"""
Guidance for the model, added to the tools the Gateway makes: their descriptions, and a few defaults.

The Gateway makes each tool from the data model, so that any agent can use it. Every app also has its own assistant, its own data and its
own questions, and a model uses the tools better when it is told a little about them. For example: how to count the products that match
a condition, or which values a field accepts. That is what this file adds, in our own copy of the tools.

The Gateway itself is not changed. You do not need to read or change this file to do the exercises.
"""

import functools
import json
from pathlib import Path

DATA_MODEL_FILE = Path(__file__).parent / "context-surface.json"

# A tool's description is cut at 1024 characters, so the allowed values of the last fields of the product do not fit in it.
PRODUCT_FIELDS_WITH_ALLOWED_VALUES = ["usage", "season"]

# A tool that groups its results (by brand, for example) returns 10 groups unless it is asked for more, sorted by name. The assistant
# cannot find the biggest group in a list that is cut short, so it always asks for the most the Gateway allows.
MOST_GROUPS_THE_GATEWAY_ALLOWS = 100


def adjust_tool_metadata(tools: list) -> list:
    """Adjust each of the tools the Gateway made, and return them."""

    for tool in tools:
        remove_all_of_from_schema(tool)

        if tool.name == "shop__count_product":
            explain_how_to_count(tool)
            always_ask_for_all_groups(tool)

        if tool.name == "shop__summarize_product":
            explain_groups(tool)
            always_ask_for_all_groups(tool)

        if tool.name == "shop__filter_product":
            add_allowed_values_and_total_count(tool)

    return tools


def remove_all_of_from_schema(tool) -> None:
    """
    OpenAI does not accept `allOf` at the top of a tool's schema, and shop__count_product has one (a rule about when `field` is needed).

    We take it out of our copy: the Gateway still checks the rule when the tool is called. Taking it out also hides the rule from the
    model, which then sends `field` with `count` and is refused. So explain_how_to_count tells the model the rule in words.
    """

    tool.args_schema.pop("allOf", None)


def explain_how_to_count(tool) -> None:
    """Tell the model the rules of the count tool, and how to count the products that match a condition, which this tool cannot do."""

    tool.description += (
        "\n\nRules for the arguments: 'field' is only for function 'count_distinct', where it is required. With function 'count', never "
        "send 'field'. "
        "This tool takes no filter. To count the products that match a condition, such as a brand, call shop__filter_product with "
        "that condition and 'limit' 1, and read 'total_count' from its answer. "
        "To count products for each brand, category and so on, use function 'count' with 'group_by' (not 'field') set to that name: "
        "without 'group_by' you only get one total. For the most, the fewest or the top, always set 'group_by'. "
        "The answer always has the first 100 groups, sorted by name, not by size, whatever 'limit' you send, "
        "so pick the largest or the smallest counts yourself from that list."
    )


def explain_groups(tool) -> None:
    """Tell the model how the groups of the summarize tool are returned."""

    tool.description += (
        "\n\nWith 'group_by', the answer always has the first 100 groups, sorted by name, not by size, whatever 'limit' or 'offset' "
        "you send. For the highest or the lowest, pick them yourself from that list."
    )


def always_ask_for_all_groups(tool) -> None:
    """
    Whatever 'limit' and 'offset' the model sends, ask the Gateway for the first 100 groups.

    The model often sends the default of 10, or the number it wants in its answer, such as 3 for "the top 3 brands". It then sees only the
    first groups by name, and answers wrongly from them. The model still sees both arguments: the description says they are not used.
    """

    original_coroutine = tool.coroutine
    original_function = tool.func

    @functools.wraps(original_coroutine)
    async def ask_for_all_groups_async(*args, **arguments):
        arguments["limit"] = MOST_GROUPS_THE_GATEWAY_ALLOWS
        arguments["offset"] = 0
        return await original_coroutine(*args, **arguments)

    @functools.wraps(original_function)
    def ask_for_all_groups(*args, **arguments):
        arguments["limit"] = MOST_GROUPS_THE_GATEWAY_ALLOWS
        arguments["offset"] = 0
        return original_function(*args, **arguments)

    tool.coroutine = ask_for_all_groups_async
    tool.func = ask_for_all_groups


def add_allowed_values_and_total_count(tool) -> None:
    """
    Add what the model needs to filter products correctly, and what the description of the tool does not show.

    The allowed values come from the data model, so they cannot drift from it.
    """

    allowed_values = read_allowed_values("Product", PRODUCT_FIELDS_WITH_ALLOWED_VALUES)

    parts = []
    for field_name, values in allowed_values.items():
        parts.append(f"{field_name}: {', '.join(values)}")

    tool.description += (
        "\n\nAllowed values, which the list above may not show in full. " + "; ".join(parts) + ". "
        "Use only these values for these fields. "
        "The answer has 'total_count', the number of products that match: read it to count them."
    )


def read_allowed_values(entity_name: str, field_names: list[str]) -> dict[str, list[str]]:
    """Read the allowed values of some fields of one entity from the data model."""

    data_model = json.loads(DATA_MODEL_FILE.read_text())

    allowed_values = {}
    for entity in data_model["entities"]:
        if entity["name"] != entity_name:
            continue

        for field in entity["fields"]:
            if field["name"] in field_names and field.get("allowed_values"):
                allowed_values[field["name"]] = field["allowed_values"]

    return allowed_values
