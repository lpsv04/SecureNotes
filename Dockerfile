FROM python:3.11-slim

WORKDIR /app
COPY . .

RUN pip install flask requests --no-cache-dir

# Уязвимая версия по умолчанию
EXPOSE 5000
CMD ["python", "app.py"]
