"""The Python SDK: the same scrapers, retries and session handling the API uses.

    from ums_api import UMS

    ums = UMS("12345678", "password")
    me = await ums.me()

It logs in on first use (through FlareSolverr, see FLARESOLVERR_URL), logs in again when UMS
drops the session, and never runs two logins for one user at once: UMS allows one session
per user, so a second login would end the first.
"""

from ums_api import services, session_store, ums_client
from ums_api.schema.user_schema import UserRequests
from ums_api.scrapers.announcements_ums import get_all_annoucements
from ums_api.scrapers.assignments_ums import get_all_assignments_and_marks
from ums_api.scrapers.cgpa_term_wise import get_cgpa_term_wise
from ums_api.scrapers.exams_ums import get_exams_details
from ums_api.scrapers.get_time_table import get_time_table_details
from ums_api.scrapers.hostel_electricity_ums import get_hosteler_details
from ums_api.scrapers.hostel_leave_slip_ums import get_hostel_leave_slip
from ums_api.scrapers.know_your_authorities import get_user_heads
from ums_api.scrapers.makeup_ums import get_makeup_classes
from ums_api.scrapers.marks_term_wise import get_marks_term_wise
from ums_api.scrapers.pending_assignments_ums import get_pending_assignments
from ums_api.scrapers import placement_drives_ums, placement_portal
from ums_api.scrapers.user_course_syllabus import get_user_syllabus_with_attendance
from ums_api.scrapers.user_message import get_user_messages


class UMS:
    """One student's UMS account. Safe to share across tasks; calls are queued per user."""

    def __init__(self, reg_no: str, password: str):
        self._user = UserRequests(reg_no=reg_no, password=password, cookie="")
        self._placement = UserRequests(reg_no=reg_no, password=password, cookie="")

    def __repr__(self):
        return f"UMS(reg_no={self._user.reg_no!r})"

    async def login(self) -> None:
        """Log in now rather than on the first call; raises CREDENTIALS_NOT_VALID if wrong."""
        if self._user._ums_cookie is None:
            await services.dependency_verify_cookie_ums_home(self._user)

    async def _ums(self, scraper):
        await self.login()
        return await services.scrape(self._user, scraper)

    async def _portal(self, scraper):
        if self._placement._ums_cookie is None:
            await services.dependency_verify_cookie_placement_portal(self._placement)
        return await services.scrape(
            self._placement, scraper, services.dependency_verify_cookie_placement_portal
        )

    # UMS home
    async def me(self):
        return await self._ums(services.get_user_details)

    async def messages(self):
        return await self._ums(get_user_messages)

    async def syllabus(self):
        return await self._ums(get_user_syllabus_with_attendance)

    async def authorities(self):
        return await self._ums(get_user_heads)

    async def attendance(self):
        await self.login()
        return await services.get_attendance(self._user)

    async def assignments(self):
        return await self._ums(get_all_assignments_and_marks)

    async def pending_assignments(self):
        return await self._ums(get_pending_assignments)

    async def exams(self):
        return await self._ums(get_exams_details)

    async def cgpa(self):
        return await self._ums(get_cgpa_term_wise)

    async def marks(self):
        return await self._ums(get_marks_term_wise)

    async def timetable(self):
        return await self._ums(get_time_table_details)

    async def makeup_classes(self):
        return await self._ums(get_makeup_classes)

    async def announcements(self):
        return await self._ums(get_all_annoucements)

    async def hostel(self):
        return await self._ums(get_hosteler_details)

    async def leave_slip(self):
        """The latest hostel leave slip, or None if there is none."""
        return await self._ums(get_hostel_leave_slip)

    async def drives(self):
        """Placement drives listed on UMS."""
        return await self._ums(placement_drives_ums.get_placement_drives)

    # Placement portal (opened from the UMS session)
    async def placement_home(self):
        return await self._portal(placement_portal.get_home_page_details)

    async def placement_drives(self):
        return await self._portal(placement_portal.get_placement_drives)


async def close():
    """Close the shared HTTP connections and the session store; call once at shutdown."""
    await ums_client.close()
    await session_store.close()
