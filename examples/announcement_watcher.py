"""Keep one client running and print new announcements as they appear. Stop with Ctrl+C.

A long-lived UMS object keeps its session between calls and logs in again by itself when UMS
ends it, so there are no cookies to manage. Don't poll often: every check is a request to UMS.
"""

import asyncio

from _credentials import credentials

from ums_api import UMS, close

CHECK_EVERY_SECONDS = 15 * 60


async def main():
    ums = UMS(*credentials())
    seen: set[str] = set()
    try:
        while True:
            result = await ums.announcements()
            items = result["annoucements"]  # sic: the key is spelled this way in the API too
            new = [a for a in items if a["announcement_id"] not in seen]
            if not seen:
                print(f"{len(items)} announcements so far; watching for new ones...")
            else:
                for a in new:
                    print(f"[{a['date']} {a['time']}] {a['category_name']}: {a['subject']} ({a['employee_name']})")
            seen.update(a["announcement_id"] for a in items)
            await asyncio.sleep(CHECK_EVERY_SECONDS)
    finally:
        await close()


try:
    asyncio.run(main())
except KeyboardInterrupt:
    pass
