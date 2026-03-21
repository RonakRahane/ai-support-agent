"""
Chat endpoint — orchestrates the full advanced RAG pipeline:
1. Multi-query expansion
2. Hybrid search (dense + sparse + RRF)
3. Cohere rerank
4. Quote-grounded answer generation
5. Faithfulness verification
"""

import traceback
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.base import get_db
from app.db.models import Conversation, Message
from app.rag.retriever import hybrid_search
from app.core.confidence import calculate_confidence
from app.core.answer import generate_answer
from app.api.dependencies.auth import verify_token, User

router = APIRouter(prefix="/api/v1", tags=["chat"])


class ChatRequest(BaseModel):
    message: str
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    message: str
    conversation_id: str
    confidence_score: float
    confidence_action: str
    confidence_factors: dict
    confidence_reasoning: str
    citations: list[dict]
    follow_up_question: str | None = None
    faithfulness_verdict: str | None = None


@router.post("/chat/", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    """Advanced RAG chat with multi-query, reranking, and faithfulness verification."""

    try:
        # ── Get or create conversation ──
        conversation = None
        conversation_history = []

        if request.conversation_id:
            try:
                conv_uuid = uuid.UUID(request.conversation_id)
                result = await db.execute(
                    select(Conversation).where(
                        Conversation.id == conv_uuid,
                        Conversation.user_id == user.id,
                    )
                )
                conversation = result.scalar_one_or_none()
            except (ValueError, Exception):
                pass

        if conversation:
            # Load history
            msg_result = await db.execute(
                select(Message)
                .where(Message.conversation_id == conversation.id)
                .order_by(Message.created_at)
            )
            messages = msg_result.scalars().all()
            conversation_history = [
                {"role": msg.role, "content": msg.content} for msg in messages
            ]
            conversation.last_activity = datetime.utcnow()
        else:
            conversation = Conversation(user_id=user.id)
            db.add(conversation)
            await db.flush()

        # ── Save user message ──
        user_msg = Message(
            conversation_id=conversation.id,
            role="user",
            content=request.message,
        )
        db.add(user_msg)
        await db.flush()

        # ── Layer 1-4: Retrieval pipeline (multi-query + hybrid + rerank) ──
        print(f"\n{'='*60}")
        print(f"💬 Query: {request.message}")
        print(f"👤 User: {user.id}")

        import time
        t_total_start = time.time()

        retrieved_docs = await hybrid_search(
            db=db,
            query=request.message,
            top_k=5,
            user_id=user.id,
        )

        t_retrieval = time.time() - t_total_start
        print(f"📚 Retrieved {len(retrieved_docs)} documents in {t_retrieval:.2f}s")
        for i, doc in enumerate(retrieved_docs):
            score = doc.get("rerank_score", doc.get("similarity", 0))
            print(f"   [{i+1}] {doc.get('title', '?')} (score: {score:.3f}): {doc['content'][:80]}...")

        # ── Confidence scoring ──
        confidence = calculate_confidence(
            query=request.message,
            retrieved_docs=retrieved_docs,
        )

        print(f"🎯 Confidence: {confidence['score']:.2f} → {confidence['action']}")

        # ── Layer 5-6: Answer generation (includes inline faithfulness) ──
        t_answer_start = time.time()
        answer = await generate_answer(
            query=request.message,
            retrieved_docs=retrieved_docs,
            confidence=confidence,
            conversation_history=conversation_history,
        )
        t_answer = time.time() - t_answer_start

        t_total = time.time() - t_total_start
        print(f"✅ Answer ({len(answer.answer)} chars) in {t_answer:.2f}s, Faithfulness: {answer.faithfulness_verdict}")
        print(f"⏱️  TOTAL pipeline time: {t_total:.2f}s")
        print(f"{'='*60}\n")

        # ── Save assistant message ──
        assistant_msg = Message(
            conversation_id=conversation.id,
            role="assistant",
            content=answer.answer,
            sources=[c.model_dump() for c in answer.citations],
            confidence_score=confidence["score"],
            faithfulness_verdict=answer.faithfulness_verdict,
        )
        db.add(assistant_msg)
        await db.flush()

        return ChatResponse(
            message=answer.answer,
            conversation_id=str(conversation.id),
            confidence_score=confidence["score"],
            confidence_action=confidence["action"],
            confidence_factors=confidence["factors"],
            confidence_reasoning=confidence["reasoning"],
            citations=[c.model_dump() for c in answer.citations],
            follow_up_question=answer.follow_up_question,
            faithfulness_verdict=answer.faithfulness_verdict,
        )

    except Exception as e:
        tb = traceback.format_exc()
        print(f"❌ Chat error: {e}\n{tb}")
        return ChatResponse(
            message=f"I encountered an error processing your request. Please try again.",
            conversation_id=request.conversation_id or "",
            confidence_score=0.0,
            confidence_action="error",
            confidence_factors={},
            confidence_reasoning=f"Error: {str(e)}",
            citations=[],
            follow_up_question=None,
            faithfulness_verdict="ERROR",
        )
