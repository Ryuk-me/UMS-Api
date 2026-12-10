from bs4 import BeautifulSoup
import aiohttp
from ums_api import ums_client
from ums_api.constants import constant
from ums_api.utilities.clean_str_regex import regex_replace_str
import json


async def get_user_messages(cookie):
    url = constant.UMS_USER_MESSAGES
    headers = dict(constant.USER_AGENT_JSON)  # copy: a Cookie set on the shared dict leaks across users
    headers["Cookie"] = cookie
    async with ums_client.session() as session:
        async with session.post(url, headers=headers, data=json.dumps({})) as res:
            html = await res.json()
            soup = BeautifulSoup(html["d"], "lxml")
            msg_list = {"messages": []}
            divs = soup.find_all("div", class_="right-arrow")
            ps = soup.find_all("p", class_="text-muted")
            for idx in range(len(divs)):
                my_dict = {}
                title = regex_replace_str(divs[idx].get_text(strip=True))
                desc = regex_replace_str(ps[idx].get_text(strip=True))
                my_dict["title"] = title
                my_dict["message"] = desc
                msg_list["messages"].append(my_dict)
            return msg_list
