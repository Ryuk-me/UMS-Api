"""Login coordination shared by every worker.

UMS allows one session per user, so two logins for the same user end each other's session.
This module gives each user one login at a time across all workers, and a short-lived cache
of the latest login that requests queued behind it reuse.

Backends: memory (SDK default: one process, nothing written anywhere), SQLite (set
SESSION_STORE_KEY; every worker on one host shares the file) or Redis (also set REDIS_URL;
needed when workers run on several hosts). The API always uses a shared one.

Secrecy: nothing user-identifying or secret is stored in plaintext. Cookies and password
fingerprints are encrypted (Fernet: AES + HMAC) with a key derived from SESSION_STORE_KEY,
and store keys are HMACs of the registration number, so the store does not reveal who is in
it. Nothing here logs, prints or returns a stored value except to `fresh_login`'s caller.

Clients never see a UMS cookie either: they get an encrypted token (`client_token`) that
only opens for the same registration number and password (`open_client_token`).
"""

import asyncio
import base64
import hashlib
import hmac
import os
import sqlite3
import time
import uuid
from contextlib import asynccontextmanager

from cryptography.fernet import Fernet, InvalidToken

from ums_api.Config import settings

FRESH_LOGIN_SECONDS = 60  # long enough for queued requests; a later password change still bites
LOCK_LEASE_SECONDS = 120  # a login (FlareSolverr + UMS) takes 10-20s; the lease outlives a crash
# UMS throttles a session that sends many calls at once (answers {"d": null}), so each user
# gets this many UMS calls in flight across all workers; the rest queue.
UMS_CALLS_PER_USER = 2
CALL_LEASE_SECONDS = 60  # a call (with retries) stays well under this; frees a crashed worker's slot
_POLL_DELAYS = (0.05, 0.1, 0.2, 0.4, 0.5)  # then every 0.5s while another worker logs in


class Keyed:
    """One asyncio primitive per key, dropped once nobody holds or waits for it.

    asyncio.Lock and Semaphore wake waiters in FIFO order, so requests queue fairly.
    """

    def __init__(self, factory):
        self._factory = factory
        self._entries: dict[str, list] = {}  # key -> [primitive, holders + waiters]

    @asynccontextmanager
    async def __call__(self, key: str):
        entry = self._entries.setdefault(key, [self._factory(), 0])
        entry[1] += 1
        try:
            async with entry[0]:
                yield
        finally:
            entry[1] -= 1
            if entry[1] == 0:
                del self._entries[key]


_local_login_locks = Keyed(asyncio.Lock)
_local_call_slots = Keyed(lambda: asyncio.Semaphore(UMS_CALLS_PER_USER))


