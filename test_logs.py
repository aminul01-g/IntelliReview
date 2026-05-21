import asyncio
import logging
from api.routes.queue_status import get_queue_status
import sys

logging.basicConfig(level=logging.INFO, stream=sys.stdout)

async def main():
    print("Running queue status with INFO level (warnings should NOT appear):")
    await get_queue_status()
    print("Done.")

asyncio.run(main())
