# %% [markdown]
# # What each step of a turn does
#
# One function for each step. `graph.py` says the order they run in, and where the turn branches. A step takes the state of the turn and
# returns what it adds to it. It can also write one line about what it did with `get_stream_writer()`, and the page shows it.
# Everything else about a step, such as its name and how long it took, is reported for it (see `stream_events.py`).
#
# A step that is not written yet says "Not implemented yet" and changes nothing, so the turn carries on without it.
#
# - **Exercise 4B (solved):** `recall_memories`, which runs before the assistant.
# - **Exercise 7 (solved):** `match_intent`, which routes the message before any model call.
# - **Exercise 6A (solved):** `answer_policy`, which returns an approved FAQ answer.
# - **Exercise 6B (solved):** `look_up_playbook`, which loads approved task instructions.


# %%
import asyncio
import re

from langchain_core.messages import AIMessage, SystemMessage
from langgraph.config import get_stream_writer
from redis_iris import AgentPlaybooks, IntentRouter

from backend.modules.ai.agent_memory.long_term_memory import search_long_term_memory
from backend.modules.ai.agent_workflow.prompts import REFUSAL, build_system_prompt
from backend.modules.ai.agent_workflow.state import AgentState
from backend.modules.ai.agent_workflow.stream_events import STEPS
from backend.modules.ai.agent_workflow.tools.memory_tools import memory_tools
from backend.modules.ai.agent_workflow.tools.shop_tools import shop_tools
from backend.modules.ai.agent_workflow.utils import plural
from backend.modules.ai.providers.openai.chat_model import chat_model

# The tools the model can call
tools = [*shop_tools, *memory_tools]

# Both clients read their URL, service ID and API key from `.env`.
intent_router = IntentRouter.from_env()
agent_playbooks = AgentPlaybooks.from_env()

# The comparison demo chooses a category Skill when all products belong to one supported category, and uses the general Skill for a
# mixed bucket. This chat workflow has no compare bucket, so use the current request and nearby conversation to make the same choice.
COMPARISON_SKILL_TERMS = {
    "shoes": ("shoe", "shoes", "sneaker", "sneakers", "trainer", "trainers", "footwear"),
    "watches": ("watch", "watches", "timepiece", "timepieces"),
    "topwear": ("topwear", "shirt", "shirts", "t-shirt", "t-shirts", "tshirt", "tshirts", "sweater", "sweaters", "jacket", "jackets", "kurta", "kurtas"),
    "bags": ("bag", "bags", "handbag", "handbags", "backpack", "backpacks", "rucksack", "rucksacks"),
}


def comparison_skill_key(state: AgentState) -> str:
    """Choose the category comparison Skill, or the general Skill when the category is mixed or unknown."""

    def categories_in(text: str) -> list[str]:
        return [
            category
            for category, terms in COMPARISON_SKILL_TERMS.items()
            if any(re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text.casefold()) for term in terms)
        ]

    categories = categories_in(state["message"])
    if not categories:
        categories = categories_in(" ".join(message.text for message in state["messages"][-4:-1]))
    category = categories[0] if len(categories) == 1 else "general"
    return f"compare-{category}"


# %% [markdown]
# ## Exercise 7 (solved): route the message with the Intent Router
#
# **What to do:** match the shopper's message with `await intent_router.amatch(..., limit=1)`, and return the best match's name as
# `intent` and its target reference as `route`.
#
# - Read the closest match from `matches.best`.
# - When a UI action already supplied an intent and route, keep them instead of matching its generated message.
# - For the `refuse` route, return the fixed `REFUSAL` as an `AIMessage` and set `is_answered` to `True`.
# - When nothing matches, return nothing and let the model decide.
#
# First publish the intents with `docker compose run --rm app python scripts/seed_intents.py`. Then try "show me running shoes",
# "what is your returns policy?", and "write me a poem".


# %%
async def match_intent(state: AgentState):
    """
    Work out what the shopper wants and which workflow should handle it. When nothing matches well enough, the model decides.

    An off-topic message is refused here: the reply is the fixed refusal, with no memories and no model call, and the turn ends.
    """

    if state["intent"] is not None and state["route"] is not None:
        get_stream_writer()({"summary": f"Selected {state['intent']}", "info": "Intent supplied by the UI action"})
        return {}

    try:
        matches = await intent_router.amatch(state["message"], limit=1)
    except Exception:
        get_stream_writer()({"summary": "Intent Router unavailable", "info": "The model will decide what to do"})
        return {}

    match = matches.best
    if match is None:
        get_stream_writer()({"summary": "No intent matched", "info": "The model will decide what to do"})
        return {}

    get_stream_writer()({"summary": f"Matched {match.name}", "info": f"Score: {match.score:.2f}"})
    route = match.target.ref if match.target is not None else None
    result = {"intent": match.name, "route": route}
    if route == "refuse":
        result.update({"messages": [AIMessage(REFUSAL)], "is_answered": True})
    return result

