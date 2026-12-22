# Redis Iris Workshop: Agentic E-commerce

Learn to build context-aware agents that reuse knowledge, scale with demand, and cut production costs.

## Table of contents

- [Introduction](#introduction)
- [Set up](#set-up)
- [Set environment variables](#set-environment-variables)
- [Seed some preliminary data](#seed-some-preliminary-data)
- [Run the application](#run-the-application)
- [Workshop instructions](#workshop-instructions)
- [Resources](#resources)
- [Maintainers](#maintainers)

## Introduction

You will build an AI shopping assistant that remembers each shopper, finds the right products, manages their cart and orders, and answers with the right context. You build it step by step with Redis Iris.

- The assistant runs on [LangGraph](https://langchain-ai.github.io/langgraph/), [FastAPI](https://fastapi.tiangolo.com/) and OpenAI.
- [Redis Agent Memory](https://redis.io/docs/latest/operate/iris/agent-memory/create-service/) remembers the conversation, and what each shopper likes.
- [Redis Context Gateway](https://redis.io/docs/latest/operate/iris/context-gateway/create-gateway) generates the tools that give the assistant the shop's data.
- [Redis Agent Playbooks](https://redis.io/docs/latest/operate/iris/agent-playbook/create-playbook) answers questions about the shop from approved content, and the [Redis Intent Router](https://redis.io/docs/latest/operate/iris/intent-router/create-router) works out what a shopper wants.
- [Redis Lens](https://redis.io/docs/latest/operate/iris/lens/create-lens/) shows every step the assistant takes.
- The shop's products, carts and orders are kept in Redis.

![Screenshot of the app](docs/images/shop-assistant.png)

## Set up

Pick **one** of these two ways to run the workshop. Each step below shows the command for each of them where they differ.

**Option 1: Docker** (nothing to install except [Docker](https://docs.docker.com/get-started/get-docker/)): get the code, then follow the steps below. Where a step has a `uv` command, the Docker command is next to it.

**Option 2: Your machine** (needs [uv](https://docs.astral.sh/uv/); it fetches Python 3.15 for you): get the code, then install uv with one of these (see the [installation guide](https://docs.astral.sh/uv/getting-started/installation/)):

- macOS with Homebrew: `brew install uv`
- macOS and Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`
- Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`

> [!IMPORTANT]
> Already have uv? Make sure it is recent: it must be version 0.13.9 or newer to find Python 3.15. Check with `uv --version`, and update with `uv self update` (or `brew upgrade uv` if you installed it with Homebrew).

Then install the packages once:

```bash
uv sync
```

## Set environment variables

```bash
cp .env.example .env
```

Each step below gives you values for `.env`. You only need real values for steps 1 and 2 to seed the shop. The other values can stay as they are in `.env.example` until you create each service.

### 1. OpenAI API key

Ask the workshop instructor to provide you with one, or create a key on the [OpenAI API keys page](https://platform.openai.com/api-keys). This is your `OPENAI_API_KEY`.

### 2. Redis database

Follow [Set up a Redis database](docs/setup/redis-database-setup.md). It gives you `REDIS_URL`.

### 3. Redis Iris

The shop uses five Redis Iris services: Agent Memory, Agent Playbooks, Intent Router, Context Gateway and Lens.

Set them up in one of two ways.

#### Option 1: Set up all Redis Iris services automatically

1. In the [Redis Cloud console](https://cloud.redis.io/), open **Access Management → API Keys**. Copy the **API account key**, and create an **API user key** (it is shown only once). Put them in your `.env`:

   ```text
   REDIS_API_ACCOUNT_KEY=your_api_account_key
   REDIS_API_USER_KEY=your_api_user_key
   ```
2. Run it with the ID of your database:

   ```bash
   uv run python scripts/create_iris_services.py --database-id <database-id>
   ```

   **With Docker:**

   ```bash
   docker compose run --rm app python scripts/create_iris_services.py --database-id <database-id>
   ```

This will spin-up the Redis Iris services - Agent Memory, Agent Playbooks, Intent Router and Context Gateway for you, and fill in their values in your `.env`.

#### Option 2: Manual setup via Redis Cloud Console

Follow the guide for each service. Each one adds its own values to your `.env`:

| Service | What it does | Values it adds to `.env` | Set up by hand |
|---|---|---|---|
| Agent Memory | Remembers the conversation and what each shopper likes | `IRIS_AGENT_MEMORY_URL`, `IRIS_AGENT_MEMORY_STORE_ID`, `IRIS_AGENT_MEMORY_API_KEY` | [Guide](docs/setup/redis-agent-memory-setup.md) |
| Agent Playbooks | Holds the shop's approved answers and procedures | `IRIS_AGENT_PLAYBOOKS_URL`, `IRIS_AGENT_PLAYBOOKS_PLAYBOOK_ID`, `IRIS_AGENT_PLAYBOOKS_API_KEY` | [Guide](docs/setup/redis-agent-playbooks-setup.md) |
| Intent Router | Works out what each message is about | `IRIS_INTENT_ROUTER_URL`, `IRIS_INTENT_ROUTER_ID`, `IRIS_INTENT_ROUTER_API_KEY` | [Guide](docs/setup/redis-intent-router-setup.md) |
| Context Gateway | Gives the assistant tools to read the shop's data | `IRIS_CONTEXT_GATEWAY_URL`, `IRIS_CONTEXT_GATEWAY_ID`, `IRIS_CONTEXT_GATEWAY_API_KEY` | [Guide](docs/setup/redis-context-gateway-setup.md) |

#### Optionally - setup Iris Lens

Set up Iris Lens by following [Set up Redis Lens](docs/setup/redis-lens-setup.md). It shows what the assistant did in each turn, and gives you `IRIS_LENS_ENDPOINT` and `IRIS_LENS_API_KEY`.

### 4. Check it

```bash
uv run python scripts/check.py
```

With Docker (the first time, this builds the image, which takes a few minutes):

```bash
docker compose run --rm app python scripts/check.py
```

It tests OpenAI, your Redis database and each Iris service, and says what is missing or wrong.

## Seed some preliminary data

The shop needs its products and its shoppers before it can start. Run these two in order. Each one prints what it did, and each is safe to run again.

The other seeds are run later, inside the exercises that need them. All the scripts are described in [docs/scripts.md](docs/scripts.md).

> [!TIP]
> Short of time? You can [seed everything at once](docs/scripts.md#seed-everything-at-once).

### 1. The products

```bash
uv run python scripts/seed_products.py
```

With Docker:

```bash
docker compose run --rm app python scripts/seed_products.py
```

This reads the dataset in `data/dataset/products` and turns every product into a vector with OpenAI, so it is slow. It needs a real `OPENAI_API_KEY` and `REDIS_URL`.

**Note:** The free 30 MB plan is not enough for this workshop. The products, the shoppers and the data of the Iris services together need more space, so create the database on a paid Essentials plan.

### 2. The shoppers and their orders

```bash
uv run python scripts/seed_shoppers.py
```

With Docker:

```bash
docker compose run --rm app python scripts/seed_shoppers.py
```

This gives you three shoppers, each with an empty cart and one or two past orders (delivered, shipped or returned). Orders you place in the app stay in Redis when you run it again.

## Run the application

You can start the app using one of the following ways:

### Option 1: Start the app with Docker

```bash
docker compose up --build
```

This also starts JupyterLab, at http://localhost:8888.

### Option 2: Start the app (with uv, on your machine)

```bash
uv run uvicorn backend.main:app --port 3000 --reload      # restarts when you save a file
```

### Open it

Open http://localhost:3000?user=ashwin to go straight into the shop as a shopper. The name after `user=` is the shopper's ID. Without it, the page asks you to type a name or pick one of the three seeded shoppers, and then adds `?user=` to the address. 

Use the **Developer mode** switch at the top to see how long each search took, which Redis command it used, and the scores of each product.

### See the finished app (optional)

```bash
./solve run --port 5010
```

With Docker (the app must be running):

```bash
docker compose exec app ./solve run --port 5010
```

Open http://localhost:5010.

## Workshop instructions

You spend your time on the Redis Iris code. The rest of the shop is already written. The assistant you start with has no memory and no Context Gateway tools, and each exercise adds one piece.

To see how the pieces fit together, and which ones each exercise adds, open the [architecture diagram](frontend/architecture.html). With the app running, it is at http://localhost:3000/architecture.html.

### How to work on the files

**Option #1: In your own editor.** Open the files from the tables, edit them and save. The running app only sees what you save, and `--reload` restarts it when you do.

**Option #2: Run them as notebooks in JupyterLab (optional).** 

Start JupyterLab with `uv` (skip this if you have done `docker compose up --build` ):

```bash
uv run python -m ipykernel install --sys-prefix --name workshop-redis-iris-agentic-ecommerce --display-name "Agentic e-commerce with Redis Iris" --env PYTHONPATH "$(pwd)"
uv run jupyter lab
```

The exercise files can be run cell by cell, so you can try a step on its own before the app uses it.

Right-click an exercise file and choose **Open With → Notebook**. When it asks for a kernel, choose **Agentic e-commerce with Redis Iris**: it is the one with this project's packages, so a cell that says a module is missing is on another kernel.

### Overview

#### Part 1: Agent memory

| Exercise | What to do |
|---|---|
| 1. See what no memory looks like | Run the app and watch it forget |
| 2. Session memory | Remember the conversation so far |
| 3. Save a long-term memory | Let the model save a lasting fact about the shopper |
| 4. Recall memories | Look up what we know about the shopper before the model runs |

#### Part 2: Context Gateway

| Exercise | What to do |
|---|---|
| 5. Use Context Gateway to make the data in Redis available as tools to your agent | Initialize the Context Gateway and view the tools it generates, then approve only the product catalog tools and give them to the agent |

#### Part 3: Route requests and use approved content

| Exercise | What to do |
|---|---|
| 6. Route requests with the Intent Router | Match what the shopper wants before calling the model, and refuse off-topic requests without a model call |
| 7. Use Agent Playbooks | Answer policy questions from approved FAQs, and load approved Skills for comparisons and returns |

### Exercises

Where to write: look for `# TODO` in the files.

> [!TIP]
> Stuck? You have two ways to get the solution:
>
> - **Copy it from the file.** Under each step there is a collapsed **Show solution** block with the finished code. Open it and copy what you need. It shows when you open the file as a notebook in JupyterLab, or in VS Code's notebook view.
> - **Run `./solve {exercise number}`.** Each step gives a `./solve` command. It saves your version of the files in `.solve-backup/`, then copies the finished code over them. A solution includes what the earlier steps in the same file did, so run them in order if you skip one. `./solve all` runs every step. On Windows, run it as `python solve 2a`. With Docker, run it as `docker compose run --rm app ./solve 2a`.

#### Exercise 1: See what no memory looks like

Nothing to write. Run the app, sign in as `ashwin` and open the assistant. Say "I wear size 9 shoes". Then open the **Memory** tab, press **Start a new conversation**, and ask "what shoe size do I wear?". The assistant has no idea what you mean. Without memory, every conversation starts from nothing.

---

#### Exercise 2: Session memory

Make the assistant remember the conversation so far.

**Step A.** Write two functions. One saves a message to the session in Redis Agent Memory, whether it's from the shopper, or the response from the assistant. The other fetches the conversation for that session: the earlier messages from both the shopper and the assistant, in order, plus a summary of the older ones.

<table>
  <tr><th align="left">Relevant files</th><td><a href="backend/modules/ai/agent_memory/session_memory.py"><code>agent_memory/session_memory.py</code></a></td></tr>
  <tr><th align="left">Apply the solution</th><td><code>./solve 2a</code></td></tr>
  <tr><th align="left">Apply the solution (Docker)</th><td><code>docker compose run --rm app ./solve 2a</code></td></tr>
</table>

**Step B.** Load the conversation before the assistant runs, and save the turn after it. Ask "which shoes did you just show me?" to try it. Then change how many of the latest messages the model gets (`MAX_MESSAGES_IN_PROMPT`), and watch what it forgets.

<table>
  <tr><th align="left">Relevant files</th><td><a href="backend/modules/ai/agent_workflow/index.py"><code>agent_workflow/index.py</code></a></td></tr>
  <tr><th align="left">Apply the solution</th><td><code>./solve 2b</code></td></tr>
  <tr><th align="left">Apply the solution (Docker)</th><td><code>docker compose run --rm app ./solve 2b</code></td></tr>
</table>

Apply all steps in this exercise:

<table>
  <tr><th align="left">On local</th><td><code>./solve 2</code></td></tr>
  <tr><th align="left">With Docker</th><td><code>docker compose run --rm app ./solve 2</code></td></tr>
</table>

---

#### Exercise 3: Save a long-term memory

Make a lasting fact outlive the conversation.

First, let's create long-term memories for a few sample shoppers. This writes the preferences (sizes, brands, budget) of each of the three shoppers:

```bash
uv run python scripts/seed_agent_memory.py
```

With Docker:

```bash
docker compose run --rm app python scripts/seed_agent_memory.py
```

**Step A.** Write a function to save a user preference to long-term memory.

<table>
  <tr><th align="left">Relevant files</th><td><a href="backend/modules/ai/agent_memory/long_term_memory.py"><code>agent_memory/long_term_memory.py</code></a></td></tr>
  <tr><th align="left">Apply the solution</th><td><code>./solve 3a</code></td></tr>
  <tr><th align="left">Apply the solution (Docker)</th><td><code>docker compose run --rm app ./solve 3a</code></td></tr>
</table>

**Step B.** Expose that function as a tool, and provide it to the assistant by adding it to the `memory_tools` list at the bottom of its file. Say "I wear size M in tops", then check the new memory in the Agent Memory console in Redis Cloud.

<table>
  <tr><th align="left">Relevant files</th><td><a href="backend/modules/ai/agent_workflow/tools/memory_tools.py"><code>tools/memory_tools.py</code></a></td></tr>
  <tr><th align="left">Apply the solution</th><td><code>./solve 3b</code></td></tr>
  <tr><th align="left">Apply the solution (Docker)</th><td><code>docker compose run --rm app ./solve 3b</code></td></tr>
</table>

Apply all steps in this exercise:

<table>
  <tr><th align="left">On local</th><td><code>./solve 3</code></td></tr>
  <tr><th align="left">With Docker</th><td><code>docker compose run --rm app ./solve 3</code></td></tr>
</table>

---

#### Exercise 4: Recall memories

Instead of waiting for the model to ask, look up what we know about the shopper before the model runs, so it has their sizes and brands from the first word.

**Step A.** Write a function to search a shopper's long-term memories by meaning. It looks only at this shopper's memories, and can look at one memory type only.

<table>
  <tr><th align="left">Relevant files</th><td><a href="backend/modules/ai/agent_memory/long_term_memory.py"><code>agent_memory/long_term_memory.py</code></a></td></tr>
  <tr><th align="left">Apply the solution</th><td><code>./solve 4a</code></td></tr>
  <tr><th align="left">Apply the solution (Docker)</th><td><code>docker compose run --rm app ./solve 4a</code></td></tr>
</table>

**Step B.** Use that function in `recall_memories` in `nodes.py`, so the memories are in the prompt before the assistant runs. It searches for what the shopper just said, and for their lasting preferences, at the same time. Sign in as `ashwin`, say "hey" and ask for running shoes, and see that the assistant already knows his sizes and brands. Then try signing in with your own name.

<table>
  <tr><th align="left">Relevant files</th><td><a href="backend/modules/ai/agent_workflow/nodes.py"><code>agent_workflow/nodes.py</code></a></td></tr>
  <tr><th align="left">Apply the solution</th><td><code>./solve 4b</code></td></tr>
  <tr><th align="left">Apply the solution (Docker)</th><td><code>docker compose run --rm app ./solve 4b</code></td></tr>
</table>

Apply all steps in this exercise:

<table>
  <tr><th align="left">On local</th><td><code>./solve 4</code></td></tr>
  <tr><th align="left">With Docker</th><td><code>docker compose run --rm app ./solve 4</code></td></tr>
</table>

---

#### Exercise 5: Use Context Gateway to make the data in Redis available as tools to your agent

The Context Gateway builds tools from the shop's data model. You choose which of them the assistant can use.

**Step A.** Initialize the Context Gateway and view the tools it generates. Write `print_gateway_tools`, then run the cell under it.

From a terminal:

```bash
uv run python -m backend.modules.ai.context_gateway.tools
```

With Docker:

```bash
docker compose run --rm app python -m backend.modules.ai.context_gateway.tools
```

<table>
  <tr><th align="left">Relevant files</th><td><a href="backend/modules/ai/context_gateway/tools.py"><code>context_gateway/tools.py</code></a></td></tr>
</table>

**Step B.** Approve only the four product catalog tools, and expose them to the assistant: put their names in the `product_catalog_tools` list in `tools.py`. The app adds what it returns when it starts. Turn on **Developer mode**, ask "how many Nike products are there?", and look for the Context Gateway step.

<table>
  <tr><th align="left">Relevant files</th><td><a href="backend/modules/ai/context_gateway/tools.py"><code>context_gateway/tools.py</code></a></td></tr>
  <tr><th align="left">Apply the solution</th><td><code>./solve 5b</code></td></tr>
  <tr><th align="left">Apply the solution (Docker)</th><td><code>docker compose run --rm app ./solve 5b</code></td></tr>
</table>

Apply all steps in this exercise:

<table>
  <tr><th align="left">On local</th><td><code>./solve 5</code></td></tr>
  <tr><th align="left">With Docker</th><td><code>docker compose run --rm app ./solve 5</code></td></tr>
</table>

---

#### Exercise 6: Route requests with the Intent Router

Work out what the shopper wants before any model call. The graph can then take a cheaper, deterministic path for an off-topic request
or a policy question, and let the assistant handle the remaining shopping intents.

First, publish the shop's intent definitions. This is safe to run again:

```bash
uv run python scripts/seed_intents.py
```

With Docker:

```bash
docker compose run --rm app python scripts/seed_intents.py
```

Match the shopper's message in `match_intent`. Return the best intent and its target workflow to the graph. The graph routes to the
refusal, approved policy answer, or shopping agent workflow. Try "show me running shoes", "what is your returns policy?", and "write me a poem about the
weather" with **Developer mode** on.

<table>
  <tr><th align="left">Relevant files</th><td><a href="backend/modules/ai/agent_workflow/nodes.py"><code>agent_workflow/nodes.py</code></a></td></tr>
  <tr><th align="left">Apply the solution</th><td><code>./solve 6</code></td></tr>
  <tr><th align="left">Apply the solution (Docker)</th><td><code>docker compose run --rm app ./solve 6</code></td></tr>
</table>

---

#### Exercise 7: Use Agent Playbooks

Use content the shop owns and publishes separately from the application. FAQs are approved answers returned whole; Skills are
approved procedures whose full instructions are loaded only when the task needs them.

**Step A.** Publish the FAQs, then implement `answer_policy`. Discover the closest FAQ for a policy question and return its answer
exactly as published, ending the turn without a model call.

```bash
uv run python scripts/seed_faqs.py
```

With Docker:

```bash
docker compose run --rm app python scripts/seed_faqs.py
```

<table>
  <tr><th align="left">Relevant files</th><td><a href="backend/modules/ai/agent_workflow/nodes.py"><code>agent_workflow/nodes.py</code></a></td></tr>
  <tr><th align="left">Apply the solution</th><td><code>./solve 7a</code></td></tr>
  <tr><th align="left">Apply the solution (Docker)</th><td><code>docker compose run --rm app ./solve 7a</code></td></tr>
</table>

**Step B.** Publish the Skills, then implement `look_up_playbook`. For a comparison, choose and pin the category Skill (shoes,
watches, topwear or bags), falling back to the general comparison Skill for mixed or unknown categories. For a return, pin its
approved entries. Load every Skill in full and put the guidance in the model's prompt. Select two to four product cards with
**Compare**, run the comparison, and try "I want to return my shoes" as a shopper with an order.

```bash
uv run python scripts/seed_skills.py
```

With Docker:

```bash
docker compose run --rm app python scripts/seed_skills.py
```

<table>
  <tr><th align="left">Relevant files</th><td><a href="backend/modules/ai/agent_workflow/nodes.py"><code>agent_workflow/nodes.py</code></a></td></tr>
  <tr><th align="left">Apply the solution</th><td><code>./solve 7b</code></td></tr>
  <tr><th align="left">Apply the solution (Docker)</th><td><code>docker compose run --rm app ./solve 7b</code></td></tr>
</table>

Apply all steps in this exercise:

<table>
  <tr><th align="left">On local</th><td><code>./solve 7</code></td></tr>
  <tr><th align="left">With Docker</th><td><code>docker compose run --rm app ./solve 7</code></td></tr>
</table>

## Resources

- [Try Redis free](https://redis.io/try-free/?utm_source=devrel&utm_medium=workshop)
- [RedisVL](https://redis.io/docs/latest/develop/ai/redisvl/?utm_source=devrel&utm_medium=workshop)
- [Redis Agent Memory](https://redis.io/docs/latest/operate/iris/agent-memory/create-service/)
- [Redis Context Gateway](https://redis.io/docs/latest/operate/iris/context-gateway/create-gateway)
- [Redis Agent Playbooks](https://redis.io/docs/latest/operate/iris/agent-playbook/create-playbook)
- [Redis Intent Router](https://redis.io/docs/latest/operate/iris/intent-router/create-router)
- [Redis Lens](https://redis.io/docs/latest/operate/iris/lens/create-lens/)

## Maintainers

- **Ashwin Hariharan** - [LinkedIn](https://www.linkedin.com/in/iyerashwinhariharan/)
- **Bhavana Giri** - [LinkedIn](https://www.linkedin.com/in/bhavana-anant-giri-0a43109b/)
