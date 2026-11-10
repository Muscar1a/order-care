"""Dịch vụ tính toán vector nhúng 768 chiều cho chính sách — PRD §6.2.

Sử dụng trực tiếp mô hình BAAI/bge-base-en-v1.5 qua FastEmbed ONNX CPU in-process.
Tuyệt đối không sử dụng vector giả lập (mock embedding).
"""

import logging
import os
from collections.abc import Sequence
from typing import Any

import httpx

from order_care.llm.config import llm_settings

logger = logging.getLogger(__name__)

_fastembed_cache: dict[str, Any] = {}


def get_fastembed_model(model_name: str = "BAAI/bge-base-en-v1.5") -> Any:
    """Nạp và lưu trữ mô hình FastEmbed ONNX (Singleton) để tối ưu RAM và CPU."""
    if model_name not in _fastembed_cache:
        try:
            from fastembed import TextEmbedding

            logger.info("Đang nạp mô hình FastEmbed in-process: %s...", model_name)
            model = TextEmbedding(model_name=model_name)
            list(model.embed(["khởi động"]))
            _fastembed_cache[model_name] = model
            logger.info("Nạp mô hình FastEmbed %s hoàn tất.", model_name)
        except Exception as exc:  # noqa: BLE001
            logger.error("Không thể nạp FastEmbed in-process: %s", exc)
            raise RuntimeError(f"Không thể khởi tạo FastEmbed model '{model_name}': {exc}") from exc
    return _fastembed_cache[model_name]


class EmbeddingService:
    """Dịch vụ embedding 768 chiều cho Order Care."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        service_url: str | None = None,
    ):
        self.service_url = (
            service_url
            or os.getenv("EMBEDDING_SERVICE_URL")
            or getattr(llm_settings, "embedding_service_url", None)
        )
        if self.service_url:
            self.service_url = str(self.service_url).rstrip("/")

        self.model = model or getattr(
            llm_settings, "embedding_model", "BAAI/bge-base-en-v1.5"
        )
        self.dimension = int(getattr(llm_settings, "embedding_dimension", 768))

        self.api_key = api_key if api_key is not None else llm_settings.google_api_key
        self._client = None
        self._local_model = None

        # 1. Google GenAI Client (khi truyền api_key và cần tương thích ngược)
        if (
            self.api_key
            and ("gemini" in self.model or "text-embedding" in self.model)
        ):
            try:
                from google import genai

                self._client = genai.Client(api_key=self.api_key)
            except ImportError:
                logger.debug("Google genai SDK không khả dụng.")

        # 2. FastEmbed In-process (mặc định chính thức, suy luận trực tiếp nội bộ)
        if not self._client and not self.service_url:
            self._local_model = get_fastembed_model(self.model)

    async def get_embedding(self, text: str) -> list[float]:
        """Tính toán vector 768 chiều cho một chuỗi văn bản."""
        if not text.strip():
            return [0.0] * self.dimension

        # Ưu tiên 1: FastEmbed CPU cục bộ in-process (chuẩn BAAI/bge-base-en-v1.5)
        if self._local_model is not None:
            try:
                vecs = list(self._local_model.embed([text]))
                if vecs:
                    return vecs[0].tolist()
            except Exception as exc:  # noqa: BLE001
                logger.error("Lỗi suy luận FastEmbed cục bộ: %s", exc)
                raise RuntimeError(f"Lỗi suy luận vector FastEmbed: {exc}") from exc

        # Ưu tiên 2: Google GenAI (khi client được cấu hình)
        if self._client is not None:
            google_model = (
                self.model
                if ("gemini" in self.model or "text-embedding" in self.model)
                else "gemini-embedding-2"
            )
            res = await self._client.aio.models.embed_content(
                model=google_model,
                contents=text,
                config={"output_dimensionality": self.dimension},
            )
            if res.embeddings and res.embeddings[0].values:
                return res.embeddings[0].values
            raise RuntimeError("Google GenAI không trả về vector nhúng hợp lệ.")

        # Ưu tiên 3: Gọi Dịch vụ AI ngoài nếu service_url được cung cấp
        if self.service_url:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.post(
                        f"{self.service_url}/embed",
                        json={"texts": text},
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        embeddings = data.get("embeddings", [])
                        if embeddings and len(embeddings[0]) == self.dimension:
                            return embeddings[0]
                raise RuntimeError(f"Không thể lấy vector từ AI Worker tại {self.service_url}")
            except Exception as exc:
                raise RuntimeError(f"Lỗi kết nối tới AI Worker ({self.service_url}): {exc}") from exc

        # Nạp trực tiếp FastEmbed nếu _local_model chưa được gán
        model = get_fastembed_model(self.model)
        vecs = list(model.embed([text]))
        if vecs:
            return vecs[0].tolist()
        raise RuntimeError(f"Không thể tạo vector nhúng cho văn bản: {text[:50]}...")

    async def get_embeddings(self, texts: Sequence[str]) -> list[list[float]]:
        """Tính toán vector cho danh sách chuỗi văn bản."""
        if not texts:
            return []

        # Ưu tiên 1: Xử lý theo lô qua FastEmbed cục bộ in-process
        if self._local_model is not None:
            sanitized = [t if t.strip() else " " for t in texts]
            vecs = list(self._local_model.embed(sanitized))
            return [v.tolist() for v in vecs]

        # Ưu tiên 2: Google GenAI
        if self._client is not None:
            return [await self.get_embedding(t) for t in texts]

        # Ưu tiên 3: Dịch vụ AI Worker ngoài
        if self.service_url:
            sanitized = [t if t.strip() else " " for t in texts]
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    f"{self.service_url}/embed",
                    json={"texts": sanitized},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    embeddings = data.get("embeddings", [])
                    if len(embeddings) == len(texts):
                        return embeddings

        model = get_fastembed_model(self.model)
        sanitized = [t if t.strip() else " " for t in texts]
        vecs = list(model.embed(sanitized))
        return [v.tolist() for v in vecs]
