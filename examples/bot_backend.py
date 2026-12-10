"""The SDK behind a bot or web app that serves many students at once.

Keep one UMS client per student and reuse it across their requests: it holds the session,
so most requests need no login. Creating a new client per request would log in every time,
which is slow (~10 s) and ends the student's other UMS sessions (UMS allows one per account).

Different students run fully in parallel; one student's calls are queued by the SDK.
"""

import asyncio

from _credentials import credentials

from ums_api import UMS, UMSError, close


class Students:
    def __init__(self):
        self._clients: dict[str, tuple[str, UMS]] = {}  # reg_no -> (password, client)

    def client(self, reg_no: str, password: str) -> UMS:
        known = self._clients.get(reg_no)
        # a changed password gets a fresh client; the old one could only fail now
        if known is None or known[0] != password:
            known = self._clients[reg_no] = (password, UMS(reg_no, password))
        return known[1]

    def forget(self, reg_no: str):
        """Call when a student logs out of your app or their password stops working."""
        self._clients.pop(reg_no, None)


students = Students()


async def handle(reg_no: str, password: str, command: str) -> str:
    """What a chat command would do: one reply per request."""
    ums = students.client(reg_no, password)
    try:
        if command == "/cgpa":
            me = await ums.me()
            return f"{me['name']}: CGPA {me['cgpa']}"
        if command == "/attendance":
            me = await ums.me()
            return f"Overall attendance: {me['agg_attendance']}%"
        if command == "/exams":
            exams = (await ums.exams())["exams"]
            return "\n".join(f"{e['date']} {e['course_code']} {e['exam_type']}" for e in exams) or "No exams scheduled"
        return "Commands: /cgpa, /attendance, /exams"
    except UMSError as e:
        if e.status_code == 403:  # wrong password
            students.forget(reg_no)
        return f"Sorry: {e.detail}"


async def main():
    reg_no, password = credentials()
    try:
        # three requests arriving together from the same student: one login, shared session
        replies = await asyncio.gather(*(handle(reg_no, password, c) for c in ["/cgpa", "/attendance", "/exams"]))
        print("\n\n".join(replies))
    finally:
        await close()  # at app shutdown, not per request


asyncio.run(main())
