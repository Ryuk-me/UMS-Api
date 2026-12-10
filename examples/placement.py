"""Placement portal: your placement status and the drives you can register for.

There is no separate placement login: the client opens the portal from the UMS session.
"""

import asyncio

from _credentials import credentials

from ums_api import UMS, close


async def main():
    ums = UMS(*credentials())
    try:
        home = await ums.placement_home()
        drives = await ums.placement_drives()
    finally:
        await close()

    print(f"Placement ID: {home['placement_id']}")
    print(f"Placement services: {home['placement_services_status']}")

    print("\nDrives")
    for drive in drives["drive_details"]:
        print(f"  {drive['drive_date']}  {drive['company']} ({drive['status']})")
    if not drives["drive_details"]:
        print("  none open")


asyncio.run(main())
