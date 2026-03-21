"""
Streaming chat endpoint — SSE (Server-Sent Events) for real-time token rendering.

Event types sent to the frontend:
  - status: pipeline progress ("Searching documents...", "Generating answer...")
  - token: individual LLM tokens as they're generated
  - metadata: confidence, citations, faithfulness (sent after stream completes)
  - done: signals the stream is finished
  - error: signals an error occurred
"""

import json
import time
import traceback
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.base import get_db
from app.db.models import Conversation, Message
from app.rag.retriever import hybrid_search
from app.core.confidence import calculate_confidence
from app.core.answer import SYSTEM_PROMPT, ANSWER_PROMPT, CLARIFY_PROMPT, _detect_multi_part
from app.core.faithfulness import lightweight_faithfulness_check
from app.llm.client import stream_chat_completion
from app.api.dependencies.auth import verify_token, User

router = APIRouter(prefix="/api/v1", tags=["chat-stream"])


class StreamChatRequest(BaseModel):
    message: str
    conversation_id: str | None = None


def sse_event(event: str, data: dict) -> str:
    """Format a Server-Sent Event."""
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.post("/chat/stream")
async def chat_stream(
    request: StreamChatRequest,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    """Streaming chat endpoint using Server-Sent Events."""

    async def generate():
        t_start = time.time()

        try:
            # ── Status: Starting ──
            yield sse_event("status", {"text": "Searching documents..."})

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

            # Save user message
            user_msg = Message(
                conversation_id=conversation.id,
                role="user",
                content=request.message,
            )
            db.add(user_msg)
            await db.flush()

            # ── Retrieval pipeline ──
            t_retrieval = time.time()
            retrieved_docs = await hybrid_search(
                db=db,
                query=request.message,
                top_k=5,
                user_id=user.id,
            )
            retrieval_time = time.time() - t_retrieval
            print(f"📚 Retrieved {len(retrieved_docs)} docs in {retrieval_time:.2f}s")

            # ── Confidence scoring ──
            yield sse_event("status", {"text": "Analyzing confidence..."})

            confidence = calculate_confidence(
                query=request.message,
                retrieved_docs=retrieved_docs,
            )
            print(f"🎯 Confidence: {confidence['score']:.2f} → {confidence['action']}")

            action = confidence.get("action", "answer")

            # ── Handle low confidence / escalation ──
            if action == "escalate" or not retrieved_docs:
                fallback_msg = (
                    "I don't have enough information in my knowledge base to answer this question reliably. "
                    "Let me connect you with a human agent who can help."
                    if action == "escalate"
                    else "I couldn't find any relevant information for this question. Could you try rephrasing?"
                )
                yield sse_event("token", {"text": fallback_msg})
                yield sse_event("metadata", {
                    "conversation_id": str(conversation.id),
                    "confidence_score": confidence["score"],
                    "confidence_action": action,
                    "confidence_factors": confidence["factors"],
                    "confidence_reasoning": confidence["reasoning"],
                    "citations": [],
                    "faithfulness_verdict": "N/A",
                })

                # Save fallback message
                assistant_msg = Message(
                    conversation_id=conversation.id,
                    role="assistant",
                    content=fallback_msg,
                    sources=[],
                    confidence_score=confidence["score"],
                    faithfulness_verdict="N/A",
                )
                db.add(assistant_msg)
                await db.flush()

                yield sse_event("done", {})
                return

            # ── Build LLM messages ──
            yield sse_event("status", {"text": "Generating answer..."})

            # Build context
            context_parts = []
            for i, doc in enumerate(retrieved_docs, 1):
                title = doc.get("title", "Unknown")
                content = doc["content"]
                context_parts.append(f"[Source {i}: {title}]\n{content}")
            context = "\n\n---\n\n".join(context_parts)

            # Build messages
            llm_messages = []
            if conversation_history:
                for msg in conversation_history[-4:]:
                    llm_messages.append({"role": msg["role"], "content": msg["content"]})

            multi_part_hint = _detect_multi_part(request.message)

            if action == "clarify":
                user_prompt = CLARIFY_PROMPT.format(query=request.message, context=context)
            else:
                user_prompt = ANSWER_PROMPT.format(query=request.message, context=context)
                if multi_part_hint:
                    user_prompt += f"\n\nIMPORTANT: This question has multiple parts. Address EACH one:\n{multi_part_hint}"

            llm_messages.insert(0, {"role": "system", "content": SYSTEM_PROMPT})
            llm_messages.append({"role": "user", "content": user_prompt})

            # ── Stream LLM tokens ──
            t_llm = time.time()
            full_answer = ""

            async for token in stream_chat_completion(
                messages=llm_messages,
                temperature=0.2,
                max_tokens=4096,
            ):
                full_answer += token
                yield sse_event("token", {"text": token})

            llm_time = time.time() - t_llm
            print(f"⚡ LLM streamed: {len(full_answer)} chars in {llm_time:.2f}s")

            # ── Lightweight faithfulness check ──
            faith_result = lightweight_faithfulness_check(full_answer, retrieved_docs)

            # ── Build citations ──
            citations = []
            for doc in retrieved_docs[:5]:
                citations.append({
                    "title": doc.get("title", "Unknown Source"),
                    "content_preview": (
                        doc["content"][:150] + "..."
                        if len(doc["content"]) > 150
                        else doc["content"]
                    ),
                    "relevance_score": round(
                        doc.get("rerank_score", doc.get("similarity", 0.0)), 3
                    ),
                })

            # ── Send metadata ──
            yield sse_event("metadata", {
                "conversation_id": str(conversation.id),
                "confidence_score": confidence["score"],
                "confidence_action": confidence["action"],
                "confidence_factors": confidence["factors"],
                "confidence_reasoning": confidence["reasoning"],
                "citations": citations,
                "faithfulness_verdict": faith_result.get("verdict", "UNCHECKED"),
            })

            # ── Save assistant message ──
            assistant_msg = Message(
                conversation_id=conversation.id,
                role="assistant",
                content=full_answer,
                sources=citations,
                confidence_score=confidence["score"],
                faithfulness_verdict=faith_result.get("verdict", "UNCHECKED"),
            )
            db.add(assistant_msg)
            await db.flush()

            total_time = time.time() - t_start
            print(f"⏱️  TOTAL streaming pipeline: {total_time:.2f}s")

            yield sse_event("done", {})

        except Exception as e:
            tb = traceback.format_exc()
            print(f"❌ Stream error: {e}\n{tb}")
            yield sse_event("error", {"message": str(e)})

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
