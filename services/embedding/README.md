---
title: Order Care Embedding Worker
emoji: ⚡
colorFrom: blue
colorTo: indigo
sdk: gradio
sdk_version: 4.44.0
app_file: app.py
pinned: false
---

# Order Care - Dedicated AI Embedding Worker Microservice

Dedicated AI Microservice tính toán vector embedding 768 chiều (mô hình ONNX CPU `BAAI/bge-base-en-v1.5`) cho hệ thống Order Care.

## API Endpoints:
- `GET /health` : Kiểm tra trạng thái sẵn sàng (Health check)
- `POST /embed` : Tính toán vector cho một hoặc nhiều chuỗi văn bản
- `GET /` : Giao diện trực quan Gradio để thử nghiệm
