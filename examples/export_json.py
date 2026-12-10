"""Save everything the SDK can fetch into one JSON file.

Sections are fetched concurrently and independently: one that fails (or that UMS has nothing
for) is recorded as an error instead of losing the rest. The file holds personal data, so it
is created readable by you only.

    python export_json.py my-ums.json
"""

import asyncio
import json
import os
import sys

from _credentials import credentials

from ums_api import UMS, UMSError, close

SECTIONS = [
    "me", "messages", "syllabus", "authorities", "attendance", "assignments",
    "pending_assignments", "exams", "cgpa", "marks", "timetable", "makeup_classes",
    "announcements", "hostel", "leave_slip", "drives", "placement_home", "placement_drives",
]


async def main(path: str):
    ums = UMS(*credentials())
    try:
        await ums.login()  # fail fast on a wrong password instead of once per section
        results = await asyncio.gather(*(getattr(ums, name)() for name in SECTIONS), return_exceptions=True)
    finally:
        await close()

    export = {}
    for name, result in zip(SECTIONS, results):
        if isinstance(result, UMSError):
            export[name] = {"error": result.detail}
        elif isinstance(result, Exception):
            export[name] = {"error": f"{type(result).__name__}: {result}"}
        else:
            export[name] = result

    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(export, f, indent=2, ensure_ascii=False)
    failed = [name for name, value in export.items() if isinstance(value, dict) and "error" in value]
    print(f"Saved {len(SECTIONS) - len(failed)} of {len(SECTIONS)} sections to {path}")
    if failed:
        print("Failed: " + ", ".join(failed))


asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "ums-export.json"))
