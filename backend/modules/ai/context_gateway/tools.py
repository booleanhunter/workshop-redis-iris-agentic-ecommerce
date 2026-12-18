# %% [markdown]
# # The Context Gateway's tools
#
# The Context Gateway makes the data in Redis available as tools. It generates the tools, and their definitions, automatically from a
# data model that describes the records in Redis. To see what the data model of this shop looks like, open `context-surface.json`.
# You do not write the tools: you look at what the Gateway made, and choose which of them the assistant may use.
#
# Why use it:
#
# - Your agent gets tools from many sources through one MCP connection.
# - You do not change your code every time your storage layer changes. The Gateway makes the tools again from the data model.
# - The tool names, arguments and descriptions come from the data model, so you do not write or keep them by hand.
#
# In this file:
#
# - **Exercise 5A:** see the tools the Gateway made.
# - **Exercise 5B:** choose the tools the assistant may use, and give them to it.


# %%
import logging

from redis_iris import ContextGateway
from redis_iris.context_gateway import ContextGatewaySettings
from redis_iris.integrations.langgraph import gateway_tools

from backend.config import config
from backend.modules.ai.context_gateway.tool_meta_helpers import adjust_tool_metadata
from backend.modules.ai.context_gateway.tool_table import show_tools

logger = logging.getLogger(__name__)


# %% [markdown]
# ## Initialize the Context Gateway
#
# The Redis Context Gateway client. It talks to your Gateway's MCP endpoint over HTTP.


# %%
gateway = ContextGateway(
    ContextGatewaySettings(
        url=config.context_gateway_url,
        gateway_id=config.context_gateway_id,
        api_key=config.context_gateway_api_key,
    )
)


# %% [markdown]
# ## Exercise 5A: see the tools the Gateway made
#
# **What to do:** ask the Gateway for all its tools, and show them as a table: the name, what the tool does, and the arguments it takes.
#
# Use it to see what the Gateway made from your data model, and to choose which tools the assistant may use.


# %%
def print_gateway_tools() -> None:
    """Ask the Gateway for all its tools, and show them as a table: the name, what the tool does, and the arguments it takes."""

    all_tools = gateway_tools(gateway)
    show_tools(all_tools)


# %% [markdown]
# Run it. In a notebook it is a table you can scroll, and you can open a tool to read what each of its arguments means. From a terminal,
# run `uv run python -m backend.modules.ai.context_gateway.tools`. The app does not run it when it starts.


# %%
if __name__ == "__main__":
    print_gateway_tools()


# %% [markdown]
# ## Prepare the tools for the model (optional)
#
# The Gateway makes the description and the schema of each tool from the data model, and they are not always enough for a model. Before
# the model sees the tools, you can adjust this metadata: for example, add a rule to a description, or the values a field accepts. The
# functions that do it are in `tool_meta_helpers.py`. You do not have to change anything to do the exercise.


# %%
def prepare_tools_for_model(tools: list) -> list:
    """
    Adjust the metadata of the tools (their descriptions and schemas) before the model sees them.

    This is optional. Edit `tool_meta_helpers.py` if the model uses a tool in the wrong way and you want to tell it how, in words.
    """

    return adjust_tool_metadata(tools)


# %% [markdown]
# ## Exercise 5B: expose the approved tools to the agent
#
# **What to do:** choose which of the Gateway's tools the assistant may use, and give them to it. Only the four that read the product
# catalog:
#
# - `shop__filter_product`
# - `shop__get_product_by_id`
# - `shop__summarize_product`
# - `shop__count_product`
#
# Put their names in the `product_catalog_tools` list. The rest of the function asks the Gateway for only those tools, and the app adds
# what it returns when it starts.
#
# Next try asking the agent:  "how many Nike products are there?", and look for the Context Gateway step.


# %%
def fetch_product_catalog_tools() -> list:
    """
    Ask the Gateway for only the tools the model may use: the ones that read the product catalog, which is public.

    The search tool is left out: its search is by words only, and the assistant has its own, which also searches by meaning.

    If the Gateway cannot be reached, the assistant carries on with its own tools.

    The tools are then adjusted for the model by `prepare_tools_for_model`.
    """

    # TODO start (Exercise 5B): list the names of the four product catalog tools the assistant may use.
    # Until you write this, the assistant gets no tools from the Gateway.

    product_catalog_tools = []

    # TODO end (Exercise 5B)

    try:
        tools = gateway_tools(gateway, allow=product_catalog_tools)
    except Exception:
        logger.exception("Could not fetch the product catalog tools from the Context Gateway")
        return []

    return prepare_tools_for_model(tools)


# %% [markdown]
# <details>
# <summary>Show solution</summary>
#
# ```python
# product_catalog_tools = ["shop__filter_product", "shop__get_product_by_id", "shop__summarize_product", "shop__count_product"]
# ```
#
# </details>