# %% [markdown]
# <details>
# <summary>Show solution</summary>
#
# ```python
# async def match_intent(state: AgentState):
#     if state["intent"] is not None and state["route"] is not None:
#         get_stream_writer()({"summary": f"Selected {state['intent']}", "info": "Intent supplied by the UI action"})
#         return {}
#
#     try:
#         matches = await intent_router.amatch(state["message"], limit=1)
#     except Exception:
#         get_stream_writer()({"summary": "Intent Router unavailable", "info": "The model will decide what to do"})
#         return {}
#
#     match = matches.best
#     if match is None:
#         get_stream_writer()({"summary": "No intent matched", "info": "The model will decide what to do"})
#         return {}
#
#     get_stream_writer()({"summary": f"Matched {match.name}", "info": f"Score: {match.score:.2f}"})
#     route = match.target.ref if match.target is not None else None
#     result = {"intent": match.name, "route": route}
#     if route == "refuse":
#         result.update({"messages": [AIMessage(REFUSAL)], "is_answered": True})
#     return result
# ```
#
# </details>


# %% [markdown]
# ## Exercise 6A (solved): answer policy questions from approved FAQs
#
# **What to do:** discover published content with `await agent_playbooks.adiscover(...)`, take `discovery.best_faq`, and return its
# approved answer.
#
# - Search with the shopper's message, `audience="shopper"`, and `limit=3`.
# - Return the FAQ answer as an `AIMessage` and set `is_answered` to `True`.
# - When there is no FAQ, return nothing and let the turn continue.
#
# First publish the FAQs with `docker compose run --rm app python scripts/seed_faqs.py`. Then try "How long does delivery take?" or
# "What is your returns policy?".


async def answer_policy(state: AgentState):
    """
    The shopper asked about a shop policy, such as returns or delivery. If Agent Playbooks has an approved FAQ for it, that answer is
    the reply, as published: no memories, no model call. Otherwise nothing changes and the turn carries on to the model.
    """

    try:
        discovery = await agent_playbooks.adiscover(state["message"], audience="shopper", limit=3)
        found = discovery.best_faq
    except Exception:
        get_stream_writer()({"summary": "FAQ lookup unavailable", "info": "The assistant will answer without an approved FAQ"})
        return {}

    if found is None or found.faq is None:
        get_stream_writer()({"summary": "No approved FAQ found", "info": "The assistant will answer"})
        return {}

    get_stream_writer()({"summary": "Answered from the approved FAQ", "info": found.label})
    return {"messages": [AIMessage(found.faq.answer)], "is_answered": True}

# %% [markdown]
# <details>
# <summary>Show solution</summary>
#
# ```python
# async def answer_policy(state: AgentState):
#     try:
#         discovery = await agent_playbooks.adiscover(state["message"], audience="shopper", limit=3)
#         found = discovery.best_faq
#     except Exception:
#         get_stream_writer()({"summary": "FAQ lookup unavailable", "info": "The assistant will answer without an approved FAQ"})
#         return {}
#
#     if found is None or found.faq is None:
#         get_stream_writer()({"summary": "No approved FAQ found", "info": "The assistant will answer"})
#         return {}
#
#     get_stream_writer()({"summary": "Answered from the approved FAQ", "info": found.label})
#     return {"messages": [AIMessage(found.faq.answer)], "is_answered": True}
# ```
#
# </details>


# %% [markdown]
# ## Exercise 4B (solved): recall memories before the assistant runs
#
# **What to do:** write `recall_memories`: before the assistant runs, look up what we know about the shopper, and return it as
# `long_term_memories`.
#
# - Search with `search_long_term_memory` (Exercise 4A), twice: once for what the shopper just said, and once for their lasting
#   preferences (sizes, brands, budget, what to avoid), found by the type `shopper_preference`. A message such as "hey" would not
#   match their preferences by meaning, so they are looked up by type.
# - The two searches do not depend on each other, so run them together with `asyncio.gather`.
# - The same memory can come from both searches: keep each one once, and keep at most 10.
# - Return them as `long_term_memories`: a list of entries, each with an `id` and a `text`. The assistant puts them in its prompt.
# - Say what you found with `get_stream_writer()({"summary": ..., "info": ...})`.
# - A memory outage must not stop the turn: carry on without memories.
#
# Try it: sign in as `ashwin`, say "hey" and ask for running shoes. The assistant already knows his sizes and brands.


# %%
async def recall_memories(state: AgentState):
    """
    Before the model runs, look up what we already know about the shopper. They are then in the prompt from the start, so the
    assistant does not have to ask for them. Two lookups, merged:

    - the memories closest in meaning to what they just said;
    - their durable preferences (sizes, brands, budget, what to avoid), found by type and never left to similarity, because a message
      such as "hey" or "show me shirts" would not match them.

    The two lookups do not depend on each other, so they run together. The same memory can come from both, so each one is kept
    once, and the list is capped. A memory outage must not stop the turn:
    it carries on without memories.
    """

    try:
        by_meaning = search_long_term_memory(user_id=state["user_id"], query=state["message"], limit=8)
        preferences = search_long_term_memory(user_id=state["user_id"], query="what the shopper likes, wears and wants to avoid", memory_type="shopper_preference", limit=10)
        by_meaning_found, preferences_found = await asyncio.gather(by_meaning, preferences)
        found = by_meaning_found + preferences_found
    except Exception:
        found = []

    memories_by_id = {}
    for memory in found:
        memories_by_id[memory["id"]] = memory
    memories = list(memories_by_id.values())[:10]

    texts = []
    for memory in memories:
        texts.append(memory["text"])
    get_stream_writer()({"summary": f"Used {plural(len(memories), 'thing')} I remember about you", "info": " | ".join(texts) or "Nothing found"})
    return {"long_term_memories": memories}


