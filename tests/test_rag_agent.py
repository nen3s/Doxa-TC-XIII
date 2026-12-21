import asyncio

import pytest

from ai.app.agents import rag_agent
from ai.app.backend_client import BackendClient, BackendForbidden
from ai.app.config import settings
from ai.app.schemas import AIResponse


def test_query_rewrite_uses_structured_prompt(monkeypatch):
    calls = []

    async def fake_structured(system, user, model):
        calls.append((system, user))
        return model(query="Power BI banking experience")

    monkeypatch.setattr(rag_agent.llm, "structured", fake_structured)

    normalized = asyncio.run(rag_agent._normalize_query("Power BI dans une banque"))

    assert normalized == "Power BI banking experience"
    assert "question" in calls[0][1]


def test_answer_rag_returns_cited_evidence_without_real_services(monkeypatch):
    async def fake_structured(system, user, model):
        return model(query="Power BI bancaire")

    def fake_embed(texts, input_type):
        assert input_type == "query"
        return [[0.25] * settings.embedding_dim]

    class FakeResponse:
        def json(self):
            return {
                "hits": [
                    {
                        "document_id": "doc-1",
                        "application_id": "app-1",
                        "filename": "CV-1.pdf",
                        "section": "EXPERIENCE",
                        "page": 3,
                        "text": "Expérience avec Power BI dans une banque.",
                    }
                ]
            }

    class FakeBackendClient:
        def __init__(self, token):
            assert token == "user-jwt"
            self.closed = False

        @staticmethod
        def parse_hits(response_data):
            return BackendClient.parse_hits(response_data)

        async def rag_search(self, query_embedding, offer_id, top_k):
            assert query_embedding == [0.25] * settings.embedding_dim
            assert offer_id == "offer-1"
            assert top_k == 8
            return FakeResponse()

        async def close(self):
            self.closed = True

    client_instances = []

    monkeypatch.setattr(rag_agent.llm, "structured", fake_structured)
    monkeypatch.setattr(rag_agent, "embed", fake_embed)
    original_init = FakeBackendClient.__init__

    def track_client(self, token):
        original_init(self, token)
        client_instances.append(self)

    monkeypatch.setattr(FakeBackendClient, "__init__", track_client)
    monkeypatch.setattr(rag_agent, "BackendClient", FakeBackendClient)

    response = asyncio.run(
        rag_agent.answer_rag(
            "Power BI dans une banque",
            offer_id="offer-1",
            token="user-jwt",
        )
    )

    assert isinstance(response, AIResponse)
    assert response.citations[0].document_id == "doc-1"
    assert response.citations[0].section == "EXPERIENCE"
    assert response.citations[0].page == 3
    assert client_instances[0].closed


def test_answer_rag_propagates_backend_forbidden(monkeypatch):
    async def fake_structured(system, user, model):
        return model(query="Power BI")

    def fake_embed(texts, input_type):
        return [[0.25] * settings.embedding_dim]

    clients = []

    class FakeBackendClient:
        def __init__(self, token):
            self.closed = False
            clients.append(self)

        async def rag_search(self, query_embedding, offer_id, top_k):
            raise BackendForbidden()

        async def close(self):
            self.closed = True

    monkeypatch.setattr(rag_agent.llm, "structured", fake_structured)
    monkeypatch.setattr(rag_agent, "embed", fake_embed)
    original_init = FakeBackendClient.__init__

    def track_client(self, token):
        original_init(self, token)
        clients.append(self)

    monkeypatch.setattr(FakeBackendClient, "__init__", track_client)
    monkeypatch.setattr(rag_agent, "BackendClient", FakeBackendClient)

    with pytest.raises(BackendForbidden):
        asyncio.run(rag_agent.answer_rag("Power BI", token="user-jwt"))
    assert clients[0].closed
