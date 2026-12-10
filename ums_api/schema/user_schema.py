from pydantic import BaseModel, ConfigDict, Field, PrivateAttr
from typing import Union


class UserLogin(BaseModel):
    reg_no: str
    password: str = Field(repr=False)

    model_config = ConfigDict(
        json_schema_extra={"reg_no": "123456789", "password": "verySecuredPassword"}
    )


class Token(BaseModel):
    cookie: str = Field(repr=False)

    model_config = ConfigDict(
        json_schema_extra={"cookie": "gAAAAAB...opaque_token_from_login"}
    )


class UserRequests(BaseModel):
    reg_no: str
    password: str = Field(repr=False)
    cookie: str = Field(repr=False)  # the opaque token /login returned, not a UMS cookie
    # the UMS cookie inside it, set by the dependencies; private attrs never serialise
    _ums_cookie: Union[str, None] = PrivateAttr(default=None)

    model_config = ConfigDict(
        json_schema_extra={
            "reg_no": "123456789",
            "password": "verySecuredPassword",
            "cookie": "gAAAAAB...opaque_token_from_login",
        }
    )


class UserOut(BaseModel):
    registration_number: str
    name: str
    program: str
    section: str
    profile_image: Union[str, None]
    dob: str
    cgpa: Union[str, None]
    phone: Union[str, None]
    agg_attendance: Union[str, None]
    roll_number: Union[str, None]
    cookie: str = Field(repr=False)
