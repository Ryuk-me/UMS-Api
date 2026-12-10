"""LPU UMS, as a Python SDK (`from ums_api import UMS`) or a web API (`ums-api`, needs the
`api` extra)."""

from importlib.metadata import PackageNotFoundError, version

from ums_api import error_status
from ums_api.Config import settings
from ums_api.client import UMS, close
from ums_api.error_status import UMSError

try:
    __version__ = version("ums-api")
except PackageNotFoundError:  # running from a source checkout that isn't installed
    __version__ = "0+unknown"

__all__ = ["UMS", "UMSError", "close", "error_status", "settings", "__version__"]
