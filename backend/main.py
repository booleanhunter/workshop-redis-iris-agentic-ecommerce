"""The app: the shop's API, the product photos, and the front end.

    uv run uvicorn backend.main:app --reload --port 3000
"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from redis_iris import lens

from backend.lib.redis_client import redis_client
from backend.modules.ai.agent_workflow.index import start_agent
from backend.modules.cart.api.cart_routes import router as cart_router
from backend.modules.chat.api.chat_routes import router as chat_router
from backend.modules.order.api.order_routes import router as order_router
from backend.modules.product.api.product_routes import router as product_router

FRONTEND_DIRECTORY = Path(__file__).parent.parent / "frontend"



@asynccontextmanager
async def lifespan(app: FastAPI):
    lens.init()
    try:
        await start_agent()
        yield
    finally:
        lens.shutdown(timeout_millis=5_000)


app = FastAPI(title="Workshop: Redis Iris e-commerce", lifespan=lifespan)
app.include_router(product_router)
app.include_router(cart_router)
app.include_router(order_router)
app.include_router(chat_router)


@app.get("/api/health")
async def health() -> dict:
    """Tells whether the app can reach Redis."""

    return {"redis": await redis_client.ping()}


# Last, because it answers every address the routes above did not
app.mount("/", StaticFiles(directory=FRONTEND_DIRECTORY, html=True), name="frontend")
