from app.llm.completion import async_chat_completion


COMPRESSION_PROMPT = """Summarize this customer support conversation, preserving:
1. Key decisions made
2. Commitments or promises given
3. Important constraints mentioned
4. User preferences expressed
5. Unresolved questions

Conversation:
{conversation}

Summary (max 200 words):"""


class CompressedContext:
    def __init__(
        self,
        summary: str | None,
        recent_messages: list[dict],
        is_compressed: bool,
        original_count: int = 0,
        compressed_count: int = 0,
    ):
        self.summary = summary
        self.recent_messages = recent_messages
        self.is_compressed = is_compressed
        self.original_count = original_count
        self.compressed_count = compressed_count

    def to_messages(self) -> list[dict]:
        messages = []
        if self.summary:
            messages.append({
                "role": "system",
                "content": f"Previous conversation summary: {self.summary}",
            })
        messages.extend(self.recent_messages)
        return messages


class ConversationCompressor:
    THRESHOLD_COUNT = 10
    THRESHOLD_CHARS = 8000

    async def compress(
        self,
        messages: list[dict],
        preserve_last_n: int = 3,
    ) -> CompressedContext:
        total_chars = sum(len(m.get("content", "")) for m in messages)

        if len(messages) <= preserve_last_n or (
            len(messages) < self.THRESHOLD_COUNT and total_chars < self.THRESHOLD_CHARS
        ):
            return CompressedContext(
                summary=None,
                recent_messages=messages,
                is_compressed=False,
                original_count=len(messages),
            )

        to_compress = messages[:-preserve_last_n]
        recent = messages[-preserve_last_n:]

        conversation_text = "\n".join(
            f"{m['role']}: {m['content']}" for m in to_compress
        )

        summary = await async_chat_completion(
            messages=[{"role": "user", "content": COMPRESSION_PROMPT.format(conversation=conversation_text)}],
            temperature=0.1,
            max_tokens=300,
        )

        return CompressedContext(
            summary=summary.strip(),
            recent_messages=recent,
            is_compressed=True,
            original_count=len(messages),
            compressed_count=len(to_compress),
        )
