"""Multiplexed PLE protocol client and task-local MCP discovery."""
import asyncio
import base64
import itertools
import json
import re
import time


class TaskCancelled(Exception):
    pass


def encode(data):
    if isinstance(data, str):
        data = data.encode()
    return base64.b64encode(data).decode()


def decode(data):
    return base64.b64decode(data or "")


def rpc_messages(body):
    text = body.decode("utf-8", "replace").strip()
    if not text:
        return []
    if text.startswith(("{", "[")):
        chunks = [text]
    else:
        chunks = ["\n".join(line[5:].lstrip() for line in block.splitlines()
                            if line.startswith("data:"))
                  for block in re.split(r"\r?\n\r?\n", text)]
    result = []
    for chunk in chunks:
        try:
            obj = json.loads(chunk)
            result.extend(x for x in (obj if isinstance(obj, list) else [obj])
                          if isinstance(x, dict))
        except (ValueError, TypeError):
            continue
    return result


class Wire:
    def __init__(self, ws):
        self.ws = ws
        self.ids = itertools.count(1)
        self.pending = {}
        self.cancelled = asyncio.Event()
        self.slots = asyncio.Semaphore(8)
        self.send_lock = asyncio.Lock()
        self.deadline = None

    async def send(self, data):
        async with self.send_lock:
            await self.ws.send(json.dumps(data, ensure_ascii=True))

    async def receive(self):
        try:
            async for raw in self.ws:
                msg = json.loads(raw)
                if msg.get("type") == "cancel":
                    self.cancelled.set()
                    for fut in self.pending.values():
                        if not fut.done():
                            fut.set_exception(TaskCancelled())
                    return
                if msg.get("type") == "result":
                    fut = self.pending.get(msg.get("id"))
                    if fut and not fut.done():
                        fut.set_result(msg)
        finally:
            self.cancelled.set()
            for fut in self.pending.values():
                if not fut.done():
                    fut.set_exception(TaskCancelled())

    async def request(self, kind, **fields):
        async with self.slots:
            if self.cancelled.is_set():
                raise TaskCancelled()
            ident = str(next(self.ids))
            fut = asyncio.get_running_loop().create_future()
            self.pending[ident] = fut
            try:
                await self.send(dict(type=kind, id=ident, **fields))
                return await fut
            finally:
                self.pending.pop(ident, None)

    async def shell(self, command, timeout=180):
        return await self.request("exec", command=command, timeout_sec=timeout)

    async def read(self, path):
        r = await self.request("read_file", path=path)
        if not r.get("ok"):
            raise RuntimeError(r.get("error", "read failed"))
        return decode(r.get("content_b64")), r.get("truncated", False)

    async def write(self, path, data):
        r = await self.request("write_file", path=path, content_b64=encode(data))
        if not r.get("ok"):
            raise RuntimeError(r.get("error", "write failed"))
        return r

    def remaining(self):
        return float("inf") if self.deadline is None else self.deadline - time.monotonic()


class TaskMCP:
    def __init__(self, wire, servers):
        self.wire = wire
        self.servers = {str(s["name"]): s["url"] for s in servers
                        if s.get("name") and s.get("url")}
        self.headers = {}
        self.ids = itertools.count(1)
        self.catalog = {}

    async def rpc(self, server, method, params=None, notification=False):
        if server not in self.servers:
            raise ValueError("Unknown MCP server")
        ident = next(self.ids)
        payload = {"jsonrpc": "2.0", "method": method}
        if not notification:
            payload["id"] = ident
        if params is not None:
            payload["params"] = params
        headers = self.headers.setdefault(server, {
            "Content-Type": "application/json", "Accept": "application/json, text/event-stream"})
        reply = await self.wire.request("http", method="POST", url=self.servers[server],
                                        headers=dict(headers), body_b64=encode(json.dumps(payload)),
                                        timeout_sec=180)
        if reply.get("truncated") or reply.get("status", 500) >= 400:
            raise RuntimeError("MCP transport error: " + str(reply.get("status")))
        for k, v in reply.get("headers", {}).items():
            if k.lower() == "mcp-session-id":
                headers["Mcp-Session-Id"] = v
        if notification:
            return {}
        for msg in rpc_messages(decode(reply.get("body_b64"))):
            if msg.get("id") == ident:
                if "error" in msg:
                    raise RuntimeError(str(msg["error"]))
                return msg.get("result", {})
        raise RuntimeError("Missing MCP response")

    async def discover(self):
        for server in self.servers:
            try:
                init = await self.rpc(server, "initialize", {
                    "protocolVersion": "2025-06-18", "capabilities": {},
                    "clientInfo": {"name": "loadpath", "version": "1.0"}})
                self.headers[server]["MCP-Protocol-Version"] = init.get("protocolVersion", "2025-06-18")
                await self.rpc(server, "notifications/initialized", notification=True)
                cursor = None
                for _ in range(30):
                    page = await self.rpc(server, "tools/list", {"cursor": cursor} if cursor else {})
                    for tool in page.get("tools", []):
                        if tool.get("name"):
                            self.catalog[(server, tool["name"])] = tool
                    cursor = page.get("nextCursor")
                    if not cursor:
                        break
            except (RuntimeError, ValueError, KeyError):
                continue

    def search(self, query):
        words = set(re.findall(r"[a-z0-9]+", query.lower()))
        ranked = []
        for (server, name), tool in self.catalog.items():
            hay = (name + " " + str(tool.get("description", ""))).lower()
            score = sum(w in hay for w in words)
            if score or not words:
                ranked.append((score, server, name, tool))
        ranked.sort(key=lambda x: (-x[0], x[1], x[2]))
        return [{"server": s, "name": n, "description": str(t.get("description", ""))[:500],
                 "schema": t.get("inputSchema", {})} for _, s, n, t in ranked[:12]]

    async def call(self, server, name, arguments):
        if (server, name) not in self.catalog:
            raise ValueError("Tool not in discovered catalog")
        return await self.rpc(server, "tools/call", {"name": name, "arguments": arguments})
