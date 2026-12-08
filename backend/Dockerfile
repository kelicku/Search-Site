FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

# Chromium for JavaScript-rendered showcase pages (used only when ENABLE_PLAYWRIGHT=true).
ARG INSTALL_PLAYWRIGHT=true
RUN if [ "$INSTALL_PLAYWRIGHT" = "true" ]; then playwright install --with-deps chromium; fi

COPY app ./app
COPY tests ./tests

RUN useradd --create-home appuser && chown -R appuser /app
# Playwright browsers are installed for root; make them readable for appuser.
RUN if [ -d /root/.cache/ms-playwright ]; then mkdir -p /home/appuser/.cache && cp -r /root/.cache/ms-playwright /home/appuser/.cache/ && chown -R appuser /home/appuser/.cache; fi
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
