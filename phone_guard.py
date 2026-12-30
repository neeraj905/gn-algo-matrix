import hashlib
import json
import os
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
            clean[pid] = {k: v for k, v in pdata.items() if k != "handler"}
        with open(STORE_FILE, "w") as f:
            json.dump(clean, f)
    except Exception:
        pass

def get_phone_id():
    if "pid" in st.query_params:
        try:
            del st.query_params["pid"]
        except Exception:
            pass

    if st.session_state.get("verified_locker_id"):
        return st.session_state["verified_locker_id"]

    st.markdown("### 🔐 Apna Personal Trading Locker Kholein")
    st.caption("Har customer ka poora app (Paper + Real Trading, Broker ID aur P&L) uske apne PIN se 100% alag aur surakshit rehta hai.")
    c1, c2 = st.columns(2)
    u_id = c1.text_input("📱 Mobile No. / Customer ID", key="login_uid_box").strip().upper()
    u_pin = c2.text_input("🔑 4-Digit Secret PIN", type="password", key="login_pin_box").strip()

    if st.button("🔓 Open My Application", type="primary", use_container_width=True):
        if len(u_id) >= 3 and len(u_pin) >= 4:
            raw = f"{u_id}:{u_pin}"
            locker_key = "CUST_" + hashlib.sha256(raw.encode()).hexdigest()[:12].upper()
            st.session_state["verified_locker_id"] = locker_key
            st.rerun()
        else:
            st.error("⚠️ Kam se kam 3 akshar ka Mobile/ID aur 4 digit ka PIN dalein!")
    st.stop()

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
