import streamlit as st
from phone_guard import get_my_phone_vault, save_all_phone_vaults
from broker_manager import MultiBrokerHandler

def save_broker_profile(broker_name, creds, handler):
    vault = get_my_phone_vault()
    if "saved_brokers" not in vault:
        vault["saved_brokers"] = {}
    vault["saved_brokers"][broker_name] = creds
    vault["selected_broker"] = broker_name
    vault["creds"] = creds
    vault["broker_connected"] = True
    vault["broker_handler"] = handler
    save_all_phone_vaults()

def delete_broker_profile(broker_name):
    vault = get_my_phone_vault()
    saved = vault.get("saved_brokers", {})
    if broker_name in saved:
        del saved[broker_name]
    if vault.get("selected_broker") == broker_name:
        vault["broker_connected"] = False
        vault["creds"] = {}
        vault["broker_handler"] = None
        st.session_state.broker_connected = False
        st.session_state.creds = {}
        st.session_state.broker_handler = None
    save_all_phone_vaults()

def render_saved_brokers_manager():
    vault = get_my_phone_vault()
    saved = vault.get("saved_brokers", {})
    if not saved:
        return

    st.markdown("### 💼 Saved Broker Accounts (1-Click Switch / Delete)")
    for b_name, b_creds in list(saved.items()):
        is_active = st.session_state.get("broker_connected") and st.session_state.get("selected_broker") == b_name
        uid = b_creds.get("client_id") or b_creds.get("api_key", "")[:6]
        badge = "🟢 ACTIVE" if is_active else "⚪ SAVED"

        st.markdown(f"<div style='background:#1E293B;border:1px solid #334155;padding:10px;border-radius:8px;margin-bottom:6px;color:#F8FAFC;'><b>{b_name}</b> ({uid}) — <span>{badge}</span></div>", unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        if not is_active:
            if c1.button(f"⚡ Switch to {b_name}", key=f"sw_{b_name}", use_container_width=True):
                h = MultiBrokerHandler(b_name, b_creds)
                ok, msg = h.connect()
                if ok:
                    st.session_state.broker_connected = True
                    st.session_state.selected_broker = b_name
                    st.session_state.creds = b_creds
                    st.session_state.broker_handler = h
                    save_broker_profile(b_name, b_creds, h)
                    st.success(f"{b_name} Connected!")
                    st.rerun()
                else:
                    st.error(msg)
        else:
            c1.button("✅ Currently Active", key=f"act_{b_name}", disabled=True, use_container_width=True)

        if c2.button(f"🗑️ Delete {b_name}", key=f"del_{b_name}", use_container_width=True):
            delete_broker_profile(b_name)
            st.warning(f"{b_name} ID Deleted!")
            st.rerun()
