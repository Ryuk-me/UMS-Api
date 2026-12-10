"""One HTTP connection pool for every UMS scraper call.

Opening a ClientSession per call paid a new TCP + TLS handshake to Cloudflare on every
request; a shared session keeps those connections alive and reuses them.
"""

from contextlib import asynccontextmanager
from urllib.parse import urlsplit

import aiohttp

_session: aiohttp.ClientSession | None = None


class SessionExpired(Exception):
    """UMS redirected the request to its login page."""


# Loading any of these ends the UMS / placement session server-side, even when UMS sent us
# there by mistake (it does, in bursts). Stopping at the redirect keeps a live session alive.
_SESSION_ENDING_PATHS = ("/loginnew.aspx", "/removesession.aspx", "/lpuums", "/lpuums/")


async def _stop_before_login_page(session, ctx, params):
    path = urlsplit(params.response.headers.get("Location", "")).path.lower()
    if path.endswith(_SESSION_ENDING_PATHS[:2]) or path in _SESSION_ENDING_PATHS[2:]:
        raise SessionExpired(path)


def redirect_guard() -> aiohttp.TraceConfig:
    """Pass in trace_configs to make a session raise SessionExpired instead of logging out."""
    trace = aiohttp.TraceConfig()
    trace.on_request_redirect.append(_stop_before_login_page)
    return trace


def get_session() -> aiohttp.ClientSession:
    global _session
    if _session is None or _session.closed:
        _session = aiohttp.ClientSession(
            # cookies are per user and sent as headers; a shared jar would leak them across users
            cookie_jar=aiohttp.DummyCookieJar(),
            timeout=aiohttp.ClientTimeout(total=30),
            trace_configs=[redirect_guard()],
        )
    return _session


@asynccontextmanager
async def session():
    """Drop-in for `async with aiohttp.ClientSession() as session` that leaves the pool open."""
    yield get_session()


async def close():
    if _session is not None and not _session.closed:
        await _session.close()
