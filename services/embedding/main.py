"""Dịch vụ AI Embedding Độc Lập — FastEmbed ONNX CPU Microservice.

Phục vụ tính toán vector 768 chiều cho Order Care không cần GPU hoặc PyTorch.
"""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("embedding-service")

MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", "BAAI/bge-base-en-v1.5")
EXPECTED_DIM = 768

embedding_model = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Khởi tạo mô hình ONNX khi dịch vụ khởi động."""
    global embedding_model
    logger.info("Đang nạp mô hình FastEmbed ONNX: %s...", MODEL_NAME)
    try:
        from fastembed import TextEmbedding

        embedding_model = TextEmbedding(model_name=MODEL_NAME)
        # Thử tính vector 1 chuỗi để làm ấm bộ nhớ đệm (warmup)
        list(embedding_model.embed(["khởi động"]))
        logger.info(
            "Nạp mô hình ONNX hoàn tất. Sẵn sàng phục vụ vector %s chiều.", EXPECTED_DIM
        )
    except Exception as exc:
        logger.error("Lỗi khi nạp mô hình: %s", exc)
        raise
    yield
    logger.info("Đang giải phóng tài nguyên mô hình.")


app = FastAPI(
    title="Order Care Dedicated Embedding Service",
    version="1.0.0",
    description="Microservice tính toán vector 768 chiều chạy CPU ONNX Runtime",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class EmbedRequest(BaseModel):
    texts: str | list[str] = Field(
        ...,
        description="Một chuỗi văn bản hoặc danh sách các chuỗi văn bản cần tính vector",
    )


class EmbedResponse(BaseModel):
    embeddings: list[list[float]] = Field(
        ..., description="Danh sách các vector 768 chiều"
    )
    dimension: int = Field(default=EXPECTED_DIM, description="Kích thước vector")
    count: int = Field(..., description="Số lượng chuỗi đã xử lý")


@app.get("/health")
async def health_check():
    """Kiểm tra trạng thái sẵn sàng của dịch vụ."""
    if embedding_model is None:
        raise HTTPException(status_code=503, detail="Mô hình ONNX chưa sẵn sàng")
    return {
        "status": "healthy",
        "model": MODEL_NAME,
        "dimension": EXPECTED_DIM,
    }


@app.post("/embed", response_model=EmbedResponse)
async def generate_embeddings(payload: EmbedRequest):
    """Tính toán vector cho văn bản đầu vào."""
    if embedding_model is None:
        raise HTTPException(status_code=503, detail="Mô hình ONNX chưa sẵn sàng")

    raw_input = payload.texts
    input_list = [raw_input] if isinstance(raw_input, str) else raw_input

    # Lọc chuỗi rỗng
    sanitized_inputs = [t if t.strip() else " " for t in input_list]

    try:
        # FastEmbed trả về generator của numpy ndarray
        vectors_gen = embedding_model.embed(sanitized_inputs)
        embeddings = [vec.tolist() for vec in vectors_gen]

        return EmbedResponse(
            embeddings=embeddings,
            dimension=len(embeddings[0]) if embeddings else EXPECTED_DIM,
            count=len(embeddings),
        )
    except Exception as exc:
        logger.error("Lỗi tính toán vector: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc
