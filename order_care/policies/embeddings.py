"""Dịch vụ tính toán vector nhúng 768 chiều cho chính sách — PRD §6.2.

Hạ tầng:
1. Cloudflare Workers AI (@cf/baai/bge-base-en-v1.5) — Chuẩn sản xuất, RAM cực thấp (< 70MB trên Render).
2. Dedicated AI Microservice (nếu cấu hình EMBEDDING_SERVICE_URL).
3. Google GenAI (nếu cấu hình API key).

Tuyệt đối không sử dụng vector giả lập (mock embedding) trong môi trường thực tế.
"""

import logging
import os
from collections import OrderedDict
from collections.abc import Sequence
from typing import Any

import httpx

from order_care.llm.config import llm_settings

logger = logging.getLogger(__name__)

_UNSET = object()


class LRUVectorCache:
    """Bộ nhớ đệm LRU lưu vector nhúng 768 chiều trong bộ nhớ RAM."""

    def __init__(self, maxsize: int = 1024):
        self._maxsize = maxsize
        self._cache: OrderedDict[str, list[float]] = OrderedDict()

    def get(self, key: str) -> list[float] | None:
        if key not in self._cache:
            return None
        self._cache.move_to_end(key)
        return self._cache[key]

    def set(self, key: str, value: list[float]) -> None:
        if key in self._cache:
            self._cache.move_to_end(key)
            self._cache[key] = value
            return
        if len(self._cache) >= self._maxsize:
            self._cache.popitem(last=False)
        self._cache[key] = value

    def clear(self) -> None:
        self._cache.clear()

    def __len__(self) -> int:
        return len(self._cache)


_global_vector_cache = LRUVectorCache(maxsize=1024)
_shared_cf_client: httpx.AsyncClient | None = None


def get_shared_cf_client() -> httpx.AsyncClient:
    """Trả về phiên kết nối HTTP dùng chung hỗ trợ Keep-Alive và Connection Pool."""
    global _shared_cf_client
    if _shared_cf_client is None or _shared_cf_client.is_closed:
        _shared_cf_client = httpx.AsyncClient(
            timeout=httpx.Timeout(30.0, connect=5.0),
            limits=httpx.Limits(
                max_keepalive_connections=10,
                max_connections=20,
                keepalive_expiry=60.0,
            ),
        )
    return _shared_cf_client


