"""Offline checks that one user's cookie or session never reaches another user.

No UMS access needed: a local echo server stands in for UMS, and logins are faked.
"""

import asyncio
import glob
import multiprocessing
import os
import time

import pytest
from aiohttp import web
from pydantic import SecretStr

from ums_api import UMS, error_status, services, session_store, ums_client
from ums_api.Config import settings
from ums_api.constants import constant
from ums_api.schema.user_schema import UserLogin, UserRequests

TEST_KEY = "test-key-" + "x" * 32
# opt-in: the Redis tests FLUSH this database, so point it at a throwaway Redis
REDIS_TEST_URL = os.environ.get("REDIS_TEST_URL")


@pytest.fixture(params=["memory", "sqlite", "redis"])
def store(request, monkeypatch, tmp_path):
    """The login store on each backend, isolated per test."""
    key = None if request.param == "memory" else SecretStr(TEST_KEY)  # the SDK default
    monkeypatch.setattr(settings, "SESSION_STORE_KEY", key)
    monkeypatch.setattr(settings, "SESSION_DB_PATH", str(tmp_path / "store.db"))
    if request.param == "redis":
        if not REDIS_TEST_URL:
            pytest.skip("set REDIS_TEST_URL to a throwaway Redis to run the Redis backend")
        import redis

        redis.from_url(REDIS_TEST_URL).flushdb()
        monkeypatch.setattr(settings, "REDIS_URL", SecretStr(REDIS_TEST_URL))
    else:
        monkeypatch.setattr(settings, "REDIS_URL", None)
    monkeypatch.setattr(session_store, "_backend", None)
    return request.param


def run(coro):
    """asyncio.run that also closes the store inside the same event loop."""

    async def main():
        try:
            return await coro
        finally:
            await session_store.close()

    return asyncio.run(main())


async def _echo_server():
    async def echo(request):
        resp = web.json_response({"cookie": request.headers.get("Cookie")})
        # a real server setting cookies must not make the shared pool remember them
        resp.set_cookie("ASP.NET_SessionId", "set-by-server")
        return resp

    app = web.Application()
    app.router.add_get("/", echo)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    # a hostname, not an IP: aiohttp jars ignore cookies from bare IPs, hiding a leak
    return runner, f"http://localhost:{port}/"


def test_shared_pool_never_mixes_cookies():
    async def main():
        runner, url = await _echo_server()
        try:

            async def fetch(i):
                headers = dict(constant.USER_AGENT_ONLY)
                headers["Cookie"] = f"user={i}"
                async with ums_client.session() as session:
                    async with session.get(url, headers=headers) as res:
                        return i, (await res.json())["cookie"]

            results = await asyncio.gather(*(fetch(i) for i in range(300)))
            assert all(cookie == f"user={i}" for i, cookie in results)
            assert len(ums_client.get_session().cookie_jar) == 0
            assert "Cookie" not in constant.USER_AGENT_ONLY
        finally:
            await ums_client.close()
            await runner.cleanup()

    asyncio.run(main())


def test_redirect_to_login_page_is_never_followed():
    hits = []

    async def main():
        async def page(request):
            raise web.HTTPFound("/LpuUms/LoginNew.aspx")

        async def login_page(request):
            hits.append("login")  # loading this ends the user's UMS session
            return web.Response(text="login")

        app = web.Application()
        app.router.add_get("/page", page)
        app.router.add_get("/LpuUms/LoginNew.aspx", login_page)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        port = site._server.sockets[0].getsockname()[1]
        try:
            async with ums_client.session() as session:
                await session.get(f"http://127.0.0.1:{port}/page")
        except ums_client.SessionExpired:
            return "stopped"
        finally:
            await ums_client.close()
            await runner.cleanup()

    assert asyncio.run(main()) == "stopped"
    assert hits == []


