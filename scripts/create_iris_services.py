"""
Sets up the shop on Redis Cloud, and fills in your .env. It is the scripted version of the guides in docs/setup/.

It does these steps, in order:

  1. creates the Redis database, with the Redis Cloud REST API (skipped when you pass --database-id);
  2. creates the Agent Memory service, and adds the shopper_preference memory type;
  3. creates the Intent Router;
  4. creates the Agent Playbooks;
  5. creates the Context Gateway, and adds the shop as its Context Surface.

Steps 2 to 5 use the `iris` command line tool that comes with the redis-iris package. Each one writes the URL, the ID and the
key of its service into your .env, and never prints a key.

What it does not do: it does not create a subscription (you pass the ID of one you already have, so it never buys anything), and
it does not set up Lens, which has no command line tool. Your OpenAI key is yours to add.

It needs these two keys in your .env (Redis Cloud console, Access Management, API Keys):

    REDIS_API_ACCOUNT_KEY   the API account key
    REDIS_API_USER_KEY      the API user key

Try it first. --dry-run prints every call and sends nothing:

    uv run python scripts/create_iris_services.py --subscription-id 123456 --dry-run
    uv run python scripts/create_iris_services.py --subscription-id 123456

On the free plan, create the database in the console first. A free plan allows only one database, and the console makes it together
with its subscription, so this script cannot add another. Copy its endpoint and password into REDIS_URL in your .env, and pass the
database's ID instead of the subscription's:

    uv run python scripts/create_iris_services.py --database-id 14834452 --dry-run
    uv run python scripts/create_iris_services.py --database-id 14834452

The free plan holds 30 MB, which is less than the shop needs. Load fewer products into it:
uv run python scripts/seed_products.py --limit 370

Running it again is safe for the services, which it reuses when they have the same name. The database step is not: once the
database exists, run it again with --database-id.
"""

import argparse
import json
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path

import httpx
from dotenv import dotenv_values, load_dotenv

PROJECT_FOLDER = Path(__file__).parent.parent
CONFIG_FOLDER = Path(__file__).parent / "iris_config"
ENV_FILE = PROJECT_FOLDER / ".env"
CONTEXT_SURFACE_FILE = PROJECT_FOLDER / "backend" / "modules" / "ai" / "context_gateway" / "context-surface.json"

REDIS_CLOUD_API = "https://api.redislabs.com/v1"
SECONDS_BETWEEN_CHECKS = 5
MOST_SECONDS_TO_WAIT = 600

# While a service starts, its state is checked every few seconds: often at first, then less often
SECONDS_BETWEEN_STATE_CHECKS_AT_FIRST = 5
SECONDS_BETWEEN_STATE_CHECKS_LATER = 10
SECONDS_OF_QUICK_CHECKS = 60
MOST_SECONDS_TO_WAIT_FOR_A_SERVICE = 600
# A new service can take a moment to show up. Keep asking for this long before saying it never appeared.
SECONDS_TO_WAIT_FOR_A_SERVICE_TO_APPEAR = 60
# Outside a terminal there is no line to update, so a "still waiting" line is printed this often
SECONDS_BETWEEN_PROGRESS_LINES = 30

TOTAL_STEPS = 5

