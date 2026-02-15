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


@router.post("/sessions")
async def create_session(
    response: Response,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
):
    chat_session = await chat_service.create_session(db)

    response.set_cookie("session_id", str(chat_session.id), httponly=True)
    return {"session_id": str(chat_session.id)}


@router.post("/chat")
async def chat(
    payload: ChatRequest,
    session_id: Optional[str] = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
):
    chat_session = await chat_service.get_valid_session(db, session_id)
    reply = await chat_service.save_user_and_assistant_messages(
        db, session_id=chat_session.id, user_message=payload.message
    )
    return {"reply": reply}


@router.get("/sessions/me/messages")
async def get_session_messages(
    session_id: Optional[str] = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
):
    chat_session = await chat_service.get_valid_session(db, session_id)
    return await chat_service.get_session_messages(db, session_id=chat_session.id)