def _fake_logins(monkeypatch, passwords):
    calls = []

    async def login(user):
        calls.append(user.reg_no)
        await asyncio.sleep(0.05)  # let concurrent requests queue up behind the lock
        if passwords[user.reg_no] != user.password:
            raise error_status.CREDENTIALS_NOT_VALID
        return f"session-of-{user.reg_no}-{len(calls)}"

    async def is_valid(cookie):
        return cookie is not None and cookie.startswith("session-of-")

    monkeypatch.setattr(services, "login_using_reg_no_ums_home", login)
    monkeypatch.setattr(services, "check_auth_status_ums_home", is_valid)
    return calls


def test_concurrent_logins_share_one_session_per_user(store, monkeypatch):
    calls = _fake_logins(monkeypatch, {"A": "pa", "B": "pb"})
    reqs = [UserRequests(reg_no=r, password=p, cookie="dead") for r, p in [("A", "pa"), ("B", "pb")] * 5]

    async def main():
        await asyncio.gather(*(services.dependency_verify_cookie_ums_home(u) for u in reqs))

    run(main())
    assert sorted(calls) == ["A", "B"]  # one login per user, not one per request
    assert all(u._ums_cookie.startswith(f"session-of-{u.reg_no}-") for u in reqs)
    assert not any("session-of" in u.cookie for u in reqs)  # clients only get tokens


def test_token_only_opens_for_its_owner(store, monkeypatch):
    calls = _fake_logins(monkeypatch, {"A": "pa", "B": "pb"})

    async def main():
        token_a = services.client_token(UserLogin(reg_no="A", password="pa"), "session-of-A-0")
        assert session_store.open_client_token(token_a, "A", "pa") == "session-of-A-0"
        assert session_store.open_client_token(token_a, "A", "guess") is None
        assert session_store.open_client_token(token_a, "B", "pa") is None
        assert session_store.open_client_token(token_a[:-4] + "AAAA", "A", "pa") is None
        assert session_store.open_client_token("session-of-A-0", "A", "pa") is None  # raw cookie

        # B presents A's token: B must never get A's session, only one of their own
        b = UserRequests(reg_no="B", password="pb", cookie=token_a)
        await services.dependency_verify_cookie_ums_home(b)
        assert b._ums_cookie.startswith("session-of-B-")
        assert session_store.open_client_token(b.cookie, "B", "pb") == b._ums_cookie

    run(main())
    assert calls == ["B"]


def test_wrong_password_never_gets_cached_session(store, monkeypatch):
    _fake_logins(monkeypatch, {"A": "pa"})

    async def main():
        await services.login_ums(UserLogin(reg_no="A", password="pa"))
        assert await session_store.fresh_login("A", "guess") is None
        try:
            await services.login_ums(UserLogin(reg_no="A", password="guess"))
        except error_status.CREDENTIALS_NOT_VALID:
            return None
        return "leaked"

    assert run(main()) is None


def test_cached_session_expires(store, monkeypatch):
    calls = _fake_logins(monkeypatch, {"A": "pa"})
    monkeypatch.setattr(session_store, "FRESH_LOGIN_SECONDS", 1)

    async def main():
        await services.login_ums(UserLogin(reg_no="A", password="pa"))
        await asyncio.sleep(1.2)
        await services.login_ums(UserLogin(reg_no="A", password="pa"))

    run(main())
    assert calls == ["A", "A"]  # second request had to prove the password again


def test_placement_renewal_is_not_cached(store, monkeypatch):
    async def is_valid(cookie):
        return False

    async def sso(cookie):
        return f"portal-from-{cookie}"

    monkeypatch.setattr(services, "check_auth_status_placement_portal", is_valid)
    monkeypatch.setattr(services, "placement_sso", sso)

    async def main():
        token = services.client_token(UserLogin(reg_no="A", password="pa"), "ums-A")
        user = UserRequests(reg_no="A", password="pa", cookie=token)
        await services.dependency_verify_cookie_placement_portal(user)
        # renewing proves the cookie, not the password: nothing to reuse for the next login
        return user._ums_cookie, await session_store.fresh_login("A", "pa")

    assert run(main()) == ("portal-from-ums-A", None)


