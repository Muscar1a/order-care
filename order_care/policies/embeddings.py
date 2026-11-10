"""Dịch vụ tính toán vector nhúng 768 chiều cho chính sách — PRD §6.2.

Hỗ trợ 3 tầng hạ tầng:
1. Cloudflare Workers AI (@cf/baai/bge-base-en-v1.5) — Chuẩn sản xuất, RAM cực thấp (< 70MB trên Render).
2. Dedicated AI Microservice (nếu cấu hình EMBEDDING_SERVICE_URL).
3. FastEmbed ONNX CPU in-process (dự phòng nội bộ/offline, tải lười on-demand).

Tuyệt đối không sử dụng vector giả lập (mock embedding).
"""

import logging
import os
from collections.abc import Sequence
from typing import Any

import httpx

from order_care.llm.config import llm_settings

logger = logging.getLogger(__name__)

_UNSET = object()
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
        cf_account_id: str | None = None,
        cf_api_token: str | None = None,
        use_cloudflare: bool = True,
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
        self.cf_account_id = (
            cf_account_id
            or os.getenv("CLOUDFLARE_ACCOUNT_ID")
            or getattr(llm_settings, "cloudflare_account_id", None)
        )
        self.cf_api_token = (
            cf_api_token
            or os.getenv("CLOUDFLARE_API_TOKEN")
            or getattr(llm_settings, "cloudflare_api_token", None)
        )
        self._use_cloudflare = use_cloudflare

        self._client = None
        self._explicit_local_model: Any = _UNSET
        self._cached_local_model: Any = None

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

        # Log cấu hình đang hoạt động
        if self._client is not None:
            logger.info("EmbeddingService sử dụng Google GenAI (%s)", self.model)
        elif self.service_url:
            logger.info("EmbeddingService sử dụng Remote AI Worker (%s)", self.service_url)
        elif self.is_cloudflare_enabled:
            logger.info(
                "EmbeddingService sử dụng Cloudflare Workers AI (%s) — Tối ưu RAM < 70MB.",
                self.cf_model_slug,
            )
        else:
            logger.info("EmbeddingService sử dụng FastEmbed in-process (chế độ tải lười/offline).")

    @property
    def is_cloudflare_enabled(self) -> bool:
        """Kiểm tra có kích hoạt Cloudflare Workers AI hay không."""
        return bool(self._use_cloudflare and self.cf_account_id and self.cf_api_token)

    @property
    def cf_model_slug(self) -> str:
        """Định dạng model ID cho Cloudflare Workers AI."""
        if self.model and self.model.startswith("@cf/"):
            return self.model
        return getattr(llm_settings, "cloudflare_model", "@cf/baai/bge-base-en-v1.5")

    @property
    def _local_model(self) -> Any:
        """Mô hình FastEmbed ONNX cục bộ. Chỉ nạp vào RAM khi được truy xuất trực tiếp."""
        if self._explicit_local_model is not _UNSET:
            return self._explicit_local_model
        if self._cached_local_model is None:
            self._cached_local_model = get_fastembed_model(self.model)
        return self._cached_local_model

    @_local_model.setter
    def _local_model(self, value: Any) -> None:
        self._explicit_local_model = value

    async def _embed_cloudflare_batch(self, texts: Sequence[str]) -> list[list[float]]:
        """Gọi Cloudflare Workers AI REST API để tính vector 768 chiều theo lô."""
        url = f"https://api.cloudflare.com/client/v4/accounts/{self.cf_account_id}/ai/run/{self.cf_model_slug}"
        headers = {
            "Authorization": f"Bearer {self.cf_api_token}",
            "Content-Type": "application/json",
        }
        sanitized = [t if t.strip() else " " for t in texts]
        batch_size = getattr(llm_settings, "embedding_batch_size", 50)
        all_vecs: list[list[float]] = []

        async with httpx.AsyncClient(timeout=30.0) as client:
            for i in range(0, len(sanitized), batch_size):
                chunk = sanitized[i : i + batch_size]
                try:
                    resp = await client.post(url, headers=headers, json={"text": chunk})
                except Exception as exc:  # noqa: BLE001
                    logger.error("Lỗi kết nối Cloudflare Workers AI: %s", exc)
                    raise RuntimeError(f"Lỗi kết nối Cloudflare Workers AI: {exc}") from exc

                if resp.status_code != 200:
                    raise RuntimeError(
                        f"Cloudflare Workers AI HTTP {resp.status_code}: {resp.text}"
                    )
                data = resp.json()
                if not data.get("success"):
                    errors = data.get("errors", [])
                    raise RuntimeError(f"Cloudflare Workers AI trả về lỗi: {errors}")

                result = data.get("result", {})
                vecs = result.get("data", [])
                if not isinstance(vecs, list) or len(vecs) != len(chunk):
                    raise RuntimeError(
                        f"Cloudflare Workers AI trả về {len(vecs)} vectors, kỳ vọng {len(chunk)}"
                    )
                all_vecs.extend(vecs)

        return all_vecs

    async def _embed_cloudflare_single(self, text: str) -> list[float]:
        """Gọi Cloudflare Workers AI REST API cho một chuỗi văn bản."""
        vecs = await self._embed_cloudflare_batch([text])
        if vecs and len(vecs[0]) == self.dimension:
            return vecs[0]
        raise RuntimeError(f"Cloudflare Workers AI không trả về vector {self.dimension} chiều.")

    async def get_embedding(self, text: str) -> list[float]:
        """Tính toán vector 768 chiều cho một chuỗi văn bản."""
        if not text.strip():
            return [0.0] * self.dimension

        # 1. Override trực tiếp qua _local_model nếu được gán tường minh trong test
        if self._explicit_local_model is not _UNSET and self._explicit_local_model is not None:
            try:
                vecs = list(self._explicit_local_model.embed([text]))
                if vecs:
                    return vecs[0].tolist()
            except Exception as exc:  # noqa: BLE001
                raise RuntimeError(f"Lỗi suy luận vector FastEmbed mock: {exc}") from exc

        # 2. Google GenAI (khi cấu hình Gemini)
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

        # 3. Dịch vụ AI Worker ngoài (khi cấu hình service_url)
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

        # 4. Cloudflare Workers AI (chuẩn sản xuất, tiết kiệm RAM)
        if self.is_cloudflare_enabled:
            return await self._embed_cloudflare_single(text)

        # 5. FastEmbed CPU cục bộ in-process (dự phòng khi không có dịch vụ cloud)
        if self._local_model is not None:
            try:
                vecs = list(self._local_model.embed([text]))
                if vecs:
                    return vecs[0].tolist()
            except Exception as exc:  # noqa: BLE001
                logger.error("Lỗi suy luận FastEmbed cục bộ: %s", exc)
                raise RuntimeError(f"Lỗi suy luận vector FastEmbed: {exc}") from exc

        raise RuntimeError(f"Không thể tạo vector nhúng cho văn bản: {text[:50]}...")

    async def get_embeddings(self, texts: Sequence[str]) -> list[list[float]]:
        """Tính toán vector cho danh sách chuỗi văn bản."""
        if not texts:
            return []

        # 1. Override trực tiếp qua _local_model nếu được gán tường minh trong test
        if self._explicit_local_model is not _UNSET and self._explicit_local_model is not None:
            sanitized = [t if t.strip() else " " for t in texts]
            vecs = list(self._explicit_local_model.embed(sanitized))
            return [v.tolist() for v in vecs]

        # 2. Google GenAI
        if self._client is not None:
            return [await self.get_embedding(t) for t in texts]

        # 3. Dịch vụ AI Worker ngoài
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

        # 4. Cloudflare Workers AI
        if self.is_cloudflare_enabled:
            return await self._embed_cloudflare_batch(texts)

        # 5. FastEmbed CPU cục bộ in-process
        if self._local_model is not None:
            sanitized = [t if t.strip() else " " for t in texts]
            vecs = list(self._local_model.embed(sanitized))
            return [v.tolist() for v in vecs]

        raise RuntimeError("Không có embedding provider hợp lệ để tính toán vector theo lô.")
