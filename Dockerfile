FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir data && chown 10001 data
COPY src/ src/
COPY main.py selection.txt sections.txt ./
USER 10001
ENTRYPOINT ["python", "main.py"]
