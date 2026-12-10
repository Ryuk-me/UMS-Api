from fastapi import APIRouter
from ums_api.Config import settings
from fastapi import Depends, status
from ums_api.schema import user_schema
from ums_api import services
from typing import Annotated
from ums_api.scrapers.placement_portal import get_home_page_details, get_placement_drives


router = APIRouter(
    prefix=settings.BASE_API_V1 + "/placement",
    tags=["Placement Portal Routes"],
    redirect_slashes=False,
)


@router.post("/login", status_code=status.HTTP_200_OK, response_model=user_schema.Token)
async def placement_portal_login(user: user_schema.UserLogin):
    """
    Returns an opaque placement session token: send it back as `cookie` on placement routes.
    """
    cookie = await services.login_placement(user)
    return {"cookie": services.client_token(user, cookie)}


@router.post("/", status_code=status.HTTP_200_OK)
async def get_placement_portal_home_details(
    user: Annotated[
        user_schema.UserRequests,
        Depends(services.dependency_placement_session),
    ],
):
    """
    Return placement portal home page details containing recent drives and fines.
    """
    res = await services.scrape(user, get_home_page_details, services.dependency_verify_cookie_placement_portal)
    res["cookie"] = user.cookie
    return res


@router.post("/drives", status_code=status.HTTP_200_OK)
async def get_placement_drives_details(
    user: Annotated[
        user_schema.UserRequests,
        Depends(services.dependency_placement_session),
    ],
):
    """
    Returns All eligible drives details.
    """
    res = await services.scrape(user, get_placement_drives, services.dependency_verify_cookie_placement_portal)
    res["cookie"] = user.cookie
    return res
