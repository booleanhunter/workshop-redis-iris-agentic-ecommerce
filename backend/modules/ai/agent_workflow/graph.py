"""How one message moves through the assistant. `build_graph` connects the steps, and `nodes.py` holds what each step does.

The graph is complete. A step that is not written yet in `nodes.py` says "Not implemented yet" and changes nothing, so the turn goes
the way it would if that step had nothing to say.

The conversation is not part of the graph: `index.py` reads it before the graph runs and records the reply after it."""

from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from backend.modules.ai.agent_workflow.nodes import agent, answer_policy, look_up_playbook, match_intent, recall_memories, tools
from backend.modules.ai.agent_workflow.state import AgentState
from backend.modules.ai.agent_workflow.tools.middleware import process_tool_call


# ---------- edges: where the turn goes next ----------
# An edge that is a function chooses the next step by reading the state. It returns the name of that step, and it changes nothing.


def edge_after_intent(state: AgentState) -> str:
    """After `match_intent`: follow the workflow targeted by the matched intent."""

    if state["route"] == "refuse":
        return END
    if state["route"] == "answer_policy":
        return "answer_policy"
    return "recall_memories"


def edge_after_policy(state: AgentState) -> str:
    """After `answer_policy`: an FAQ answer is the reply, and the turn ends. If there was none, the turn carries on to the model."""

    if state["is_answered"]:
        return END
    return "recall_memories"


# ---------- the graph ----------


def build_graph():
    """
        START → match_intent ── refuse ───────────────────────────────────────────────────→ END
                    │
                    ├── answer_policy ──→ answer_policy ──→ (an FAQ answered) ─────────────→ END
                    │                              └──→ (no FAQ) ──┐
                    └── shopping_agent/default ───────────────────┴→ recall_memories → look_up_playbook → agent ──→ END
                                                                                                           ↑  │ (the model asked for tools)
                                                                                                           └─ tools ←┘
    """

    return (
        StateGraph(AgentState)
        .add_node("match_intent", match_intent)
        .add_node("answer_policy", answer_policy)
        .add_node("recall_memories", recall_memories)
        .add_node("look_up_playbook", look_up_playbook)
        .add_node("agent", agent)
        .add_node("tools", ToolNode(tools, awrap_tool_call=process_tool_call))  # runs the tools the model asked for
        .add_edge(START, "match_intent")
        .add_conditional_edges("match_intent", edge_after_intent, [END, "answer_policy", "recall_memories"])
        .add_conditional_edges("answer_policy", edge_after_policy, [END, "recall_memories"])
        .add_edge("recall_memories", "look_up_playbook")
        .add_edge("look_up_playbook", "agent")
        .add_conditional_edges("agent", tools_condition, {"tools": "tools", END: END})
        .add_edge("tools", "agent")
        .compile()
    )
