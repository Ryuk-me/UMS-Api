from bs4 import BeautifulSoup
import aiohttp
from ums_api import ums_client
from ums_api.constants import constant
import json


async def get_pending_assignments(cookie):
    url = constant.UMS_PENDING_ASSIGNMENTS_URL
    headers = dict(constant.USER_AGENT_JSON)  # copy: a Cookie set on the shared dict leaks across users
    headers["Cookie"] = cookie
    async with ums_client.session() as session:
        async with session.post(url, headers=headers, data=json.dumps({})) as res:
            html = await res.json()
            soup = BeautifulSoup(html["d"], "lxml")

            pending_assignments = {"assignments": []}
            assignments_divs = soup.find_all("div", class_="mycoursesdiv")
            for assignment_div in assignments_divs:
                course_code = assignment_div.find("div", class_="right-arrow").get_text(
                    strip=True
                )
                assignment_name = assignment_div.find("p").get_text(strip=True)
                pending_assignments["assignments"].append(
                    {"course_code": course_code, "assignment_name": assignment_name}
                )
            soup.decompose()
            return pending_assignments
