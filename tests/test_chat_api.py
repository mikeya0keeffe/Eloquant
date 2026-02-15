import os
from uuid import UUID
from uuid import uuid4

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
from server.app.controllers.chat_controller import router as chat_router
from server.app.dependencies import get_current_active_user
from server.app.models import Base, ChatMessage, ChatSession
from server.app.schemas import User

SYNC_DATABASE_URL = TEST_DATABASE_URL.replace("postgresql+asyncpg", "postgresql+psycopg2")
sync_engine = create_engine(SYNC_DATABASE_URL)
SyncSession = sessionmaker(bind=sync_engine)
async_test_engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
AsyncTestSession = sessionmaker(
    bind=async_test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


def reset_db():
    with sync_engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS chat_messages"))
        conn.execute(text("DROP TABLE IF EXISTS chat_sessions"))
        Base.metadata.create_all(
            bind=conn,
            tables=[ChatSession.__table__, ChatMessage.__table__],
        )


def get_messages_for_session(session_id: str):
    with SyncSession() as db:
        result = db.execute(
            select(ChatMessage)
            .where(ChatMessage.session_id == UUID(session_id))
            .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
        )
        return result.scalars().all()


def make_client(*, authenticated: bool = True):
    app = FastAPI()

    async def override_get_db():
        async with AsyncTestSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    if authenticated:
        async def override_current_user():
            return User(id=uuid4(), username="chat-test-user", disabled=False)

        app.dependency_overrides[get_current_active_user] = override_current_user

    app.include_router(chat_router)
    return TestClient(app)


def test_chat_endpoints_require_bearer_token():
    reset_db()
    client = make_client(authenticated=False)

    create_session_response = client.post("/sessions")
    assert create_session_response.status_code == 401

    chat_response = client.post("/chat", json={"message": "hello"})
    assert chat_response.status_code == 401

    history_response = client.get("/sessions/me/messages")
    assert history_response.status_code == 401


def test_create_session_sets_cookie():
    reset_db()
    client = make_client()

    response = client.post("/sessions")

    assert response.status_code == 200
    session_id = response.json()["session_id"]
    assert UUID(session_id)
    assert "session_id=" in response.headers["set-cookie"]
    assert "HttpOnly" in response.headers["set-cookie"]


def test_post_chat_persists_two_messages():
    reset_db()
    client = make_client()

    session_response = client.post("/sessions")
    session_id = session_response.json()["session_id"]

    chat_response = client.post("/chat", json={"message": "hello"})

    assert chat_response.status_code == 200
    assert chat_response.json() == {"reply": "OK: hello"}

    messages = get_messages_for_session(session_id)
    assert len(messages) == 2
    assert messages[0].role == "user"
    assert messages[0].content == "hello"
    assert messages[1].role == "assistant"
    assert messages[1].content == "OK: hello"


def test_history_returns_both_messages():
    reset_db()
    client = make_client()

    client.post("/sessions")
    client.post("/chat", json={"message": "history-check"})

    history_response = client.get("/sessions/me/messages")

    assert history_response.status_code == 200
    messages = history_response.json()
    assert len(messages) == 2
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "history-check"
    assert messages[1]["role"] == "assistant"
    assert messages[1]["content"] == "OK: history-check"
    assert messages[0]["created_at"] is not None
    assert messages[1]["created_at"] is not None
