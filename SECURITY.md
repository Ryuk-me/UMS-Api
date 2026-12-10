# Security policy

This project handles student passwords and UMS sessions, so security reports are welcome
and taken seriously.

## Reporting a vulnerability

Report it privately through GitHub:
[Report a vulnerability](https://github.com/Ryuk-me/UMS-Api/security/advisories/new). Please
don't open a public issue, pull request or discussion for it.

Include what an attacker could do, how to reproduce it, and the version or commit you
tested. Never include a real password, cookie or token; use your own test account and
describe it instead.

You'll get a reply as soon as possible. Once a fix is released, the advisory is published,
and you are credited if you want to be.

## In scope

- One user getting another user's data, session, cookie or token
- Forging or reusing a client token for an account it wasn't issued to
- Passwords, cookies or tokens appearing in logs, errors, responses or files
- Weaknesses in the encrypted session store (`ums_api/session_store.py`)
- Anything that makes the API or SDK do something on UMS the user didn't ask for

## Out of scope

- Vulnerabilities in UMS itself: report those to LPU, not here
- Vulnerabilities in FlareSolverr, Cloudflare or other dependencies: report upstream
  (if this project uses them unsafely, that is in scope)
- Attacks that need root access to the server running the API

## Supported versions

Only the latest release and the `main` branch get security fixes.
