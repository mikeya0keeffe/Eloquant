import os
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

TEST_DATABASE_URL = (
    os.getenv("TEST_DATABASE_URL")
    or os.getenv("DATABASE_URL")
    or "postgresql+asyncpg://appuser:dbpassword@localhost:5432/store"
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

from server.app.connect import get_db
from server.app.controllers import chat_controller
from server.app import embeddings
from server.app.dependencies import get_current_active_user
from server.app.models import Base, ChatMessage, ChatSession, Customer
from server.app.schemas import User
from server.app.services.rag_service import RAGService

chat_router = chat_controller.router

SYNC_DATABASE_URL = TEST_DATABASE_URL.replace(
    "postgresql+asyncpg", "postgresql+psycopg2"
)
sync_engine = create_engine(SYNC_DATABASE_URL)
SyncSession = sessionmaker(bind=sync_engine)
async_test_engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
AsyncTestSession = sessionmaker(
    bind=async_test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

TEST_USER_ID = UUID("11111111-1111-1111-1111-111111111111")
OTHER_USER_ID = UUID("22222222-2222-2222-2222-222222222222")


def reset_db():
    with sync_engine.begin() as conn:
        Base.metadata.create_all(
            bind=conn,
            tables=[Customer.__table__, ChatSession.__table__, ChatMessage.__table__],
        )
        conn.execute(text("DELETE FROM chat_messages"))
        conn.execute(text("DELETE FROM chat_sessions"))
        conn.execute(
            text(
                """
                INSERT INTO customers (id, name, address, username, hash, disabled)
                VALUES
                    (:test_user_id, 'Test User', '100 Test St', 'chat-test-user', 'hash', false),
                    (:other_user_id, 'Other User', '200 Test St', 'chat-other-user', 'hash', false)
                ON CONFLICT (id) DO NOTHING
                """
            ),
            {
                "test_user_id": str(TEST_USER_ID),
                "other_user_id": str(OTHER_USER_ID),
            },
        )


def get_messages_for_session(session_id: str):
    with SyncSession() as db:
        result = db.execute(
            select(ChatMessage)
            .where(ChatMessage.session_id == UUID(session_id))
            .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
        )
        return result.scalars().all()


def make_client(*, authenticated: bool = True, user_id: UUID = TEST_USER_ID):
    app = FastAPI()

    async def override_get_db():
        async with AsyncTestSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    if authenticated:

        async def override_current_user():
            username = (
                "chat-other-user" if user_id == OTHER_USER_ID else "chat-test-user"
            )
            return User(id=user_id, username=username, disabled=False)

        app.dependency_overrides[get_current_active_user] = override_current_user

    app.include_router(chat_router)
    return TestClient(app)


def mock_rag(
    monkeypatch: pytest.MonkeyPatch,
    *,
    matches: list[dict] | None = None,
    reply: str = "grounded answer",
    configured: bool = True,
):
    rag = chat_controller.chat_service.rag_service

    monkeypatch.setattr(rag, "configured", lambda: configured)
    monkeypatch.setattr(rag, "embed_query", lambda _text: [0.1, 0.2, 0.3])
    monkeypatch.setattr(rag, "query_index", lambda _vec, top_k=5: matches or [])

    captured: dict = {}

    def capture_generate(question: str, context: str):
        captured["question"] = question
        captured["context"] = context
        return reply

    monkeypatch.setattr(rag, "generate_reply", capture_generate)
    return captured


def test_chat_endpoints_require_bearer_token():
    reset_db()
    client = make_client(authenticated=False)

    create_session_response = client.post("/sessions")
    assert create_session_response.status_code == 401

    chat_response = client.post("/chat", json={"message": "hello"})
    assert chat_response.status_code == 401

    history_response = client.get("/sessions/me/messages")
    assert history_response.status_code == 401

    sessions_response = client.get("/sessions/me")
    assert sessions_response.status_code == 401


def test_create_session_sets_cookie():
    reset_db()
    client = make_client()

    response = client.post("/sessions")

    assert response.status_code == 200
    session_id = response.json()["session_id"]
    assert UUID(session_id)
    assert "session_id=" in response.headers["set-cookie"]
    assert "HttpOnly" in response.headers["set-cookie"]


def test_chat_includes_retrieved_context_in_llm_prompt(monkeypatch: pytest.MonkeyPatch):
    reset_db()
    client = make_client()
    client.post("/sessions")

    captured = mock_rag(
        monkeypatch,
        matches=[
            {
                "score": 0.92,
                "metadata": {
                    "source_file": "docs/knowledge_base.md",
                    "section_title": "How does auth work?",
                    "text": "Chat endpoints require bearer token and session cookie.",
                },
            }
        ],
        reply="Auth uses bearer token and session cookie.",
    )

    chat_response = client.post("/chat", json={"message": "How does auth work?"})

    assert chat_response.status_code == 200
    body = chat_response.json()
    assert body["reply"] == "Auth uses bearer token and session cookie."
    assert body["sources"] == [
        {
            "source_file": "docs/knowledge_base.md",
            "section_title": "How does auth work?",
            "score": 0.92,
        }
    ]
    assert (
        "Chat endpoints require bearer token and session cookie." in captured["context"]
    )


def test_chat_retrieval_filters_by_threshold_and_uses_top_k_5(
    monkeypatch: pytest.MonkeyPatch,
):
    reset_db()
    client = make_client()
    client.post("/sessions")

    rag = chat_controller.chat_service.rag_service
    captured: dict = {}

    monkeypatch.setattr(rag, "configured", lambda: True)
    monkeypatch.setattr(rag, "embed_query", lambda _text: [0.1, 0.2, 0.3])
    monkeypatch.setattr(rag, "min_score", 0.6)

    def fake_query(_vec, top_k=5):
        captured["top_k"] = top_k
        return [
            {
                "score": 0.91,
                "metadata": {
                    "source_file": "docs/knowledge_base.md",
                    "section_title": "A",
                    "text": "high-a",
                },
            },
            {
                "score": 0.42,
                "metadata": {
                    "source_file": "docs/knowledge_base.md",
                    "section_title": "B",
                    "text": "low-b",
                },
            },
            {
                "score": 0.78,
                "metadata": {
                    "source_file": "docs/knowledge_base.md",
                    "section_title": "C",
                    "text": "high-c",
                },
            },
            {
                "score": 0.3,
                "metadata": {
                    "source_file": "docs/knowledge_base.md",
                    "section_title": "D",
                    "text": "low-d",
                },
            },
            {
                "score": 0.61,
                "metadata": {
                    "source_file": "docs/knowledge_base.md",
                    "section_title": "E",
                    "text": "high-e",
                },
            },
        ]

    monkeypatch.setattr(rag, "query_index", fake_query)

    def fake_generate(_question: str, context: str):
        captured["context"] = context
        return "filtered answer"

    monkeypatch.setattr(rag, "generate_reply", fake_generate)

    response = client.post("/chat", json={"message": "test retrieval filtering"})
    assert response.status_code == 200
    body = response.json()

    assert captured["top_k"] == 5
    assert body["reply"] == "filtered answer"
    assert len(body["sources"]) == 3
    assert [s["section_title"] for s in body["sources"]] == ["A", "C", "E"]
    assert "high-a" in captured["context"]
    assert "high-c" in captured["context"]
    assert "high-e" in captured["context"]
    assert "low-b" not in captured["context"]
    assert "low-d" not in captured["context"]


def test_chat_retrieval_caps_context_to_three_best_matches(
    monkeypatch: pytest.MonkeyPatch,
):
    reset_db()
    client = make_client()
    client.post("/sessions")

    rag = chat_controller.chat_service.rag_service
    captured: dict = {}

    monkeypatch.setattr(rag, "configured", lambda: True)
    monkeypatch.setattr(rag, "embed_query", lambda _text: [0.1, 0.2, 0.3])
    monkeypatch.setattr(rag, "min_score", 0.6)
    monkeypatch.setattr(
        rag,
        "query_index",
        lambda _vec, top_k=5: [
            {
                "score": 0.72,
                "metadata": {
                    "source_file": "docs/knowledge_base.md",
                    "section_title": "S1",
                    "text": "t1",
                },
            },
            {
                "score": 0.95,
                "metadata": {
                    "source_file": "docs/knowledge_base.md",
                    "section_title": "S2",
                    "text": "t2",
                },
            },
            {
                "score": 0.81,
                "metadata": {
                    "source_file": "docs/knowledge_base.md",
                    "section_title": "S3",
                    "text": "t3",
                },
            },
            {
                "score": 0.67,
                "metadata": {
                    "source_file": "docs/knowledge_base.md",
                    "section_title": "S4",
                    "text": "t4",
                },
            },
            {
                "score": 0.89,
                "metadata": {
                    "source_file": "docs/knowledge_base.md",
                    "section_title": "S5",
                    "text": "t5",
                },
            },
        ],
    )

    def fake_generate(_question: str, context: str):
        captured["context"] = context
        return "top3 answer"

    monkeypatch.setattr(rag, "generate_reply", fake_generate)

    response = client.post("/chat", json={"message": "test top three"})
    assert response.status_code == 200
    body = response.json()

    assert body["reply"] == "top3 answer"
    assert len(body["sources"]) == 3
    assert [s["section_title"] for s in body["sources"]] == ["S2", "S5", "S3"]
    assert "t2" in captured["context"]
    assert "t5" in captured["context"]
    assert "t3" in captured["context"]
    assert "t1" not in captured["context"]
    assert "t4" not in captured["context"]


def test_chat_returns_i_dont_know_when_no_relevant_matches(
    monkeypatch: pytest.MonkeyPatch,
):
    reset_db()
    client = make_client()
    client.post("/sessions")

    rag = chat_controller.chat_service.rag_service
    called = {"llm": 0}
    monkeypatch.setattr(rag, "min_score", 0.6)
    mock_rag(monkeypatch, matches=[], reply="should not be used")
    monkeypatch.setattr(
        rag,
        "generate_reply",
        lambda *_args, **_kwargs: called.__setitem__("llm", called["llm"] + 1),
    )

    chat_response = client.post("/chat", json={"message": "Unknown question"})

    assert chat_response.status_code == 200
    body = chat_response.json()
    assert "couldn’t find that explicitly" in body["reply"].lower()
    assert body["sources"] == []
    assert body["fallback_type"] == "no_strong_match"
    assert called["llm"] == 0


def test_chat_returns_i_dont_know_for_low_score_matches(
    monkeypatch: pytest.MonkeyPatch,
):
    reset_db()
    client = make_client()
    client.post("/sessions")

    rag = chat_controller.chat_service.rag_service
    monkeypatch.setattr(rag, "min_score", 0.6)
    called = {"llm": 0}
    mock_rag(
        monkeypatch,
        matches=[
            {
                "score": 0.58,
                "metadata": {
                    "source_file": "docs/knowledge_base.md",
                    "section_title": "Password Reset",
                    "text": "This should be ignored due to low score.",
                },
            },
            {
                "score": 0.41,
                "metadata": {
                    "source_file": "docs/knowledge_base.md",
                    "section_title": "Account Lockout",
                    "text": "This should also be ignored due to low score.",
                },
            },
            {
                "score": 0.39,
                "metadata": {
                    "source_file": "docs/knowledge_base.md",
                    "section_title": "Two-Factor Authentication (2FA)",
                    "text": "Still below threshold.",
                },
            },
            {
                "score": 0.2,
                "metadata": {
                    "source_file": "docs/knowledge_base.md",
                    "section_title": "Billing Cycle",
                    "text": "Lower related section.",
                },
            },
        ],
        reply="should not be used",
    )
    monkeypatch.setattr(
        rag,
        "generate_reply",
        lambda *_args, **_kwargs: called.__setitem__("llm", called["llm"] + 1),
    )

    chat_response = client.post("/chat", json={"message": "Unknown question"})

    assert chat_response.status_code == 200
    body = chat_response.json()
    assert "closest related sections" in body["reply"].lower()
    assert body["fallback_type"] == "no_strong_match"
    assert len(body["sources"]) == 3
    assert [s["section_title"] for s in body["sources"]] == [
        "Password Reset",
        "Account Lockout",
        "Two-Factor Authentication (2FA)",
    ]
    assert called["llm"] == 0


def test_fallback_reply_is_persisted_in_session_messages(monkeypatch: pytest.MonkeyPatch):
    reset_db()
    client = make_client()

    session_response = client.post("/sessions")
    session_id = session_response.json()["session_id"]

    rag = chat_controller.chat_service.rag_service
    monkeypatch.setattr(rag, "min_score", 0.6)
    mock_rag(
        monkeypatch,
        matches=[],
        reply="should not be used",
    )

    chat_response = client.post("/chat", json={"message": "Unanswered question"})
    assert chat_response.status_code == 200
    fallback_reply = chat_response.json()["reply"]

    messages = get_messages_for_session(session_id)
    assert len(messages) == 2
    assert messages[0].role == "user"
    assert messages[1].role == "assistant"
    assert messages[1].content == fallback_reply


def test_generate_reply_uses_strict_system_prompt_and_context():
    rag = RAGService()
    captured: dict = {}

    class FakeCompletions:
        @staticmethod
        def create(model, messages, temperature):
            captured["model"] = model
            captured["messages"] = messages
            captured["temperature"] = temperature

            class _Message:
                content = "grounded response"

            class _Choice:
                message = _Message()

            class _Resp:
                choices = [_Choice()]

            return _Resp()

    class FakeChat:
        completions = FakeCompletions()

    class FakeOpenAI:
        chat = FakeChat()

    rag.openai_client = FakeOpenAI()
    rag.chat_model = "gpt-4o-mini"

    reply = rag.generate_reply("How do I reset my password?", "Password reset context")
    assert reply == "grounded response"
    assert captured["model"] == "gpt-4o-mini"
    assert captured["temperature"] == 0

    system_message = captured["messages"][0]
    user_message = captured["messages"][1]
    assert system_message["role"] == "system"
    assert "ONLY using the provided context" in system_message["content"]
    assert user_message["role"] == "user"
    assert "Password reset context" in user_message["content"]


def test_post_chat_persists_two_messages(monkeypatch: pytest.MonkeyPatch):
    reset_db()
    client = make_client()

    session_response = client.post("/sessions")
    session_id = session_response.json()["session_id"]

    mock_rag(
        monkeypatch,
        matches=[
            {
                "score": 0.91,
                "metadata": {
                    "source_file": "docs/knowledge_base.md",
                    "section_title": "General",
                    "text": "hello chunk",
                },
            }
        ],
        reply="RAG hello",
    )

    chat_response = client.post("/chat", json={"message": "hello"})

    assert chat_response.status_code == 200
    assert chat_response.json()["reply"] == "RAG hello"

    messages = get_messages_for_session(session_id)
    assert len(messages) == 2
    assert messages[0].role == "user"
    assert messages[0].content == "hello"
    assert messages[1].role == "assistant"
    assert messages[1].content == "RAG hello"


def test_history_returns_both_messages(monkeypatch: pytest.MonkeyPatch):
    reset_db()
    client = make_client()

    client.post("/sessions")

    mock_rag(
        monkeypatch,
        matches=[
            {
                "score": 0.95,
                "metadata": {
                    "source_file": "docs/knowledge_base.md",
                    "section_title": "General",
                    "text": "history chunk",
                },
            }
        ],
        reply="history reply",
    )

    client.post("/chat", json={"message": "history-check"})

    history_response = client.get("/sessions/me/messages")

    assert history_response.status_code == 200
    messages = history_response.json()
    assert len(messages) == 2
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "history-check"
    assert messages[1]["role"] == "assistant"
    assert messages[1]["content"] == "history reply"
    assert messages[0]["created_at"] is not None
    assert messages[1]["created_at"] is not None


def test_session_history_lists_first_user_message_by_session(
    monkeypatch: pytest.MonkeyPatch,
):
    reset_db()
    client = make_client(user_id=TEST_USER_ID)

    mock_rag(
        monkeypatch,
        matches=[
            {
                "score": 0.9,
                "metadata": {
                    "source_file": "docs/knowledge_base.md",
                    "section_title": "General",
                    "text": "chunk",
                },
            }
        ],
        reply="reply",
    )

    client.post("/sessions")
    client.post("/chat", json={"message": "first session message"})

    client.post("/sessions")
    client.post("/chat", json={"message": "second session message"})

    sessions_response = client.get("/sessions/me")

    assert sessions_response.status_code == 200
    sessions = sessions_response.json()
    assert len(sessions) == 2
    assert sessions[0]["created_at"] is not None
    assert sessions[0]["first_message"] == "second session message"
    assert sessions[1]["first_message"] == "first session message"


def test_session_cookie_is_user_scoped():
    reset_db()
    user_one_client = make_client(user_id=TEST_USER_ID)
    user_two_client = make_client(user_id=OTHER_USER_ID)

    user_one_client.post("/sessions")

    response = user_two_client.get(
        "/sessions/me/messages", cookies=user_one_client.cookies
    )
    assert response.status_code == 401


def test_select_session_sets_cookie_for_owner():
    reset_db()
    client = make_client(user_id=TEST_USER_ID)

    session_response = client.post("/sessions")
    session_id = session_response.json()["session_id"]

    select_response = client.post(
        "/sessions/me/select", json={"session_id": session_id}
    )
    assert select_response.status_code == 200
    assert select_response.json()["session_id"] == session_id
    assert f"session_id={session_id}" in select_response.headers["set-cookie"]


def test_delete_session_is_user_scoped_and_removes_messages(
    monkeypatch: pytest.MonkeyPatch,
):
    reset_db()
    owner_client = make_client(user_id=TEST_USER_ID)
    other_client = make_client(user_id=OTHER_USER_ID)

    mock_rag(
        monkeypatch,
        matches=[
            {
                "score": 0.9,
                "metadata": {
                    "source_file": "docs/knowledge_base.md",
                    "section_title": "General",
                    "text": "chunk",
                },
            }
        ],
        reply="to delete",
    )

    session_response = owner_client.post("/sessions")
    session_id = session_response.json()["session_id"]
    owner_client.post("/chat", json={"message": "to delete"})

    forbidden_delete = other_client.delete(f"/sessions/{session_id}")
    assert forbidden_delete.status_code == 404

    delete_response = owner_client.delete(f"/sessions/{session_id}")
    assert delete_response.status_code == 200
    assert delete_response.json() == {"deleted": True}

    messages = get_messages_for_session(session_id)
    assert len(messages) == 0


def test_embedding_provider_local_uses_local_embedder(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "local")
    with pytest.raises(RuntimeError, match="1536-dim embeddings"):
        embeddings.embed_text("hello")


def test_embedding_dimension_guard(monkeypatch: pytest.MonkeyPatch):
    class FakeEmbeddings:
        @staticmethod
        def create(model: str, input: str):
            class _Data:
                embedding = [0.1, 0.2]

            class _Resp:
                data = [_Data()]

            return _Resp()

    class FakeOpenAI:
        embeddings = FakeEmbeddings()

    monkeypatch.setenv("EMBEDDING_PROVIDER", "openai")
    monkeypatch.setattr(embeddings, "_OPENAI_CLIENT", FakeOpenAI())

    with pytest.raises(RuntimeError, match="1536-dim embeddings"):
        embeddings.embed_text("hello")
