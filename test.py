import asyncio
import sys
import aiohttp


async def main():
    print(sys.version.split()[0], "aiohttp", aiohttp.__version__)
    ok = 0
    for i in range(10):
        try:
            async with aiohttp.ClientSession() as s:
                timeout = aiohttp.ClientTimeout(total=10)
                async with s.get("https://api.telegram.org", allow_redirects=False, timeout=timeout):
                    ok += 1
        except Exception as e:
            print(type(e).__name__)
        await asyncio.sleep(2)
    print(f"Natija: {ok}/10")


asyncio.run(main())