def test_store_holds_no_plaintext(store, tmp_path):
    secret_cookie, password, reg_no = "_ga_B0Z6G6GCD8=SECRETSESSIONVALUE", "hunter2-pass", "12345678"

    async def main():
        await session_store.remember_login(reg_no, password, secret_cookie)
        assert await session_store.fresh_login(reg_no, password) == secret_cookie
        if store == "redis":
            r = session_store._backend._redis
            return b"".join([k + (await r.get(k) or b"") async for k in r.scan_iter("ums:*")])
        return b"".join(open(f, "rb").read() for f in glob.glob(str(tmp_path / "store.db*")))

    if store == "memory":
        pytest.skip("the memory store writes nothing anywhere")
    raw = run(main())
    if store == "sqlite":  # the db and the -wal/-shm files SQLite makes next to it
        assert {oct(os.stat(f).st_mode & 0o777) for f in glob.glob(str(tmp_path / "store.db*"))} == {"0o600"}
    assert raw  # something was stored...
    for plain in (secret_cookie, "SECRETSESSIONVALUE", password, reg_no):
        assert plain.encode() not in raw  # ...but none of it readable


def test_token_holds_no_plaintext(store):
    token = session_store.client_token("12345678", "hunter2-pass", "_ga_B0Z6G6GCD8=SECRETVALUE")
    for plain in ("12345678", "hunter2-pass", "SECRETVALUE"):
        assert plain not in token


def test_secrets_never_in_repr():
    user = UserRequests(reg_no="1", password="pw-SECRET", cookie="ck-SECRET")
    user._ums_cookie = "ums-SECRET"
    assert "ums-SECRET" not in user.model_dump_json()  # never serialised into a response
    shown = repr(user) + str(user) + repr(UserLogin(reg_no="1", password="pw-SECRET"))
    assert "SECRET" not in shown
    original = settings.SESSION_STORE_KEY
    try:
        settings.SESSION_STORE_KEY = SecretStr("key-SECRET")
        assert "SECRET" not in repr(settings) + str(settings)
    finally:
        settings.SESSION_STORE_KEY = original


def _use_store(env):
    """In a worker process: point it at the test's store. Settings were already built from
    the environment (and any .env) when this module was imported, so set them directly."""
    from ums_api import session_store as store

    settings.SESSION_STORE_KEY = SecretStr(env["SESSION_STORE_KEY"])
    settings.SESSION_DB_PATH = env["SESSION_DB_PATH"]
    settings.REDIS_URL = SecretStr(env["REDIS_URL"]) if env["REDIS_URL"] else None
    store._backend = None
    return store


def _hold_login_lock(env):
    """Runs in a separate process: holds A's login lock briefly, returns when it held it."""
    store = _use_store(env)

    async def main():
        async with store.login_lock("A"):
            start = time.time()
            await asyncio.sleep(0.3)
            end = time.time()
        await store.close()
        return start, end

    return asyncio.run(main())


def test_login_lock_spans_processes(store, tmp_path):
    if store == "memory":
        pytest.skip("the memory store is for one process (the SDK)")
    env = {"SESSION_STORE_KEY": TEST_KEY, "SESSION_DB_PATH": str(tmp_path / "store.db")}
    env["REDIS_URL"] = REDIS_TEST_URL if store == "redis" else ""
    with multiprocessing.get_context("spawn").Pool(4) as pool:
        spans = sorted(pool.map(_hold_login_lock, [env] * 4))
    # like four uvicorn workers: each held the lock alone, one after another
    assert all(prev_end <= start for (_, prev_end), (start, _) in zip(spans, spans[1:]))


def _hold_call_slot(env):
    """Runs in a separate process: holds one of A's UMS call slots briefly."""
    store = _use_store(env)

    async def main():
        async with store.call_slot("A"):
            start = time.time()
            await asyncio.sleep(0.3)
            end = time.time()
        await store.close()
        return start, end

    return asyncio.run(main())


