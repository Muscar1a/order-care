import math
from unittest.mock import AsyncMock, MagicMock

import pytest

from order_care.policies.embeddings import EmbeddingService


@pytest.mark.anyio
async def test_get_embedding_empty_text():
    service = EmbeddingService()
    vec = await service.get_embedding("")
    assert len(vec) == 768
    assert all(x == 0.0 for x in vec)

    vec_spaces = await service.get_embedding("   ")
    assert len(vec_spaces) == 768
    assert all(x == 0.0 for x in vec_spaces)


@pytest.mark.anyio
async def test_get_embedding_fastembed_deterministic():
    """Kiểm tra suy luận FastEmbed BAAI/bge-base-en-v1.5 cục bộ đạt chuẩn 768 chiều và chuẩn hóa l2-norm."""
    service = EmbeddingService()
    vec1 = await service.get_embedding("Đơn hàng giao trễ")
    vec2 = await service.get_embedding("Đơn hàng giao trễ")
    assert len(vec1) == 768
    assert vec1 == vec2

    norm = math.sqrt(sum(x * x for x in vec1))
    assert math.isclose(norm, 1.0, rel_tol=1e-3)


@pytest.mark.anyio
async def test_get_embeddings_batch():
    service = EmbeddingService()
    vectors = await service.get_embeddings(["Câu 1", "Câu 2"])
    assert len(vectors) == 2
    assert len(vectors[0]) == 768
    assert len(vectors[1]) == 768
    assert vectors[0] != vectors[1]


@pytest.mark.anyio
async def test_get_embedding_with_api_client():
    service = EmbeddingService(api_key="fake-key", model="gemini-embedding-2")

    mock_client = MagicMock()
    mock_resp = MagicMock()
    mock_item = MagicMock()
    mock_item.values = [0.1] * 768
    mock_resp.embeddings = [mock_item]

    mock_client.aio.models.embed_content = AsyncMock(return_value=mock_resp)
    service._client = mock_client

    vec = await service.get_embedding("Chính sách hoàn tiền")
    assert vec == [0.1] * 768
    mock_client.aio.models.embed_content.assert_awaited_once_with(
        model="gemini-embedding-2",
        contents="Chính sách hoàn tiền",
        config={"output_dimensionality": 768},
    )


@pytest.mark.anyio
async def test_get_embedding_api_exception_raises_error():
    service = EmbeddingService(api_key="fake-key", model="gemini-embedding-2")

    mock_client = MagicMock()
    mock_client.aio.models.embed_content = AsyncMock(
        side_effect=RuntimeError("Google GenAI API connection failed")
    )
    service._client = mock_client

    with pytest.raises(RuntimeError):
        await service.get_embedding("Chính sách hoàn tiền")


@pytest.mark.anyio
async def test_get_embedding_via_remote_ai_worker(monkeypatch):
    """Kiểm tra gọi Dịch vụ AI Worker qua HTTP với mô hình BAAI/bge-base-en-v1.5."""
    import httpx

    expected_vector = [0.05] * 768

    async def mock_post(client, url, json):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "embeddings": [expected_vector],
            "dimension": 768,
            "count": 1,
        }
        return mock_response

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    service = EmbeddingService(
        service_url="https://mock-order-care-embedding.hf.space",
        model="BAAI/bge-base-en-v1.5",
    )
    vec = await service.get_embedding("Chính sách bảo hành Amazon 30 ngày")
    assert len(vec) == 768
    assert vec == expected_vector


@pytest.mark.anyio
async def test_get_embeddings_batch_via_remote_ai_worker(monkeypatch):
    """Kiểm tra gọi lô qua Dịch vụ AI Worker."""
    import httpx

    vector_a = [0.1] * 768
    vector_b = [0.2] * 768

    async def mock_post(client, url, json):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "embeddings": [vector_a, vector_b],
            "dimension": 768,
            "count": 2,
        }
        return mock_response

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    service = EmbeddingService(
        service_url="https://mock-order-care-embedding.hf.space",
        model="BAAI/bge-base-en-v1.5",
    )
    vecs = await service.get_embeddings(["Câu 1", "Câu 2"])
    assert len(vecs) == 2
    assert vecs[0] == vector_a
    assert vecs[1] == vector_b


@pytest.mark.anyio
async def test_get_embedding_remote_ai_worker_error_raises_error(monkeypatch):
    """Kiểm tra báo lỗi khi AI Worker gặp sự cố kết nối và không có provider nào khác."""
    import httpx

    async def mock_post(client, url, json):
        raise httpx.ConnectError("Connection timed out")

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    service = EmbeddingService(
        service_url="https://mock-order-care-embedding.hf.space",
        model="BAAI/bge-base-en-v1.5",
    )
    service._local_model = None
    with pytest.raises(RuntimeError):
        await service.get_embedding("Văn bản kiểm tra sự cố")


@pytest.mark.anyio
async def test_get_embedding_cloudflare_success(monkeypatch):
    """Kiểm tra gọi Cloudflare Workers AI thành công với vector 768 chiều."""
    import httpx

    expected_vector = [0.08] * 768

    async def mock_post(client, url, headers, json):
        assert "accounts/cf-test-acc/ai/run/@cf/baai/bge-base-en-v1.5" in url
        assert headers.get("Authorization") == "Bearer cf-test-tok"
        assert json == {"text": ["Khách yêu cầu hoàn tiền"]}
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "success": True,
            "result": {
                "shape": [1, 768],
                "data": [expected_vector],
            },
        }
        return mock_resp

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    service = EmbeddingService(
        cf_account_id="cf-test-acc",
        cf_api_token="cf-test-tok",
    )
    vec = await service.get_embedding("Khách yêu cầu hoàn tiền")
    assert len(vec) == 768
    assert vec == expected_vector


@pytest.mark.anyio
async def test_get_embeddings_batch_cloudflare_success(monkeypatch):
    """Kiểm tra gọi Cloudflare Workers AI theo lô thành công."""
    import httpx

    vector_1 = [0.12] * 768
    vector_2 = [0.24] * 768

    async def mock_post(client, url, headers, json):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "success": True,
            "result": {
                "shape": [2, 768],
                "data": [vector_1, vector_2],
            },
        }
        return mock_resp

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    service = EmbeddingService(
        cf_account_id="cf-test-acc",
        cf_api_token="cf-test-tok",
    )
    vecs = await service.get_embeddings(["Yêu cầu hủy đơn", "Chính sách đổi trả"])
    assert len(vecs) == 2
    assert vecs[0] == vector_1
    assert vecs[1] == vector_2


@pytest.mark.anyio
async def test_get_embedding_cloudflare_http_error(monkeypatch):
    """Kiểm tra xử lý lỗi HTTP khi gọi Cloudflare Workers AI."""
    import httpx

    async def mock_post(client, url, headers, json):
        mock_resp = MagicMock()
        mock_resp.status_code = 401
        mock_resp.text = "Unauthorized: Invalid API Token"
        return mock_resp

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    service = EmbeddingService(
        cf_account_id="cf-test-acc",
        cf_api_token="cf-test-tok",
    )
    with pytest.raises(RuntimeError) as exc_info:
        await service.get_embedding("Kiểm tra token lỗi")
    assert "Cloudflare Workers AI HTTP 401" in str(exc_info.value)

