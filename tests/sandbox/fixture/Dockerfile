# One small image for the invented LLM, participant, page and host. Not a product; see prototypowanie/atlas-agent.
FROM python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
COPY requirements.txt /tmp/
RUN python -m pip install --no-cache-dir --require-hashes --only-binary=:all: -r /tmp/requirements.txt \
    && install -d -m 1777 /var/lib/atlas-agent
COPY fixture.py /app/
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001
ENTRYPOINT ["python", "/app/fixture.py"]
