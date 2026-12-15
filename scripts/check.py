"""
Checks that everything the workshop needs is reachable, before you start.

    uv run python scripts/check.py
"""

import asyncio
import os
import sys
import uuid

import httpx
from dotenv import load_dotenv
from redis.asyncio import Redis
from redis_iris import ContextGateway, lens
from redis_iris.agent_memory import AgentMemory
from redis_iris.agent_playbooks import AgentPlaybooks
from redis_iris.intent_router import IntentRouter

load_dotenv()

NEWEST_NEEDED_REDIS_VERSION = (8, 6, 2)

SETTING_NAMES = [
    "OPENAI_API_KEY",
    "REDIS_URL",
    "IRIS_AGENT_MEMORY_URL",
    "IRIS_AGENT_MEMORY_STORE_ID",
    "IRIS_AGENT_MEMORY_API_KEY",
    "IRIS_AGENT_PLAYBOOKS_URL",
    "IRIS_AGENT_PLAYBOOKS_PLAYBOOK_ID",
    "IRIS_AGENT_PLAYBOOKS_API_KEY",
    "IRIS_INTENT_ROUTER_URL",
    "IRIS_INTENT_ROUTER_ID",
    "IRIS_INTENT_ROUTER_API_KEY",
    "IRIS_CONTEXT_GATEWAY_URL",
    "IRIS_CONTEXT_GATEWAY_ID",
    "IRIS_CONTEXT_GATEWAY_API_KEY",
]
missing = [name for name in SETTING_NAMES if not os.environ.get(name)]
if missing:
    print(f"✗ Missing settings: {', '.join(missing)}. Copy .env.example to .env and fill it in, or set them as Codespaces secrets.")
    sys.exit(1)


async def check(label: str, run) -> bool:
    try:
        detail = await run()
        print(f"✓ {label}" + (f" ({detail})" if detail else ""))
        return True
    except Exception as error:
        print(f"✗ {label}: {error}")
        return False


async def check_openai() -> None:
    async with httpx.AsyncClient() as client:
        response = await client.get("https://api.openai.com/v1/models", headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"})
    if not response.is_success:
        raise RuntimeError(f"status {response.status_code}")


async def check_redis() -> str:
    redis = Redis.from_url(os.environ["REDIS_URL"])
    try:
        await redis.ping()
        version_text = (await redis.info("server"))["redis_version"]
        version = tuple(int(part) for part in version_text.split(".")[:3])
        if version < NEWEST_NEEDED_REDIS_VERSION:
            needed = ".".join(str(part) for part in NEWEST_NEEDED_REDIS_VERSION)
            raise RuntimeError(f"Redis {version_text} is too old: Agent Mesh needs {needed} or later")
        await redis.execute_command("FT._LIST")  # fails when Redis Query Engine is not on
        return f"Redis {version_text}"
    finally:
        await redis.aclose()


async def check_agent_memory() -> None:
    await AgentMemory.from_env().client.store_health_async()


async def check_agent_playbooks() -> None:
    await asyncio.to_thread(AgentPlaybooks.from_env().client.get_playbook_health)


async def check_intent_router() -> None:
    await asyncio.to_thread(IntentRouter.from_env().health)


async def check_context_gateway() -> str:
    # The gateway lists no tools until the shop's Context Surface exists (docs/setup/redis-context-gateway-setup.md)
    tools = await asyncio.to_thread(lambda: list(ContextGateway.from_env().tools()))
    return f"{len(tools)} tools" if tools else "reachable, but no tools yet: add the Context Surface"


async def check_lens() -> None:
    # One small trace, so you can see it in the Lens console
    def send_trace() -> None:
        lens.init()
        with lens.turn(f"check-{uuid.uuid4().hex[:8]}", user_id="check") as turn:
            turn.set_outcome("completed")
        if not lens.shutdown(timeout_millis=5_000):
            raise RuntimeError("Lens did not accept the trace within five seconds")

    await asyncio.to_thread(send_trace)


async def main() -> int:
    results = [
        await check("OpenAI key works", check_openai),
        await check("Redis database is reachable", check_redis),
        await check("Redis Agent Memory is reachable", check_agent_memory),
        await check("Redis Agent Playbooks is reachable", check_agent_playbooks),
        await check("Redis Intent Router is reachable", check_intent_router),
        await check("Redis Context Gateway is reachable", check_context_gateway),
    ]
    if os.environ.get("IRIS_LENS_ENDPOINT") and os.environ.get("IRIS_LENS_API_KEY"):
        results.append(await check("Redis Lens accepts a trace", check_lens))
    else:
        print("- Redis Lens is not set up, so it is skipped. It is optional.")
    return 0 if all(results) else 1


sys.exit(asyncio.run(main()))
