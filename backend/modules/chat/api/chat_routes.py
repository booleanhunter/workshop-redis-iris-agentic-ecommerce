import asyncio
import json
import logging
from collections.abc import AsyncIterator
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from backend.modules.ai.agent_memory.long_term_memory import find_long_term_memories_by_user_id
from backend.modules.ai.agent_memory.session_memory import find_conversation_by_session_id, find_session_of_user, list_sessions_by_user_id
from backend.modules.ai.agent_workflow.index import run_turn

router = APIRouter(prefix="/api/chat")
logger = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    session_id: str
    message: str
    intent: Literal["compare_products"] | None = None


def server_event(name: str, data: dict) -> str:
    """One event in the form a browser reads from a stream: a name, the data as JSON, and a blank line."""

    return f"event: {name}\ndata: {json.dumps(data, default=str)}\n\n"


async def event_stream(user_id: str, session_id: str, message: str, intent: str | None = None) -> AsyncIterator[str]:
    """Run the turn in the background, and give each event it sends as it comes."""

    queue: asyncio.Queue[dict | None] = asyncio.Queue()

    async def run() -> None:
        try:
            await run_turn(user_id, session_id, message, send=queue.put_nowait, intent=intent)
        except Exception:
            logger.exception("The assistant could not answer")
            queue.put_nowait({"event": "error", "data": {"message": "The assistant could not answer. Try again."}})
        finally:
            queue.put_nowait(None)

    task = asyncio.create_task(run())
    while (event := await queue.get()) is not None:
        yield server_event(event["event"], event["data"])
    await task


@router.post("")
async def chat(request: ChatRequest, user_id: str) -> StreamingResponse:
    """The assistant's answer to the shopper's message, streamed as it is written. The conversation so far is the session's, kept
    in Agent Memory. The events are step (the assistant reading the session, calling the model or a tool, first running and then
    done), attachment (what a tool found or did, for the page to show), token (a piece of the answer), done, and error."""

    return StreamingResponse(event_stream(user_id, request.session_id, request.message, request.intent), media_type="text/event-stream")


@router.get("/memory")
async def memory(user_id: str, session_id: str) -> dict:
    """What the Memory tab shows: what we know about the shopper, and the summary of this conversation."""

    entries = await find_long_term_memories_by_user_id(user_id)
    conversation = await find_conversation_by_session_id(user_id, session_id)
    return {"entries": entries, "summary": conversation["summary"], "message_count": len(conversation["messages"])}


@router.get("/sessions")
async def sessions(user_id: str) -> list[dict]:
    """The shopper's earlier conversations, newest first: the ID of the session, a title (their first message) and when it began.
    The Memory tab lists them."""

    return await list_sessions_by_user_id(user_id)


@router.get("/sessions/{session_id}")
async def session(session_id: str, user_id: str) -> dict:
    """One earlier conversation, with its messages in order and its summary, so the shopper can open it and carry on. It is a 404 if
    the session does not exist or is not the shopper's."""

    conversation = await find_session_of_user(user_id, session_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="We could not find that conversation.")
    return conversation
