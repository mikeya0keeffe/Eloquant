from uuid import UUID
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from server.app.models import ChatSession
from server.app.repositories.chat_repository import ChatRepository
from server.app.services.base_service import BaseService


class ChatService(BaseService[ChatSession]):
    def __init__(self):
        super().__init__(ChatRepository())

    async def create_session(self, db: AsyncSession) -> ChatSession:
        return await self.repository.create_session(db)

    async def get_valid_session(self, db: AsyncSession, session_id: str | None) -> ChatSession:
        if not session_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing session_id cookie",
            )

        try:
            session_uuid = UUID(session_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid session_id cookie",
            ) from exc

        chat_session = await self.repository.get_session_by_id(db, session_uuid)
        if not chat_session:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid session_id cookie",
            )
        return chat_session

    async def save_user_and_assistant_messages(
        self, db: AsyncSession, session_id: UUID, user_message: str
    ) -> str:
        await self.repository.create_message(
            db, session_id=session_id, role="user", content=user_message
        )

        reply = f"OK: {user_message}"
        await self.repository.create_message(
            db, session_id=session_id, role="assistant", content=reply
        )
        await self.repository.commit(db)
        return reply

    async def get_session_messages(self, db: AsyncSession, session_id: UUID) -> list[dict]:
        messages = await self.repository.get_messages_for_session(db, session_id)
        return [
            {
                "role": message.role,
                "content": message.content,
                "created_at": message.created_at.isoformat() if message.created_at else None,
            }
            for message in messages
        ]
