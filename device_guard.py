import streamlit as st
import streamlit.components.v1 as components

@st.cache_resource
def get_all_device_vaults():
    return {}

def init_device_id():
    components.html("<script>let d=localStorage.getItem('algo_dev_id');if(!d){d='DEV_'+Math.random().toString(36).substr(2,12)+Date.now().toString(36);localStorage.setItem('algo_dev_id',d);}if(!window.parent.location.search.includes('dev=')){const u=new URL(window.parent.location.href);u.searchParams.set('dev',d);window.parent.location.replace(u.toString());}</script>", height=0)
    if "dev" in st.query_params:
        st.session_state.device_id = st.query_params["dev"]
    elif "device_id" not in st.session_state:
        st.session_state.device_id = "temp_device"

def get_private_vault():
    init_device_id()
    dev_id = st.session_state.get("device_id", "default_device")
    all_v = get_all_device_vaults()
    if dev_id not in all_v:
        all_v[dev_id] = {
            "bot_running": False,
            "active_trades": {},
            "realized_pnl": 0.0,
            "trade_history": [],
            "logs": []
        }
    return all_v[dev_id]
