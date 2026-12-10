FROM python:3.12-slim
ENV TZ=Asia/Kolkata \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    POETRY_VIRTUALENVS_CREATE=false
WORKDIR /srv
RUN pip install --no-cache-dir "poetry==2.4.1"
# locked dependencies first, so a code change doesn't reinstall them
COPY pyproject.toml poetry.lock ./
RUN poetry install --only main --extras "api redis" --no-root --no-interaction && rm -rf /root/.cache
COPY README.md ./
COPY ums_api ./ums_api
RUN poetry install --only main --extras "api redis" --no-interaction \
    && useradd --system ums && mkdir /data && chown ums /data
# not root: the session store at /data and the process memory belong to this user only
USER ums
EXPOSE 8009
CMD ["ums-api", "--host", "0.0.0.0", "--workers", "4"]
