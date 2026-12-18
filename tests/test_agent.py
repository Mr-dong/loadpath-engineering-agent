import asyncio
import base64
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import History, loop, SYSTEM
from transport import TaskMCP, Wire, decode, encode, rpc_messages


class FakeWire:
    deadline = None
    def __init__(self):
        self.cancelled = asyncio.Event()
        self.sent = []
        self.files = {}
    def remaining(self):
        return 1000
    async def send(self, obj):
        self.sent.append(obj)
    async def write(self, path, data):
        self.files[path] = data
        return {"ok": True, "size": len(data)}
    async def read(self, path):
        return self.files[path].encode(), False
    async def shell(self, command, timeout):
        return {"exit_code": 0, "output": command}


class FakeGateway:
    name = "test"
    def __init__(self):
        self.turn = 0
    async def ask(self, messages, tools, remaining):
        self.turn += 1
        if self.turn == 1:
            return {"tool_calls": [{"id": "c1", "function": {"name": "write",
                "arguments": json.dumps({"path": "report.md", "content": "Checked 2 kN"})}}]}, {"prompt_tokens": 7}
        if self.turn == 2:
            assert messages[-1]["role"] == "tool"
            return {"tool_calls": [{"id": "c2", "function": {"name": "read",
                "arguments": '{"path":"report.md"}'}}]}, {}
        assert "Checked 2 kN" in messages[-1]["content"]
        return {"content": "Wrote report.md"}, {}


class AgentTests(unittest.IsolatedAsyncioTestCase):
    async def test_worker_round_trip(self):
        wire = FakeWire()
        result = await loop(FakeGateway(), wire, TaskMCP(wire, []), SYSTEM, "Write report")
        self.assertIn("report.md", result)
        self.assertEqual(wire.files["report.md"], "Checked 2 kN")
        self.assertEqual(wire.sent[0]["type"], "usage")

    def test_mcp_messages(self):
        self.assertEqual(rpc_messages(b'data: {"id":1,"result":{}}\n\n')[0]["id"], 1)
        self.assertEqual(decode(encode("units")), b"units")

    def test_history_preserves_tool_pairs(self):
        h = History("sys", "task")
        h.turns = [[{"role": "assistant", "tool_calls": [{"function": {
            "name": "shell", "arguments": "a"}}]}, {"role": "tool", "content": "x" * 120000}]]
        h.trim()
        self.assertFalse(any(m["role"] == "tool" for m in h.messages()))
        self.assertTrue(h.notes)

    def test_mcp_search(self):
        mcp = TaskMCP(None, [])
        mcp.catalog[("cad", "inspect")] = {"description": "Inspect drawing layers", "inputSchema": {}}
        self.assertEqual(mcp.search("drawing")[0]["name"], "inspect")

    async def test_wire_request(self):
        class Socket:
            async def send(self, raw):
                msg = json.loads(raw)
                fut = wire.pending[msg["id"]]
                fut.set_result({"type": "result", "id": msg["id"], "exit_code": 0})
        wire = Wire(Socket())
        reply = await wire.shell("true")
        self.assertEqual(reply["exit_code"], 0)
        self.assertFalse(wire.pending)


if __name__ == "__main__":
    unittest.main()

class EngineeringTests(unittest.TestCase):
    def test_units(self):
        from engineering import convert
        self.assertAlmostEqual(convert(1, "ft", "mm"), 304.8)
        with self.assertRaises(ValueError):
            convert(1, "ft", "kN")

    def test_clash(self):
        from engineering import overlaps
        boxes = [{"id": "a", "min": [0,0,0], "max": [2,2,2]},
                 {"id": "b", "min": [1,1,1], "max": [3,3,3]},
                 {"id": "c", "min": [2,0,0], "max": [3,1,1]}]
        self.assertEqual(len(overlaps(boxes)), 1)
