import os
from uuid import UUID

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
from server.app.models import Base, ChatMessage, ChatSession, Customer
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

TEST_USER_ID = UUID("11111111-1111-1111-1111-111111111111")
OTHER_USER_ID = UUID("22222222-2222-2222-2222-222222222222")


def reset_db():
    with sync_engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS chat_messages CASCADE"))
        conn.execute(text("DROP TABLE IF EXISTS chat_sessions CASCADE"))
        conn.execute(text("DROP TABLE IF EXISTS customers CASCADE"))
        Base.metadata.create_all(
            bind=conn,
            tables=[Customer.__table__, ChatSession.__table__, ChatMessage.__table__],
        )
        conn.execute(
            text(
                """
                INSERT INTO customers (id, name, address, username, hash, disabled)
                VALUES
                    (:test_user_id, 'Test User', '100 Test St', 'chat-test-user', 'hash', false),
                    (:other_user_id, 'Other User', '200 Test St', 'chat-other-user', 'hash', false)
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
            username = "chat-other-user" if user_id == OTHER_USER_ID else "chat-test-user"
            return User(id=user_id, username=username, disabled=False)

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


def test_session_history_lists_first_user_message_by_session():
    reset_db()
    client = make_client(user_id=TEST_USER_ID)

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

    response = user_two_client.get("/sessions/me/messages", cookies=user_one_client.cookies)
    assert response.status_code == 401


def test_select_session_sets_cookie_for_owner():
    reset_db()
    client = make_client(user_id=TEST_USER_ID)

    session_response = client.post("/sessions")
    session_id = session_response.json()["session_id"]

    select_response = client.post("/sessions/me/select", json={"session_id": session_id})
    assert select_response.status_code == 200
    assert select_response.json()["session_id"] == session_id
    assert f"session_id={session_id}" in select_response.headers["set-cookie"]


def test_delete_session_is_user_scoped_and_removes_messages():
    reset_db()
    owner_client = make_client(user_id=TEST_USER_ID)
    other_client = make_client(user_id=OTHER_USER_ID)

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
