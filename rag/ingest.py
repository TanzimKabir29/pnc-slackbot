"""
Ingests a handbook document (PDF, TXT, or MD) and saves a RAG index.

Usage:
    python -m rag.ingest --file path/to/handbook.pdf
    python -m rag.ingest --file path/to/handbook.md --chunk-size 600 --overlap 80
"""

import argparse
import json
import os

import dotenv
from google import genai

dotenv.load_dotenv()

_EMBED_MODEL = "gemini-embedding-001"
_DEFAULT_INDEX = "rag/index.json"
_DEFAULT_CHUNK_SIZE = 500
_DEFAULT_OVERLAP = 50


def _load_document(file_path: str) -> str:
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(file_path)
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    elif ext in (".txt", ".md"):
        with open(file_path, encoding="utf-8") as f:
            return f.read()
    else:
        raise ValueError(f"Unsupported file type: {ext}. Use PDF, TXT, or MD.")


def _chunk_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        end = start + chunk_size
        chunk = " ".join(words[start:end])
        if chunk.strip():
            chunks.append(chunk)
        start += chunk_size - overlap
    return chunks


def _embed_chunks(chunks: list[str], api_key: str) -> list[list[float]]:
    client = genai.Client(api_key=api_key)
    embeddings = []
    batch_size = 100  # API limit
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i : i + batch_size]
        result = client.models.embed_content(
            model=_EMBED_MODEL,
            contents=batch,
        )
        embeddings.extend([e.values for e in result.embeddings])
        print(f"  Embedded {min(i + batch_size, len(chunks))}/{len(chunks)} chunks...")
    return embeddings


def ingest(file_path: str, output_path: str, chunk_size: int, overlap: int) -> None:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise EnvironmentError("GEMINI_API_KEY is not set in environment.")

    print(f"Loading document: {file_path}")
    text = _load_document(file_path)
    print(f"Document loaded ({len(text.split())} words).")

    chunks = _chunk_text(text, chunk_size, overlap)
    print(f"Split into {len(chunks)} chunks.")

    print("Generating embeddings...")
    embeddings = _embed_chunks(chunks, api_key)

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump({"chunks": chunks, "embeddings": embeddings}, f)

    print(f"Index saved to {output_path} ({len(chunks)} chunks).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest handbook into RAG index.")
    parser.add_argument("--file", required=True, help="Path to the handbook (PDF/TXT/MD)")
    parser.add_argument("--output", default=_DEFAULT_INDEX, help="Output index path")
    parser.add_argument("--chunk-size", type=int, default=_DEFAULT_CHUNK_SIZE)
    parser.add_argument("--overlap", type=int, default=_DEFAULT_OVERLAP)
    args = parser.parse_args()

    ingest(args.file, args.output, args.chunk_size, args.overlap)
