## What and why

<!-- What does this change, and which issue does it fix (e.g. "Fixes #12")? -->

## How I tested it

<!-- e.g. offline tests, and/or the SDK method against my own UMS account -->

## Checklist

- [ ] No passwords, cookies, tokens or personal data in the code, fixtures, commits or this description
- [ ] `poetry run pytest tests/test_isolation.py` passes
- [ ] Scraper output keeps its existing keys (removed UMS fields return `None`)
- [ ] README endpoint table and SDK docs updated if behaviour changed
