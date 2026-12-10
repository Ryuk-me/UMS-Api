"""Log in and print who you are."""

import asyncio

from _credentials import credentials

from ums_api import UMS, UMSError, close


async def main():
    ums = UMS(*credentials())
    try:
        me = await ums.me()  # logs in on the first call
    except UMSError as e:  # wrong password, UMS down...
        print(f"UMS refused ({e.status_code}): {e.detail}")
        return
    finally:
        await close()  # once, when you are done with every client

    print(f"{me['name']} ({me['registration_number']})")
    print(f"Program: {me['program']}, section {me['section']}")
    print(f"CGPA: {me['cgpa']}, attendance: {me['agg_attendance']}%")


asyncio.run(main())
