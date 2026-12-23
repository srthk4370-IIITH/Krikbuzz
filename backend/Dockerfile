# The recipe for our image: a sealed box with Python, our packages and our code. The box runs
# the same on a laptop and on the server. PRD 21.2.
#
# One image for every part of the system. ROLE picks which part runs (app/run.py).
#
# READ: every instruction makes a layer, and Docker reuses the layers above the first change.
# So what rarely changes goes first (packages), and what often changes goes last (our code).
# Change one line of code, and the packages aren't installed again.

# Start from a small Linux that has Python
FROM python:3.12-slim

# Take the uv program out of uv's own image. A fixed version, so a new uv release can't
# change or break a build
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/uv

# The folder everything below happens in
WORKDIR /app

# Use the image's Python, compile now so that starting is faster, keep no download cache,
# and put our packages on PATH
ENV UV_PYTHON_DOWNLOADS=never \
    UV_COMPILE_BYTECODE=1 \
    UV_NO_CACHE=1 \
    PATH="/app/.venv/bin:$PATH"

# Packages first: this layer is reused until the lock file changes.
# --frozen: exactly the versions in uv.lock. --no-dev: no pytest or ruff on the server
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY app ./app
COPY scripts ./scripts
COPY migrations ./migrations

# If someone breaks into the app, they shouldn't be root
RUN useradd --system app
USER app

# Python is process 1 here, and process 1 ignores a signal it has no handler for.
# Python handles SIGINT (the same as Ctrl+C) itself but not SIGTERM, Docker's usual one. So
# without this the worker would only stop when Docker kills it, after 10 seconds
STOPSIGNAL SIGINT

# What runs when a container starts. Not "uv run": Python should get the stop signal directly
CMD ["python", "-m", "app.run"]
