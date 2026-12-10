# Contributing

Thanks for helping. UMS changes its pages without notice, and the maintainer can no longer
test most of them against a real student account, so fixes from people who can see those
pages are the most useful contributions here. See the endpoint table in the
[README](README.md#endpoints) for what has been checked recently.

## Ground rules

- **Never share credentials or personal data.** Don't put a password, UMS cookie, API token,
  registration number or anyone's personal details in an issue, pull request, commit, test
  fixture or screenshot. If you attach a saved UMS page to show a layout change, replace
  names, numbers, photos and IDs with fake values first.
- **Be gentle with UMS.** Don't add polling loops, load tests or anything that sends UMS a
  burst of requests. Every login takes about 10 seconds and ends the student's other UMS
  sessions, and many logins in a row make UMS return empty data for a while.
- Follow the [code of conduct](CODE_OF_CONDUCT.md).
- Security problems go through the [security policy](SECURITY.md), not public issues.

## Setting up

You need Python 3.11 or newer, [Poetry](https://python-poetry.org/docs/#installation) 2.x and
Docker (for FlareSolverr, which solves the Cloudflare challenge in front of UMS).

```sh
git clone https://github.com/Ryuk-me/UMS-Api && cd UMS-Api
poetry install --all-extras
docker run -d -p 8191:8191 ghcr.io/flaresolverr/flaresolverr:latest
cp .env.example .env    # fill in REG_NO and PASSWORD only if you run the live tests
```

## How the code is organised

| Path | What lives there |
|---|---|
| `ums_api/scrapers/` | One module per UMS page. Each function takes a UMS cookie and returns plain dicts. |
| `ums_api/services.py` | Session handling shared by the SDK and the API: retries, re-login, call limits. |
| `ums_api/session_store.py` | The login lock and cache shared by workers (memory, SQLite or Redis), all encrypted. |
| `ums_api/ums_client.py` | The shared HTTP client and the guard that stops redirects to the login page. |
| `ums_api/client.py` | The SDK's `UMS` class. |
| `ums_api/routers/v1/` and `ums_api/main.py` | The FastAPI app (the `api` extra). |
| `ums_api/error_status.py` | Errors as `UMSError` subclasses; the API maps each to its status code. |
| `examples/` | Runnable SDK examples. |

## Fixing a broken endpoint

1. Reproduce it with the SDK (`await UMS(reg_no, password).<method>()`) and note the error.
2. Open the same page in your browser while logged in to UMS and compare its HTML or JSON
   with what the scraper expects.
3. Change the scraper, and keep its output shape: apps already depend on these keys. If a
   field is gone from UMS, return `None` for it rather than removing the key.
4. Keep the patterns the scrapers already follow:
   - Make requests through `async with ums_client.session() as session:`. Don't create
     your own `aiohttp.ClientSession`. The shared one has no cookie jar, so one student's
     cookies can't reach another's request.
   - Copy the header dict before adding a cookie:
     `headers = dict(constant.USER_AGENT_JSON)`. Setting `Cookie` on the shared dict leaks
     it to other users.
   - Don't follow redirects to the UMS login page. Loading it ends the session for every
     request using it. The shared client raises `SessionExpired` instead.
   - Raise an `error_status` class for a real answer ("not found", "wrong password"). Let
     anything unexpected propagate: `services.scrape` retries it and logs in again if
     needed.
   - Don't write anything to disk.
5. Update the "Checked" column of the endpoint table in the README if you verified it.

## Adding an endpoint

Add a scraper in `ums_api/scrapers/`, a method on `UMS` in `ums_api/client.py`, a route in
`ums_api/routers/v1/` that calls `services.scrape(user, your_scraper)`, and a row in the
README's endpoint table.

## Tests

```sh
poetry run pytest tests/test_isolation.py   # offline, runs in CI, must pass
poetry run pytest tests/test.py             # live, against real UMS with the .env account
```

The offline tests check that one user's session or data can never reach another user. To
run their Redis variants, point `REDIS_TEST_URL` at a Redis you don't mind being emptied,
since the tests flush it. New logic in `services`, `session_store`, `ums_client` or `client`
needs an offline test. Scraper changes can use a saved, anonymised page as a fixture.

## Pull requests

- Branch from `main` and keep each pull request to one change.
- Write commit messages in the style the history uses: `fix: attendance parsing after UMS
  layout change`, `feat: add fee details endpoint`. Common types are `fix`, `feat`,
  `refactor`, `docs`, `test` and `chore`.
- Fill in the pull request template, including how you tested it.
- CI must pass and a maintainer must approve before merging. Changes to `main` only go in
  through pull requests.
- Don't reformat code you aren't changing; it hides the real change in the diff.

## Reporting bugs and ideas

Use the [issue templates](https://github.com/Ryuk-me/UMS-Api/issues/new/choose). For a broken
endpoint, include which SDK method or route, the error, and when it started. Leave out
anything personal.
