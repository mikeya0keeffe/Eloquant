import logging
import time
from uuid import UUID
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from server.app.models import ChatSession
from server.app.repositories.chat_repository import ChatRepository
from server.app.schemas import User
from server.app.services.base_service import BaseService
from server.app.services.rag_service import RAGService

logger = logging.getLogger(__name__)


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
    ) -> tuple[str, list[dict], str | None]:
        await self.repository.create_message(
            db, session_id=session_id, role="user", content=user_message
        )
        reply, sources, fallback_type = self._generate_grounded_reply(
            user_message, session_id
        )
        await self.repository.create_message(
            db, session_id=session_id, role="assistant", content=reply
        )
        await self.repository.commit(db)
        return reply, sources, fallback_type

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

    def _generate_grounded_reply(
        self, user_message: str, session_id: UUID
    ) -> tuple[str, list[dict], str | None]:

        if not self.rag_service.configured():
            logger.info(
                "chat_rag session_id=%s query=%r fallback=%s reason=%s embedding_ms=%d pinecone_ms=%d llm_ms=%d",
                session_id,
                user_message,
                True,
                "rag_not_configured",
                0,
                0,
                0,
            )
            return self.build_fallback_reply(user_message, [])

        try:
            embedding_start = time.perf_counter()
            query_embedding = self.rag_service.embed_query(user_message)
            embedding_ms = int((time.perf_counter() - embedding_start) * 1000)

            pinecone_start = time.perf_counter()
            matches = self.rag_service.query_index(query_embedding, top_k=5)
            pinecone_ms = int((time.perf_counter() - pinecone_start) * 1000)

            context, sources = self.rag_service.build_context_and_sources(matches)
            if not context:
                fallback_reply, fallback_sources, fallback_type = (
                    self.build_fallback_reply(user_message, matches)
                )
                logger.info(
                    "chat_rag session_id=%s query=%r fallback=%s reason=%s matches=%s embedding_ms=%d pinecone_ms=%d llm_ms=%d",
                    session_id,
                    user_message,
                    True,
                    "no_matches_after_filtering",
                    [
                        {
                            "section_title": s.get("section_title"),
                            "score": s.get("score"),
                        }
                        for s in fallback_sources
                    ],
                    embedding_ms,
                    pinecone_ms,
                    0,
                )
                return fallback_reply, fallback_sources, fallback_type

            llm_start = time.perf_counter()
            reply = self.rag_service.generate_reply(user_message, context)
            llm_ms = int((time.perf_counter() - llm_start) * 1000)
            used_matches = [
                {
                    "section_title": source.get("section_title"),
                    "score": source.get("score"),
                }
                for source in sources
            ]
            logger.info(
                "chat_rag session_id=%s query=%r fallback=%s matches=%s embedding_ms=%d pinecone_ms=%d llm_ms=%d",
                session_id,
                user_message,
                False,
                used_matches,
                embedding_ms,
                pinecone_ms,
                llm_ms,
            )
            if not reply:
                logger.info(
                    "chat_rag session_id=%s query=%r fallback=%s reason=%s matches=%s embedding_ms=%d pinecone_ms=%d llm_ms=%d",
                    session_id,
                    user_message,
                    True,
                    "empty_llm_reply",
                    used_matches,
                    embedding_ms,
                    pinecone_ms,
                    llm_ms,
                )
                return (
                    "I couldn’t find that explicitly in the help articles I have.",
                    sources,
                    None,
                )
            return reply, sources, None
        except Exception as exc:
            logger.warning(
                "chat_rag session_id=%s query=%r fallback=%s reason=%s",
                session_id,
                user_message,
                True,
                f"exception:{exc}",
            )
            return self.build_fallback_reply(user_message, [])

    def build_fallback_reply(
        self, user_message: str, matches: list[dict]
    ) -> tuple[str, list[dict], str]:
        related = sorted(
            matches, key=lambda m: float(m.get("score", 0.0)), reverse=True
        )[:3]
        sources = [
            {
                "source_file": str((m.get("metadata") or {}).get("source_file") or "unknown"),
                "section_title": str(
                    (m.get("metadata") or {}).get("section_title") or "General"
                ),
                "score": float(m.get("score", 0.0)),
            }
            for m in related
        ]
        clarification = self._build_clarifying_question(user_message)

        if not sources:
            reply = (
                "I couldn’t find that explicitly in the help articles I have. "
                f"{clarification}"
            )
            return reply, [], "no_strong_match"

        related_titles = ", ".join(f"“{s['section_title']}”" for s in sources)
        reply = (
            "I couldn’t find that explicitly in the help articles I have. "
            f"The closest related sections are {related_titles}. "
            f"{clarification}"
        )
        return reply, sources, "no_strong_match"

    @staticmethod
    def _build_clarifying_question(user_message: str) -> str:
        text = user_message.lower()
        if any(word in text for word in ["login", "password", "locked", "lockout"]):
            return "Is this about resetting your password or about account lockout after failed attempts?"
        if any(word in text for word in ["2fa", "authenticator", "totp"]):
            return "Is this about enabling 2FA or about issues with your authenticator app?"
        if any(word in text for word in ["billing", "refund", "subscription", "plan"]):
            return "Is this about subscription plans, billing cycle, or refund eligibility?"
        if any(word in text for word in ["api", "token", "rate limit", "429"]):
            return "Is this about API authentication tokens or API rate limit errors?"
        if any(word in text for word in ["export", "webhook", "dataset"]):
            return "Is this about data exports or webhook delivery behavior?"
        return "Which feature are you using (billing, login, API, exports, webhooks)?"
