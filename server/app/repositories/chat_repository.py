from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from server.app.models import ChatMessage, ChatSession
from server.app.repositories.base_repository import BaseRepository


class ChatRepository(BaseRepository[ChatSession]):
    def __init__(self):
        super().__init__(ChatSession)

    async def create_session(self, db: AsyncSession) -> ChatSession:
        session = ChatSession()
        db.add(session)
        await db.commit()
        await db.refresh(session)
        return session

    async def get_session_by_id(self, db: AsyncSession, session_id: UUID) -> ChatSession | None:
        return await db.get(ChatSession, session_id)

    async def create_message(
        self, db: AsyncSession, session_id: UUID, role: str, content: str
    ) -> ChatMessage:
        message = ChatMessage(session_id=session_id, role=role, content=content)
        db.add(message)
        return message

    async def commit(self, db: AsyncSession) -> None:
        await db.commit()

    async def get_messages_for_session(
        self, db: AsyncSession, session_id: UUID
    ) -> list[ChatMessage]:
        result = await db.execute(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
        )
        return result.scalars().all()
