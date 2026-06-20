FROM python:3.12-slim

# Keep stdout/stderr unbuffered so Render's log stream gets output
# immediately instead of in delayed chunks.
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# SQLite DB lives here. NOTE: on Render's free/standard plans without a
# persistent disk, this directory is wiped on every redeploy/restart,
# which means installer mappings are lost and get re-resolved from the
# audit log automatically the next time a command is run in each guild
# (see emoji_copy.py _is_authorized). If you attach a Render Disk, mount
# it at /app/data to persist across deploys.
RUN mkdir -p /app/data

EXPOSE 1000

CMD ["python", "bot.py"]
