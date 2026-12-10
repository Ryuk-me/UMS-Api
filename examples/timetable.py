"""Today's classes from the weekly timetable (pass a day name to see another day).

    python timetable.py
    python timetable.py Friday
"""

import asyncio
import sys
from datetime import date

from _credentials import credentials

from ums_api import UMS, close


async def main(day: str):
    ums = UMS(*credentials())
    try:
        result = await ums.timetable()
    finally:
        await close()

    slots = result["time_table"].get(day)
    if slots is None:
        sys.exit(f"Unknown day {day!r}; use one of: {', '.join(result['time_table'])}")

    print(f"{day} (section {result['section']}, updated {result['last_updated']})")
    classes = {time: subject for time, subject in slots.items() if subject}  # empty = free slot
    for time, subject in classes.items():
        print(f"  {time:<14} {subject}")
    if not classes:
        print("  no classes")
    print("\nLegend: " + ", ".join(f"{code} = {meaning}" for code, meaning in result["legends"].items() if meaning))


day = sys.argv[1].capitalize() if len(sys.argv) > 1 else date.today().strftime("%A")
asyncio.run(main(day))
