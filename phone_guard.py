import json
import os
import uuid
import streamlit as st
import streamlit.components.v1 as components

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
            clean[pid] = {k: v for k, v in pdata.items() if k != "handler"}
        with open(STORE_FILE, "w") as f:
            json.dump(clean, f)
    except Exception:
        pass

def get_phone_id():
    # URL se purana shared ?pid hatao taaki link share karne par kisi ka data leak na ho
    if "pid" in st.query_params:
        try:
            del st.query_params["pid"]
        except Exception:
            pass

    if "phone_id" in st.session_state and st.session_state.phone_id:
        pid = st.session_state.phone_id
    else:
        ck = st.context.cookies.get("algo_device_uid")
        if ck and str(ck).startswith("DEV_"):
            pid = str(ck)
        else:
            pid = "DEV_" + uuid.uuid4().hex[:10].upper()
        st.session_state.phone_id = pid

    # Har phone ke browser cookie mein uska apna permanent ID save karein (365 din ke liye)
    components.html(
        f"""
        <script>
        try {{
            let win = window.parent || window;
            let saved = win.localStorage.getItem("algo_device_uid");
            if (!saved || !saved.startsWith("DEV_")) {{
                saved = "{pid}";
                win.localStorage.setItem("algo_device_uid", saved);
            }}
            win.document.cookie = "algo_device_uid=" + saved + "; path=/; max-age=31536000; SameSite=Lax";
        }} catch(e) {{}}
       </script>
        """,
        height=0,
        width=0,
    )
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
    
