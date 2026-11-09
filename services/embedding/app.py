"""Dịch vụ AI Embedding Độc Lập cho Hugging Face Spaces (Gradio + FastAPI).

Chạy trên hạ tầng miễn phí của Hugging Face Spaces, sử dụng FastEmbed ONNX CPU.
Cung cấp cả giao diện trực quan và REST API:
- GET  /health : Kiểm tra sức khỏe dịch vụ
- POST /embed  : Nhận văn bản và trả về vector 768 chiều
"""

import logging
import os
from pathlib import Path

import gradio as gr
import yaml
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastembed import TextEmbedding
from pydantic import BaseModel, Field

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("embedding-service")

CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"


def load_service_config() -> dict:
    """Nạp cấu hình mô hình từ config.yaml."""
    if CONFIG_PATH.is_file():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Không thể đọc tệp config.yaml: %s. Dùng cấu hình mặc định.", exc
            )
    return {}


_config = load_service_config()
MODEL_NAME = os.getenv(
    "EMBEDDING_MODEL_NAME", _config.get("model_name", "BAAI/bge-base-en-v1.5")
)
EXPECTED_DIM = int(os.getenv("EMBEDDING_DIMENSION", _config.get("dimension", 768)))

logger.info("Đang nạp mô hình FastEmbed ONNX: %s...", MODEL_NAME)
embedding_model = TextEmbedding(model_name=MODEL_NAME)
# Khởi động làm ấm mô hình (warmup)
list(embedding_model.embed(["khởi động"]))
logger.info("Nạp mô hình ONNX thành công. Vector chuẩn %s chiều.", EXPECTED_DIM)

# Khởi tạo FastAPI App
app = FastAPI(
    title="Order Care Dedicated Embedding Service",
    version="1.0.0",
    description="Microservice tính toán vector 768 chiều chạy CPU ONNX Runtime",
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
def health_check():
    """Kiểm tra trạng thái sẵn sàng của dịch vụ."""
    return {
        "status": "healthy",
        "model": MODEL_NAME,
        "dimension": EXPECTED_DIM,
    }


@app.post("/embed", response_model=EmbedResponse)
def generate_embeddings(payload: EmbedRequest):
    """API nội bộ cho Backend: tính toán vector cho danh sách văn bản."""
    raw_input = payload.texts
    input_list = [raw_input] if isinstance(raw_input, str) else raw_input
    sanitized_inputs = [t if t.strip() else " " for t in input_list]

    try:
        vectors_gen = embedding_model.embed(sanitized_inputs)
        embeddings = [vec.tolist() for vec in vectors_gen]

        return EmbedResponse(
            embeddings=embeddings,
            dimension=len(embeddings[0]) if embeddings else EXPECTED_DIM,
            count=len(embeddings),
        )
    except Exception as exc:  # noqa: BLE001
        logger.error("Lỗi tính toán vector: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


try:
    import spaces
except ImportError:

    class _SpacesMock:
        """Giả lập module spaces cho môi trường local và CI/CD không có ZeroGPU."""

        @staticmethod
        def GPU(func=None, *args, **kwargs):
            if func is not None:
                return func
            return lambda f: f

    spaces = _SpacesMock()


@spaces.GPU
def test_embedding_ui(text: str) -> str:
    """Hàm xử lý cho giao diện kiểm tra nhanh trên web."""
    if not text.strip():
        return "Vui lòng nhập văn bản cần thử nghiệm."
    try:
        vec = next(iter(embedding_model.embed([text]))).tolist()
        return (
            f"Kích thước vector: {len(vec)} chiều\n"
            f"5 giá trị đầu tiên: {vec[:5]}\n\n"
            f"Vector đầy đủ:\n{vec}"
        )
    except Exception as exc:  # noqa: BLE001
        return f"Lỗi: {exc}"


# Giao diện Gradio tương tác trực tiếp
with gr.Blocks(title="Order Care Embedding Service") as demo:
    gr.Markdown("# 🤖 Order Care - AI Embedding Microservice")
    gr.Markdown(
        f"Dịch vụ tính vector phục vụ tìm kiếm ngữ nghĩa chính sách bồi hoàn Amazon. "
        f"Mô hình ONNX CPU: `{MODEL_NAME}` ({EXPECTED_DIM} chiều)."
    )

    with gr.Row():
        input_text = gr.Textbox(
            label="Nhập văn bản cần tính vector",
            placeholder="Ví dụ: Chính sách hoàn tiền cho sản phẩm bị lỗi trong 30 ngày...",
            lines=3,
        )
    btn_submit = gr.Button("Tính toán Vector (768 chiều)", variant="primary")
    output_result = gr.Textbox(label="Kết quả phân tích vector", lines=8)

    btn_submit.click(test_embedding_ui, inputs=input_text, outputs=output_result)

# Tích hợp giao diện Gradio vào ứng dụng FastAPI
app = gr.mount_gradio_app(app, demo, path="/")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=7860)
