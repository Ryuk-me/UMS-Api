"""For each subject: how many classes you can still miss, or must attend, to stay at a target.

Attendance is attended / delivered. Missing m more classes gives attended / (delivered + m);
attending a more in a row gives (attended + a) / (delivered + a).
"""

import asyncio
import math
from fractions import Fraction

from _credentials import credentials

from ums_api import UMS, close

TARGET = Fraction(75, 100)  # exact: float rounding would be off by one at the boundary


def plan(attended: int, delivered: int) -> str:
    if delivered == 0:
        return "no classes yet"
    if Fraction(attended, delivered) >= TARGET:
        can_miss = math.floor(attended / TARGET - delivered)
        return f"can miss {can_miss} more"
    must_attend = math.ceil((TARGET * delivered - attended) / (1 - TARGET))
    return f"attend the next {must_attend} in a row"


async def main():
    ums = UMS(*credentials())
    try:
        attendance = await ums.attendance()
    finally:
        await close()

    print(f"Target: {float(TARGET):.0%}\n")
    if not attendance["summary"]:
        print("UMS has no attendance records for you.")
    for subject in attendance["summary"]:
        try:
            attended, delivered = int(subject["total_attended"]), int(subject["total_delivered"])
        except (TypeError, ValueError):
            continue  # UMS left the numbers out for this subject
        share = attended / delivered if delivered else 0
        print(f"{subject['subject_code']:<10} {attended:>3}/{delivered:<3} {share:>6.1%}  {plan(attended, delivered)}")


asyncio.run(main())
