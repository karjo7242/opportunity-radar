FROM python:3.12-slim
WORKDIR /srv/radar
COPY requirements-platform.txt ./requirements-platform.txt
RUN pip install --no-cache-dir -r requirements-platform.txt
COPY . .
ENV PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["uvicorn","app.platform:app","--host","0.0.0.0","--port","8000"]