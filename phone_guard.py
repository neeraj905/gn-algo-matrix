import json
import os
import uuid
import streamlit as st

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
            clean[pid] = {k: v for k, v in pdata.items() if k != "broker_handler"}
        with open(STORE_FILE, "w") as f:
            json.dump(clean, f)
    except Exception:
        pass

import streamlit.components.v1 as components

def get_phone_id():
    if "phone_id" not in st.session_state:
        qp = st.query_params.get("pid")
        if qp:
            st.session_state.phone_id = str(qp)
        else:
            new_id = "PH_" + uuid.uuid4().hex[:10].upper()
            st.session_state.phone_id = new_id
            st.query_params["pid"] = new_id
    pid = st.session_state.phone_id
    components.html(f"<script>if(!window.parent.location.search.includes('pid=')){{window.parent.history.replaceState(null,'','?pid={pid}');}}</script>", height=0)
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
    return all_v[pid]
