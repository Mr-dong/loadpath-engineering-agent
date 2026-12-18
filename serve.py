"""WebSocket entry point for the Loadpath engineering agent."""
import asyncio
import os

from websockets.asyncio.server import serve

from harness import run_session


async def main():
    async with serve(run_session, "0.0.0.0", int(os.environ.get("PORT", "8080")),
                     max_size=16 * 2**20, ping_interval=None):
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
