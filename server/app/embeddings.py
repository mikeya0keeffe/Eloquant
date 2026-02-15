import os
from openai import OpenAI

EXPECTED_CHALLENGE_DIMENSION = 1536
_OPENAI_CLIENT = None


def _get_openai_client():
    global _OPENAI_CLIENT
    if _OPENAI_CLIENT is not None:
        return _OPENAI_CLIENT

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "OPENAI_API_KEY is required for embeddings. "
            "Challenge Pinecone index requires 1536-dim OpenAI embeddings."
        )

    _OPENAI_CLIENT = OpenAI(api_key=api_key)
    return _OPENAI_CLIENT


def embed_text(text: str) -> list[float]:
    provider = (os.getenv("EMBEDDING_PROVIDER") or "openai").strip().lower()
    if provider != "openai":
        raise RuntimeError(
            "Challenge Pinecone index requires 1536-dim embeddings; use text-embedding-3-small."
        )

    model = os.getenv("OPENAI_EMBEDDING_MODEL") or "text-embedding-3-small"
    client = _get_openai_client()

    response = client.embeddings.create(model=model, input=text)
    embedding = list(response.data[0].embedding)

    if len(embedding) != EXPECTED_CHALLENGE_DIMENSION:
        raise RuntimeError(
            "Challenge Pinecone index requires 1536-dim embeddings; use text-embedding-3-small."
        )

    return embedding
