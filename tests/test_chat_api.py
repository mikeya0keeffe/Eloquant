import asyncio
import os
from uuid import UUID

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_chat.db"

from server.app.connect import async_db_session, async_engine
from server.app.controllers.chat_controller import router as chat_router
from server.app.models import Base, ChatMessage


async def reset_db():
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)


async def get_messages_for_session(session_id: str):
    async with async_db_session() as db:
        result = await db.execute(
            select(ChatMessage)
            .where(ChatMessage.session_id == UUID(session_id))
            .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
        )
        return result.scalars().all()


def make_client():
    app = FastAPI()
    app.include_router(chat_router)
    return TestClient(app)


def test_create_session_sets_cookie():
    asyncio.run(reset_db())
    client = make_client()

    response = client.post("/sessions")

    assert response.status_code == 200
    session_id = response.json()["session_id"]
    assert UUID(session_id)
    assert "session_id=" in response.headers["set-cookie"]
    assert "HttpOnly" in response.headers["set-cookie"]


def test_post_chat_persists_two_messages():
    asyncio.run(reset_db())
    client = make_client()

    session_response = client.post("/sessions")
    session_id = session_response.json()["session_id"]

    chat_response = client.post("/chat", json={"message": "hello"})

    assert chat_response.status_code == 200
    assert chat_response.json() == {"reply": "OK: hello"}

    messages = asyncio.run(get_messages_for_session(session_id))
    assert len(messages) == 2
    assert messages[0].role == "user"
    assert messages[0].content == "hello"
    assert messages[1].role == "assistant"
    assert messages[1].content == "OK: hello"


def test_history_returns_both_messages():
    asyncio.run(reset_db())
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
