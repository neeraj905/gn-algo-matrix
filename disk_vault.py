import json
import os
import streamlit as st
from broker_manager import MultiBrokerHandler
from phone_guard import get_phone_id

def _get_sf(): return f"vault_{get_phone_id()}.json"

def load_from_disk():
    if os.path.exists(STORE_FILE):
        try:
            with open(STORE_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_to_disk(vault):
    try:
        clean = {k: v for k, v in vault.items() if k != "broker_handler"}
        with open(STORE_FILE, "w") as f:
            json.dump(clean, f)
    except Exception:
        pass

def restore_vault_and_broker(vault):
    if not vault.get("_disk_loaded"):
        saved = load_from_disk()
        for k in ["bot_running", "active_trades", "realized_pnl", "trade_history", "logs", "broker_connected", "selected_broker", "creds"]:
            if k in saved:
                vault[k] = saved[k]
        vault["_disk_loaded"] = True

    if not st.session_state.get("broker_connected") and vault.get("broker_connected") and vault.get("creds"):
        b_name = vault.get("selected_broker", "Angel One")
        b_creds = vault.get("creds", {})
        h = vault.get("broker_handler")
        if not h:
            h = MultiBrokerHandler(b_name, b_creds)
            ok, _ = h.connect()
            if ok:
                vault["broker_handler"] = h
        if vault.get("broker_handler"):
            st.session_state.broker_connected = True
            st.session_state.selected_broker = b_name
            st.session_state.creds = b_creds
            st.session_state.broker_handler = vault["broker_handler"]
