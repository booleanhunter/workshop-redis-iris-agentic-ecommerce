# %% [markdown]
# # Keeping track of a turn
#
# The timing of a turn, the tokens it used, and the last event, "done", that tells the page the turn is over. `run_turn` in
# `agent_workflow/index.py` uses it through `tracked_turn`, so you do not need to read this file for Exercise 2B.
#
# > **Note:** `@asynccontextmanager` is plain Python, from the standard library's `contextlib`. It has nothing to do with Redis or the
# > agent's context. It lets a function be used in an `async with` block: the code before `yield` runs when the block starts, the code
# > inside the block runs at `yield`, and the code after it runs when the block ends. Here that means
# > `async with tracked_turn(...): <the turn>`.


# %%
import time
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from langchain_core.callbacks import AsyncCallbackHandler
from langchain_core.outputs import LLMResult

from backend.modules.ai.agent_workflow.stream_events import Send
from backend.modules.ai.lens.tracing import trace_turn


class UsageCallbackHandler(AsyncCallbackHandler):
    """
    Adds up the token usage of every model call in a run. Create one for each turn and pass it in the run's config:
    `{"callbacks": [usage_handler]}`. Then read the totals from `usage_handler.usage`.
    """

    def __init__(self) -> None:
        self.input_tokens = 0
        self.output_tokens = 0
        self.total_tokens = 0

    async def on_llm_end(self, response: LLMResult, **kwargs) -> None:
        for batch in response.generations:
            for generation in batch:
                usage_metadata = getattr(getattr(generation, "message", None), "usage_metadata", None)
                if not usage_metadata:
                    continue
                self.input_tokens += usage_metadata.get("input_tokens", 0)
                self.output_tokens += usage_metadata.get("output_tokens", 0)
                self.total_tokens += usage_metadata.get("total_tokens", 0)

    @property
    def usage(self) -> dict:
        """The totals, in the names the page reads."""

        return {"input_tokens": self.input_tokens, "output_tokens": self.output_tokens, "total_tokens": self.total_tokens}


class TrackedTurn:
    """One turn being tracked: who it is for, where its events go, and the count of its tokens."""

    def __init__(self, user_id: str, session_id: str, send: Send, usage_handler: UsageCallbackHandler) -> None:
        self.user_id = user_id
        self.session_id = session_id
        self.send = send
        self.usage_handler = usage_handler


@asynccontextmanager
async def tracked_turn(user_id: str, session_id: str, send: Send) -> AsyncGenerator[TrackedTurn]:
    """
    Wrap a turn: record it in Lens, time it, add up its tokens, and when it ends send the last event, "done".
    """

    usage_handler = UsageCallbackHandler()
    started = time.perf_counter()

    with trace_turn(session_id, user_id):
        yield TrackedTurn(user_id, session_id, send, usage_handler)
        send({"event": "done", "data": {"seconds": round(time.perf_counter() - started, 1), **usage_handler.usage}})