async def close_shared_cf_client() -> None:
    """Đóng phiên HTTP dùng chung khi tắt ứng dụng."""
    global _shared_cf_client
    if _shared_cf_client is not None and not _shared_cf_client.is_closed:
        await _shared_cf_client.aclose()
        _shared_cf_client = None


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

        # 1. Google GenAI Client (khi truyền api_key và cần tương thích ngược)
        if self.api_key and ("gemini" in self.model or "text-embedding" in self.model):
            try:
                from google import genai

                self._client = genai.Client(api_key=self.api_key)
            except ImportError:
                logger.debug("Google genai SDK không khả dụng.")

        # Log cấu hình đang hoạt động
        if self._client is not None:
            logger.info("EmbeddingService sử dụng Google GenAI (%s)", self.model)
        elif self.service_url:
            logger.info(
                "EmbeddingService sử dụng Remote AI Worker (%s)", self.service_url
            )
        elif self.is_cloudflare_enabled:
            logger.info(
                "EmbeddingService sử dụng Cloudflare Workers AI (%s) — Tối ưu RAM < 70MB.",
                self.cf_model_slug,
            )
        else:
            logger.info("EmbeddingService chưa cấu hình dịch vụ cloud.")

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
        """Mock model phục vụ kiểm thử."""
        return (
            self._explicit_local_model
            if self._explicit_local_model is not _UNSET
            else None
        )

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

        client = get_shared_cf_client()
        for i in range(0, len(sanitized), batch_size):
            chunk = sanitized[i : i + batch_size]
            try:
                resp = await client.post(url, headers=headers, json={"text": chunk})
            except Exception as exc:  # noqa: BLE001
                logger.error("Lỗi kết nối Cloudflare Workers AI: %s", exc)
                raise RuntimeError(
                    f"Lỗi kết nối Cloudflare Workers AI: {exc}"
                ) from exc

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
        raise RuntimeError(
            f"Cloudflare Workers AI không trả về vector {self.dimension} chiều."
        )

    async def get_embedding(self, text: str) -> list[float]:
        """Tính toán vector 768 chiều cho một chuỗi văn bản có hỗ trợ LRU Cache."""
        if not text.strip():
            return [0.0] * self.dimension

        cache_key = f"{self.cf_model_slug}:{text.strip()}"
        cached = _global_vector_cache.get(cache_key)
        if cached is not None:
            return cached

        # 1. Override trực tiếp qua _local_model nếu được gán tường minh trong test
        if (
            self._explicit_local_model is not _UNSET
            and self._explicit_local_model is not None
        ):
            try:
                vecs = list(self._explicit_local_model.embed([text]))
                if vecs:
                    vec = vecs[0].tolist()
                    _global_vector_cache.set(cache_key, vec)
                    return vec
            except Exception as exc:  # noqa: BLE001
                raise RuntimeError(
                    f"Lỗi suy luận vector FastEmbed mock: {exc}"
                ) from exc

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
                vec = res.embeddings[0].values
                _global_vector_cache.set(cache_key, vec)
                return vec
            raise RuntimeError("Google GenAI không trả về vector nhúng hợp lệ.")

        # 3. Dịch vụ AI Worker ngoài (khi cấu hình service_url)
        if self.service_url:
            try:
                client = get_shared_cf_client()
                resp = await client.post(
                    f"{self.service_url}/embed",
                    json={"texts": text},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    embeddings = data.get("embeddings", [])
                    if embeddings and len(embeddings[0]) == self.dimension:
                        vec = embeddings[0]
                        _global_vector_cache.set(cache_key, vec)
                        return vec
                raise RuntimeError(
                    f"Không thể lấy vector từ AI Worker tại {self.service_url}"
                )
            except Exception as exc:
                raise RuntimeError(
                    f"Lỗi kết nối tới AI Worker ({self.service_url}): {exc}"
                ) from exc

        # 4. Cloudflare Workers AI (chuẩn sản xuất, tiết kiệm RAM)
        if self.is_cloudflare_enabled:
            vec = await self._embed_cloudflare_single(text)
            _global_vector_cache.set(cache_key, vec)
            return vec

        raise RuntimeError(
            f"Dịch vụ vector embedding chưa được cấu hình cho văn bản: {text[:50]}..."
        )

    async def get_embeddings(self, texts: Sequence[str]) -> list[list[float]]:
        """Tính toán vector cho danh sách chuỗi văn bản có hỗ trợ LRU Cache."""
        if not texts:
            return []

        results: list[list[float] | None] = [None] * len(texts)
        missing_indices: list[int] = []
        missing_texts: list[str] = []

        for idx, t in enumerate(texts):
            clean_t = t.strip()
            if not clean_t:
                results[idx] = [0.0] * self.dimension
                continue
            cache_key = f"{self.cf_model_slug}:{clean_t}"
            cached = _global_vector_cache.get(cache_key)
            if cached is not None:
                results[idx] = cached
            else:
                missing_indices.append(idx)
                missing_texts.append(t)

        if not missing_texts:
            return [r for r in results if r is not None]

        computed_vecs: list[list[float]] = []

        # 1. Override trực tiếp qua _local_model nếu được gán tường minh trong test
        if (
            self._explicit_local_model is not _UNSET
            and self._explicit_local_model is not None
        ):
            sanitized = [t if t.strip() else " " for t in missing_texts]
            vecs = list(self._explicit_local_model.embed(sanitized))
            computed_vecs = [v.tolist() for v in vecs]
        # 2. Google GenAI
        elif self._client is not None:
            computed_vecs = [await self.get_embedding(t) for t in missing_texts]
        # 3. Dịch vụ AI Worker ngoài
        elif self.service_url:
            sanitized = [t if t.strip() else " " for t in missing_texts]
            client = get_shared_cf_client()
            resp = await client.post(
                f"{self.service_url}/embed",
                json={"texts": sanitized},
            )
            if resp.status_code == 200:
                data = resp.json()
                embeddings = data.get("embeddings", [])
                if len(embeddings) == len(missing_texts):
                    computed_vecs = embeddings
            if not computed_vecs:
                raise RuntimeError("Dịch vụ AI Worker không trả về đủ vector.")
        # 4. Cloudflare Workers AI
        elif self.is_cloudflare_enabled:
            computed_vecs = await self._embed_cloudflare_batch(missing_texts)
        else:
            raise RuntimeError(
                "Không có embedding provider hợp lệ để tính toán vector theo lô."
            )

        for idx, vec in zip(missing_indices, computed_vecs, strict=False):
            results[idx] = vec
            cache_key = f"{self.cf_model_slug}:{texts[idx].strip()}"
            _global_vector_cache.set(cache_key, vec)

        return [r for r in results if r is not None]
