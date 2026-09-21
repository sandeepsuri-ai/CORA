FROM python:3.11-slim-bookworm

ARG PIP_INDEX_URL=https://packagefeedproxy.microsoft.io/pypi/simple/
ENV PIP_INDEX_URL=$PIP_INDEX_URL
WORKDIR /app
RUN apt-get update \
	&& apt-get install --no-install-recommends --yes ca-certificates curl \
	&& install -d /usr/share/postgresql-common/pgdg \
	&& curl --fail --silent --show-error --location \
		https://www.postgresql.org/media/keys/ACCC4CF8.asc \
		--output /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc \
	&& echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt bookworm-pgdg main" \
		> /etc/apt/sources.list.d/pgdg.list \
	&& apt-get update \
	&& apt-get install --no-install-recommends --yes postgresql-client-17 \
	&& pg_dump --version | grep --quiet " 17\." \
	&& rm -rf /var/lib/apt/lists/*
COPY pyproject.toml ./
COPY app ./app
COPY config ./config
COPY data ./data
COPY scripts ./scripts
COPY migrations ./migrations
COPY alembic.ini ./alembic.ini
RUN pip install --no-cache-dir --no-build-isolation .
RUN groupadd --system cora && useradd --system --gid cora --home /app cora \
	&& mkdir -p /data /app/objects \
	&& chown -R cora:cora /app /data

EXPOSE 8000
USER cora
CMD ["sh", "-c", "python -m alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
