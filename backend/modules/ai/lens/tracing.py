# %% [markdown]
# # Recording a turn in Lens
#
# `trace_turn` records one turn in Redis Iris Lens: as completed if it ends well, or as failed if it raises. `run_turn` in
# `agent_workflow/index.py` uses it through `tracked_turn`, so you do not need to read this file for Exercise 2B.
#
# > **Note:** `@contextmanager` is plain Python, from the standard library's `contextlib`. It has nothing to do with Redis, Lens or the
# > agent's context. It lets a function be used in a `with` block: the code before `yield` runs when the block starts, the code inside
# > the block runs at `yield`, and the code after it runs when the block ends. Here that means `with trace_turn(...): <the turn>`.


# %%
from collections.abc import Generator
from contextlib import contextmanager

from redis_iris import lens


@contextmanager
def trace_turn(session_id: str, user_id: str) -> Generator[None]:
    """Record this turn in Redis Lens: as completed if it ends well, or as failed if it raises. The error goes on."""

    with lens.turn(session_id, user_id=user_id) as trace:
        try:
            yield
            trace.set_outcome("completed")
        except Exception:
            trace.set_outcome("failed")
            raise
