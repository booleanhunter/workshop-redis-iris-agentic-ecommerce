# %% [markdown]
# # Running one turn
#
# A turn is one message from the shopper and the assistant's reply. This file builds the assistant when the app starts, and
# runs a turn.
#
# **Exercise 2B** remembers the conversation: the turn loads it before the assistant runs, and saves it after.


# %%
import time

from langchain_core.messages import AIMessage, HumanMessage
from redis_iris import lens

from backend.modules.ai.agent_memory.session_memory import Conversation, Message, find_conversation_by_session_id, save_message
from backend.modules.ai.agent_workflow.nodes import tools
from backend.modules.ai.agent_workflow.stream_events import STREAM_MODES, Send, read_run
from backend.modules.ai.agent_workflow.usage import UsageCallbackHandler
from backend.modules.ai.context_gateway.tools import fetch_product_catalog_tools

graph = None


async def start_agent() -> None:
    """Build the assistant. It is built when the app starts, because the Gateway's tools are loaded from its server."""

    global graph
    from backend.modules.ai.agent_workflow.graph import build_graph

    # The Gateway's product catalog tools are added to the assistant's own before the graph is built
    tools.extend(fetch_product_catalog_tools())
    graph = build_graph()


# %% [markdown]
# ## Exercise 2B: remember the conversation
#
# **What to do:** load the conversation before the assistant runs, and save the turn after it, using the calls you wrote in step A
# (`agent_memory/session_memory.py`).
#
# - `history_for_prompt`: give the model the latest messages of the conversation (at most `MAX_MESSAGES_IN_PROMPT`), as
#   `HumanMessage` and `AIMessage`.
# - `save_turn`: save each message of the turn with `save_message`.
# - `run_turn`: load the conversation with `find_conversation_by_session_id` before the graph runs, and save the turn after it.
#   Save it after the model call, not before: the question must not be in the history twice.
#
# A session is one conversation. Try it:
#
# - Ask "show me running shoes", then "which shoes did you just show me?". Then press **Start a new conversation** in the Memory
#   tab and ask again.
#
# Stretch: how much of the conversation does the assistant see? `find_conversation_by_session_id` returns everything the service
# still has, and `history_for_prompt` decides what the model is given. Try changing it and watch what the assistant forgets:
#
# - set `MAX_MESSAGES_IN_PROMPT` to 2, then ask "what did I just ask for?"
# - give the model only the summary, or only the latest message
# - keep the first message as well as the last ones


# %%
# How many of the latest messages of the conversation the model is given
MAX_MESSAGES_IN_PROMPT = 10


def history_for_prompt(conversation: Conversation) -> list[HumanMessage | AIMessage]:
    """What the model is given of the conversation so far: the latest messages."""

    # TODO start (Exercise 2B): turn the latest messages of the conversation (at most MAX_MESSAGES_IN_PROMPT) into HumanMessage and AIMessage.
    # Until you write this, the assistant is given no history.

    return []

    # TODO end (Exercise 2B)


async def save_turn(session_id: str, user_id: str, messages: list[Message]) -> None:
    """Add this turn's messages to the conversation, so the next turn can read them and the service can extract memories from them."""

    # TODO start (Exercise 2B): save each message of the turn to the session with `save_message`.
    # Until you write this, nothing is saved.

    return None

    # TODO end (Exercise 2B)


# %% [markdown]
# <details>
# <summary>Show solution</summary>
#
# ```python
# MAX_MESSAGES_IN_PROMPT = 10
#
#
# def history_for_prompt(conversation: Conversation) -> list[HumanMessage | AIMessage]:
#     """What the model is given of the conversation so far: the latest messages."""
#
#     history = []
#     for message in conversation["messages"][-MAX_MESSAGES_IN_PROMPT:]:
#         if message["role"] == "user":
#             history.append(HumanMessage(message["content"]))
#         else:
#             history.append(AIMessage(message["content"]))
#     return history
#
#
# async def save_turn(session_id: str, user_id: str, messages: list[Message]) -> None:
#     """Add this turn's messages to the conversation, so the next turn can read them and the service can extract memories from them."""
#
#     for message in messages:
#         await save_message(session_id, user_id, message)
# ```
#
# </details>


