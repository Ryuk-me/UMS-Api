"""Fetch attendance, exams and pending assignments at the same time.

The client queues each student's calls (UMS throttles a session that gets many at once), so
asyncio.gather is safe, and still faster than making the calls one after another.
"""

import asyncio

from _credentials import credentials

from ums_api import UMS, close

MIN_ATTENDANCE = 75


def percent(value) -> float | None:
    try:
        return float(str(value).rstrip("%"))
    except ValueError:
        return None


async def main():
    ums = UMS(*credentials())
    try:
        attendance, exams, pending = await asyncio.gather(
            ums.attendance(), ums.exams(), ums.pending_assignments()
        )
    finally:
        await close()

    print("Attendance")
    for subject in attendance["summary"]:
        share = percent(subject["agg_attendance"])
        warning = f"  <- below {MIN_ATTENDANCE}%" if share is not None and share < MIN_ATTENDANCE else ""
        print(f"  {subject['subject_code']:<10} {subject['agg_attendance']:>5}%  {subject['subject_name']}{warning}")
    if not attendance["summary"]:
        print("  no records")

    print("\nExams")
    for exam in exams["exams"]:
        print(f"  {exam['date']} {exam['time']}  {exam['course_code']} {exam['exam_type']}, room {exam['room_no']}")
    if not exams["exams"]:
        print("  none scheduled")

    print("\nPending assignments")
    for assignment in pending["assignments"]:
        print(f"  {assignment['course_code']}: {assignment['assignment_name']}")
    if not pending["assignments"]:
        print("  none")


asyncio.run(main())