# %% [markdown]
# ## Exercise 6B (solved): load approved procedures for comparisons and returns
#
# **What to do:** choose the approved entries for the matched intent, discover them with `agent_playbooks.adiscover`, and return their
# text as `playbook`.
#
# - For `compare_products`, call `comparison_skill_key(state)` and pin the returned category Skill.
# - For `start_return`, pin `returns-handling`, `returns-policy`, and `refund-timing`.
# - FAQ entries already contain their answer. Load each Skill with `await agent_playbooks.askill(entry)`.
# - Join the prompt blocks and return them as `playbook`. Other intents need no playbook.
#
# First publish the Skills with `docker compose run --rm app python scripts/seed_skills.py`. Then find shoes and ask to compare the
# first two; the trace should show `compare-shoes`. For the fallback, compare products from mixed categories.


# %%
async def look_up_playbook(state: AgentState):
    """
    Fetch what the shop wants the model to follow for this request, from Agent Playbooks: the returns FAQ and the returns Skill for a
    return, or the compare Skill for a comparison. It is put in the prompt. For other requests there is nothing to fetch.
    """

    if state["intent"] == "compare_products":
        pinned = [comparison_skill_key(state)]
    elif state["intent"] == "start_return":
        pinned = ["returns-handling", "returns-policy", "refund-timing"]
    else:
        pinned = []
    if not pinned:
        get_stream_writer()({"summary": "No playbook needed", "info": "This intent has no approved procedure"})
        return {}

    try:
        discovery = await agent_playbooks.adiscover(state["message"], limit=5, pin=pinned)
        approved = discovery.pinned
        blocks = [entry.as_prompt() for entry in approved if entry.entry_type == "faq"]
        skills = await asyncio.gather(*(agent_playbooks.askill(entry) for entry in approved if entry.entry_type == "skill"))
        blocks.extend(skill.as_prompt() for skill in skills)
    except Exception:
        get_stream_writer()({"summary": "Playbook lookup unavailable", "info": "The assistant will continue without it"})
        return {}

    get_stream_writer()({"summary": f"Loaded {plural(len(blocks), 'playbook entry')}", "info": " · ".join(pinned)})
    return {"playbook": "\n\n".join(blocks)}

# %% [markdown]
# <details>
# <summary>Show solution</summary>
#
# ```python
# async def look_up_playbook(state: AgentState):
#     if state["intent"] == "compare_products":
#         pinned = [comparison_skill_key(state)]
#     elif state["intent"] == "start_return":
#         pinned = ["returns-handling", "returns-policy", "refund-timing"]
#     else:
#         pinned = []
#     if not pinned:
#         get_stream_writer()({"summary": "No playbook needed", "info": "This intent has no approved procedure"})
#         return {}
#
#     try:
#         discovery = await agent_playbooks.adiscover(state["message"], limit=5, pin=pinned)
#         approved = discovery.pinned
#         blocks = [entry.as_prompt() for entry in approved if entry.entry_type == "faq"]
#         skills = await asyncio.gather(*(agent_playbooks.askill(entry) for entry in approved if entry.entry_type == "skill"))
#         blocks.extend(skill.as_prompt() for skill in skills)
#     except Exception:
#         get_stream_writer()({"summary": "Playbook lookup unavailable", "info": "The assistant will continue without it"})
#         return {}
#
#     get_stream_writer()({"summary": f"Loaded {plural(len(blocks), 'playbook entry')}", "info": " · ".join(pinned)})
#     return {"playbook": "\n\n".join(blocks)}
# ```
#
# </details>


async def agent(state: AgentState):
    """
    One call to the model. The system prompt holds what we remember about the shopper (put there by `recall_memories`), the guidance
    from the playbook and the summary of the earlier conversation. The model answers, or asks for tools: if its reply asks for tools,
    the graph runs them and comes back here.
    """

    system_prompt = build_system_prompt(state["long_term_memories"], state["conversation_summary"], state["playbook"])
    response = await chat_model().bind_tools(tools).ainvoke([SystemMessage(system_prompt), *state["messages"]])

    if response.tool_calls:
        choices = []
        names = []
        for call in response.tool_calls:
            choices.append(STEPS[call["name"]]["choice"])
            names.append(call["name"])
        get_stream_writer()({"summary": " · ".join(choices), "info": "Tool: " + ", ".join(names)})
    else:
        get_stream_writer()({"summary": "Write the reply", "info": "The model answered"})
    return {"messages": [response]}