# %%
async def run_turn(user_id: str, session_id: str, message: str, send: Send, intent: str | None = None) -> None:
    """
    One turn: load the conversation from the session in Agent Memory, run the graph for the shopper's message and send what happens to
    `send` as it happens (see stream_events.py), then save what was said. The last event is "done".
    """

    with lens.turn(session_id, user_id=user_id) as trace:
        try:
            usage_handler = UsageCallbackHandler()
            started = time.perf_counter()

            # TODO start (Exercise 2B): load the conversation of this session with `find_conversation_by_session_id`.
            # Until you write this, the assistant knows nothing of it.

            conversation: Conversation = {"messages": [], "summary": None}

            # TODO end (Exercise 2B)

            history = history_for_prompt(conversation)

            stream = graph.astream(
                {
                    "user_id": user_id,
                    "session_id": session_id,
                    "message": message,
                    "messages": [*history, HumanMessage(message)],
                    "conversation_summary": conversation["summary"],
                    "intent": intent,
                    "route": "shopping_agent" if intent == "compare_products" else None,
                    "is_answered": False,
                    "playbook": None,
                    "long_term_memories": [],
                },
                # `configurable` is how the tools learn who is asking. The handler adds up the tokens of every model call.
                {"configurable": {"user_id": user_id, "session_id": session_id}, "recursion_limit": 12, "callbacks": [usage_handler]},
                stream_mode=STREAM_MODES,
                version="v2",
            )
            final_state = await read_run(stream, send)

            # The last message of the finished run is the reply
            reply = final_state["messages"][-1].text

            # TODO start (Exercise 2B): save this turn with `save_turn`: the shopper's message, then the reply. Only if there is a reply.
            # Until you write this, nothing is saved.
            # TODO end (Exercise 2B)

            send({"event": "done", "data": {"seconds": round(time.perf_counter() - started, 1), **usage_handler.usage}})
            trace.set_outcome("completed")
        except Exception:
            trace.set_outcome("failed")
            raise


# %% [markdown]
# <details>
# <summary>Show solution</summary>
#
# ```python
# async def run_turn(user_id: str, session_id: str, message: str, send: Send, intent: str | None = None) -> None:
#     """
#     One turn: load the conversation from the session in Agent Memory, run the graph for the shopper's message and send what happens to
#     `send` as it happens (see stream_events.py), then save what was said. The last event is "done".
#     """
#
#     usage_handler = UsageCallbackHandler()
#     started = time.perf_counter()
#
#     conversation = await find_conversation_by_session_id(user_id, session_id)
#     history = history_for_prompt(conversation)
#
#     stream = graph.astream(
#         {
#             "user_id": user_id,
#             "session_id": session_id,
#             "message": message,
#             "messages": [*history, HumanMessage(message)],
#             "conversation_summary": conversation["summary"],
#             "intent": intent,
#             "route": "shopping_agent" if intent == "compare_products" else None,
#             "is_answered": False,
#             "playbook": None,
#             "long_term_memories": [],
#         },
#         # `configurable` is how the tools learn who is asking. The handler adds up the tokens of every model call.
#         {"configurable": {"user_id": user_id, "session_id": session_id}, "recursion_limit": 12, "callbacks": [usage_handler]},
#         stream_mode=STREAM_MODES,
#         version="v2",
#     )
#     final_state = await read_run(stream, send)
#
#     # The last message of the finished run is the reply
#     reply = final_state["messages"][-1].text
#     if reply:
#         turn = [{"role": "user", "content": message}, {"role": "assistant", "content": reply}]
#         await save_turn(session_id, user_id, turn)
#     send({"event": "done", "data": {"seconds": round(time.perf_counter() - started, 1), **usage_handler.usage}})
# ```
#
# </details>
