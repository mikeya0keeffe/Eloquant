from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from server.app.models import ChatMessage, ChatSession
from server.app.repositories.base_repository import BaseRepository


class ChatRepository(BaseRepository[ChatSession]):
    def __init__(self):
        super().__init__(ChatSession)

    async def create_session(self, db: AsyncSession, customer_id: UUID) -> ChatSession:
        session = ChatSession(customer_id=customer_id)
        db.add(session)
        await db.commit()
        await db.refresh(session)
        return session

    async def get_session_by_id_for_customer(
        self, db: AsyncSession, session_id: UUID, customer_id: UUID
    ) -> ChatSession | None:
        result = await db.execute(
            select(ChatSession).where(
                ChatSession.id == session_id, ChatSession.customer_id == customer_id
            )
        )
        return result.scalar_one_or_none()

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

    async def get_sessions_for_customer(self, db: AsyncSession, customer_id: UUID) -> list[dict]:
        first_user_message_subquery = (
            select(ChatMessage.content)
            .where(
                ChatMessage.session_id == ChatSession.id,
                ChatMessage.role == "user",
            )
            .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
            .limit(1)
            .scalar_subquery()
        )

        result = await db.execute(
            select(
                ChatSession.id,
                ChatSession.created_at,
                first_user_message_subquery.label("first_message"),
            )
            .where(ChatSession.customer_id == customer_id)
            .order_by(ChatSession.created_at.desc(), ChatSession.id.desc())
        )

        return [
            {
                "session_id": str(row.id),
                "created_at": row.created_at.isoformat() if row.created_at else None,
                "first_message": row.first_message,
            }
            for row in result.all()
        ]

    async def delete_session_for_customer(
        self, db: AsyncSession, session_id: UUID, customer_id: UUID
    ) -> bool:
        chat_session = await self.get_session_by_id_for_customer(db, session_id, customer_id)
        if not chat_session:
            return False

        await db.delete(chat_session)
        await db.commit()
        return True
