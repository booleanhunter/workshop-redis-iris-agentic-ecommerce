"""What the assistant can do in the shop: search the products, look at the cart and the orders, and change the cart and the
orders by adding to the cart, placing an order and returning one.

The tools run for the shopper who is signed in. The shopper's id is filled in from the graph's state by `InjectedState`. It is not part of
what the model is shown, and the model cannot set it, so it cannot touch anyone else's cart or orders."""

from datetime import datetime, timezone
from typing import Annotated

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState
from pydantic import BaseModel, Field

from backend.modules.cart.domain.cart_service import add_to_cart, get_cart, remove_from_cart
from backend.modules.order.data.order_store import list_orders
from backend.modules.order.domain.order_service import place_order, start_return
from backend.modules.product.data.product_reader import load_product
from backend.modules.product.domain.product_filters import ProductFilters
from backend.modules.product.domain.product_search import search_products


class SearchProductsInput(BaseModel):
    query: str = Field(description='What the shopper is looking for, for example "navy shirt for work" or "something warm for winter"')
    max_price: int | None = Field(default=None, description="The most the shopper wants to pay, in rupees. Leave out when they gave no budget.")
    limit: int = Field(default=5, ge=1, le=20, description="How many products to return, from 1 to 20. Ask for more when the shopper wants to browse or compare.")


@tool(
    "search_products",
    args_schema=SearchProductsInput,
    description=(
        "Search the shop's products by what the shopper describes. It finds products by their words and by their meaning, so "
        "the shopper does not have to use the shop's own words. Use it whenever the shopper wants to find, compare or pick "
        "something to wear. It only returns products that are in stock, best match first."
    ),
)
async def search_products_tool(query: str, max_price: int | None = None, limit: int = 15) -> list[dict]:
    """Search the products and return the best matches that are in stock."""

    filters = ProductFilters(text=query, maximum_price=max_price, in_stock_only=True)
    page = await search_products(filters, limit=limit)

    for product in page.products:
        # The long write-up is for the product page. The model does not need it to pick products.
        product.pop("details", None)
    return page.products


# TODO (Context Gateway): once the Gateway can limit a caller to their own rows, its shopper tools can replace this one, because the
# cart is in the shopper's record. We write our own for now because the shopper's id must come from us and not from the model, and the
# Gateway's tools take any id.
@tool(
    "view_cart",
    description=(
        "Look at what is in the shopper's cart: each line with its name, brand, unit price, quantity and line total, how many "
        "items the cart holds and the total in rupees. Use it when the shopper asks about their cart or what they are about to buy."
    ),
)
async def view_cart_tool(*, user_id: Annotated[str, InjectedState("user_id")]) -> dict:
    """Read the cart of the shopper who is signed in."""

    return await get_cart(user_id)


def format_date(seconds: int) -> str:
    return datetime.fromtimestamp(seconds, tz=timezone.utc).strftime("%d %b %Y")


# TODO (Context Gateway): once the Gateway can limit a caller to their own rows, its order tools can replace this one. We write our
# own for now because the shopper's id must come from us and not from the model, and the Gateway's tools take any id.
@tool(
    "view_orders",
    description=(
        "Look at the shopper's orders, newest first. Each has its status, total, items, shipment (carrier, tracking number and "
        "delivery date) and its return, if there is one. Use it when the shopper asks where an order is, what they ordered, or "
        "whether something can be returned."
    ),
)
async def view_orders_tool(*, user_id: Annotated[str, InjectedState("user_id")]) -> list[dict]:
    """Read the orders of the shopper who is signed in. Each date is also written out, because the model cannot read a timestamp."""

    orders = await list_orders(user_id)

    for order in orders:
        order["placed_on"] = format_date(order["placed_at"])
        shipment = order.get("shipment")
        if shipment and "delivered_at" in shipment:
            shipment["delivered_on"] = format_date(shipment["delivered_at"])
        elif shipment:
            shipment["expected_on"] = format_date(shipment["expected_at"])
    return orders


class AddToCartInput(BaseModel):
    product_id: int = Field(description="The id of the product to add (its product_id from a search result)")
    user_id: Annotated[str, InjectedState("user_id")]


@tool(
    "add_to_cart",
    args_schema=AddToCartInput,
    description=(
        "Put one of a product in the shopper's cart. Call it again to add another one. Use it only when the shopper asks to add "
        "something to their cart. It fails when the product is sold out or not enough are left."
    ),
)
async def add_to_cart_tool(product_id: int, user_id: str) -> dict:
    """Add one of a product to the cart of the shopper who is signed in, and return the cart."""

    try:
        return await add_to_cart(user_id, product_id)
    except (LookupError, ValueError) as error:
        return {"error": str(error)}


class RemoveFromCartInput(BaseModel):
    product_id: int = Field(description="The id of the product to take out, as it is in the cart")
    user_id: Annotated[str, InjectedState("user_id")]