# The settings of the four services. This script creates the services and writes these into .env,
# so whatever .env says about them before the run (such as the placeholders from .env.example) is ignored.
SERVICE_SETTINGS = [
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
# A value longer than this is shortened when a command is printed, so the log stays readable. The command itself is not changed.
LONGEST_VALUE_TO_PRINT = 60


def read_arguments() -> argparse.Namespace:
    """Read what you typed after the script's name."""

    parser = argparse.ArgumentParser(description="Set up the shop on Redis Cloud and fill in .env.")
    parser.add_argument("--subscription-id", type=int, help="the Essentials subscription to create the database in")
    parser.add_argument("--database-id", type=int, help="use this database, and skip creating one (REDIS_URL must already be in .env)")
    parser.add_argument("--name", default="redis-iris-shop", help="the name for the database and for every service")
    parser.add_argument("--dry-run", action="store_true", help="print every call and send nothing")
    return parser.parse_args()


def fail(message: str) -> None:
    """Stop with a message."""

    print(f"✗ {message}")
    sys.exit(1)


def print_step(number: int, title: str) -> None:
    """Print a heading for a step."""

    print(f"\nStep {number} of {TOTAL_STEPS}: {title}")


def shorten(value: str) -> str:
    """A long value, such as the exclusion text, is shown by its first words and its length."""

    if len(value) <= LONGEST_VALUE_TO_PRINT:
        return value
    return f'"{value[:40]}..." ({len(value)} characters)'


def describe_command(arguments: list[str]) -> list[str]:
    """
    The lines to print for an `iris` command: the command on the first line, and each option on a line of its own.
    An option takes at most one value. Any other word is part of the command, such as `upstream list` or a store's ID.
    """

    words = []
    option_lines = []
    position = 0

    while position < len(arguments):
        argument = arguments[position]
        position += 1
        if not argument.startswith("--"):
            words.append(argument)
            continue

        next_is_value = position < len(arguments) and not arguments[position].startswith("--")
        if next_is_value:
            option_lines.append(f"    {argument} {shorten(arguments[position])}")
            position += 1
        else:
            option_lines.append(f"    {argument}")

    return ["iris " + " ".join(words)] + option_lines


# ---------- step 1: the Redis database, with the Redis Cloud REST API ----------


def wait_for_task(client: httpx.Client, task_id: str) -> dict:
    """Redis Cloud does the work in the background. Check the task until it is finished, and return it."""

    waited = 0
    while waited < MOST_SECONDS_TO_WAIT:
        task = client.get(f"/tasks/{task_id}").raise_for_status().json()
        status = task["status"]
        if status == "processing-completed":
            return task
        if status == "processing-error":
            error = task["response"].get("error")
            if "REACHED_MAX_DATABASES_COUNT" in str(error):
                fail("This subscription cannot hold another database (a free plan allows one). Use the database it already has: pass --database-id.")
            fail(f"Redis Cloud could not finish the task: {error}")
        time.sleep(SECONDS_BETWEEN_CHECKS)
        waited += SECONDS_BETWEEN_CHECKS
    fail("The database was not ready after ten minutes. Look at it in the Redis Cloud console.")
    return {}


def create_database(arguments: argparse.Namespace, account_key: str, user_key: str) -> str:
    """Create the database, wait until it is ready, and write REDIS_URL into .env. Returns the database's ID, as text."""

    if arguments.subscription_id is None:
        fail("Pass --subscription-id: the ID of your Essentials subscription (or --database-id, to use a database you already have).")

    password = secrets.token_hex(16)
    request_body = {"name": arguments.name, "protocol": "stack", "password": password}
    path = f"/fixed/subscriptions/{arguments.subscription_id}/databases"

    if arguments.dry_run:
        print(f"  would send: POST {REDIS_CLOUD_API}{path}")
        print(f"      body: {json.dumps({**request_body, 'password': '<generated>'})}")
        print("  then wait for the task, read the database's public endpoint, and write REDIS_URL into .env")
        return "<database-id>"

    headers = {"x-api-key": account_key, "x-api-secret-key": user_key}
    with httpx.Client(base_url=REDIS_CLOUD_API, headers=headers, timeout=30) as client:
        created = client.post(path, json=request_body).raise_for_status().json()
        task = wait_for_task(client, created["taskId"])
        database_id = task["response"]["resourceId"]

        database_path = f"{path}/{database_id}"
        database = client.get(database_path).raise_for_status().json()

    endpoint = database["publicEndpoint"]
    write_env_values({"REDIS_URL": f"redis://default:{password}@{endpoint}"})
    print(f"  ✓ Database {arguments.name} (ID {database_id}) is ready. REDIS_URL is in .env.")
    return str(database_id)


# ---------- steps 2 to 5: the Iris services, with the iris command line tool ----------


def write_env_values(values: dict[str, str]) -> None:
    """Add or replace these settings in .env, and keep every other line as it is."""

    lines = []
    if ENV_FILE.exists():
        lines = ENV_FILE.read_text().splitlines()

    for name, value in values.items():
        new_line = f"{name}={value}"
        found = False
        for position, line in enumerate(lines):
            if line.startswith(f"{name}="):
                lines[position] = new_line
                found = True
        if not found:
            lines.append(new_line)

    ENV_FILE.write_text("\n".join(lines) + "\n")


def run_iris(arguments: list[str], dry_run: bool, cloud_environment: dict[str, str]) -> str:
    """Run one `iris` command, and return what it printed. In a dry run it only prints the command."""

    command = [sys.executable, "-m", "redis_iris", *arguments]
    lines = describe_command(arguments)
    label = "would run:" if dry_run else "running:"
    print(f"  {label} {lines[0]}")
    for line in lines[1:]:
        print(f"  {line}")
    if dry_run:
        return ""

    settings_before = dotenv_values(ENV_FILE)
    started = time.monotonic()
    result = subprocess.run(command, env=cloud_environment, cwd=PROJECT_FOLDER, capture_output=True, text=True)
    seconds = round(time.monotonic() - started)

    if result.returncode != 0:
        fail(f"iris stopped with an error after {seconds}s:\n{result.stdout}{result.stderr}")

    message = f"  ✓ done in {seconds}s"
    if "--write-env" in arguments:
        settings_after = dotenv_values(ENV_FILE)
        changed = [name for name, value in settings_after.items() if settings_before.get(name) != value]
        if changed:
            message += ". Wrote to .env: " + ", ".join(changed)
    print(message)
    return result.stdout


def read_state(output: str) -> str | None:
    """The state of a service, from the output of `iris --json <service> service show`. None when the output has no state."""

    data = json.loads(output)
    if isinstance(data, dict):
        state = data.get("state") or data.get("status")
        if state:
            return str(state).upper()
    return None


def show_progress(label: str, state: str, seconds: int, state_changed: bool, seconds_since_last_line: float) -> bool:
    """
    Tell the user the service is still starting. In a terminal one line is rewritten in place. Anywhere else, a line is printed when
    the state changes and every so often. Returns True when a line was printed.
    """

    if sys.stdout.isatty():
        print(f"\r  {label}: {state}... {seconds}s", end="", flush=True)
        return True

    if state_changed or seconds_since_last_line >= SECONDS_BETWEEN_PROGRESS_LINES:
        print(f"  {label}: {state} ({seconds}s)")
        return True
    return False


def wait_until_ready(label: str, command: str, service_id: str, cloud_environment: dict[str, str]) -> None:
    """
    Check the service's state until it is READY. Stop at once when it fails or never appears, and say which. The only fixed limit is
    a long one, as a safety net.
    """

    started = time.monotonic()
    last_line_at = started
    last_state = None

    def stop(message: str) -> None:
        """Stop with a message. In a terminal, first end the line that shows the progress."""

        if sys.stdout.isatty() and last_state is not None:
            print()
        fail(message)

    while True:
        seconds = round(time.monotonic() - started)
        command_line = [sys.executable, "-m", "redis_iris", "--json", command, "service", "show", service_id]
        result = subprocess.run(command_line, env=cloud_environment, cwd=PROJECT_FOLDER, capture_output=True, text=True)

        if result.returncode == 0:
            state = read_state(result.stdout)
            if state is None:
                print(f"\n  ! Could not read the state of the {label}, so I am not waiting for it.")
                return
        else:
            reply = (result.stdout + result.stderr).lower()
            if "404" not in reply and "not found" not in reply:
                stop(f"Could not ask for the state of the {label}:\n{result.stdout}{result.stderr}")
            if seconds >= SECONDS_TO_WAIT_FOR_A_SERVICE_TO_APPEAR:
                stop(f"The {label} ({service_id}) was created but never appeared after {seconds}s. Look at it in the Redis Cloud console.")
            state = "NOT FOUND YET"

        if state == "READY":
            if sys.stdout.isatty() and last_state is not None:
                print()
            print(f"  ✓ {label} is READY after {seconds}s")
            return
        if any(word in state for word in ("FAIL", "ERROR", "DELETE")):
            stop(f"The {label} ({service_id}) is in state {state} after {seconds}s. Look at it in the Redis Cloud console.")
        if seconds >= MOST_SECONDS_TO_WAIT_FOR_A_SERVICE:
            stop(f"The {label} ({service_id}) was still {state} after {seconds}s. Look at it in the Redis Cloud console.")

        printed = show_progress(label, state, seconds, state != last_state, time.monotonic() - last_line_at)
        if printed:
            last_line_at = time.monotonic()
        last_state = state

        seconds_to_sleep = SECONDS_BETWEEN_STATE_CHECKS_AT_FIRST if seconds < SECONDS_OF_QUICK_CHECKS else SECONDS_BETWEEN_STATE_CHECKS_LATER
        time.sleep(seconds_to_sleep)


def read_env_value(name: str) -> str:
    """Read one setting from .env. In a dry run the service does not exist yet, so a placeholder stands in."""

    return dotenv_values(ENV_FILE).get(name) or f"<{name}>"


def wait_for_service(label: str, command: str, id_setting: str, dry_run: bool, cloud_environment: dict[str, str]) -> None:
    """Wait until the service that was just created is READY. Its ID is in .env, where the create command wrote it."""

    if dry_run:
        print(f"  would wait until the {label} is READY")
        return
    wait_until_ready(label, command, read_env_value(id_setting), cloud_environment)


def set_up_agent_memory(name: str, database_id: str, dry_run: bool, cloud_environment: dict[str, str]) -> None:
    """Create the Agent Memory service with the settings from docs/setup, and add the shopper_preference memory type."""

    print_step(2, "Agent Memory")
    exclusions = (CONFIG_FOLDER / "exclusions.txt").read_text().strip()
    run_iris(
        [
            "agent-memory", "service", "create",
            "--name", name,
            "--database-id", database_id,
            "--short-term-ttl", "1d",
            "--long-term-ttl", "365d",
            "--extraction-cadence", "60s",
            "--summarize",
            "--summarize-after", "6",
            "--keep-recent", "2",
            "--exclusions-prompt", exclusions,
            "--write-env", ".env",
            "--reuse",
        ],
        dry_run,
        cloud_environment,
    )

    store_id = read_env_value("IRIS_AGENT_MEMORY_STORE_ID")
    existing_types = run_iris(["agent-memory", "memory-types", "list", store_id], dry_run, cloud_environment)
    if "shopper_preference" in existing_types:
        print("  ✓ The shopper_preference memory type is already there")
        return
    memory_type_file = (CONFIG_FOLDER / "shopper_preference.json").relative_to(PROJECT_FOLDER)
    run_iris(["agent-memory", "memory-types", "create", store_id, "--from", str(memory_type_file)], dry_run, cloud_environment)


def intent_router_url(dry_run: bool) -> str:
    """Build the Intent Router URL from the Agent Memory URL. Both live on the same host, with a different first part.

    The iris command line tool cannot look this URL up for a new router, but it needs it before it creates the router.
    """

    agent_memory_url = read_env_value("IRIS_AGENT_MEMORY_URL")
    agent_memory_start = "https://agent-memory."
    if agent_memory_url.startswith(agent_memory_start):
        return "https://intent-router." + agent_memory_url[len(agent_memory_start):]
    if dry_run:
        return "https://intent-router.<same host as the Agent Memory URL>"
    fail(f"Cannot build the Intent Router URL: IRIS_AGENT_MEMORY_URL in .env should start with {agent_memory_start}. Set IRIS_INTENT_ROUTER_URL by hand and pass it with --url.")


def set_up_intent_router(name: str, database_id: str, dry_run: bool, cloud_environment: dict[str, str]) -> None:
    """Create the Intent Router. The key can read and write, because the seed script adds the intents."""

    print_step(3, "Intent Router")
    env_values = dotenv_values(ENV_FILE)
    embedding_model = env_values.get("EMBEDDING_MODEL") or "text-embedding-3-small"
    embedding_dimensions = env_values.get("EMBEDDING_DIMENSIONS") or "1536"
    run_iris(
        [
            "intent-router", "service", "create",
            "--name", name,
            "--provider", "openai",
            "--model", embedding_model,
            "--dimensions", embedding_dimensions,
            "--database-id", database_id,
            "--url", intent_router_url(dry_run),
            "--template", "custom",
            "--role", "full",
            "--write-env", ".env",
            "--reuse",
        ],
        dry_run,
        cloud_environment,
    )
    wait_for_service("Intent Router", "intent-router", "IRIS_INTENT_ROUTER_ID", dry_run, cloud_environment)


def set_up_agent_playbooks(name: str, database_id: str, dry_run: bool, cloud_environment: dict[str, str]) -> None:
    """Create the Agent Playbooks. The key can publish, because the seed scripts publish the FAQs and the Skills."""

    print_step(4, "Agent Playbooks")
    run_iris(
        [
            "agent-playbooks", "service", "create",
            "--name", name,
            "--database-id", database_id,
            "--key-actions", "read,write,publish",
            "--write-env", ".env",
            "--reuse",
        ],
        dry_run,
        cloud_environment,
    )
    wait_for_service("Agent Playbooks", "agent-playbooks", "IRIS_AGENT_PLAYBOOKS_PLAYBOOK_ID", dry_run, cloud_environment)


def set_up_context_gateway(name: str, database_id: str, dry_run: bool, cloud_environment: dict[str, str]) -> None:
    """Create the Context Gateway, then add the shop as its Context Surface, so it makes the shop's tools."""

    print_step(5, "Context Gateway")
    run_iris(
        [
            "context-gateway", "service", "create",
            "--name", name,
            "--tool-exposure-mode", "full",
            "--cache", "disabled",
            "--compression", "disabled",
            "--write-env", ".env",
            "--reuse",
        ],
        dry_run,
        cloud_environment,
    )

    gateway_id = read_env_value("IRIS_CONTEXT_GATEWAY_ID")
    existing_upstreams = run_iris(["context-gateway", "--gateway-id", gateway_id, "upstream", "list"], dry_run, cloud_environment)
    if "shop" in existing_upstreams:
        print("  ✓ The shop is already a Context Surface of the gateway")
        return
    data_model_file = CONTEXT_SURFACE_FILE.relative_to(PROJECT_FOLDER)
    run_iris(
        [
            "context-gateway", "--gateway-id", gateway_id, "upstream", "add",
            "--kind", "context-surface",
            "--name", name,
            "--namespace", "shop",
            "--surface-database-id", database_id,
            "--data-model", str(data_model_file),
        ],
        dry_run,
        cloud_environment,
    )


def forget_service_settings() -> None:
    """Remove the settings of the four services from the environment of this script, and so from the iris commands it runs.

    The iris command trusts any value it finds there. A fresh .env still has the placeholders from .env.example,
    and they would be used as if they were real. The .env file itself is not changed here: the iris commands write it.
    """

    for name in SERVICE_SETTINGS:
        os.environ.pop(name, None)


def main() -> None:
    """Run the steps in order."""

    load_dotenv(ENV_FILE)
    forget_service_settings()
    arguments = read_arguments()

    account_key = os.environ.get("REDIS_API_ACCOUNT_KEY")
    user_key = os.environ.get("REDIS_API_USER_KEY")
    if not account_key or not user_key:
        fail("Put REDIS_API_ACCOUNT_KEY and REDIS_API_USER_KEY in your .env (Redis Cloud console, Access Management, API Keys).")

    # The iris command line tool reads the same two keys under its own names
    cloud_environment = {
        **os.environ,
        "REDIS_CLOUD_API_KEY": account_key,
        "REDIS_CLOUD_API_SECRET": user_key,
        "IRIS_CONFIG": str(CONFIG_FOLDER / "iris.toml"),
        "IRIS_PROFILE": "cloud",
    }

    print_step(1, "Redis database")
    if arguments.database_id is not None:
        database_id = str(arguments.database_id)
        print(f"  skipped: using the database you passed (ID {database_id})")
    else:
        database_id = create_database(arguments, account_key, user_key)

    set_up_agent_memory(arguments.name, database_id, arguments.dry_run, cloud_environment)
    set_up_intent_router(arguments.name, database_id, arguments.dry_run, cloud_environment)
    set_up_agent_playbooks(arguments.name, database_id, arguments.dry_run, cloud_environment)
    set_up_context_gateway(arguments.name, database_id, arguments.dry_run, cloud_environment)

    if arguments.dry_run:
        print("\nDry run: nothing was sent.")
    else:
        print("\n✓ Done. Your .env has the URLs, IDs and keys. Add your OPENAI_API_KEY, and set up Lens by hand (docs/setup/redis-lens-setup.md).")
        print("Check it with: uv run python scripts/check.py")


main()
