FROM python:3.14-rc-slim

RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    python3-dev \
    gcc \
    gfortran \
    libopenblas-dev \
    liblapack-dev \
    libsdl2-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN pip install --no-cache-dir --upgrade pip setuptools wheel

COPY pyproject.toml .

RUN pip install --no-cache-dir .[gui]

COPY . .

EXPOSE 8000
EXPOSE 8501

CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000"]