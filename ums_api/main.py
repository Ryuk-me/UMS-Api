import ctypes
import sys
import time
from contextlib import asynccontextmanager

try:
    import uvicorn
    from fastapi import FastAPI, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
    from mangum import Mangum
except ImportError as e:
    raise ImportError(f"The web API needs the api extra: pip install 'ums-api[api]' ({e})") from None

from ums_api import __version__, session_store, ums_client
from ums_api.Config import settings
from ums_api.error_status import UMSError
from ums_api.routers.v1 import (
    announcement_router,
    hostel_router,
    misc_router,
    placement_portal_router,
    time_table_router,
    user_router,
)
from ums_api.utilities.getUptime import getUptime

startTime = time.time()


def harden_process():
    """Keep decrypted cookies and passwords in this process's memory out of crash dumps and
    away from other processes. It can't stop root, who can read any process's memory."""
    if sys.platform == "win32":
        return  # neither core limits nor prctl exist there
    import resource

    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))  # no core files
    if sys.platform.startswith("linux"):
        # non-dumpable: no core dump even if re-enabled, and other non-root processes of the
        # same user can't ptrace this one or read /proc/<pid>/mem
        PR_SET_DUMPABLE = 4
        ctypes.CDLL(None, use_errno=True).prctl(PR_SET_DUMPABLE, 0, 0, 0, 0)


@asynccontextmanager
async def lifespan(app: FastAPI):
    harden_process()  # per worker: lifespan runs in each one
    session_store.init(shared=True)  # workers must share logins; fail at boot if misconfigured
    yield
    await ums_client.close()
    await session_store.close()


app = FastAPI(
    lifespan=lifespan,
    title=settings.APP_NAME,
    version=settings.APP_VERSION or __version__,
    description=settings.APP_DESCRIPTION,
    docs_url="/docs" if settings.DOCS_ENABLED else None,
    contact={
        "name": "Neeraj Kumar",
        "url": "https://github.com/ryuk-me",
        "email": "neerajkr1210@gmail.com",
    },
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(UMSError)
async def ums_error_handler(request: Request, exc: UMSError):
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


@app.get("/health")
async def health_route(req: Request):
    """
    Health Route : Returns App details.

    """
    return JSONResponse(
        {
            "app": settings.APP_NAME,
            "version": "v" + (settings.APP_VERSION or __version__),
            "ip": req.client.host,
            "uptime": getUptime(startTime),
            "mode": settings.PYTHON_ENV,
        }
    )


app.include_router(user_router.router)
app.include_router(time_table_router.router)
app.include_router(announcement_router.router)
app.include_router(misc_router.router)
app.include_router(hostel_router.router)
app.include_router(placement_portal_router.router)

handler = Mangum(app)


def run():
    """The `ums-api` command: uvicorn serving this app; takes uvicorn's options (--port, --workers...)."""
    # the configured PORT unless --port is given (click keeps the last occurrence)
    uvicorn.main.main(args=["ums_api.main:app", "--port", str(settings.PORT), *sys.argv[1:]])
