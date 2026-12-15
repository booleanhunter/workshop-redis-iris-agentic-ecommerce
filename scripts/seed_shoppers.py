"""
Fills the shop's shoppers and their past orders. Run seed_products.py first: the past orders are of products in the shop.

  - The shoppers and their past orders come from data/shoppers.json. A shopper is one record, with an empty cart. Each past
    order is a record of its own, holding its item, what happened to it (its events), its shipment and, for a returned one,
    its return. The orders get a search index.

Safe to run again, and quick: it puts the shoppers back as they began, with empty carts and only their past orders, and
rebuilds the orders' search index. Orders the app has placed since stay in Redis.

    uv run python scripts/seed_shoppers.py
"""

import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))  # so this file can import `backend` when it is run directly

from redis.asyncio import Redis

from backend.config import config
from backend.modules.order.data.order_index import create_order_index

DATA_DIRECTORY = Path(__file__).parent.parent / "data"

CARRIERS = ["ParcelPoint", "SwiftShip"]
DAY_IN_SECONDS = 24 * 3600
PLACED_HOUR_IN_SECONDS = 10 * 3600


async def read_products(redis: Redis, product_ids: set[int]) -> dict[int, dict]:
    """What the past orders need to know about the products they hold."""

    products = {}
    for product_id in sorted(product_ids):
        found = await redis.json().get(f"shop:product:{product_id}", "$.name", "$.brand", "$.price", "$.image_url")
        if not found:
            raise SystemExit(f"✗ Product {product_id} is not in the shop yet: run scripts/seed_products.py first.")
        products[product_id] = {"product_id": product_id, **{path.removeprefix("$."): values[0] for path, values in found.items()}}
    return products


def to_seconds(date: str, extra_seconds: int = 0) -> int:
    return int(datetime.fromisoformat(date).replace(tzinfo=timezone.utc).timestamp()) + extra_seconds


def order_events(status: str, placed_at: int) -> list[dict]:
    """What happened to a past order, from when it was placed up to where it stands now."""

    steps = [
        ("placed", 0, "Order placed"),
        ("confirmed", 3600, "Order confirmed"),
        ("packed", DAY_IN_SECONDS, "Packed at the warehouse"),
        ("shipped", 2 * DAY_IN_SECONDS, "Handed to the carrier"),
        ("delivered", 5 * DAY_IN_SECONDS, "Delivered"),
    ]
    reached = {"shipped": 4, "delivered": 5, "returned": 5}[status]
    events = [{"status": name, "at": placed_at + offset, "note": note} for name, offset, note in steps[:reached]]
    if status == "returned":
        events += [
            {"status": "return_requested", "at": placed_at + 8 * DAY_IN_SECONDS, "note": "Return requested: It did not suit me"},
            {"status": "refunded", "at": placed_at + 12 * DAY_IN_SECONDS, "note": "Refund sent to the original payment method"},
        ]
    return events


def shopper_record(shopper: dict) -> dict:
    """The shopper's record: who they are, and an empty cart."""

    return {"user_id": shopper["id"], "name": shopper["name"], "gender": shopper["gender"], "cart": {"items": []}}


def order_records(shopper: dict, products_by_id: dict[int, dict]) -> dict[str, dict]:
    """The shopper's past orders, by the key each is written to. An order holds its item, what happened to it, its shipment
    and, if it came back, its return."""

    records = {}
    for past_order in shopper["past_orders"]:
        order_id = past_order["order_id"]
        product = products_by_id[past_order["product_id"]]
        placed_at = to_seconds(past_order["date"], PLACED_HOUR_IN_SECONDS)

        order = {
            "order_id": order_id,
            "user_id": shopper["id"],
            "status": past_order["status"],
            "item_count": 1,
            "total": product["price"],
            "placed_at": placed_at,
            "items": [
                {
                    "product_id": product["product_id"],
                    "name": product["name"],
                    "brand": product["brand"],
                    "unit_price": product["price"],
                    "quantity": 1,
                    "image_url": product["image_url"],
                    "line_total": product["price"],
                }
            ],
            "events": order_events(past_order["status"], placed_at),
            "shipment": {
                "carrier": CARRIERS[order_id % len(CARRIERS)],
                "tracking_number": f"TRK{order_id:08d}",
                "status": "shipped" if past_order["status"] == "shipped" else "delivered",
                "expected_at": placed_at + 5 * DAY_IN_SECONDS,
            },
        }
        if past_order["status"] != "shipped":
            order["shipment"]["delivered_at"] = placed_at + 5 * DAY_IN_SECONDS
        if past_order["status"] == "returned":
            order["return"] = {
                "status": "refunded",
                "reason": "It did not suit me",
                "refund_amount": product["price"],
                "requested_at": placed_at + 8 * DAY_IN_SECONDS,
            }
        records[f"shop:order:{order_id}"] = order
    return records


async def main() -> int:
    shoppers = json.loads((DATA_DIRECTORY / "shoppers.json").read_text())["shoppers"]

    redis = Redis.from_url(config.redis_url, decode_responses=True)
    try:
        product_ids = {past_order["product_id"] for shopper in shoppers for past_order in shopper["past_orders"]}
        products_by_id = await read_products(redis, product_ids)

        orders = 0
        for shopper in shoppers:
            await redis.json().set(f"shop:shopper:{shopper["id"]}", "$", shopper_record(shopper))
            for key, order in order_records(shopper, products_by_id).items():
                await redis.json().set(key, "$", order)
                orders += 1
        await create_order_index(redis)
        print(f"Wrote {', '.join(shopper['id'] for shopper in shoppers)} with empty carts, and their {orders} past orders, with the orders' search index.")
        return 0
    finally:
        await redis.aclose()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
