# Build stage: Poetry installs the locked dependencies and the app into /srv/.venv.
FROM python:3.13-slim AS build
ENV POETRY_VIRTUALENVS_IN_PROJECT=true \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv
RUN pip install --no-cache-dir "poetry==2.4.1"
# locked dependencies first, so a code change doesn't reinstall them
COPY pyproject.toml poetry.lock ./
RUN poetry install --only main --extras "api redis" --no-root --no-interaction
COPY README.md ./
COPY ums_api ./ums_api
RUN poetry install --only main --extras "api redis" --no-interaction

# Runtime stage: only the environment and the code; Poetry (~50 MB) stays behind.
FROM python:3.13-slim
ENV TZ=Asia/Kolkata \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/srv/.venv/bin:$PATH
WORKDIR /srv
# same path and base image as the build stage, so the venv's interpreter links still resolve
COPY --from=build /srv /srv
RUN useradd --system ums && mkdir /data && chown ums /data
# not root: the session store at /data and the process memory belong to this user only
USER ums
EXPOSE 8009
CMD ["ums-api", "--host", "0.0.0.0", "--workers", "4"]
