from uuid import UUID
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from server.app.connect import get_db
from server.app.models import ChatMessage, ChatSession

router = APIRouter()


class ChatRequest(BaseModel):
    message: str


@router.post("/sessions")
async def create_session(response: Response, db: AsyncSession = Depends(get_db)):
    chat_session = ChatSession()
    db.add(chat_session)
    await db.commit()
    await db.refresh(chat_session)

    response.set_cookie("session_id", str(chat_session.id), httponly=True)
    return {"session_id": str(chat_session.id)}


@router.post("/chat")
async def chat(
    payload: ChatRequest,
    session_id: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
):
    if not session_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing session_id cookie")

    try:
        session_uuid = UUID(session_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session_id cookie") from exc

    chat_session = await db.get(ChatSession, session_uuid)
    if not chat_session:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session_id cookie")

    user_message = ChatMessage(session_id=chat_session.id, role="user", content=payload.message)
    db.add(user_message)

    reply = f"OK: {payload.message}"
    assistant_message = ChatMessage(session_id=chat_session.id, role="assistant", content=reply)
    db.add(assistant_message)

    await db.commit()
    return {"reply": reply}


@router.get("/sessions/me/messages")
async def get_session_messages(
    session_id: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
):
    if not session_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing session_id cookie")

    try:
        session_uuid = UUID(session_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session_id cookie") from exc

    chat_session = await db.get(ChatSession, session_uuid)
    if not chat_session:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session_id cookie")

    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_uuid)
        .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
    )
    messages = result.scalars().all()

    return [
        {
            "role": message.role,
            "content": message.content,
            "created_at": message.created_at.isoformat() if message.created_at else None,
        }
        for message in messages
    ]
