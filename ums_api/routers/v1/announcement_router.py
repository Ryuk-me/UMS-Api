from fastapi import APIRouter
from ums_api.Config import settings
from fastapi import Depends, status
from ums_api.schema import user_schema
from ums_api.scrapers.announcements_ums import get_all_annoucements
from ums_api import services
from typing import Annotated

router = APIRouter(
    prefix=settings.BASE_API_V1 + "/annoucements",
    tags=["Announcements"],
    redirect_slashes=False,
)


@router.post("/", status_code=status.HTTP_200_OK)
async def get_all_announcements_route(
    user: Annotated[
        user_schema.UserRequests, Depends(services.dependency_verify_cookie_ums_home)
    ]
):
    """
    Returns recent announcements
    """
    resp = await services.scrape(user, get_all_annoucements)
    resp["cookie"] = user.cookie
    return resp
