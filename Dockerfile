FROM python:3.13-slim
WORKDIR /app
COPY backend ./backend
COPY frontend/dist ./frontend/dist
RUN pip install --no-cache-dir -r backend/requirements.txt gunicorn whitenoise dj-database-url
WORKDIR /app/backend
CMD python manage.py collectstatic --noinput && python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:$PORT

