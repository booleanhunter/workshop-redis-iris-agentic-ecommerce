"""
Publishes the shop's Skills to Agent Playbooks, from backend/modules/ai/agent_playbooks/skills/.
These are the procedures: how to compare products by category, and how to handle a return.

Safe to run again: the Skills are compared with what the Playbook already has, so only what you changed is published again.

    uv run python scripts/seed_skills.py
"""

import sys

from _playbooks import publish_folder

sys.exit(publish_folder("skills", "Skills"))
