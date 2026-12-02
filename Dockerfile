FROM python:3.12-slim

WORKDIR /app
COPY validator/ ./validator/
COPY tests/ ./tests/

RUN useradd --create-home appuser
USER appuser

ENTRYPOINT ["python", "-m", "validator.cli"]
