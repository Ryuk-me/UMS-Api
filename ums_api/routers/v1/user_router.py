from fastapi import APIRouter, Depends
from ums_api.Config import settings
from typing import Annotated
from fastapi import status
from ums_api.schema import user_schema
from ums_api.scrapers.user_message import get_user_messages
from ums_api.scrapers.user_course_syllabus import get_user_syllabus_with_attendance
from ums_api.scrapers.know_your_authorities import get_user_heads
from ums_api.scrapers.assignments_ums import get_all_assignments_and_marks
from ums_api.scrapers.exams_ums import get_exams_details
from ums_api.scrapers.pending_assignments_ums import get_pending_assignments
from ums_api.scrapers.cgpa_term_wise import get_cgpa_term_wise
from ums_api.scrapers.marks_term_wise import get_marks_term_wise
from ums_api import services

router = APIRouter(
    prefix=settings.BASE_API_V1 + "/user", tags=["User Route"], redirect_slashes=False
)


@router.post(
    "/login",
    status_code=status.HTTP_200_OK,
    response_model=user_schema.Token,
)
async def login_user(user: user_schema.UserLogin):
    """
    Returns an opaque session token: send it back as `cookie` on every other route.
    """
    cookie = await services.login_ums(user)
    return {"cookie": services.client_token(user, cookie)}


@router.post("/me", status_code=status.HTTP_200_OK, response_model=user_schema.UserOut)
async def current_user_details(
    user: Annotated[
        user_schema.UserRequests, Depends(services.dependency_verify_cookie_ums_home)
    ],
):
    """
    Returns current user details
    """
    user_details = await services.scrape(user, services.get_user_details)
    user_details["cookie"] = user.cookie
    return user_details


@router.post("/messages", status_code=status.HTTP_200_OK)
async def get_user_messages_route(
    user: Annotated[
        user_schema.UserRequests, Depends(services.dependency_verify_cookie_ums_home)
    ],
):
    """
    Returns current user's message.
    """
    resp = await services.scrape(user, get_user_messages)
    resp["cookie"] = user.cookie
    return resp


@router.post("/syllabus", status_code=status.HTTP_200_OK)
async def get_user_syllabus_route(
    user: Annotated[
        user_schema.UserRequests, Depends(services.dependency_verify_cookie_ums_home)
    ],
):
    """
    Returns user's course with syllabus
    """
    syallabus = await services.scrape(user, get_user_syllabus_with_attendance)
    syallabus["cookie"] = user.cookie
    return syallabus


@router.post("/authorities", status_code=status.HTTP_200_OK)
async def get_user_authorities_route(
    user: Annotated[
        user_schema.UserRequests, Depends(services.dependency_verify_cookie_ums_home)
    ],
):
    """
    Returns Authority Details.
    """
    resp = await services.scrape(user, get_user_heads)
    resp["cookie"] = user.cookie
    return resp


@router.post("/attendance", status_code=status.HTTP_200_OK)
async def get_user_individual_attendance_route(
    user: Annotated[
        user_schema.UserRequests, Depends(services.dependency_verify_cookie_ums_home)
    ],
):
    """
    Returns user's attendance details.
    """

    summary = await services.get_attendance(user)
    summary["cookie"] = user.cookie
    return summary


@router.post("/assignments", status_code=status.HTTP_200_OK)
async def get_user_assignments(
    user: Annotated[
        user_schema.UserRequests, Depends(services.dependency_verify_cookie_ums_home)
    ],
):
    res = await services.scrape(user, get_all_assignments_and_marks)
    res["cookie"] = user.cookie
    return res


@router.post("/exams", status_code=status.HTTP_200_OK)
async def get_user_exams(
    user: Annotated[
        user_schema.UserRequests, Depends(services.dependency_verify_cookie_ums_home)
    ],
):
    res = await services.scrape(user, get_exams_details)
    res["cookie"] = user.cookie
    return res


@router.post("/pending_assignments", status_code=status.HTTP_200_OK)
async def get_user_pending_assignments_route(
    user: Annotated[
        user_schema.UserRequests, Depends(services.dependency_verify_cookie_ums_home)
    ],
):
    res = await services.scrape(user, get_pending_assignments)
    res["cookie"] = user.cookie
    return res


@router.post("/cgpa", status_code=status.HTTP_200_OK)
async def get_user_cgpa_term_wise_route(
    user: Annotated[
        user_schema.UserRequests, Depends(services.dependency_verify_cookie_ums_home)
    ],
):
    res = await services.scrape(user, get_cgpa_term_wise)
    res["cookie"] = user.cookie
    return res


@router.post("/marks", status_code=status.HTTP_200_OK)
async def get_user_marks_term_wise_route(
    user: Annotated[
        user_schema.UserRequests, Depends(services.dependency_verify_cookie_ums_home)
    ],
):
    res = await services.scrape(user, get_marks_term_wise)
    res["cookie"] = user.cookie
    return res
