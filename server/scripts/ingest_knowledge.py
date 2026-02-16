#!/usr/bin/env python
import argparse
import hashlib
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pinecone import Pinecone
from server.scripts.chunking import parse_markdown_chunks
from server.app.embeddings import embed_text

MAX_METADATA_TEXT = 3000


def deterministic_id(source_file: str, chunk_index: int, chunk_text: str) -> str:
    payload = f"{source_file}:{chunk_index}:{chunk_text}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--path",
        default="docs/knowledge_base.md",
        help="Path to markdown knowledge source",
    )
    args = parser.parse_args()

    source_path = Path(args.path)
    if not source_path.exists():
        raise FileNotFoundError(f"Knowledge source not found: {source_path}")

    pinecone_api_key = os.getenv("PINECONE_API_KEY")
    pinecone_host = os.getenv("PINECONE_HOST")
    pinecone_index = os.getenv("PINECONE_INDEX")

    if not pinecone_api_key:
        raise RuntimeError("PINECONE_API_KEY is required")
    if not pinecone_host and not pinecone_index:
        raise RuntimeError("Either PINECONE_HOST or PINECONE_INDEX is required")

    chunks = parse_markdown_chunks(source_path)
    if not chunks:
        raise RuntimeError("No chunks parsed from source")

    first_embedding = embed_text(chunks[0]["text"])

    pc = Pinecone(api_key=pinecone_api_key)
    if pinecone_host:
        index = pc.Index(host=pinecone_host)
    else:
        index = pc.Index(pinecone_index)

    vectors = []
    for idx, chunk in enumerate(chunks):
        text = chunk["text"]
        embedding = first_embedding if idx == 0 else embed_text(text)

        vector_id = deterministic_id(str(source_path), idx, text)
        metadata = {
            "source_file": str(source_path),
            "section_title": chunk.get("section_title", "General"),
            "chunk_index": idx,
            "part_index": int(chunk.get("part_index", 0)),
        }

        if len(text) <= MAX_METADATA_TEXT:
            metadata["text"] = text
        else:
            metadata["text_preview"] = text[:MAX_METADATA_TEXT]

        vectors.append({"id": vector_id, "values": embedding, "metadata": metadata})

    batch_size = 100
    for start in range(0, len(vectors), batch_size):
        index.upsert(vectors=vectors[start : start + batch_size])

    target = pinecone_host or pinecone_index
    print(f"Ingested {len(vectors)} chunks into Pinecone target '{target}'.")


if __name__ == "__main__":
    main()