@tool(
    "remove_from_cart",
    args_schema=RemoveFromCartInput,
    description="Take a product out of the shopper's cart, however many of it there are. Use it only when the shopper asks to remove something.",
)
async def remove_from_cart_tool(product_id: int, user_id: str) -> dict:
    """Remove a product from the cart of the shopper who is signed in, and return the cart."""

    return await remove_from_cart(user_id, product_id)


@tool(
    "place_order",
    description=(
        "Place an order for everything that is in the shopper's cart, and empty the cart. Use it only when the shopper clearly "
        "asks to buy or order what is in their cart. It fails when the cart is empty."
    ),
)
async def place_order_tool(*, user_id: Annotated[str, InjectedState("user_id")]) -> dict:
    """Turn the cart of the shopper who is signed in into an order."""

    try:
        return await place_order(user_id)
    except ValueError as error:
        return {"error": str(error)}


class StartReturnInput(BaseModel):
    order_id: int = Field(description="The number of the order to return")
    reason: str = Field(description="Why the shopper is returning it, in their own words")
    user_id: Annotated[str, InjectedState("user_id")]


@tool(
    "start_return",
    args_schema=StartReturnInput,
    description=(
        "Start a return for one of the shopper's orders. Use it only when the shopper asks to return an order. Only an order that "
        "has been delivered can be returned, and only within 30 days of its delivery. It fails when the order cannot be returned."
    ),
)
async def start_return_tool(order_id: int, reason: str, user_id: str) -> dict:
    """Start a return for an order of the shopper who is signed in."""

    try:
        return await start_return(user_id, order_id, reason)
    except (LookupError, ValueError) as error:
        return {"error": str(error)}


class ProsAndCons(BaseModel):
    product_id: int = Field(description="The id of the product these points are about")
    pros: list[str] = Field(description="One to three short good points of this product for this shopper")
    cons: list[str] = Field(description="One to three short drawbacks of this product for this shopper. Say so when the data shows none.")


class ComparisonCriterion(BaseModel):
    name: str = Field(description='What is compared, for example "Best for" or "Value for money"')
    value_per_product: list[str] = Field(description='One short value for each product, in the same order as product_ids. Write "not in the data" when the product fields do not answer it.')


class FormatProductComparisonInput(BaseModel):
    product_ids: list[int] = Field(min_length=2, max_length=4, description="The ids of the two to four products compared, each once")
    criteria: list[ComparisonCriterion] = Field(description="The criteria of the comparison Skill, one for each")
    pros_and_cons: list[ProsAndCons] = Field(description="The good points and the drawbacks, one entry for each product")
    recommended_product_id: int = Field(description="The id of the product you recommend. It must be one of product_ids.")
    reasons_to_recommend: list[str] = Field(description="Two to four short reasons for the recommendation, in plain words")
    summary_for_shopper: str = Field(description="Two sentences for the shopper, in plain words")


@tool(
    "format_product_comparison",
    args_schema=FormatProductComparisonInput,
    description=(
        "Formats a comparison of 2 or more products you have already worked out, and shows it on the shopper's screen as a table with a recommendation. "
        "It does not compare anything itself: it only lays out the result you give it. So first do the comparison, by following "
        "the steps of the relevant comparison playbook for these products and using the criteria it lists, and decide the "
        "recommendation and the reasons yourself from the product details and what you remember about the shopper. Then pass the "
        "finished result to this tool, once."
    ),
)
async def format_product_comparison_tool(
    product_ids: list[int], criteria: list[ComparisonCriterion], pros_and_cons: list[ProsAndCons], recommended_product_id: int, reasons_to_recommend: list[str], summary_for_shopper: str
) -> dict:
    """Check the comparison, add what the page needs to show each product, and return it. The page shows it beside the chat."""

    if len(set(product_ids)) != len(product_ids):
        return {"error": "Each product can be compared only once."}
    if recommended_product_id not in product_ids:
        return {"error": "The recommended product must be one of the products compared."}

    products = []
    for product_id in product_ids:
        product = await load_product(product_id)
        if product is None:
            return {"error": f"There is no product with the id {product_id}."}
        # The long write-up is for the product page. The comparison does not need it.
        product.pop("details", None)
        products.append(product)

    checked_criteria = []
    for criterion in criteria:
        if len(criterion.value_per_product) != len(product_ids):
            return {"error": f"The criterion \"{criterion.name}\" needs one value for each of the {len(product_ids)} products, in the order of product_ids."}
        checked_criteria.append({"name": criterion.name, "value_per_product": criterion.value_per_product})

    for product in products:
        product_pros_and_cons = next((entry for entry in pros_and_cons if entry.product_id == product["product_id"]), None)
        product["pros"] = product_pros_and_cons.pros if product_pros_and_cons else []
        product["cons"] = product_pros_and_cons.cons if product_pros_and_cons else []

    return {"products": products, "criteria": checked_criteria, "recommended_product_id": recommended_product_id, "reasons_to_recommend": reasons_to_recommend, "summary_for_shopper": summary_for_shopper}


shop_tools = [search_products_tool, view_cart_tool, view_orders_tool, add_to_cart_tool, remove_from_cart_tool, place_order_tool, start_return_tool, format_product_comparison_tool]
