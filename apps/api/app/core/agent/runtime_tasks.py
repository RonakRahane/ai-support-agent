from __future__ import annotations

import asyncio
import logging

from app.core.agent import screening
from app.core.agent.phases import current_recorder

logger = logging.getLogger(__name__)


class RuntimeTasks:
    def start_screen(self, state: dict) -> None:
        """Drafts are held until the screen decides, so a refused message shows none."""
        task = asyncio.ensure_future(screening.read(state["query"], state.get("messages")))
        self._screen = task
        recorder = current_recorder()
        if recorder is None:
            return
        recorder.hold_drafts()
        settings, keyword_hit = state.get("guardrails"), state.get("keyword_hit")
        task.add_done_callback(
            lambda _: recorder.release_drafts(
                show=screening.refusal(self.screen_if_ready(), settings, keyword_hit) is None,
            )
        )

    def screen_if_ready(self) -> screening.Reading | None:
        task = self._screen
        if task is None or not task.done() or task.cancelled():
            return None
        if task.exception() is not None:
            logger.error("The message screen failed; the keyword check stands.", exc_info=task.exception())
            return None
        return task.result()

    async def screen(self) -> screening.Reading | None:
        if self._screen is not None:
            await asyncio.wait({self._screen})
        return self.screen_if_ready()

    def start_classification(self, work) -> None:
        self._classification = asyncio.ensure_future(work)

    async def classification(self) -> dict:
        if self._classification is None:
            return {}
        try:
            result = await self._classification
            return result if isinstance(result, dict) else {}
        except Exception:
            logger.exception("Classification failed — the run is recorded without a category.")
            return {}
        finally:
            self._classification = None

    def classification_if_ready(self) -> dict | None:
        task = self._classification
        if task is None:
            return {}
        if not task.done():
            return None
        self._classification = None
        if task.cancelled():
            return {}
        if task.exception() is not None:
            logger.error(
                "Classification failed — the run is recorded without a category.",
                exc_info=task.exception(),
            )
            return {}
        result = task.result()
        return result if isinstance(result, dict) else {}

    async def _collect_pending_classification(self, state: dict) -> None:
        if not state.pop("classification_pending", False):
            return
        classified = await self.classification()
        if classified.get("classification"):
            state["classification"] = classified["classification"]
        state["trace_entries"] = [
            *(state.get("trace_entries") or []), *(classified.get("trace_entries") or []),
        ]
