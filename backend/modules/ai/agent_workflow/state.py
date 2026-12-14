from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """What the assistant carries through one turn."""

    user_id: str
    session_id: str
    # What the shopper just said
    message: str
    # The conversation: what was said before (read from the session by index.py), ending with what the shopper just said, then this turn's messages.
    messages: Annotated[list[AnyMessage], add_messages]
    # What the service wrote about the older part of the conversation, if it has written something.
    conversation_summary: str | None
    # What the Intent Router matched the message to, such as "off_topic" or "shop_policy". None when nothing matched well enough.
    intent: str | None
    # Which graph workflow the matched intent targets: "refuse", "answer_policy" or "shopping_agent".
    route: str | None
    # A step already wrote the reply, so there is no model call: a refusal, or an FAQ answer.
    is_answered: bool
    # What the Agent Playbooks gave for the model to follow, such as the returns FAQ or the compare Skill.
    playbook: str | None
    # The long-term memories found for this message.
    long_term_memories: list[dict]
