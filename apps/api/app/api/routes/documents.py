from typing import Literal

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    Query,
    UploadFile,
)
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, verify_token
from app.core.knowledge import ingestion_service as ingestion
from app.core.knowledge import source_management
from app.core.security.rate_limit_http import limit_by_user
from app.db.base import get_db


router = APIRouter(prefix="/api/v1/documents", tags=["documents"])


class DocumentResponse(BaseModel):
    id: str
    title: str
    source_type: str
    chunk_count: int
    size_bytes: int = 0
    created_at: str
    status: str = "READY"
    failure_reason: str | None = None
    page_count: int | None = None
    can_retry: bool = False
    unreadable_page_count: int = 0
    # response_model drops undeclared fields, so every field the service returns must be listed here.
    stalled: bool = False
    system: bool = False
    original_uri: str | None = None
    crawl_scope: str = "page"
    crawl: dict | None = None


class IngestionAccepted(BaseModel):
    source_id: str
    status: str
    title: str
    message: str


class PageReport(BaseModel):
    total_pages: int
    read_pages: list[int]
    ocr_pages: list[int]
    blank_pages: list[int]
    unreadable_pages: list[int]
    pages_with_tables: list[int]
    table_count: int
    counts: dict[str, int]
    labels: dict[str, str]
    summary: str | None = None


class SourceDetailResponse(BaseModel):
    source_id: str
    status: str
    chunk_count: int
    size_bytes: int = 0
    page_count: int | None = None
    failure_reason: str | None = None
    title: str
    source_type: str
    created_at: str
    indexed_at: str | None = None
    embedded_chunks: int = 0
    can_retry: bool = False
    stalled: bool = False
    worker_alive: bool | None = None
    pages: PageReport | None = None
    crawl_scope: str = "page"
    crawl: dict | None = None


class URLRequestWithAgent(BaseModel):
    url: str
    agent_id: str | None = None
    crawl_scope: Literal["page", "site"] = "page"
    max_pages: int | None = Field(default=None, ge=1, le=5000)
    max_depth: int | None = Field(default=None, ge=1, le=10)


@router.post("/upload", response_model=IngestionAccepted, status_code=202,
             dependencies=[Depends(limit_by_user("upload"))])
async def upload_document(
    background: BackgroundTasks,
    file: UploadFile = File(...),
    agent_id: str | None = Form(None),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    return await ingestion.accept_upload(
        db, background, file=file, agent_id=agent_id, user_id=user.id,
    )


@router.post("/text", response_model=IngestionAccepted, status_code=202,
             dependencies=[Depends(limit_by_user("upload"))])
async def add_text(
    background: BackgroundTasks,
    text: str = Form(...),
    title: str = Form("Pasted Text"),
    agent_id: str | None = Form(None),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    return await ingestion.accept_text(
        db, background, text=text, title=title, agent_id=agent_id, user_id=user.id,
    )


@router.post("/url", response_model=IngestionAccepted, status_code=202,
             dependencies=[Depends(limit_by_user("upload"))])
async def add_url(
    body: URLRequestWithAgent,
    background: BackgroundTasks,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    return await ingestion.accept_url(
        db, background, url=body.url, agent_id=body.agent_id, user_id=user.id,
        crawl_scope=body.crawl_scope, max_pages=body.max_pages, max_depth=body.max_depth,
    )


@router.post("/{document_id}/reindex", response_model=IngestionAccepted,
             status_code=202,
             dependencies=[Depends(limit_by_user("upload"))])
async def reindex_document(
    document_id: str,
    background: BackgroundTasks,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    return await source_management.retry_source(
        db, background, document_id=document_id, user_id=user.id,
    )


@router.get("/{document_id}/status", response_model=SourceDetailResponse)
async def get_source_status(
    document_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    return await source_management.source_detail(
        db, document_id=document_id, user_id=user.id,
    )


@router.get("", response_model=list[DocumentResponse])
@router.get("/", response_model=list[DocumentResponse])
async def list_documents(
    agent_id: str | None = Query(default=None),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    return await source_management.list_source_summaries(
        db, user_id=user.id, agent_id=agent_id,
    )


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    return await source_management.delete_source(
        db, document_id=document_id, user_id=user.id,
    )
