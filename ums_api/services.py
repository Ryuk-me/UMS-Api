import asyncio
import json

from ums_api.schema import user_schema
from ums_api.constants import constant
from ums_api import error_status, session_store, ums_client
from ums_api.scrapers.login_ums import (
    RETRY_DELAYS,
    check_auth_status_ums_home,
    login_using_reg_no_ums_home,
    check_auth_status_placement_portal,
    placement_sso,
    ums_part,
)
from ums_api.scrapers.attendance_summary import get_attendance_detail, get_attendance_summary
from ums_api.utilities.clean_str_regex import regex_replace_str


async def get_user_details(cookie: str):
    async with ums_client.session() as session:
        headers = dict(constant.USER_AGENT_JSON)  # copy: a Cookie set on the shared dict leaks across users
        headers["Cookie"] = cookie
        resp = await session.post(
            constant.UMS_STUDENT_BASIC_INFO_URL,
            headers=headers,
            data=json.dumps({}),
        )
        rs_json = await resp.json()
        obj = rs_json["d"][0]
        new_user = {}
        new_user["registration_number"] = obj["Registrationnumber"]
        new_user["name"] = obj["StudentName"]
        new_user["program"] = regex_replace_str(obj["Program"])
        new_user["section"] = obj["Section"]
        new_user["profile_image"] = obj["StudentPicture"]
        new_user["dob"] = obj["DateofBirth"]
        new_user["cgpa"] = obj["CGPA"]
        new_user["agg_attendance"] = obj["AggAttendance"]
        new_user["roll_number"] = obj["RollNumber"]
        new_user["phone"] = obj["StudentMobile"]
        return new_user


######################################
#
#    Dependencies
#
######################################


def client_token(user, cookie: str) -> str:
    return session_store.client_token(user.reg_no, user.password, cookie)


def _use_session(user: user_schema.UserRequests, cookie: str):
    user._ums_cookie = cookie  # for the scrapers; never leaves the server
    user.cookie = client_token(user, cookie)  # what the route hands back


async def login_ums(user, dead_cookie: str | None = None) -> str:
    # one login per user across all workers: a second UMS login would end the first one
    async with session_store.login_lock(user.reg_no):
        cached = await session_store.fresh_login(user.reg_no, user.password)
        # A login under a minute old, made with this password, is trusted without a check:
        # a throttled check would call it dead and log in again, ending it for every request
        # already using it. Only the session the caller just found dead is never reused.
        if cached and cached != dead_cookie:
            return cached
        cookie = await login_using_reg_no_ums_home(user)  # raises on a wrong password
        await session_store.remember_login(user.reg_no, user.password, cookie)
        return cookie


async def login_placement(user, dead_cookie: str | None = None) -> str:
    for _ in range(2):
        ums_cookie = await login_ums(user, dead_cookie)  # reuse the user's UMS session rather than end it
        async with session_store.login_lock(user.reg_no):
            cookie = await placement_sso(ums_cookie)
        if cookie:
            return cookie
        dead_cookie = ums_cookie  # SSO refused it: that UMS session is gone too
    raise error_status.SOMETHING_WRONG_WITH_UMS_SERVER


async def dependency_verify_cookie_ums_home(user: user_schema.UserRequests):
    cookie = session_store.open_client_token(user.cookie, user.reg_no, user.password)
    alive = False
    if cookie:
        async with session_store.call_slot(user.reg_no):
            alive = await check_auth_status_ums_home(cookie)
    if not alive:  # also a token that isn't this user's: log in with the request's own creds
        cookie = await login_ums(user, dead_cookie=cookie)
    _use_session(user, cookie)
    return user


async def dependency_verify_cookie_placement_portal(user: user_schema.UserRequests):
    cookie = session_store.open_client_token(user.cookie, user.reg_no, user.password)
    alive = False
    if cookie:
        async with session_store.call_slot(user.reg_no):
            alive = await check_auth_status_placement_portal(cookie)
    if not alive:
        renewed = None
        if cookie:
            # one bad page load makes the portal drop its session (RemoveSession.aspx) while the
            # UMS session usually survives, so renew from it before paying for a full login.
            # Not cached: renewing proves the cookie, not the password.
            async with session_store.login_lock(user.reg_no):
                renewed = await placement_sso(cookie)
        cookie = renewed or await login_placement(user, dead_cookie=cookie and ums_part(cookie))
    _use_session(user, cookie)
    return user


async def dependency_placement_session(user: user_schema.UserRequests):
    """Placement route dependency: a valid token is used without loading the portal first.

    A portal check costs a 5-12s page load and the scraper loads the same page anyway; on a
    dead session the redirect guard stops it and scrape() re-checks and renews.
    """
    cookie = session_store.open_client_token(user.cookie, user.reg_no, user.password)
    if cookie is None:
        return await dependency_verify_cookie_placement_portal(user)
    _use_session(user, cookie)
    return user


async def scrape(user: user_schema.UserRequests, scraper, reauth=dependency_verify_cookie_ums_home):
    """Run scraper(cookie), recovering from UMS dropping the session mid-request.

    UMS sometimes answers a valid session with {"d": null} or a login page, which the
    scrapers hit as a parse error. Re-check the session (logging in again if it died)
    and retry; the last failure is re-raised so real layout changes stay visible.
    """
    for attempt, delay in enumerate(RETRY_DELAYS):
        await asyncio.sleep(delay)
        try:
            async with session_store.call_slot(user.reg_no):
                return await scraper(user._ums_cookie)
        except error_status.UMSError:  # a real answer (wrong password, not found): don't retry
            raise
        except Exception:
            if attempt == len(RETRY_DELAYS) - 1:
                raise
            await reauth(user)


async def get_attendance(user: user_schema.UserRequests):
    """Attendance summary with each subject's detailed attendance merged in."""
    # each takes one of the user's UMS call slots; concurrent re-logins collapse into one
    summary, details = await asyncio.gather(
        scrape(user, get_attendance_summary),
        scrape(user, get_attendance_detail),
    )
    for subject in summary["summary"]:
        subject["detailed_attendance"] = details[subject["subject_code"]]
    return summary
