"""Term-wise TGPA with each course's grade, and how many of each grade you got."""

import asyncio
from collections import Counter

from _credentials import credentials

from ums_api import UMS, close


async def main():
    ums = UMS(*credentials())
    try:
        me, result = await asyncio.gather(ums.me(), ums.cgpa())
    finally:
        await close()

    print(f"CGPA: {me['cgpa']}\n")
    grades = Counter()
    for term, details in result["cgpa"].items():  # term is a label such as "Term : I"
        print(f"{term}  TGPA {details['tgpa']}")
        for course in details["course_grades"]:
            print(f"    {course['grade']:<3} {course['course_code']:<9} {course['course_name']}")
            grades[course["grade"]] += 1
        print()

    print("Grades: " + ", ".join(f"{grade} x{count}" for grade, count in sorted(grades.items())))


asyncio.run(main())
