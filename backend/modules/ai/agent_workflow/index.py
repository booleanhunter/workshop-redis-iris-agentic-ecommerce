# %% [markdown]
# # Running one turn
#
# A turn is one message from the shopper and the assistant's reply. This file builds the assistant when the app starts, and
# runs a turn.
#
# **Exercise 2B** remembers the conversation: the turn loads it before the assistant runs, and saves it after.


# %%
from langchain_core.messages import AIMessage, HumanMessage

from backend.modules.ai.agent_memory.session_memory import Conversation, Message, find_conversation_by_session_id, save_message
from backend.modules.ai.agent_workflow.graph import run_graph
from backend.modules.ai.agent_workflow.nodes import tools
from backend.modules.ai.agent_workflow.stream_events import Send
from backend.modules.ai.agent_workflow.turn_metrics import tracked_turn
from backend.modules.ai.context_gateway.tools import fetch_product_catalog_tools

graph = None


async def start_agent() -> None:
    """Build the assistant. It is built when the app starts, because the Gateway's tools are loaded from its server."""

    global graph
    from backend.modules.ai.agent_workflow.graph import build_graph

    # The Gateway's product catalog tools are added to the assistant's own before the graph is built
    tools.extend(fetch_product_catalog_tools())
    graph = build_graph()


# %%
# How many of the latest messages of the conversation the model is given
MAX_MESSAGES_IN_PROMPT = 10


def history_for_prompt(conversation: Conversation) -> list[HumanMessage | AIMessage]:
    """What the model is given of the conversation so far: the latest messages, as HumanMessage and AIMessage."""

    history = []
    for message in conversation["messages"][-MAX_MESSAGES_IN_PROMPT:]:
        if message["role"] == "user":
            history.append(HumanMessage(message["content"]))
        else:
            history.append(AIMessage(message["content"]))
    return history


# %% [markdown]
# ## Exercise 2B: load and save the session around each turn
#
# **What to do:** load the conversation before the assistant runs, and save the turn after it, using the calls you wrote in step A
# (`agent_memory/session_memory.py`).
#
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
# still has, and `history_for_prompt` (already written) decides what the model is given. Try changing it and watch what the assistant forgets:
#
# - set `MAX_MESSAGES_IN_PROMPT` to 2, then ask "what did I just ask for?"
# - give the model only the summary, or only the latest message
# - keep the first message as well as the last ones


# %%
async def save_turn(session_id: str, user_id: str, messages: list[Message]) -> None:
    """
    Called at the end of each turn: add this turn's messages to the conversation, so the next turn can read them and the
    service can extract memories from them.
    """

    # TODO start (Exercise 2B): save each message of the turn to the session with `save_message`.
    # Until you write this, nothing is saved.

    return None

    # TODO end (Exercise 2B)


# %% [markdown]
# <details>
# <summary>Show solution</summary>
#
# ```python
# async def save_turn(session_id: str, user_id: str, messages: list[Message]) -> None:
#     """
#     Called at the end of each turn: add this turn's messages to the conversation, so the next turn can read them and the
#     service can extract memories from them.
#     """
#
#     for message in messages:
#         await save_message(session_id, user_id, message)
# ```
#
# </details>


# %%
async def run_turn(user_id: str, session_id: str, message: str, send: Send, intent: str | None = None) -> None:
    """
    One turn: load the conversation from the session in Agent Memory, let the assistant answer the shopper's message, then save what was
    said. The last event is "done".

    The timing and the token count are in turn_metrics.py, the Lens trace in lens/tracing.py, and running the graph in graph.py.
    """

    async with tracked_turn(user_id, session_id, send) as turn:
        # TODO start (Exercise 2B): load the conversation of this session with `find_conversation_by_session_id`.
        # Until you write this, the assistant knows nothing of it.

        conversation: Conversation = {"messages": [], "summary": None}

        # TODO end (Exercise 2B)

        history = history_for_prompt(conversation)

        # The assistant answers. The reply is the last message of its run.
        reply = await run_graph(graph, turn, message, intent, history, conversation["summary"])

        # TODO start (Exercise 2B): save this turn with `save_turn`: the shopper's message, then the reply. Only if there is a reply.
        # Until you write this, nothing is saved.
        # TODO end (Exercise 2B)


# %% [markdown]
# <details>
# <summary>Show solution</summary>
#
# ```python
# async def run_turn(user_id: str, session_id: str, message: str, send: Send, intent: str | None = None) -> None:
#     """
#     One turn: load the conversation from the session in Agent Memory, let the assistant answer the shopper's message, then save what was
#     said. The last event is "done".
#
#     The timing and the token count are in turn_metrics.py, the Lens trace in lens/tracing.py, and running the graph in graph.py.
#     """
#
#     async with tracked_turn(user_id, session_id, send) as turn:
#         conversation = await find_conversation_by_session_id(user_id, session_id)
#         history = history_for_prompt(conversation)
#
#         reply = await run_graph(graph, turn, message, intent, history, conversation["summary"])
#
#         if reply:
#             await save_turn(session_id, user_id, [{"role": "user", "content": message}, {"role": "assistant", "content": reply}])
# ```
#
# </details>
