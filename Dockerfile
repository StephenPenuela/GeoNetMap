FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV GEONETMAP_HOST=0.0.0.0
ENV GEONETMAP_PORT=5050

EXPOSE 5050

CMD ["python", "run.py"]
