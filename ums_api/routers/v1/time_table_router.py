from fastapi import APIRouter
from ums_api.Config import settings
from fastapi import Depends, status
from ums_api.schema import user_schema
from ums_api import error_status
from ums_api.scrapers.get_time_table import get_time_table_details
from ums_api.scrapers.makeup_ums import get_makeup_classes
from ums_api import services
from typing import Annotated


router = APIRouter(
    prefix=settings.BASE_API_V1 + "/timetable",
    tags=["Time Table and Make Up Route"],
    redirect_slashes=False,
)


@router.post("/classes", status_code=status.HTTP_200_OK)
async def time_table_route(
    user: Annotated[
        user_schema.UserRequests, Depends(services.dependency_verify_cookie_ums_home)
    ]
):
    """
    Return user's time table.
    """
    res = await services.scrape(user, get_time_table_details)
    res["cookie"] = user.cookie
    return res


@router.post("/makeup", status_code=status.HTTP_200_OK)
async def make_up_class_route(
    user: Annotated[
        user_schema.UserRequests, Depends(services.dependency_verify_cookie_ums_home)
    ]
):
    """
    Return makeup classes.
    """
    makeup_details = await services.scrape(user, get_makeup_classes)
    makeup_details["cookie"] = user.cookie
    return makeup_details


@router.post("/today", status_code=status.HTTP_410_GONE)
async def get_user_today_time_table_route():
    """
    Gone: UMS removed the old home page (default3.aspx) this came from, and requesting it
    now redirects to the login page, which ends the user's UMS session.
    """
    raise error_status.TODAY_TIME_TABLE_GONE
