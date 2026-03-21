"""
Document management routes: upload, parse, chunk, embed, store.
All operations are scoped to a user_id for isolation.
"""

import uuid
from fastapi import APIRouter, UploadFile, File, Form, Header, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, text
from pydantic import BaseModel

from app.db.base import get_db
from app.db.models import Document
from app.rag.parser import parse_pdf, parse_text
from app.rag.chunker import chunk_pages, chunk_text
from app.rag.embeddings import embed_texts
from app.api.dependencies.auth import verify_token, User

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])


# ═══ Response Models ═══

class DocumentResponse(BaseModel):
    id: str
    title: str
    source_type: str
    chunk_count: int
    created_at: str


class UploadResponse(BaseModel):
    message: str
    document_id: str
    chunks_created: int
    title: str


# ═══ Routes ═══

@router.post("/upload", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    """Upload a PDF/TXT file, parse, chunk, embed, and store."""

    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")

    # Validate file type
    allowed_types = [".pdf", ".txt"]
    file_ext = "." + file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if file_ext not in allowed_types:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {file_ext}. Allowed: {allowed_types}")

    # Read file
    file_bytes = await file.read()

    # Parse based on type
    if file_ext == ".pdf":
        pages = parse_pdf(file_bytes, file.filename)
    else:
        text_content = file_bytes.decode("utf-8", errors="ignore")
        pages = parse_text(text_content, title=file.filename)

    if not pages:
        raise HTTPException(status_code=400, detail="No text content found in the file")

    # Chunk with section-aware strategy
    chunks = chunk_pages(pages, chunk_size=2000, chunk_overlap=200)

    if not chunks:
        raise HTTPException(status_code=400, detail="No chunks generated from file")

    print(f"📄 {file.filename}: {len(chunks)} chunks (user: {user.id})")
    for i, c in enumerate(chunks[:3]):
        print(f"   Chunk {i}: {len(c['text'])} chars — {c['text'][:80]}...")

    # Embed
    chunk_texts = [c["text"] for c in chunks]
    embeddings = await embed_texts(chunk_texts)

    # Store in DB
    parent_id = uuid.uuid4()
    title = file.filename

    for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
        doc = Document(
            user_id=user.id,
            title=title,
            content=chunk["text"],
            source_type="pdf" if file_ext == ".pdf" else "text",
            chunk_index=i,
            parent_doc_id=parent_id,
            embedding=embedding,
            metadata_=chunk.get("metadata", {}),
        )
        db.add(doc)

    await db.flush()

    return UploadResponse(
        message=f"Successfully processed {file.filename}",
        document_id=str(parent_id),
        chunks_created=len(chunks),
        title=title,
    )


@router.post("/text", response_model=UploadResponse)
async def add_text(
    text: str = Form(...),
    title: str = Form("Pasted Text"),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    """Add raw text content, chunk, embed, and store."""

    if not text.strip():
        raise HTTPException(status_code=400, detail="Text content is empty")

    # Parse text
    pages = parse_text(text, title=title)

    # Chunk with section-aware strategy
    chunks = chunk_pages(pages, chunk_size=2000, chunk_overlap=200)

    if not chunks:
        raise HTTPException(status_code=400, detail="No chunks generated from text")

    print(f"📝 Text '{title}': {len(chunks)} chunks (user: {user.id})")

    # Embed
    chunk_texts = [c["text"] for c in chunks]
    embeddings = await embed_texts(chunk_texts)

    # Store
    parent_id = uuid.uuid4()

    for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
        doc = Document(
            user_id=user.id,
            title=title,
            content=chunk["text"],
            source_type="text",
            chunk_index=i,
            parent_doc_id=parent_id,
            embedding=embedding,
            metadata_=chunk.get("metadata", {}),
        )
        db.add(doc)

    await db.flush()

    return UploadResponse(
        message=f"Successfully saved text: {title}",
        document_id=str(parent_id),
        chunks_created=len(chunks),
        title=title,
    )


@router.get("/", response_model=list[DocumentResponse])
async def list_documents(
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    """List all uploaded documents for this user."""

    result = await db.execute(
        text("""
            SELECT 
                parent_doc_id::text AS id,
                title,
                source_type,
                COUNT(*) AS chunk_count,
                MIN(created_at)::text AS created_at
            FROM documents
            WHERE parent_doc_id IS NOT NULL
              AND user_id = :user_id
            GROUP BY parent_doc_id, title, source_type
            ORDER BY MIN(created_at) DESC
        """),
        {"user_id": user.id},
    )

    rows = result.mappings().all()
    return [DocumentResponse(**dict(row)) for row in rows]


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    """Delete a document and all its chunks (scoped to user)."""

    try:
        doc_uuid = uuid.UUID(document_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid document ID")

    result = await db.execute(
        delete(Document).where(
            Document.parent_doc_id == doc_uuid,
            Document.user_id == user.id,
        )
    )

    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Document not found")

    return {"message": f"Deleted {result.rowcount} chunks", "document_id": document_id}
