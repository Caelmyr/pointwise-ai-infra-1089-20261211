FROM python:3.11-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src
COPY src ./src
EXPOSE 22380
CMD ["python", "-m", "formcase", "--archive", "/app/var/field.sqlite", "serve", "--host", "0.0.0.0", "--port", "22380"]
