from fastapi import APIRouter
from ums_api.Config import settings
from fastapi import Depends, status
from ums_api.schema import user_schema
from ums_api import services, ums_client
from ums_api.scrapers.placement_drives_ums import get_placement_drives
from ums_api import error_status
from typing import Annotated
from ums_api.Config import settings

router = APIRouter(
    prefix=settings.BASE_API_V1 + "/misc",
    tags=["Miscellaneous routes"],
    redirect_slashes=False,
)


@router.post("/drives", status_code=status.HTTP_200_OK)
async def placemet_drive_route(
    user: Annotated[
        user_schema.UserRequests, Depends(services.dependency_verify_cookie_ums_home)
    ]
):
    """
    Returns today happened drives.
    """
    res = await services.scrape(user, get_placement_drives)
    res["cookie"] = user.cookie
    return res


@router.get("/search_user/", status_code=status.HTTP_200_OK)
async def search_user_from_lpu_live_route(id: str):
    """
    Returns user/s details from lpu live with the help of name/UID
    """
    url = "https://lpulive.lpu.in/fugu-api/api/chat/groupChatSearch"
    params = {"en_user_id": settings.LPU_LIVE_TOKEN, "search_text": id, "user_role": "USER"}
    try:
        async with ums_client.session() as session:
            async with session.get(
                url, params=params, headers={"app_version": "1.0.0", "device_type": "WEB"}
            ) as res:
                users = (await res.json(content_type=None))["data"]["users"]
    except Exception:
        raise error_status.LPU_LIVE_SEARCH_ERROR
    if len(users) == 0:
        return {"detail": "No user found."}
    return {"users": users}
