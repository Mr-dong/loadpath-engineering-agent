"""Protocol integration test with a simulated evaluator and model."""
import asyncio
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
import harness


class StubGateway:
    name = "stub"
    def __init__(self):
        self.calls = 0
    async def ask(self, messages, tools, remaining):
        self.calls += 1
        if self.calls == 1:
            return {"tool_calls": [{"id": "1", "function": {"name": "write",
                "arguments": '{"path":"hello.txt","content":"HELLO"}'}}]}, {"prompt_tokens": 5}
        if self.calls == 2:
            return {"content": "Created hello.txt."}, {}
        return {"content": "PASS File created."}, {}
    async def close(self):
        pass


class WebSocketTest(unittest.IsolatedAsyncioTestCase):
    async def test_task_lifecycle(self):
        files = {}
        with patch.object(harness, "Gateway", StubGateway):
            async with serve(harness.run_session, "127.0.0.1", 0, ping_interval=None) as server:
                port = server.sockets[0].getsockname()[1]
                async with connect(f"ws://127.0.0.1:{port}", ping_interval=None) as ws:
                    await ws.send(json.dumps({"type": "task", "protocol": 1,
                        "instruction": "Create hello.txt", "workdir": "/app",
                        "limits": {"agent_timeout_sec": 600}, "mcp_servers": []}))
                    while True:
                        msg = json.loads(await asyncio.wait_for(ws.recv(), 10))
                        if msg["type"] == "write_file":
                            import base64
                            files[msg["path"]] = base64.b64decode(msg["content_b64"]).decode()
                            await ws.send(json.dumps({"type": "result", "id": msg["id"], "ok": True}))
                        elif msg["type"] == "exec":
                            await ws.send(json.dumps({"type": "result", "id": msg["id"],
                                                      "exit_code": 0, "output": "{}"}))
                        elif msg["type"] == "done":
                            self.assertIn("hello.txt", msg["final_message"])
                            break
        self.assertEqual(files["hello.txt"], "HELLO")


if __name__ == "__main__":
    unittest.main()