def test_call_slots_span_processes(store, tmp_path):
    if store == "memory":
        pytest.skip("the memory store is for one process (the SDK)")
    env = {"SESSION_STORE_KEY": TEST_KEY, "SESSION_DB_PATH": str(tmp_path / "store.db")}
    env["REDIS_URL"] = REDIS_TEST_URL if store == "redis" else ""
    with multiprocessing.get_context("spawn").Pool(6) as pool:
        spans = pool.map(_hold_call_slot, [env] * 6)
    # like six uvicorn workers: never more than UMS_CALLS_PER_USER calls at once for one user
    busiest = max(sum(s <= t < e for s, e in spans) for t, _ in spans)
    assert busiest == session_store.UMS_CALLS_PER_USER


def test_process_cannot_dump_core():
    import resource

    from ums_api.main import harden_process

    harden_process()
    assert resource.getrlimit(resource.RLIMIT_CORE) == (0, 0)


def test_placement_route_trusts_only_a_valid_token(store, monkeypatch):
    checks = []

    async def is_valid(cookie):
        checks.append(cookie)
        return True

    monkeypatch.setattr(services, "check_auth_status_placement_portal", is_valid)

    async def main():
        good = UserRequests(reg_no="A", password="pa", cookie=services.client_token(UserLogin(reg_no="A", password="pa"), "portal-A"))
        await services.dependency_placement_session(good)
        assert good._ums_cookie == "portal-A" and checks == []  # no slow portal check
        # a raw cookie (or anyone else's token) never skips verification
        raw = UserRequests(reg_no="A", password="pa", cookie="portal-A")
        monkeypatch.setattr(services, "login_placement", lambda u, dead_cookie=None: asyncio.sleep(0, "portal-new"))
        await services.dependency_placement_session(raw)
        assert raw._ums_cookie == "portal-new"

    run(main())


def test_api_requires_a_shared_store(monkeypatch):
    monkeypatch.setattr(settings, "SESSION_STORE_KEY", None)
    monkeypatch.setattr(settings, "REDIS_URL", None)
    monkeypatch.setattr(session_store, "_backend", None)
    with pytest.raises(RuntimeError, match="SESSION_STORE_KEY"):
        session_store.init(shared=True)  # several workers can't share a memory store


def test_sdk_logs_in_once_and_recovers_a_dropped_session(store, monkeypatch):
    calls = _fake_logins(monkeypatch, {"A": "pa"})
    seen = []

    async def scraper(cookie):
        seen.append(cookie)
        if len(seen) == 3:  # UMS drops the session once
            raise TypeError("{'d': None}")
        return {"cookie_used": cookie}

    async def main():
        ums = UMS("A", "pa")
        first = await asyncio.gather(*(ums._ums(scraper) for _ in range(2)))
        dead = seen[-1]
        monkeypatch.setattr(services, "check_auth_status_ums_home", lambda c: asyncio.sleep(0, c != dead))
        after = await ums._ums(scraper)
        return first, after, dead

    monkeypatch.setattr(services, "RETRY_DELAYS", (0, 0))
    first, after, dead = run(main())
    assert calls == ["A", "A"]  # once up front for concurrent calls, once after the drop
    assert {r["cookie_used"] for r in first} == {dead} and after["cookie_used"] != dead
    assert "pa" not in repr(UMS("A", "pa"))


def test_sdk_import_does_not_need_the_api_extra():
    import subprocess
    import sys

    code = "import sys, ums_api; assert 'fastapi' not in sys.modules and 'uvicorn' not in sys.modules"
    subprocess.run([sys.executable, "-c", code], check=True)


def test_api_turns_errors_into_status_codes():
    from fastapi.testclient import TestClient

    from ums_api.main import app

    res = TestClient(app).post(settings.BASE_API_V1 + "/timetable/today")
    assert res.status_code == 410 and "timetable/classes" in res.json()["detail"]
    caught = []
    for _ in range(2):
        try:
            raise error_status.CREDENTIALS_NOT_VALID
        except error_status.UMSError as e:
            caught.append(e)
    assert caught[0] is not caught[1]  # a fresh instance per raise: no shared tracebacks
