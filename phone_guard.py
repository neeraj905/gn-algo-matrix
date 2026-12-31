import hashlib
import json
import os
import streamlit as st
from broker_manager import MultiBrokerHandler

STORE_FILE = "multi_phone_vaults.json"

@st.cache_resource
def get_all_phone_vaults():
    if os.path.exists(STORE_FILE):
        try:
            with open(STORE_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_all_phone_vaults():
    try:
        all_v = get_all_phone_vaults()
        clean = {}
        for pid, pdata in all_v.items():
            clean[pid] = {k: v for k, v in pdata.items() if k not in ("handler", "broker_handler")}
        with open(STORE_FILE, "w") as f:
            json.dump(clean, f)
    except Exception:
        pass

def get_phone_id():
    if "locked_phone_uid" in st.session_state and st.session_state["locked_phone_uid"]:
        return st.session_state["locked_phone_uid"]
    hdrs = st.context.headers
    ua = str(hdrs.get("User-Agent", "unknown"))
    lang = str(hdrs.get("Accept-Language", "en"))
    raw_sig = f"{ua}|{lang}"
    dev_hash = hashlib.sha256(raw_sig.encode()).hexdigest()[:12].upper()
    pid = f"PHONE_{dev_hash}"
    st.session_state["locked_phone_uid"] = pid
    return pid

def get_my_phone_vault():
    pid = get_phone_id()
    all_v = get_all_phone_vaults()
    if pid not in all_v:
        all_v[pid] = {
            "bot_running": False,
            "trading_mode": "PAPER (Safe Test)",
            "capital_locked": False,
            "lock_reason": "",
            "active_trades": {},
            "realized_pnl": 0.0,
            "trade_history": [],
            "logs": [],
            "broker_connected": False,
            "selected_broker": "Angel One",
            "creds": {},
            "live_snapshot": {}
        }
        save_all_phone_vaults()
    v = all_v[pid]
    if v.get("broker_connected") and v.get("creds") and not v.get("broker_handler"):
        try:
            h = MultiBrokerHandler(v.get("selected_broker", "Angel One"), v.get("creds", {}))
            ok, _ = h.connect()
            if ok:
                v["broker_handler"] = h
        except Exception:
            pass
    return v
