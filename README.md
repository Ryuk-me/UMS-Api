<h2 align='center'>UMS Unofficial API 🤫</h2>
<p align="center">
<a href="https://github.com/Ryuk-me"><img title="Author" src="https://img.shields.io/badge/Author-Ryuk--me-red.svg?style=for-the-badge&logo=github"></a>
</p>

<p align="center">
<a href="https://github.com/Ryuk-me"><img title="Followers" src="https://img.shields.io/github/followers/Ryuk-me?color=teal&style=flat-square"></a>
<a href="https://github.com/Ryuk-me/UMS-Api/stargazers/"><img title="Stars" src="https://img.shields.io/github/stars/ryuk-me/UMS-Api?color=brown&style=flat-square"></a>
<a href="https://github.com/Ryuk-me/UMS-Api/network/members"><img title="Forks" src="https://img.shields.io/github/forks/ryuk-me/UMS-Api?color=lightgrey&style=flat-square"></a>
<a href="https://github.com/Ryuk-me/UMS-Api/issues"><img title="issues" src="https://img.shields.io/github/issues/Ryuk-me/UMS-Api?style=flat-square">
</a>

</p>

<p align="center">
    An unofficial API and Python SDK for LPU's UMS.
</p>

> **DISCLAIMER: THIS REPO IS FOR EDUCATION PURPOSE ONLY. PLEASE DO NOT MISUSE IT.**

> [!NOTE]
> **Maintenance status (December 2026)**
>
> My access to UMS is now limited, so I can't test most features against real data. The
> latest update repairs the parts I can still reach: logging in to UMS (which now sits
> behind Cloudflare), the UMS dashboard and the placement portal.
>
> The other endpoints use the same login and retry fixes, but I couldn't check that what
> they return is still correct, and they may break whenever UMS changes a page. If one fails
> for you, please open an issue with the error, or send a pull request. Current students are
> in the best position to fix them.



## Installation

