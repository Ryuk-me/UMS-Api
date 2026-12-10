"""Errors the SDK raises; the API turns each into an HTTP response with its status code.

Each one is a class, so `raise error_status.CREDENTIALS_NOT_VALID` makes a new instance every
time: a shared instance would keep the traceback (and the cookies in its frames) of every
request that ever raised it.
"""


class UMSError(Exception):
    status_code = 500
    detail = "Something went wrong."

    def __init__(self, detail: str | None = None):
        if detail is not None:
            self.detail = detail
        super().__init__(self.detail)


class USER_NOT_FOUND(UMSError):
    status_code, detail = 404, "User not found"


class SOMETHING_WRONG_WITH_UMS_SERVER(UMSError):
    status_code, detail = 500, "UMS Server Down"


class CREDENTIALS_NOT_VALID(UMSError):
    status_code, detail = 403, "Incorrect Registration Number or Password."


class USER_IS_BANNED(UMSError):
    status_code, detail = 403, "You have been banned from using our services."


class TIME_TABLE_NOT_FOUND(UMSError):
    status_code, detail = 404, "Time table not found."


class MAKEUP_CLASS_NOT_FOUND(UMSError):
    status_code, detail = 404, "No makeup class available"


class LEAVE_SLIP_NOT_FOUND(UMSError):
    status_code, detail = 404, "Leave Slip Not Found"


class LPU_LIVE_SEARCH_ERROR(UMSError):
    status_code, detail = 422, "Something went wrong while searching for the user"


class TODAY_TIME_TABLE_GONE(UMSError):
    status_code, detail = 410, "UMS removed the page with today's classes; use /timetable/classes."
