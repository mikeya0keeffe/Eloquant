from typing import Optional
from fastapi import APIRouter, Cookie, Depends, Response
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from server.app.connect import get_db
from server.app.dependencies import get_current_active_user
from server.app.schemas import User
from server.app.services.chat_service import ChatService

router = APIRouter()
chat_service = ChatService()


class ChatRequest(BaseModel):
    message: str


class SessionSummary(BaseModel):
    session_id: str
    created_at: str | None
    first_message: str | None


class SelectSessionRequest(BaseModel):
    session_id: str


@router.post("/sessions")
async def create_session(
    response: Response,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    chat_session = await chat_service.create_session(db, current_user)

    response.set_cookie("session_id", str(chat_session.id), httponly=True)
    return {"session_id": str(chat_session.id)}


@router.post("/chat")
async def chat(
    payload: ChatRequest,
    session_id: Optional[str] = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    chat_session = await chat_service.get_valid_session(db, session_id, current_user)
    reply, sources, fallback_type = await chat_service.save_user_and_assistant_messages(
        db, session_id=chat_session.id, user_message=payload.message
    )
    response = {"reply": reply, "sources": sources}
    if fallback_type:
        response["fallback_type"] = fallback_type
    return response


@router.get("/sessions/me/messages")
async def get_session_messages(
    session_id: Optional[str] = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    chat_session = await chat_service.get_valid_session(db, session_id, current_user)
    return await chat_service.get_session_messages(db, session_id=chat_session.id)


@router.get("/sessions/me", response_model=list[SessionSummary])
async def get_user_sessions(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await chat_service.get_user_sessions(db, current_user)


@router.post("/sessions/me/select")
async def select_user_session(
    payload: SelectSessionRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    chat_session = await chat_service.get_user_session_by_id(
        db, current_user, payload.session_id
    )
    response.set_cookie("session_id", str(chat_session.id), httponly=True)
    return {"session_id": str(chat_session.id)}


@router.delete("/sessions/{session_id}")
async def delete_user_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await chat_service.delete_user_session(db, current_user, session_id)
    return {"deleted": True}
