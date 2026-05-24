"""
state_manager.py — Tracks which Reel message IDs have already been processed
so the bot never double-processes a Reel between runs.
"""
import json
import os

STATE_FILE = os.path.join(os.path.dirname(__file__), "processed_messages.json")


def _load_state() -> dict:
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r") as f:
            return json.load(f)
    return {"processed_message_ids": []}


def _save_state(state: dict):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)


def is_processed(message_id: str) -> bool:
    state = _load_state()
    return message_id in state["processed_message_ids"]


def mark_processed(message_id: str):
    state = _load_state()
    if message_id not in state["processed_message_ids"]:
        state["processed_message_ids"].append(message_id)
        _save_state(state)
        print(f"  Marked message {message_id} as processed.")
