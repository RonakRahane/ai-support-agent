from __future__ import annotations

from pydantic import BaseModel, Field


class CustomerProfile(BaseModel):
    user_id: str
    contact_count: int = 0
    is_repeat_customer: bool = False
    first_contact: str | None = None
    last_contact: str | None = None
    escalation_count: int = 0
    status_breakdown: dict[str, int] = Field(default_factory=dict)


class ConversationSummary(BaseModel):
    conversation_id: str
    summary: str
    status: str | None = None
    last_activity: str | None = None


class OpenEscalation(BaseModel):
    ticket_id: str
    status: str
    priority: str
    reason: str
    created_at: str | None = None


class AgentMemory(BaseModel):
    active_messages: list[dict] = Field(default_factory=list)
    recent_summaries: list[ConversationSummary] = Field(default_factory=list)
    profile: CustomerProfile | None = None
    open_escalations: list[OpenEscalation] = Field(default_factory=list)
    preferences: dict = Field(default_factory=dict)

    def context_summary(self) -> str:
        parts: list[str] = []

        if self.profile:
            p = self.profile
            if p.is_repeat_customer:
                parts.append(
                    f"Returning customer ({p.contact_count} conversations, "
                    f"{p.escalation_count} past escalations)."
                )
            else:
                parts.append("First-time customer.")

        if self.open_escalations:
            esc_list = ", ".join(
                f"#{e.ticket_id[:8]} ({e.priority})" for e in self.open_escalations[:3]
            )
            parts.append(f"Open escalations: {esc_list}.")

        if self.recent_summaries:
            for s in self.recent_summaries[:2]:
                truncated = s.summary[:150] + "..." if len(s.summary) > 150 else s.summary
                parts.append(f"Previous conversation: {truncated}")

        return "\n".join(parts) if parts else "No prior history available."