UMS sits behind Cloudflare, so every way of using this needs a
[FlareSolverr](https://github.com/FlareSolverr/FlareSolverr) instance to log in:

```sh
$ docker run -d -p 8191:8191 ghcr.io/flaresolverr/flaresolverr:latest
```

It solves the Cloudflare challenge only; your password goes straight to UMS. Point
`FLARESOLVERR_URL` at it if it isn't on `http://localhost:8191/v1`.

### Use it as a Python SDK

```sh
$ pip install "ums-api @ git+https://github.com/Ryuk-me/UMS-Api"
```

```python
import asyncio
from ums_api import UMS, UMSError, close

async def main():
    ums = UMS("12345678", "password")
    try:
        me = await ums.me()
        attendance, exams = await asyncio.gather(ums.attendance(), ums.exams())
    except UMSError as e:  # wrong password, UMS down, nothing found...
        print(e.status_code, e.detail)
    finally:
        await close()  # once, when your app shuts down

asyncio.run(main())
```

More scripts (attendance planner, CGPA report, timetable, JSON export, a multi-student bot
backend) are in [examples/](examples/).

The client logs in on first use and again whenever UMS drops the session. UMS allows one
session per account, so it never runs two logins for the same student at once. Calls you
make concurrently are queued per student. Other methods: `messages`, `syllabus`,
`authorities`, `assignments`, `pending_assignments`, `cgpa`, `marks`, `timetable`,
`makeup_classes`, `announcements`, `hostel`, `leave_slip`, `drives`, `placement_home` and
`placement_drives`. The SDK keeps its login state in memory and writes nothing to disk.

### Run the web API

```sh
$ pip install "ums-api[api] @ git+https://github.com/Ryuk-me/UMS-Api"

# required: encrypts the tokens handed to clients and the login store the workers share
$ export SESSION_STORE_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(32))")

$ ums-api --workers 4          # takes every uvicorn option; serves on PORT (8009)
$ open http://localhost:8009/docs   # with DOCS_ENABLED=true
```

Workers share logins through a SQLite file (`SESSION_DB_PATH`). For workers on several
hosts, install the `redis` extra (`ums-api[api,redis]`) and set `REDIS_URL`. All settings
are in [.env.example](.env.example).

### Docker

```sh
# Rename .env.example to .env.docker, fill it in, and set SESSION_STORE_KEY
$ docker compose --env-file ./.env.docker up --build
# with Redis instead of SQLite: add --profile redis and REDIS_URL=redis://redis:6379/0
```

### Development

```sh
$ git clone https://github.com/Ryuk-me/UMS-Api && cd UMS-Api
$ poetry install --all-extras        # core + api + redis extras + dev tools
$ cp .env.example .env               # fill in REG_NO / PASSWORD for the live tests
$ poetry run ums-api --reload
$ poetry run pytest tests/test_isolation.py   # offline
$ poetry run pytest tests/test.py             # live, against real UMS
```

---

## Endpoints

Every route is a `POST` that takes `reg_no`, `password` and the `cookie` token from login
(the login routes need only `reg_no` and `password`). Each response includes the latest
token as `cookie`; send that one next time. The SDK column is the matching `UMS` method.

| Endpoint | SDK method | Checked in Dec 2026 |
|---|---|---|
| `/api/v1/user/login` | `login()` | ✅ |
| `/api/v1/user/me` | `me()` | ✅ |
| `/api/v1/user/messages` | `messages()` | not verified |
| `/api/v1/user/syllabus` | `syllabus()` | not verified |
| `/api/v1/user/authorities` | `authorities()` | not verified |
| `/api/v1/user/attendance` | `attendance()` | not verified |
| `/api/v1/user/assignments` | `assignments()` | not verified |
| `/api/v1/user/pending_assignments` | `pending_assignments()` | not verified |
| `/api/v1/user/exams` | `exams()` | not verified |
| `/api/v1/user/cgpa` | `cgpa()` | not verified |
| `/api/v1/user/marks` | `marks()` | not verified |
| `/api/v1/timetable/classes` | `timetable()` | not verified |
| `/api/v1/timetable/makeup` | `makeup_classes()` | not verified |
| `/api/v1/timetable/today` | none | removed by UMS, returns `410` |
| `/api/v1/annoucements/` | `announcements()` | not verified |
| `/api/v1/hostel/` | `hostel()` | not verified |
| `/api/v1/hostel/leave_slip` | `leave_slip()` | not verified |
| `/api/v1/misc/drives` | `drives()` | not verified |
| `/api/v1/misc/search_user` (`GET`) | none | not verified |
| `/api/v1/placement/login` | used automatically | ✅ |
| `/api/v1/placement/` | `placement_home()` | ✅ |
| `/api/v1/placement/drives` | `placement_drives()` | ✅ |

---

## BASIC EXAMPLES

<details open>
<summary style='font-size: 15px'><span style='font-size: 20px;font-weight:bold;'>User Login UMS</span></summary>

<br/>  

  - **Endpoint :** `/api/v1/user/login`
  - **Method :** `POST`
  - **Description :** `Returns an encrypted session token. It works only with the same reg_no and password; the raw UMS cookie never leaves the server.`


**Request Body**
```json
{
  "reg_no": "string",
  "password": "string"
}
```
**Response**
```json
{
    "cookie": "gAAAAABn...encrypted-token"
}
```
</details>

---

<details open>
<summary style='font-size: 15px'><span style='font-size: 20px;font-weight:bold;'>Placement Portal Login</span></summary>

<br/>  

  - **Endpoint :** `/api/v1/placement/login`
  - **Method :** `POST`
  - **Description :** `Returns an encrypted placement session token (same rules as the UMS login token).`


**Request Body**
```json
{
  "reg_no": "string",
  "password": "string"
}
```
**Response**
```json
{
    "cookie": "gAAAAABn...encrypted-token"
}
```
</details>

<details open>
<summary style='font-size: 15px'><span style='font-size: 20px;font-weight:bold;'>Get your details</span></summary>

<br/>  

  - **Endpoint :** `/api/v1/user/me`
  - **Method :** `POST`
  - **Description :** `Retrieve current user details.`


**Request Body**
```json
{
  "reg_no": "string",
  "password": "string",
  "cookie" : "string",
}
// "cookie" is the token from /login. If its session has expired, the API logs in again with reg_no and password and returns a new token: always keep the latest one.
```
**Response**
```json
{
    "registration_number": "122131231",
    "name": "Bhupendra Jogi",
    "program": "MCA (P164-NN1 )",
    "section": "P12614",
    "profile_image": "base64image",
    "dob": "M/DD/YYYY 12:00:00 AM",
    "cgpa": "6.9",
    "phone": "9090909090:1",
    "agg_attendance": "69",
    "roll_number": "RP12614B60",
    "cookie": "gAAAAABn...encrypted-token"
}
```
</details>

---

<details open>
<summary style='font-size: 15px'><span style='font-size: 20px;font-weight:bold;'>Search People on LPU live</span></summary>

<br/>  

  - **Endpoint :** `/api/v1/misc/search_user?id=Bhupendra Jogi`
  - **Method :** `GET`
  - **Description :** `Search people on LPU live.`


**Query Params**
```json
    // Search by Name
    api/v1/misc/search_user?id=Bhupendra Jogi

    // Search by UID
    api/v1/misc/search_user?id=1231231
```
**Response**
```json

{
    "users": [
        {
            "full_name": "Bhupendra Jogi : 67152113",
            "user_id": 67152113,
            "fugu_user_id": 67152113,
            "email": "116765789897",
            "username": "116765789897",
            "department": "Computer Applications (P194-NF)",
            "user_type": 1,
            "status": "ENABLED",
            "leave_type": "",
            "phone_number": "",
            "user_thumbnail_image": "thumbnail_url",
            "user_image": "image_url"
        },
        
        .....
    ]
}
```
</details>

---

## How to get LPU LIVE TOKEN

1. `Visit lpu live website and login.`

2. `Open chrome dev tools and move to networks tab.`

3. `Apply filter FETCH/XHR.`

4. `Now refresh page.`

5. `Now click on the url where you can see en_user_id click on that link and move to payload section and copy en_user_id value and that is your LPU_LIVE_TOKEN` 

![LPU_LIVE TOKEN](./assets/live_token.png)

---

> **Announcement View URLS**


- https://ums.lpu.in/mobile/frmDisplayAnnouncement.aspx?aid={annoucemet_id}&tbl=Online
    
- https://ums.lpu.in/mobile/frmDisplayAnnouncement.aspx?aid={annoucemet_id}&tbl=StuGen

> Replace {annoucemet_id} with the announcement-id

Example : https://ums.lpu.in/mobile/frmDisplayAnnouncement.aspx?aid=123309&tbl=Online

---

## Contributing

Fixes for broken endpoints are very welcome, especially from anyone who can see the pages
they cover. Start with the [contributing guide](CONTRIBUTING.md). Report security problems
privately as described in the [security policy](SECURITY.md).

---

## Author

👤 **Neeraj Kumar**

* Github: [@Ryuk-me](https://github.com/Ryuk-me)
* LinkedIN: [@Neeraj-Kumar](https://www.linkedin.com/in/neeraj-kumar-5178281b0/)

---

##### IMPORTANT NOTE
> I HAVE DEVELOPED THIS API JUST TO DISPLAY DATA. I'M NOT STEALING, STORING, SELLING  ANY KIND OF DATA. IF LPU OFFICIALS HAVE ANY KIND OF ISSUES WITH ME THEN THEY CAN MAIL ME.

### Legal
> This code is in no way affiliated with, authorized, maintained, sponsored or endorsed by LPU or any of its affiliates or subsidiaries. This is an independent and unofficial module.

## License
&copy; Neeraj Kumar | MIT