class _Crypto:
    __slots__ = ("_fernet", "_fingerprint_key", "_store_key", "_client_fernet", "_client_key")

    def __init__(self, master: bytes):
        def derive(label: bytes) -> bytes:
            return hmac.new(master, label, hashlib.sha256).digest()

        self._fernet = Fernet(base64.urlsafe_b64encode(derive(b"ums-store/encrypt")))
        self._fingerprint_key = derive(b"ums-store/password")
        self._store_key = derive(b"ums-store/key")
        # separate keys, so a client token can't be replayed into the store or vice versa
        self._client_fernet = Fernet(base64.urlsafe_b64encode(derive(b"ums-client/encrypt")))
        self._client_key = derive(b"ums-client/owner")

    def __repr__(self):
        return "<_Crypto redacted>"

    def store_key(self, reg_no: str) -> str:
        return hmac.new(self._store_key, reg_no.encode(), hashlib.sha256).hexdigest()

    def seal(self, password: str, cookie: str) -> bytes:
        fingerprint = hmac.new(self._fingerprint_key, password.encode(), hashlib.sha256).digest()
        return self._fernet.encrypt(fingerprint + cookie.encode())

    def open(self, token: bytes, password: str) -> str | None:
        try:
            plain = self._fernet.decrypt(token, ttl=FRESH_LOGIN_SECONDS)
        except InvalidToken:  # tampered, expired, or sealed with another key
            return None
        fingerprint = hmac.new(self._fingerprint_key, password.encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(plain[:32], fingerprint):
            return None  # only a request with the same password gets the cookie back
        return plain[32:].decode()

    def _owner(self, reg_no: str, password: str) -> bytes:
        return hmac.new(self._client_key, f"{reg_no}\0{password}".encode(), hashlib.sha256).digest()

    def client_token(self, reg_no: str, password: str, cookie: str) -> str:
        return self._client_fernet.encrypt(self._owner(reg_no, password) + cookie.encode()).decode()

    def open_client_token(self, token: str, reg_no: str, password: str) -> str | None:
        try:
            plain = self._client_fernet.decrypt(token.encode())
        except (InvalidToken, ValueError):  # a raw cookie from an old client, tampered, or old key
            return None
        if not hmac.compare_digest(plain[:32], self._owner(reg_no, password)):
            return None  # someone else's token, or the password changed
        return plain[32:].decode()


class _SQLiteBackend:
    def __init__(self, path: str):
        self._path = path
        # owner-only before SQLite opens it: the -wal/-shm files it creates copy these permissions
        os.close(os.open(path, os.O_CREAT | os.O_WRONLY, 0o600))
        os.chmod(path, 0o600)  # also for a file an older version created
        for attempt in range(50):
            try:
                self._setup()
                break
            except sqlite3.OperationalError as e:
                # every worker opens a new file at once on first boot; switching it to WAL
                # needs an exclusive lock that skips the busy timeout
                if "locked" not in str(e) or attempt == 49:
                    raise
                time.sleep(0.1)

    def _setup(self):
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")  # readers don't block the writer
            db.execute(
                "CREATE TABLE IF NOT EXISTS login_locks"
                " (key TEXT PRIMARY KEY, token TEXT NOT NULL, expires REAL NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS fresh_logins"
                " (key TEXT PRIMARY KEY, value BLOB NOT NULL, expires REAL NOT NULL)"
            )

    def _connect(self):
        return sqlite3.connect(self._path, timeout=5, isolation_level=None)

    def _run(self, fn, *args):
        return asyncio.to_thread(fn, *args)  # sqlite3 blocks; keep it off the event loop

    def _try_lock(self, key, token, now, lease):
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM login_locks WHERE key = ? AND expires < ?", (key, now))
            got = db.execute(
                "INSERT OR IGNORE INTO login_locks VALUES (?, ?, ?)",
                (key, token, now + lease),
            ).rowcount
            db.execute("COMMIT")
            return got == 1

    def _unlock(self, key, token):
        with self._connect() as db:
            db.execute("DELETE FROM login_locks WHERE key = ? AND token = ?", (key, token))

    def _get(self, key, now):
        with self._connect() as db:
            row = db.execute(
                "SELECT value FROM fresh_logins WHERE key = ? AND expires > ?", (key, now)
            ).fetchone()
            return row[0] if row else None

    def _put(self, key, value, now):
        with self._connect() as db:
            db.execute("DELETE FROM fresh_logins WHERE expires < ?", (now,))
            db.execute(
                "INSERT OR REPLACE INTO fresh_logins VALUES (?, ?, ?)",
                (key, value, now + FRESH_LOGIN_SECONDS),
            )

    async def try_lock(self, key, token, lease):
        return await self._run(self._try_lock, key, token, time.time(), lease)

    async def unlock(self, key, token):
        await self._run(self._unlock, key, token)

    async def get(self, key):
        return await self._run(self._get, key, time.time())

    async def put(self, key, value):
        await self._run(self._put, key, value, time.time())

    async def close(self):
        pass


class _RedisBackend:
    # delete the lock only if we still own it (a lease that expired may belong to someone else)
    _UNLOCK = "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) end return 0"

    def __init__(self, url: str):
        try:
            import redis.asyncio as redis  # optional dependency, only needed with REDIS_URL
        except ImportError:
            raise RuntimeError("REDIS_URL is set but redis isn't installed: pip install 'ums-api[redis]'") from None

        self._redis = redis.from_url(url)

    async def try_lock(self, key, token, lease):
        return bool(await self._redis.set(f"ums:lock:{key}", token, nx=True, ex=lease))

    async def unlock(self, key, token):
        await self._redis.eval(self._UNLOCK, 1, f"ums:lock:{key}", token)

    async def get(self, key):
        return await self._redis.get(f"ums:login:{key}")

    async def put(self, key, value):
        await self._redis.set(f"ums:login:{key}", value, ex=FRESH_LOGIN_SECONDS)

    async def close(self):
        await self._redis.aclose()


class _MemoryBackend:
    """One process only: the local locks already queue everyone, so a lock is always free here."""

    def __init__(self):
        self._locks: dict[str, str] = {}
        self._logins: dict[str, tuple[bytes, float]] = {}

    async def try_lock(self, key, token, lease):
        return self._locks.setdefault(key, token) == token

    async def unlock(self, key, token):
        if self._locks.get(key) == token:
            del self._locks[key]

    async def get(self, key):
        value, expires = self._logins.get(key, (None, 0))
        return value if expires > time.monotonic() else None

    async def put(self, key, value):
        now = time.monotonic()
        self._logins = {k: v for k, v in self._logins.items() if v[1] > now}
        self._logins[key] = (value, now + FRESH_LOGIN_SECONDS)

    async def close(self):
        pass


_crypto: _Crypto | None = None
_backend = None


def init(shared: bool = False):
    """Validate config and open the backend; called at API startup (shared=True), else lazily.

    shared=True insists on a store every worker sees (SQLite or Redis), so it needs
    SESSION_STORE_KEY. Without one the SDK keeps everything in this process's memory.
    """
    global _crypto, _backend
    if _backend is not None:
        return
    key = settings.SESSION_STORE_KEY.get_secret_value() if settings.SESSION_STORE_KEY else ""
    redis_url = settings.REDIS_URL.get_secret_value() if settings.REDIS_URL else ""
    if not key and not redis_url and not shared:
        _crypto = _Crypto(os.urandom(32))  # nothing outlives the process, so neither does the key
        _backend = _MemoryBackend()
        return
    if len(key) < 32:
        raise RuntimeError(
            "SESSION_STORE_KEY is missing or shorter than 32 characters. Generate one with "
            '`python -c "import secrets; print(secrets.token_urlsafe(32))"` and use the same '
            "value for every worker."
        )
    _crypto = _Crypto(key.encode())
    if redis_url:
        _backend = _RedisBackend(redis_url)
    else:
        _backend = _SQLiteBackend(settings.SESSION_DB_PATH)


async def close():
    global _backend
    if _backend is not None:
        await _backend.close()
        _backend = None


async def _acquire(names: list[str], token: str, lease: int) -> str:
    for attempt in range(int(LOCK_LEASE_SECONDS / _POLL_DELAYS[-1])):
        for name in names:
            if await _backend.try_lock(name, token, lease):
                return name
        await asyncio.sleep(_POLL_DELAYS[min(attempt, len(_POLL_DELAYS) - 1)])
    raise TimeoutError("this user's UMS lock was held too long")


@asynccontextmanager
async def _shared_lock(names: list[str], lease: int):
    """Hold any one of the named leased locks in the shared store, polling until one frees up."""
    token = uuid.uuid4().hex
    name = await _acquire(names, token, lease)
    try:
        yield
    finally:
        await _backend.unlock(name, token)


@asynccontextmanager
async def login_lock(reg_no: str):
    """Hold the user's login lock in this worker (FIFO) and across workers (leased)."""
    init()
    key = _crypto.store_key(reg_no)
    async with _local_login_locks(key):  # one waiter per worker polls the shared store
        async with _shared_lock([key], LOCK_LEASE_SECONDS):
            yield


@asynccontextmanager
async def call_slot(reg_no: str):
    """One of the user's UMS_CALLS_PER_USER call slots, counted across all workers."""
    init()
    key = _crypto.store_key(reg_no)
    async with _local_call_slots(key):
        async with _shared_lock([f"{key}:call{i}" for i in range(UMS_CALLS_PER_USER)], CALL_LEASE_SECONDS):
            yield


async def fresh_login(reg_no: str, password: str) -> str | None:
    """The latest login's cookie, if it is under a minute old and was made with this password."""
    init()
    token = await _backend.get(_crypto.store_key(reg_no))
    return _crypto.open(token, password) if token else None


async def remember_login(reg_no: str, password: str, cookie: str):
    init()
    await _backend.put(_crypto.store_key(reg_no), _crypto.seal(password, cookie))


def client_token(reg_no: str, password: str, cookie: str) -> str:
    """What a client gets instead of the UMS cookie: encrypted, and only for this user."""
    init()
    return _crypto.client_token(reg_no, password, cookie)


def open_client_token(token: str | None, reg_no: str, password: str) -> str | None:
    """The UMS cookie inside a client token, or None if it isn't this user's valid token."""
    init()
    return _crypto.open_client_token(token, reg_no, password) if token else None
