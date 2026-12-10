# SDK examples

Each script is standalone. They need the package and a running FlareSolverr (see the main
[README](../README.md#installation)):

```sh
$ pip install "ums-api @ git+https://github.com/Ryuk-me/UMS-Api"
$ docker run -d -p 8191:8191 ghcr.io/flaresolverr/flaresolverr:latest
```

Run them from this folder. They read `UMS_REG_NO` and `UMS_PASSWORD` from the environment,
or ask for them (the password isn't echoed):

```sh
$ cd examples
$ python basic.py
```

| Script | Shows |
|---|---|
| [basic.py](basic.py) | Logging in, your profile, handling `UMSError` |
| [dashboard.py](dashboard.py) | Several calls at once with `asyncio.gather`: attendance, exams, pending assignments |
| [placement.py](placement.py) | Placement portal status and open drives |
| [announcement_watcher.py](announcement_watcher.py) | One long-running client that polls for new announcements |
| [attendance_planner.py](attendance_planner.py) | Classes you can still miss, or must attend, to stay at 75% per subject |
| [cgpa_report.py](cgpa_report.py) | Term-wise TGPA and grades, fetched alongside your profile |
| [timetable.py](timetable.py) | Today's classes, or another day's: `python timetable.py friday` |
| [export_json.py](export_json.py) | Everything in one owner-only JSON file; a failing section doesn't stop the rest |
| [bot_backend.py](bot_backend.py) | Serving many students from a bot or web app: one reused client per student |

Things worth knowing:

- Create one `UMS` object per student and reuse it. It keeps the session and logs in again
  only when UMS ends it. UMS allows one session per account, so logging in again also ends
  any other session of that student, including one in a browser.
- Each run of a script is a new process, so it logs in again (~10 s). Running many in quick
  succession makes UMS answer with empty data for a few minutes. Space them out, or set
  `SESSION_STORE_KEY` so scripts started within a minute of each other reuse one login.
- Call `ums_api.close()` once when your program is done with all clients.
- Every method returns plain dicts and lists, the same data as the matching API route
  without the `cookie` field.
