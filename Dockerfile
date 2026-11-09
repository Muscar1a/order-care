FROM python:3.11-slim

WORKDIR /app

# Cài đặt các công cụ hệ thống cần thiết
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Cài đặt toàn bộ thư viện phụ thuộc
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Nạp sẵn mô hình FastEmbed ONNX (BAAI/bge-base-en-v1.5) trong lúc build image
RUN python -c "from fastembed import TextEmbedding; TextEmbedding(model_name='BAAI/bge-base-en-v1.5')"

# Sao chép toàn bộ mã nguồn vào container
COPY . .

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:${PORT:-8000}/health || exit 1

# Tự động đồng bộ migrations Alembic lên cơ sở dữ liệu và khởi động server
CMD ["sh", "-c", "alembic upgrade head && uvicorn order_care.app:app --host 0.0.0.0 --port ${PORT:-8000}"]
