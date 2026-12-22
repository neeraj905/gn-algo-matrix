import threading
import time
from datetime import datetime, time as dtime, timezone, timedelta
import streamlit as st
from device_guard import get_all_device_vaults
from market_engine import MultiIndexLiveEngine

def get_ist_now():
    return datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)

def _background_security_loop():
    engine = MultiIndexLiveEngine()
    while True:
        try:
            ist_now = get_ist_now()
            curr_t = ist_now.time()
            is_weekday = ist_now.weekday() < 5
            is_open = is_weekday and (dtime(9, 15) <= curr_t < dtime(15, 15))

            all_vaults = get_all_device_vaults()
            for dev_id, vault in list(all_vaults.items()):
                # 1. Subah 09:15 AM par pichhle din ka 3:15 PM lock andar se auto-unlock
                if is_open and vault.get("capital_locked") and "03:15 PM" in vault.get("lock_reason", ""):
                    vault["capital_locked"] = False
                    vault["lock_reason"] = ""
                    vault["logs"].insert(0, f"[{ist_now.strftime('%H:%M:%S')}] 🔓 09:15 AM Auto-Unlock: Capital Ready")

                # 2. Theek 03:15 PM par bina phone khole sabhi orders close & capital lock
                if is_weekday and curr_t >= dtime(15, 15):
                    has_open = len(vault.get("active_trades", {})) > 0
                    if vault.get("bot_running") or has_open:
                        handler = vault.get("broker_handler")
                        mode = vault.get("trading_mode", "PAPER (Safe Test)")
                        if mode == "LIVE REAL MONEY" and handler and getattr(handler, "connected", False):
                            handler.square_off_all()

                        for idx_name, t in list(vault.get("active_trades", {}).items()):
                            exit_px = t.get("highest", t["entry"])
                            pnl = round((exit_px - t["entry"]) * t["qty"], 2)
                            vault["realized_pnl"] = round(vault.get("realized_pnl", 0.0) + pnl, 2)
                            direction = "🟢 CALL BUY" if t["side"] == "CE" else "🔴 PUT BUY"
                            vault["trade_history"].insert(0, {
                                "Time": ist_now.strftime("%H:%M:%S"),
                                "Index": idx_name,
                                "Type": direction,
                                "Contract": t["symbol"],
                                "Qty": t["qty"],
                                "Buy ₹": round(t["entry"], 2),
                                "Sell ₹": round(exit_px, 2),
                                "P&L ₹": pnl,
                                "Exit Reason": "03:15 PM Auto-Lock"
                            })
                            vault["logs"].insert(0, f"[{ist_now.strftime('%H:%M:%S')}] 🔒 03:15 PM AUTO EXIT {t['symbol']} @ ₹{exit_px} | P&L: ₹{pnl:+.2f}")

                        vault["active_trades"].clear()
                        vault["bot_running"] = False
                        vault["capital_locked"] = True
                        vault["lock_reason"] = "03:15 PM Auto Market Close Square-Off"
                        vault["logs"].insert(0, f"[{ist_now.strftime('%H:%M:%S')}] 🛡️ SERVER AUTO-LOCK: 03:15 PM Market Closed")
        except Exception:
            pass
        time.sleep(1)

@st.cache_resource
def start_background_security_daemon():
    t = threading.Thread(target=_background_security_loop, daemon=True)
    t.start()
    return True
