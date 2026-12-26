# The starter bot's image: what you submit to the Jass Leaderboard (linux/amd64, pinned by digest).
# Standard library only, so the image is the Python base plus this package. The leaderboard runs it with no network
# access at all and starts it with the command you register (default below); it must listen on port 8080.
FROM docker.io/library/python:3.13.18-slim-trixie@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
WORKDIR /app
COPY starter_bot/ /app/starter_bot/
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8080
CMD ["python", "-m", "starter_bot", "--port", "8080"]
