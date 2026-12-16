"""
Turning what the tools return into the wording of a step and into what the page shows next to the chat. `process_tool_call`
(`tools/middleware.py`) uses these after each tool call.
"""


def plural(count: int, word: str) -> str:
    """For example "1 product" and "3 products"."""

    if count == 1:
        return f"{count} {word}"
    return f"{count} {word}s"


# What the Gateway returns for a product is the whole stored record. The model and the page do not need the vector or the long write-up.
HEAVY_FIELDS = ["embedding", "details"]


def without_heavy_fields(value):
    """The same data without the fields in HEAVY_FIELDS, at any depth."""

    if isinstance(value, list):
        return [without_heavy_fields(item) for item in value]
    if isinstance(value, dict):
        return {key: without_heavy_fields(item) for key, item in value.items() if key not in HEAVY_FIELDS}
    return value


def describe_result(tool_name: str, arguments: dict, result) -> tuple[str, str]:
    """What a tool's step says it did, once it has finished: a summary for the shopper, and the details for a developer."""

    if isinstance(result, dict) and "error" in result:
        return "That did not work", result["error"]

    if tool_name == "search_products":
        found = plural(len(result), "product")
        details = f"query={arguments.get('query')}"
        if arguments.get("max_price"):
            details += f", max_price={arguments['max_price']}"
        return f"Found {found}", f"{details}, in stock only: returned {found}"

    if tool_name in ("view_cart", "add_to_cart", "remove_from_cart"):
        items = plural(result["item_count"], "item")
        return f"{items} in your cart", f"The cart of the signed-in shopper: {items}, total ₹{result['total']}"

    if tool_name == "place_order":
        return f"Order #{result['order_id']} placed", f"Created the order from the cart: total ₹{result['total']}"

    if tool_name == "start_return":
        return f"Return started for order #{result['order_id']}", f"Marked the order returned: refund ₹{result['return']['refund_amount']}"

    if tool_name == "save_memory":
        return "Saved", f"Saved as a shopper_preference memory: {arguments.get('fact')}"

    if tool_name == "shop__filter_product":
        found = plural(len(result["results"]), "product")
        return f"Found {found}", f"{arguments}: {found} of {result['total_count']}"

    if tool_name == "shop__get_product_by_id":
        return f"Found {result['name']}", f"id={arguments.get('id')}"

    if tool_name == "shop__count_product":
        return "Counted the products", f"{arguments}: {result}"

    if tool_name == "shop__summarize_product":
        return f"Worked out the {arguments.get('function')} of {arguments.get('field')}", f"{arguments}: {len(result['groups'])} groups"

    if tool_name == "format_product_comparison":
        recommended = next(product for product in result["products"] if product["product_id"] == result["recommended_product_id"])
        compared = plural(len(result["products"]), "product")
        return f"Compared {compared}", f"Showed {compared} side by side on {plural(len(result['criteria']), 'criterion')}: recommended {recommended['name']}"

    orders = plural(len(result), "order")
    return f"Found {orders}", f"Read the orders of the signed-in shopper: {orders}"


def to_attachment(tool_name: str, arguments: dict, result) -> dict | None:
    """What the page shows next to the chat for what a tool found or did: products, the cart, orders, or a comparison. None when there is
    nothing to show, such as when the tool failed."""

    if isinstance(result, dict) and "error" in result:
        return None
    if tool_name == "search_products":
        return {"type": "products", "data": {"query": arguments.get("query"), "max_price": arguments.get("max_price"), "products": result}}
    if tool_name in ("view_cart", "add_to_cart", "remove_from_cart"):
        return {"type": "cart", "data": result}
    if tool_name == "place_order":
        return {"type": "order", "data": {"order": result, "title": "Order placed"}}
    if tool_name == "start_return":
        return {"type": "order", "data": {"order": result, "title": "Return started"}}
    if tool_name == "view_orders":
        return {"type": "orders", "data": {"orders": result}}
    if tool_name == "format_product_comparison":
        return {"type": "comparison", "data": result}
    if tool_name == "shop__filter_product":
        return {"type": "products", "data": {"query": None, "max_price": None, "products": result["results"]}}
    if tool_name == "shop__get_product_by_id":
        return {"type": "products", "data": {"query": None, "max_price": None, "products": [result]}}
    return None
