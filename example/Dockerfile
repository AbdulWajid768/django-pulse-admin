# The read-only demo of Pulse Admin. Build from the repository root:
#
#   docker build -f example/Dockerfile -t pulse-admin-demo .
#   docker run -p 8000:8000 -e DJANGO_SECRET_KEY=change-me pulse-admin-demo
#
# The database is SQLite inside the container and is filled with fresh
# demo data on every start; visitors cannot change it.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PULSE_DEMO_READ_ONLY=1

WORKDIR /app
COPY pyproject.toml README.md LICENSE MANIFEST.in ./
COPY src ./src
RUN pip install .

COPY example/requirements.txt example/requirements.txt
RUN pip install -r example/requirements.txt

COPY example ./example
WORKDIR /app/example
RUN DJANGO_SECRET_KEY=collectstatic-only python manage.py collectstatic --noinput \
    && useradd --create-home demo \
    && chown -R demo /app/example
USER demo

EXPOSE 8000
CMD ["./start.sh"]
