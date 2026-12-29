"""Competition server. The official bridge owns cancellation and wire framing."""
import taskbridge
from client import Endpoint
from harness import Settings, run_task


async def solve(session):
    endpoint = Endpoint.official()
    try:
        return await run_task(session, endpoint, Settings.from_env())
    finally:
        await endpoint.close()


if __name__ == "__main__":
    taskbridge.run(solve)
