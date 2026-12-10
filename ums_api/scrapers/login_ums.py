import asyncio
from bs4 import BeautifulSoup
import aiohttp
from ums_api.constants import constant
from ums_api.schema.user_schema import UserLogin
from ums_api import error_status, ums_client
from ums_api.Config import settings


async def solve_cloudflare(url: str) -> dict:
    """Load url in FlareSolverr's browser: clears the Cloudflare challenge and solves the Turnstile widget."""
    # tabs_till_verify: Tab presses from page load to the Turnstile checkbox (txtU -> password -> widget)
    payload = {"cmd": "request.get", "url": url, "maxTimeout": 90000, "tabs_till_verify": 2}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(settings.FLARESOLVERR_URL, json=payload) as res:
                data = await res.json()
    except aiohttp.ClientError:
        raise error_status.SOMETHING_WRONG_WITH_UMS_SERVER
    solution = data.get("solution") or {}
    if data.get("status") != "ok" or not solution.get("turnstile_token"):
        raise error_status.SOMETHING_WRONG_WITH_UMS_SERVER
    # cf_clearance is bound to the browser's User-Agent: keep every scraper's headers on it
    for headers in (constant.USER_AGENT_ONLY, constant.USER_AGENT_FORM_URL_ENCODED, constant.USER_AGENT_JSON):
        headers["User-Agent"] = solution["userAgent"]
    return solution


async def login_using_reg_no_ums_home(user: UserLogin):
    url = constant.UMS_LOGIN_URL
    solution = await solve_cloudflare(url)
    headers = dict(constant.USER_AGENT_FORM_URL_ENCODED)
    cookies = {c["name"]: c["value"] for c in solution["cookies"]}
    async with aiohttp.ClientSession(cookies=cookies) as session:
        async with session.get(
            url,
            headers=headers,
        ) as res:
            #! This will get us first event and view state
            if res.status == 403:  # Cloudflare challenge, no login form served
                raise error_status.SOMETHING_WRONG_WITH_UMS_SERVER
            html = await res.text()
            soup = BeautifulSoup(html, "lxml")
            __LASTFOCUS = ""
            __EVENTTARGET = ""
            __EVENTARGUMENT = ""
            __VIEWSTATE = soup.find("input", {"id": "__VIEWSTATE"})["value"]
            __VIEWSTATEGENERATOR = soup.find("input", {"id": "__VIEWSTATEGENERATOR"})[
                "value"
            ]
            __SCROLLPOSITIONX = "0"
            __SCROLLPOSITIONY = "0"
            __EVENTVALIDATION = soup.find("input", {"id": "__EVENTVALIDATION"})["value"]
            txtU = user.reg_no
            # password/submit field names are randomized on every page render
            pwd_field = soup.find("input", {"type": "password"})["name"]
            DropDownList1 = "1"
            ddlStartWith = "StudentDashboard.aspx"

            #! Payload just with reg_number.
            payload_with_reg_no_only = {
                "__LASTFOCUS": __LASTFOCUS,
                "__EVENTTARGET": "txtU",
                "__EVENTARGUMENT": __EVENTARGUMENT,
                "__VIEWSTATE": (__VIEWSTATE),
                "__VIEWSTATEGENERATOR": __VIEWSTATEGENERATOR,
                "__SCROLLPOSITIONX": __SCROLLPOSITIONX,
                "__SCROLLPOSITIONY": __SCROLLPOSITIONY,
                "__EVENTVALIDATION": (__EVENTVALIDATION),
                "txtU": txtU,
                pwd_field: "",
                "DropDownList1": DropDownList1,
            }
            soup.decompose()
            #! Here we will make a post request just with the user id and it will give us updated states
            async with session.post(
                url, headers=headers, data=payload_with_reg_no_only
            ) as res:
                html = await res.text()
                soup = BeautifulSoup(html, "lxml")

                __VIEWSTATE = soup.find("input", {"id": "__VIEWSTATE"})["value"]
                __VIEWSTATEGENERATOR = soup.find(
                    "input", {"id": "__VIEWSTATEGENERATOR"}
                )["value"]
                __SCROLLPOSITIONX = "0"
                __SCROLLPOSITIONY = "0"
                __EVENTVALIDATION = soup.find("input", {"id": "__EVENTVALIDATION"})[
                    "value"
                ]
                pwd_field = soup.find("input", {"type": "password"})["name"]
                submit_field = soup.find("input", {"type": "submit"})["name"]

                #! Payload with updated state and Password
                payload = {
                    "__LASTFOCUS": __LASTFOCUS,
                    "__EVENTTARGET": __EVENTTARGET,
                    "__EVENTARGUMENT": __EVENTARGUMENT,
                    "__VIEWSTATE": (__VIEWSTATE),
                    "__VIEWSTATEGENERATOR": __VIEWSTATEGENERATOR,
                    "__SCROLLPOSITIONX": __SCROLLPOSITIONX,
                    "__SCROLLPOSITIONY": __SCROLLPOSITIONY,
                    "__EVENTVALIDATION": (__EVENTVALIDATION),
                    "txtU": txtU,
                    pwd_field: user.password,
                    "ddlStartWith": ddlStartWith,
                    submit_field: "Login",
                    # single-use, valid ~300s; Cloudflare verifies it by sitekey, not by page render
                    "cf-turnstile-response": solution["turnstile_token"],
                }
                soup.decompose()
                #! SignIn with updated payload
                async with session.post(url, headers=headers, data=payload) as res:
                    asp_cookie = None
                    try:
                        asp_cookie = res.request_info.headers["Cookie"]
                    except:
                        await session.close()
                        raise error_status.SOMETHING_WRONG_WITH_UMS_SERVER
                    await session.close()
                    # only a successful login redirects to the dashboard; a separate API check
                    # on a new connection sometimes gets {"d": null} and rejected valid logins
                    if res.url.path.lower().endswith("/studentdashboard.aspx"):
                        return asp_cookie
                    raise error_status.CREDENTIALS_NOT_VALID



