# One image for the web and worker processes (ADR-001, ADR-002, ADR-003).
# No provider-specific service in the data path, so the image moves between
# hosts. Secrets come from the host secret store as environment variables.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DJANGO_SETTINGS_MODULE=config.settings.production
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --system --uid 10001 app && chown -R app /app
USER app
# web:    gunicorn config.wsgi --bind 0.0.0.0:8000 --workers 2
# worker: python manage.py worker
# migrations run as a separate step with the schema-owner credential (TB6):
#         NAKURU_PROCESS=owner python manage.py migrate
EXPOSE 8000
CMD ["gunicorn", "config.wsgi", "--bind", "0.0.0.0:8000", "--workers", "2"]
