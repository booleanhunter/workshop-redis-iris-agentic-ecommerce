"""The settings the app reads from the environment (see .env.example)."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def required(name: str) -> str:
    """The value of an environment variable. Stops the app with a clear message when it is not set."""

    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing {name}. Copy .env.example to .env and fill it in, or set it as a Codespaces secret.")
    return value


class Config:
    port = int(os.environ.get("PORT", 3000))

    # The products and their photos: a folder for each product, in data/dataset/products
    dataset_directory = Path(os.environ.get("DATASET_DIRECTORY", Path(__file__).parent.parent / "data" / "dataset"))

    # The model
    openai_api_key = required("OPENAI_API_KEY")
    chat_model = os.environ.get("CHAT_MODEL", "gpt-4.1-mini")
    embedding_model = os.environ.get("EMBEDDING_MODEL", "text-embedding-3-small")
    embedding_dimensions = int(os.environ.get("EMBEDDING_DIMENSIONS", 1536))

    # Redis: the catalogue, the carts and orders, and the Agent Mesh streams
    redis_url = required("REDIS_URL")

    # Redis Iris
    agent_memory_url = required("IRIS_AGENT_MEMORY_URL")
    agent_memory_store_id = required("IRIS_AGENT_MEMORY_STORE_ID")
    agent_memory_api_key = required("IRIS_AGENT_MEMORY_API_KEY")

    agent_playbooks_url = required("IRIS_AGENT_PLAYBOOKS_URL")
    agent_playbooks_playbook_id = required("IRIS_AGENT_PLAYBOOKS_PLAYBOOK_ID")
    agent_playbooks_api_key = required("IRIS_AGENT_PLAYBOOKS_API_KEY")

    intent_router_url = required("IRIS_INTENT_ROUTER_URL")
    intent_router_id = required("IRIS_INTENT_ROUTER_ID")
    intent_router_api_key = required("IRIS_INTENT_ROUTER_API_KEY")

    context_gateway_url = required("IRIS_CONTEXT_GATEWAY_URL")
    context_gateway_id = required("IRIS_CONTEXT_GATEWAY_ID")
    context_gateway_api_key = required("IRIS_CONTEXT_GATEWAY_API_KEY")

    # Redis Lens is optional. The shop runs without it, and traces are sent once the endpoint is set.
    lens_endpoint = os.environ.get("IRIS_LENS_ENDPOINT")
    lens_api_key = os.environ.get("IRIS_LENS_API_KEY")
    lens_agent_id = os.environ.get("IRIS_LENS_AGENT_ID", "redis-iris-shop-assistant")


config = Config()
