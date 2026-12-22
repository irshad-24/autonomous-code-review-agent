FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt && python -m pip check
COPY *.py *.json dashboard.html ./
COPY monitoring/ ./monitoring/
USER 10001:10001
CMD ["python","container_app.py","worker"]
