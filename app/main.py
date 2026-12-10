from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from app.utilities.getUptime import getUptime
from fastapi.middleware.cors import CORSMiddleware
from app.routers.v1 import (
    user_router,
    time_table_router,
    announcement_router,
    misc_router,
    hostel_router,
    placement_portal_router,
)
from mangum import Mangum
import ctypes
import resource
import sys
import time
from contextlib import asynccontextmanager
from app.Config import settings
from app import session_store, ums_client

startTime = time.time()


def harden_process():
    """Keep decrypted cookies and passwords in this process's memory out of crash dumps and
    away from other processes. It can't stop root, who can read any process's memory."""
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))  # no core files
    if sys.platform.startswith("linux"):
        # non-dumpable: no core dump even if re-enabled, and other non-root processes of the
        # same user can't ptrace this one or read /proc/<pid>/mem
        PR_SET_DUMPABLE = 4
        ctypes.CDLL(None, use_errno=True).prctl(PR_SET_DUMPABLE, 0, 0, 0, 0)


@asynccontextmanager
async def lifespan(app: FastAPI):
    harden_process()  # per worker: lifespan runs in each one
    session_store.init()  # fail at boot, not on the first login, if misconfigured
    yield
    await ums_client.close()
    await session_store.close()


app = FastAPI(
    lifespan=lifespan,
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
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


@app.get("/health")
async def health_route(req: Request):
    """
    Health Route : Returns App details.

    """
    return JSONResponse(
        {
            "app": settings.APP_NAME,
            "version": "v" + settings.APP_VERSION,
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
