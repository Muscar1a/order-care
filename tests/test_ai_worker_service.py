"""Kiểm thử đơn vị cho Dedicated AI Embedding Worker Microservice."""

import pytest

pytest.importorskip("gradio", reason="Dịch vụ AI Worker yêu cầu thư viện gradio")
pytest.importorskip("fastembed", reason="Dịch vụ AI Worker yêu cầu thư viện fastembed")

from fastapi.testclient import TestClient

from services.embedding.app import EXPECTED_DIM, MODEL_NAME, app

client = TestClient(app)


def test_health_check_returns_200():
    """Kiểm tra endpoint /health phản hồi trạng thái khỏe mạnh."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["model"] == MODEL_NAME
    assert data["dimension"] == EXPECTED_DIM


def test_embed_single_text_returns_768_dim():
    """Kiểm tra tính vector cho chuỗi đơn lẻ trả về đúng 768 chiều."""
    payload = {"texts": "Chính sách đổi trả sản phẩm Amazon 30 ngày"}
    response = client.post("/embed", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 1
    assert data["dimension"] == EXPECTED_DIM
    assert len(data["embeddings"]) == 1
    assert len(data["embeddings"][0]) == EXPECTED_DIM


def test_embed_batch_texts():
    """Kiểm tra tính vector theo lô nhiều chuỗi văn bản."""
    payload = {
        "texts": [
            "Đơn hàng giao trễ quá hạn",
            "Yêu cầu hoàn tiền qua thẻ ngân hàng",
        ]
    }
    response = client.post("/embed", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 2
    assert len(data["embeddings"]) == 2
    assert len(data["embeddings"][0]) == EXPECTED_DIM
    assert len(data["embeddings"][1]) == EXPECTED_DIM
