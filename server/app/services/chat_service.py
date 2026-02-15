from uuid import UUID
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from server.app.models import ChatSession
from server.app.repositories.chat_repository import ChatRepository
from server.app.schemas import User
from server.app.services.base_service import BaseService
from server.app.services.rag_service import RAGService


class ChatService(BaseService[ChatSession]):
    def __init__(self):
        super().__init__(ChatRepository())
        self.rag_service = RAGService()

    async def create_session(self, db: AsyncSession, current_user: User) -> ChatSession:
        return await self.repository.create_session(db, current_user.id)

    async def get_valid_session(
        self, db: AsyncSession, session_id: str | None, current_user: User
    ) -> ChatSession:
        if not session_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing session_id cookie",
            )

        session_uuid = self._parse_session_uuid(
            session_id, status.HTTP_401_UNAUTHORIZED, "Invalid session_id cookie"
        )

        chat_session = await self.repository.get_session_by_id_for_customer(
            db, session_uuid, current_user.id
        )
        if not chat_session:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid session_id cookie",
            )
        return chat_session

    async def save_user_and_assistant_messages(
        self, db: AsyncSession, session_id: UUID, user_message: str
    ) -> tuple[str, list[dict]]:
        await self.repository.create_message(
            db, session_id=session_id, role="user", content=user_message
        )
        reply, sources = self._generate_grounded_reply(user_message)
        await self.repository.create_message(
            db, session_id=session_id, role="assistant", content=reply
        )
        await self.repository.commit(db)
        return reply, sources

    async def get_session_messages(
        self, db: AsyncSession, session_id: UUID
    ) -> list[dict]:
        messages = await self.repository.get_messages_for_session(db, session_id)
        return [
            {
                "role": message.role,
                "content": message.content,
                "created_at": (
                    message.created_at.isoformat() if message.created_at else None
                ),
            }
            for message in messages
        ]

    async def get_user_sessions(
        self, db: AsyncSession, current_user: User
    ) -> list[dict]:
        return await self.repository.get_sessions_for_customer(db, current_user.id)

    async def get_user_session_by_id(
        self, db: AsyncSession, current_user: User, session_id: str
    ) -> ChatSession:
        session_uuid = self._parse_session_uuid(
            session_id, status.HTTP_404_NOT_FOUND, "Session not found"
        )
        chat_session = await self.repository.get_session_by_id_for_customer(
            db, session_uuid, current_user.id
        )
        if not chat_session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Session not found",
            )
        return chat_session

    async def delete_user_session(
        self, db: AsyncSession, current_user: User, session_id: str
    ) -> None:
        session_uuid = self._parse_session_uuid(
            session_id, status.HTTP_404_NOT_FOUND, "Session not found"
        )
        deleted = await self.repository.delete_session_for_customer(
            db, session_uuid, current_user.id
        )
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Session not found",
            )

    @staticmethod
    def _parse_session_uuid(
        session_id: str, error_code: int, error_detail: str
    ) -> UUID:
        try:
            return UUID(session_id)
        except ValueError as exc:
            raise HTTPException(status_code=error_code, detail=error_detail) from exc

    def _generate_grounded_reply(self, user_message: str) -> tuple[str, list[dict]]:
        if not self.rag_service.configured():
            return (
                "I can’t find that in the help centre articles I have. If you tell me what you’re trying to do, I can suggest where to look.",
                [],
            )

        try:
            query_embedding = self.rag_service.embed_query(user_message)
            matches = self.rag_service.query_index(query_embedding, top_k=5)
            context, sources = self.rag_service.build_context_and_sources(matches)
            if not context:
                return (
                    "I can’t find that in the help centre articles I have. If you tell me what you’re trying to do, I can suggest where to look.",
                    [],
                )

            reply = self.rag_service.generate_reply(user_message, context)
            if not reply:
                return (
                    "I can’t find that in the help centre articles I have. If you tell me what you’re trying to do, I can suggest where to look.",
                    sources,
                )
            return reply, sources
        except Exception:
            return (
                "I can’t find that in the help centre articles I have. If you tell me what you’re trying to do, I can suggest where to look.",
                [],
            )
