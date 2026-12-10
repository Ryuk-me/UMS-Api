"""Shared by the examples: credentials from the environment, otherwise asked for."""

import os
from getpass import getpass


def credentials() -> tuple[str, str]:
    reg_no = os.environ.get("UMS_REG_NO") or input("Registration number: ")
    password = os.environ.get("UMS_PASSWORD") or getpass("UMS password: ")
    return reg_no, password
