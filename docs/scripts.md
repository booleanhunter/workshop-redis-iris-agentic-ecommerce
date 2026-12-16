# Scripts

All of them are in the `scripts/` folder, and you run each one with `uv run python scripts/<name>.py`. With Docker, run it as `docker compose run --rm app python scripts/<name>.py`.

| Script | What it does | When to run it |
|---|---|---|
| [`check.py`](../scripts/check.py) | Checks that OpenAI, Redis and every Iris service can be reached, and says what is wrong. | After you fill in `.env`, and any time something stops working. |
| [`seed_products.py`](../scripts/seed_products.py) | Writes the products to Redis, turns each one into a vector, and creates the product search index. This is the slow one. For a small database, such as the 30 MB free plan, add `--limit 370` to load only some of the products. | Once, first. Again only if the products change. |
| [`seed_shoppers.py`](../scripts/seed_shoppers.py) | Writes the shoppers with empty carts, their past orders, and the order search index. | After `seed_products.py`. It is quick, and it is safe to run again to put the shoppers back as they began. |
| [`seed_agent_memory.py`](../scripts/seed_agent_memory.py) | Gives each shopper a long-term memory of their preferences (sizes, brands, budget), so the assistant knows them from the first message. | After you have set up Agent Memory and added the `shopper_preference` memory type. The workshop runs it in Exercise 3. |
| [`seed_faqs.py`](../scripts/seed_faqs.py) | Publishes the shop's FAQs (returns, refunds, delivery) to Agent Playbooks. | After you have set up Agent Playbooks. The workshop runs it in Exercise 6A. |
| [`seed_skills.py`](../scripts/seed_skills.py) | Publishes the shop's Skills (category-specific product comparisons and return handling) to Agent Playbooks. | After you have set up Agent Playbooks. The workshop runs it in Exercise 6B. |
| [`seed_intents.py`](../scripts/seed_intents.py) | Publishes the shop's intents to the Intent Router. | After you have set up the Intent Router. The workshop runs it in Exercise 7. |

## Seed everything at once

The README seeds only the products and the shoppers to start with. The other seeds are run inside the exercises that need them.

If you are short of time, you can seed everything now instead. Run these in order. Each one prints what it did, and each is safe to run again. The last four need their Redis Iris service to be set up first (see [Set environment variables](../README.md#set-environment-variables)).

1. The products. This is the slow one:

   ```bash
   uv run python scripts/seed_products.py
   ```

   With Docker:

   ```bash
   docker compose run --rm app python scripts/seed_products.py
   ```
2. The shoppers and their orders:

   ```bash
   uv run python scripts/seed_shoppers.py
   ```

   With Docker:

   ```bash
   docker compose run --rm app python scripts/seed_shoppers.py
   ```
3. The shoppers' memories. Add `--reset` to delete these shoppers' memories first and add them again. It never touches anyone else's memories:

   ```bash
   uv run python scripts/seed_agent_memory.py
   ```

   With Docker:

   ```bash
   docker compose run --rm app python scripts/seed_agent_memory.py
   ```
4. The intents. You can see them on the Intent Router's **Intents** tab:

   ```bash
   uv run python scripts/seed_intents.py
   ```

   With Docker:

   ```bash
   docker compose run --rm app python scripts/seed_intents.py
   ```
5. The FAQs:

   ```bash
   uv run python scripts/seed_faqs.py
   ```

   With Docker:

   ```bash
   docker compose run --rm app python scripts/seed_faqs.py
   ```
6. The Skills. You can see the FAQs and Skills in the Agent Playbooks console:

   ```bash
   uv run python scripts/seed_skills.py
   ```

   With Docker:

   ```bash
   docker compose run --rm app python scripts/seed_skills.py
   ```
