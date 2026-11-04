import hashlib
import logging
import math
from collections.abc import Sequence

from order_care.llm.config import llm_settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """768-dim embedding"""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        use_mock: bool = False,
    ):
        self.use_mock = use_mock or (api_key == "")
        self.api_key = None if self.use_mock else (api_key if api_key is not None else llm_settings.google_api_key)
        self.model = model or getattr(llm_settings, "embedding_model", "gemini-embedding-2")
        self._client = None
        if self.api_key and not self.use_mock:
            from google import genai

            self._client = genai.Client(api_key=self.api_key)

    def _generate_mock_vector(self, text: str, dim: int = 768) -> list[float]:
        """Tạo vector chuẩn hóa giả lập dựa trên SHA-256 cho môi trường kiểm thử."""
        seed = int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:8], 16)
        vec = [math.sin(seed + i * 0.1) for i in range(dim)]
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [round(x / norm, 6) for x in vec]

    async def get_embedding(self, text: str) -> list[float]:
        if not text.strip():
            return [0.0] * 768

        if not self.api_key or not self._client:
            return self._generate_mock_vector(text)

        try:
            res = await self._client.aio.models.embed_content(
                model=self.model,
                contents=text,
                config={"output_dimensionality": 768},
            )
            if res.embeddings and res.embeddings[0].values:
                return res.embeddings[0].values
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Lỗi tạo vector từ Google GenAI (%s): %s. Dùng vector giả lập.",
                self.model,
                exc,
            )

        return self._generate_mock_vector(text)

    async def get_embeddings(self, texts: Sequence[str]) -> list[list[float]]:
        return [await self.get_embedding(t) for t in texts]
