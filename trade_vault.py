import streamlit as st
from datetime import datetime, timezone, timedelta
from disk_vault import save_to_disk
from phone_guard import get_my_phone_vault, save_all_phone_vaults
from device_guard import get_private_vault

# @st.cache_resource
def get_vault():
    return get_my_phone_vault()
    return get_private_vault()
    return {
        "bot_running": False,
        "active_trades": {},
        "realized_pnl": 0.0,
        "trade_history": [],
        "logs": []
    }

def ist_time_str():
    ist = datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)
    return ist.strftime("%H:%M:%S")

def log_event(msg):
    vault = get_vault()
    vault["logs"].insert(0, f"[{ist_time_str()}] {msg}")
    vault["logs"] = vault["logs"][:100]

def record_closed_trade(index_name, symbol, side, qty, entry_px, exit_px, pnl, reason):
    vault = get_vault()
    vault["realized_pnl"] = round(vault["realized_pnl"] + pnl, 2)
    vault["trade_history"].insert(0, {
        "Time": ist_time_str(),
        "Index": index_name,
        "Contract": symbol,
        "Type": "🟢 CALL BUY" if side == "CE" else "🔴 PUT BUY",
        "Qty": qty,
        "Buy ₹": entry_px,
        "Sell ₹": exit_px,
        "P&L ₹": round(pnl, 2),
        "Status": reason
    })
    save_to_disk(vault)

def render_vault_dashboard():
    vault = get_vault()
    history = vault["trade_history"]

    st.markdown("### 📊 Aaj Ka Complete Trade Hisab (Permanent Record)")
    c1, c2, c3 = st.columns(3)
    c1.metric("TOTAL TRADES", len(history))
    c2.metric("NET REALIZED P&L", f"₹{vault['realized_pnl']:+,.2f}")
    wins = sum(1 for t in history if t["P&L ₹"] > 0)
    c3.metric("WIN / LOSS", f"{wins}W / {len(history) - wins}L")

    if history:
        idx_counts = {}
        for t in history:
            idx_counts[t["Index"]] = idx_counts.get(t["Index"], 0) + 1
        summary_txt = " | ".join([f"{k}: {v} Trades" for k, v in idx_counts.items()])
        st.info(f"📌 Index-Wise Trades: {summary_txt}")
        st.dataframe(history, use_container_width=True, hide_index=True)
    else:
        st.warning("Abhi tak koi trade close nahi hua hai. Bot chalne par saare Buy/Sell aur Profit/Loss yahan table mein dikhenge.")

    st.markdown("### 📜 Live Activity Logs")
    if vault["logs"]:
        for item in vault["logs"][:30]:
            if "BUY_CE" in item or "CE (" in item or "P&L: ₹+" in item:
                color = "#22C55E"
            elif "BUY_PE" in item or "PE (" in item or "EXIT" in item or "LOCK" in item or "P&L: ₹-" in item:
                color = "#EF4444"
            else:
                color = "#38BDF8"
            st.markdown(f"<div style='background:#1E293B;border-left:4px solid {color};padding:8px 12px;margin-bottom:6px;border-radius:6px;color:#F8FAFC;font-size:0.85rem;'>{item}</div>", unsafe_allow_html=True)
    else:
        st.info("Abhi koi activity log nahi hai.")

    if st.button("🗑️ Purana Record & P&L Reset Karein", use_container_width=True):
        vault["realized_pnl"] = 0.0
        vault["trade_history"] = []
        vault["logs"] = []
        save_all_phone_vaults()
        st.rerun()
