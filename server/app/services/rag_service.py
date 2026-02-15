import os
from typing import Any

from openai import OpenAI
from pinecone import Pinecone
from server.app.embeddings import embed_text


class RAGService:
    def __init__(self):
        self.openai_api_key = os.getenv("OPENAI_API_KEY") or None
        self.pinecone_api_key = os.getenv("PINECONE_API_KEY") or None
        self.pinecone_host = os.getenv("PINECONE_HOST") or None
        self.pinecone_index_name = os.getenv("PINECONE_INDEX") or None
        self.embedding_model = (
            os.getenv("OPENAI_EMBEDDING_MODEL") or "text-embedding-3-small"
        )
        self.chat_model = os.getenv("OPENAI_CHAT_MODEL") or "gpt-4o-mini"
        self.min_score = self._parse_min_score(os.getenv("RAG_MIN_SCORE"))

        self.openai_client = OpenAI(api_key=self.openai_api_key) if self.openai_api_key else None

        self.pinecone_index = None
        if self.pinecone_api_key and (self.pinecone_host or self.pinecone_index_name):
            pinecone = Pinecone(api_key=self.pinecone_api_key)
            if self.pinecone_host:
                self.pinecone_index = pinecone.Index(host=self.pinecone_host)
            else:
                self.pinecone_index = pinecone.Index(self.pinecone_index_name)

    @staticmethod
    def _parse_min_score(raw_value: str | None) -> float:
        if not raw_value:
            return 0.6
        try:
            return float(raw_value)
        except ValueError:
            return 0.6

    def configured(self) -> bool:
        return self.openai_client is not None and self.pinecone_index is not None

    def embed_query(self, text: str) -> list[float]:
        return embed_text(text)

    def query_index(self, query_embedding: list[float], top_k: int = 5) -> list[dict[str, Any]]:
        if not self.pinecone_index:
            raise RuntimeError("Pinecone index is not configured")

        query_response = self.pinecone_index.query(
            vector=query_embedding,
            top_k=top_k,
            include_metadata=True,
        )

        raw_matches = getattr(query_response, "matches", None)
        if raw_matches is None and isinstance(query_response, dict):
            raw_matches = query_response.get("matches")
        raw_matches = raw_matches or []

        normalized = []
        for match in raw_matches:
            score = getattr(match, "score", None)
            metadata = getattr(match, "metadata", None)
            if isinstance(match, dict):
                score = match.get("score", score)
                metadata = match.get("metadata", metadata)

            normalized.append(
                {
                    "score": float(score or 0.0),
                    "metadata": dict(metadata or {}),
                }
            )
        return normalized

    def build_context_and_sources(self, matches: list[dict[str, Any]]) -> tuple[str | None, list[dict[str, Any]]]:
        kept_matches = [m for m in matches if float(m.get("score", 0.0)) >= self.min_score]
        kept_matches.sort(key=lambda m: float(m.get("score", 0.0)), reverse=True)
        kept_matches = kept_matches[:3]
        if not kept_matches:
            return None, []

        context_parts: list[str] = []
        sources: list[dict[str, Any]] = []

        for match in kept_matches:
            metadata = match.get("metadata") or {}
            source_file = str(metadata.get("source_file") or "unknown")
            section_title = str(metadata.get("section_title") or "General")
            text = metadata.get("text") or metadata.get("text_preview") or ""
            score = float(match.get("score", 0.0))

            context_parts.append(
                f"Source: {source_file}\\nSection: {section_title}\\nContent:\\n{text}"
            )
            sources.append(
                {
                    "source_file": source_file,
                    "section_title": section_title,
                    "score": score,
                }
            )

        return "\\n\\n---\\n\\n".join(context_parts), sources

    def generate_reply(self, question: str, context: str) -> str:
        if not self.openai_client:
            raise RuntimeError("OpenAI client is not configured")

        system_prompt = (
            "You are a support chatbot. "
            "Answer ONLY using the provided context. "
            "If the answer is not in the context, say you don't know."
        )

        response = self.openai_client.chat.completions.create(
            model=self.chat_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": f"Context:\n{context}\n\nQuestion: {question}",
                },
            ],
            temperature=0,
        )

        return (response.choices[0].message.content or "").strip()
