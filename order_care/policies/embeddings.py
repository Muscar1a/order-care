"""Dịch vụ tính toán vector nhúng 768 chiều cho chính sách — PRD §6.2.

Hỗ trợ đồng bộ mô hình BAAI/bge-base-en-v1.5 qua:
1. Google GenAI (khi client được chỉ định hoặc cấu hình GOOGLE_API_KEY)
2. FastEmbed ONNX CPU in-process (suy luận trực tiếp nội bộ, không qua mạng)
3. Vector giả lập chuẩn hóa (Mock Fallback cho môi trường test)
"""

import hashlib
import logging
import math
import os
from collections.abc import Sequence
from typing import Any

import httpx

from order_care.llm.config import llm_settings

logger = logging.getLogger(__name__)

_fastembed_cache: dict[str, Any] = {}


def get_fastembed_model(model_name: str = "BAAI/bge-base-en-v1.5") -> Any | None:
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
            logger.warning("Không thể nạp FastEmbed in-process: %s", exc)
            return None
    return _fastembed_cache.get(model_name)


class EmbeddingService:
    """Dịch vụ embedding 768 chiều cho Order Care."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        service_url: str | None = None,
        use_mock: bool = False,
    ):
        self.use_mock = use_mock or (api_key == "")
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

        self.api_key = (
            None
            if self.use_mock
            else (api_key if api_key is not None else llm_settings.google_api_key)
        )
        self._client = None
        self._local_model = None

        # 1. Google GenAI Client (khi truyền api_key và cần tương thích ngược)
        if (
            self.api_key
            and not self.use_mock
            and ("gemini" in self.model or "text-embedding" in self.model)
        ):
            try:
                from google import genai

                self._client = genai.Client(api_key=self.api_key)
            except ImportError:
                logger.debug("Google genai SDK không khả dụng.")

        # 2. FastEmbed In-process (suy luận trực tiếp nội bộ)
        if not self.use_mock and not self._client and not self.api_key:
            self._local_model = get_fastembed_model(self.model)

    def _generate_mock_vector(self, text: str, dim: int = 768) -> list[float]:
        """Tạo vector chuẩn hóa giả lập dựa trên SHA-256 cho môi trường kiểm thử."""
        seed = int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:8], 16)
        vec = [math.sin(seed + i * 0.1) for i in range(dim)]
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [round(x / norm, 6) for x in vec]

    async def get_embedding(self, text: str) -> list[float]:
        """Tính toán vector 768 chiều cho một chuỗi văn bản."""
        if not text.strip():
            return [0.0] * self.dimension

        if self.use_mock:
            return self._generate_mock_vector(text, dim=self.dimension)

        # Ưu tiên 1: Google GenAI (khi _client đã cấu hình hoặc inject trong kiểm thử)
        if self._client is not None:
            try:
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
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Lỗi tạo vector từ Google GenAI: %s. Dùng vector giả lập.", exc
                )
            return self._generate_mock_vector(text, dim=self.dimension)

        # Ưu tiên 2: Gọi Dịch vụ AI ngoài nếu service_url được cung cấp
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
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Lỗi kết nối tới Dịch vụ AI Worker (%s): %s.",
                    self.service_url,
                    exc,
                )

        # Ưu tiên 3: Suy luận trực tiếp FastEmbed CPU cục bộ in-process
        if self._local_model is not None:
            try:
                vecs = list(self._local_model.embed([text]))
                if vecs:
                    return vecs[0].tolist()
            except Exception as exc:  # noqa: BLE001
                logger.warning("Lỗi suy luận FastEmbed cục bộ: %s", exc)

        # Ưu tiên 4: Mock fallback xác định dựa trên SHA-256
        return self._generate_mock_vector(text, dim=self.dimension)

    async def get_embeddings(self, texts: Sequence[str]) -> list[list[float]]:
        """Tính toán vector cho danh sách chuỗi văn bản."""
        if not texts:
            return []

        if self.use_mock:
            return [await self.get_embedding(t) for t in texts]

        # Ưu tiên 1: Google GenAI nếu _client có sẵn
        if self._client is not None:
            return [await self.get_embedding(t) for t in texts]

        # Ưu tiên 2: Gọi lô qua Dịch vụ AI ngoài nếu có service_url
        if self.service_url:
            try:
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
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Lỗi gửi lô sang AI Worker (%s): %s", self.service_url, exc
                )

        # Ưu tiên 3: Xử lý theo lô qua FastEmbed cục bộ in-process
        if self._local_model is not None:
            try:
                sanitized = [t if t.strip() else " " for t in texts]
                vecs = list(self._local_model.embed(sanitized))
                return [v.tolist() for v in vecs]
            except Exception as exc:  # noqa: BLE001
                logger.warning("Lỗi suy luận lô FastEmbed cục bộ: %s", exc)

        return [await self.get_embedding(t) for t in texts]

