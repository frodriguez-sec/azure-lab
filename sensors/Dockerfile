# The sensors image: the ingest service by default, the worker with a
# different command (python -m app.worker).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /srv

# Dependencies first, so a code change does not reinstall them.
# To do: split the test and lint tools out so they are not in the image.
COPY requirements.txt .
# Every package must match its recorded hash, or the build stops.
RUN pip install --no-cache-dir --require-hashes -r requirements.txt

COPY app ./app
# The files keep the permissions they had on the computer that sent them.
# Make sure the ordinary user below can read them, whatever those were.
RUN chmod -R a+rX /srv/app

# Run as an ordinary user, never as root.
RUN useradd --system --uid 10001 app
USER 10001

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
