"""What the page is told while a turn runs, as events.

Every event is a dict with an "event" and its "data":
- "step": something the assistant is doing or has done, such as reading the session, calling the model or running a tool. It comes
  as running, then with a summary of what it did, and as done with how long it took, always with the same id.
- "attachment": what a tool found or did, for the page to show: products, the cart, orders, or a comparison.
- "token": a piece of the answer, as the model writes it.
- "done": the answer is complete, with how long it took and how many tokens it used.
- "error": the turn failed.
"""

import time
from collections.abc import AsyncIterator, Callable

from langchain_core.messages import AIMessage, AIMessageChunk

# What a step calls to tell the page something
Send = Callable[[dict], None]

# What the page shows for each step, by the name of the node or tool: what a shopper reads, what a developer reads, and where
# the work happens. A name that is not here is shown as it is.
STEPS = {
    "match_intent": {"friendly": "Working out what you need", "label": "Match the intent", "service": "Intent Router"},
    "answer_policy": {"friendly": "Checking our policies", "label": "Answer from the FAQ", "service": "Agent Playbooks"},
    "recall_memories": {"friendly": "Remembering your preferences", "label": "Recall memories", "service": "Agent Memory"},
    "look_up_playbook": {"friendly": "Looking up our guidance", "label": "Look up the playbook", "service": "Agent Playbooks"},
    "agent": {"friendly": "Thinking", "label": "Model call", "service": "chat model"},
    "search_products": {"friendly": "Searching the shop", "label": "Tool call: search_products", "service": "Redis search", "choice": "Search the shop"},
    "view_cart": {"friendly": "Checking your cart", "label": "Tool call: view_cart", "service": "shop services", "choice": "Look at your cart"},
    "view_orders": {"friendly": "Checking your orders", "label": "Tool call: view_orders", "service": "shop services", "choice": "Look up your orders"},
    "add_to_cart": {"friendly": "Adding it to your cart", "label": "Tool call: add_to_cart", "service": "shop services", "choice": "Add it to your cart"},
    "remove_from_cart": {"friendly": "Taking it out of your cart", "label": "Tool call: remove_from_cart", "service": "shop services", "choice": "Take it out of your cart"},
    "place_order": {"friendly": "Placing your order", "label": "Tool call: place_order", "service": "shop services", "choice": "Place your order"},
    "start_return": {"friendly": "Starting your return", "label": "Tool call: start_return", "service": "shop services", "choice": "Start your return"},
    "format_product_comparison": {"friendly": "Putting the comparison on your screen", "label": "Tool call: format_product_comparison", "service": "shop services", "choice": "Format a product comparison"},
    "shop__filter_product": {"friendly": "Looking up the catalogue", "label": "Tool call: shop__filter_product", "service": "Context Gateway", "choice": "Filter the catalogue"},
    "shop__get_product_by_id": {"friendly": "Looking up a product", "label": "Tool call: shop__get_product_by_id", "service": "Context Gateway", "choice": "Look up a product"},
    "shop__summarize_product": {"friendly": "Working out the figures", "label": "Tool call: shop__summarize_product", "service": "Context Gateway", "choice": "Work out a figure for the catalogue"},
    "shop__count_product": {"friendly": "Counting products", "label": "Tool call: shop__count_product", "service": "Context Gateway", "choice": "Count products"},
    "save_memory": {"friendly": "Remembering this for next time", "label": "Tool call: save_memory", "service": "Agent Memory", "choice": "Remember this about you"},
}

# What to ask the graph to stream. "tools" is accepted by LangGraph but is not in its documented list of modes.
STREAM_MODES = ["values", "tasks", "tools", "messages", "custom"]


async def read_run(stream: AsyncIterator[dict], send: Send) -> dict:
    """
    Turn what the graph reports into events for the page. The stream says when each node and each tool starts and ends, each
    piece of the reply as it is written, and what each step wrote about what it did. Returns the final state of the run.
    @param stream: The stream returned by the graph's `astream`
    @param send: Called with each event for the page
    """

    final_state: dict = {}
    # A tool's name comes with its start, and its end only has the call ID
    tool_names: dict[str, str] = {}
    # When each step started, to say how long it took when it finishes
    started_at: dict[str, float] = {}
    # The node that is running. A node writes its note without saying who it is, and the nodes run one at a time.
    running_node: str | None = None

    def step_started(key: str, name: str) -> None:
        started_at[key] = time.perf_counter()
        step = STEPS.get(name, {"friendly": name, "label": name, "service": ""})
        send({"event": "step", "data": {"id": key, "state": "running", "friendly": step["friendly"], "label": step["label"], "service": step["service"]}})

    def step_finished(key: str, failed: bool = False) -> None:
        duration_ms = round((time.perf_counter() - started_at.pop(key, time.perf_counter())) * 1000)
        data = {"id": key, "state": "done", "duration_ms": duration_ms}
        if failed:
            data["summary"] = "That did not work"
        send({"event": "step", "data": data})

    async for part in stream:
        kind, data = part["type"], part["data"]

        if kind == "values":
            final_state = data
        elif kind == "messages":
            # Model replies arrive as chunks from `agent`. Fixed replies arrive as complete messages from the node that answered.
            chunk, metadata = data
            node = metadata.get("langgraph_node")
            is_model_chunk = node == "agent" and isinstance(chunk, AIMessageChunk)
            is_fixed_reply = node in {"match_intent", "answer_policy"} and isinstance(chunk, AIMessage)
            if (is_model_chunk or is_fixed_reply) and chunk.text:
                send({"event": "token", "data": {"text": chunk.text}})
        elif kind == "tasks":
            # Every node of the graph starts a task and finishes it, the node name tells which. The "tools" node is
            # reported through its tool calls instead.
            if data["name"] == "tools":
                continue
            if "result" in data:
                running_node = None
                step_finished(data["id"])
            else:
                running_node = data["id"]
                step_started(data["id"], data["name"])
        elif kind == "custom":
            # What a step wrote with `get_stream_writer()`. A tool says which call it is about, a node does not.
            # It can arrive after the step has finished, so it is sent on its own.
            key = data.get("key", running_node)
            send({"event": "step", "data": {"id": key, "summary": data["summary"], "info": data["info"]}})
            if data.get("attachment"):
                send({"event": "attachment", "data": data["attachment"]})
        elif kind == "tools":
            if data["event"] == "tool-started":
                tool_names[data["tool_call_id"]] = data["tool_name"]
                step_started(data["tool_call_id"], data["tool_name"])
            elif data["event"] == "tool-finished":
                step_finished(data["tool_call_id"])
            elif data["event"] == "tool-error":
                step_finished(data["tool_call_id"], failed=True)

    return final_state