# UMS answers ~10-20% of calls on a valid session as logged out (API {"d": null}, page
# redirect to login), in bursts, and far more when one session sends many calls at once.
# Retries are spaced out to get past a burst: calling a live session dead triggers a new
# login (~12s), which really does end the session for every other request.
RETRY_DELAYS = (0, 0.5, 1.5, 3.0)


def ums_part(cookie: str) -> str:
    """A placement cookie minus the portal's own session: the UMS session it was opened from."""
    parts = [p.strip() for p in cookie.split(";")]
    return "; ".join(p for p in parts if p and not p.startswith("ASP.NET_SessionId="))


async def placement_sso(cookie: str):
    """Open the placement portal from a UMS session; returns its cookie, or None if UMS refused."""
    # /Placements/ has no login form of its own any more: the UMS session opens it through
    # an SSO redirect (UMS menu "Placement Portal") that sets the portal's ASP.NET_SessionId.
    # Drop any old portal session so the redirect issues a fresh one.
    headers = {**constant.USER_AGENT_ONLY, "Cookie": ums_part(cookie)}
    # own session: the SSO hop needs a cookie jar to carry the new portal session
    async with aiohttp.ClientSession(trace_configs=[ums_client.redirect_guard()]) as session:
        for delay in RETRY_DELAYS:
            await asyncio.sleep(delay)
            try:
                async with session.get(constant.UMS_PLACEMENT_SSO_URL, headers=headers) as res:
                    if res.url.path.lower().endswith("/homeplacementstudent.aspx"):
                        return res.request_info.headers["Cookie"]
            except ums_client.SessionExpired:
                continue
    return None


async def check_auth_status_ums_home(cookie) -> bool:
    headers = {**constant.USER_AGENT_JSON, "Cookie": cookie}
    async with ums_client.session() as session:
        for delay in RETRY_DELAYS:
            await asyncio.sleep(delay)
            try:
                async with session.post(
                    constant.UMS_STUDENT_BASIC_INFO_URL, headers=headers, data="{}"
                ) as resp:
                    rs_json = await resp.json(content_type=None)
            except (ValueError, ums_client.SessionExpired):  # HTML: challenge / login page
                continue
            if rs_json and rs_json.get("d"):
                return True
    return False


async def check_auth_status_placement_portal(cookie) -> bool:
    headers = {**constant.USER_AGENT_ONLY, "Cookie": cookie}
    async with ums_client.session() as session:
        for delay in RETRY_DELAYS:
            await asyncio.sleep(delay)
            try:
                async with session.get(
                    constant.UMS_PLACEMENT_PORTAL_HOME_PAGE, headers=headers
                ) as resp:
                    if resp.url.path.lower().endswith("/homeplacementstudent.aspx"):
                        return True
            except ums_client.SessionExpired:  # stopped before RemoveSession.aspx ended it
                continue
    return False
