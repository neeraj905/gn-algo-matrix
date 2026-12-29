import threading
import time
from datetime import datetime, time as dtime, timezone, timedelta
import streamlit as st
from future_predictor import analyze_present_and_future, lock_single_index, is_index_locked
from phone_guard import get_all_phone_vaults, save_all_phone_vaults
from market_engine import MultiIndexLiveEngine, INDEX_CONFIG
from broker_manager import MultiBrokerHandler

def ist_now():
    return datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)

def _bg_log(vault, msg):
    ts = ist_now().strftime("%H:%M:%S")
    vault["logs"].insert(0, f"[{ts}] {msg}")
    vault["logs"] = vault["logs"][:100]

def _bg_close_trade(vault, idx_name, t, exit_px, reason):
    pnl = round((exit_px - t["entry"]) * t["qty"], 2)
    vault["realized_pnl"] = round(vault.get("realized_pnl", 0.0) + pnl, 2)
    direction = "🟢 CALL BUY" if t["side"] == "CE" else "🔴 PUT BUY"
    vault["trade_history"].insert(0, {
        "Time": ist_now().strftime("%H:%M:%S"),
        "Index": idx_name,
        "Type": direction,
        "Contract": t["symbol"],
        "Qty": t["qty"],
        "Buy ₹": round(t["entry"], 2),
        "Sell ₹": round(exit_px, 2),
        "P&L ₹": pnl,
        "Status": reason
    })
    _bg_log(vault, f"🏁 EXIT {t['symbol']} @ ₹{exit_px} | P&L: ₹{pnl:+.2f} ({reason})")

def _autonomous_worker():
    engine = MultiIndexLiveEngine()
    prev_spots = {}
    while True:
        try:
            now = ist_now()
            curr_t = now.time()
            is_weekday = now.weekday() < 5
            if now.strftime("%Y-%m-%d") in {"2026-01-26", "2026-03-03", "2026-03-26", "2026-03-31", "2026-04-03", "2026-04-14", "2026-05-01", "2026-08-15", "2026-09-14", "2026-10-02", "2026-10-20", "2026-11-08", "2026-11-24", "2026-12-25"}:
                is_weekday = False
            is_open = is_weekday and (dtime(9, 25) <= curr_t < dtime(15, 10))

            all_v = get_all_phone_vaults()
            for pid, vault in list(all_v.items()):
                # Auto-restore broker in background if needed
                if vault.get("broker_connected") and not vault.get("broker_handler") and vault.get("creds"):
                    h = MultiBrokerHandler(vault.get("selected_broker", "Angel One"), vault["creds"])
                    ok, _ = h.connect()
                    if ok:
                        vault["broker_handler"] = h

                handler = vault.get("broker_handler")
                mode = vault.get("trading_mode", "PAPER (Safe Test)")

                # 09:15 AM Auto-Unlock
                if is_open and vault.get("capital_locked") and "03:15 PM" in vault.get("lock_reason", ""):
                    vault["capital_locked"] = False
                    vault["lock_reason"] = ""
                    _bg_log(vault, "🔓 09:15 AM Market Open: Daily Lock Auto-Removed")
                    save_all_phone_vaults()

                # 03:15 PM Auto Square-Off & Lock (Bina Phone Khole)
                if is_weekday and curr_t >= dtime(15, 10):
                    if vault.get("bot_running") or len(vault.get("active_trades", {})) > 0:
                        if mode == "LIVE REAL MONEY" and handler and getattr(handler, "connected", False):
                            handler.square_off_all()
                        for idx_name, t in list(vault.get("active_trades", {}).items()):
                            exit_px = t.get("highest", t["entry"])
                            _bg_close_trade(vault, idx_name, t, exit_px, "03:15 PM Auto-Lock")
                        vault["active_trades"].clear()
                        vault["bot_running"] = False
                        vault["capital_locked"] = True
                        vault["lock_reason"] = "03:15 PM Auto Market Close Square-Off"
                        _bg_log(vault, "🔒 03:15 PM AUTO SQUARE-OFF & CAPITAL LOCKED")
                        save_all_phone_vaults()
                        continue

                # Background Market Scan & Trade Execution (9:15 AM - 3:15 PM)
                snapshot = {}
                unrealized = 0.0
                for idx_name in INDEX_CONFIG.keys():
                    spot, chg_pct = engine.get_live_spot_and_change(idx_name, handler)
                    spot = spot or prev_spots.get(idx_name)
                    if not spot:
                        continue
                    prev_spots[idx_name] = spot
                    signal = engine.ai_signal_filter(chg_pct, idx_name)
                    ce_c, pe_c = engine.get_atm_option_contracts(idx_name, spot)
                    ce_ltp = handler.get_ltp(ce_c["exchange"], ce_c["symbol"], ce_c["token"]) if (handler and getattr(handler, "connected", False) and ce_c) else None
                    pe_ltp = handler.get_ltp(pe_c["exchange"], pe_c["symbol"], pe_c["token"]) if (handler and getattr(handler, "connected", False) and pe_c) else None

                    if mode == "PAPER (Safe Test)":
                        step = INDEX_CONFIG[idx_name]["step"]
                        atm = round(spot / step) * step
                        lot = INDEX_CONFIG[idx_name]["lot_size"]
                        exch = INDEX_CONFIG[idx_name]["exch_seg"]
                        if not ce_c:
                            ce_c = {"symbol": f"{idx_name} {atm} CE (PAPER)", "token": "0000", "exchange": exch, "strike": atm, "lot_size": lot}
                        if not pe_c:
                            pe_c = {"symbol": f"{idx_name} {atm} PE (PAPER)", "token": "0000", "exchange": exch, "strike": atm, "lot_size": lot}
                        if not ce_ltp:
                            ce_ltp = round(max(12.0, 24.0 + (chg_pct * 8.0)), 2)
                        if not pe_ltp:
                            pe_ltp = round(max(12.0, 24.0 - (chg_pct * 8.0)), 2)

                    active = vault["active_trades"].get(idx_name)
                    idx_pnl = 0.0
                    if active:
                        curr_ltp = ce_ltp if active["side"] == "CE" else pe_ltp
                        if curr_ltp:
                            idx_pnl = round((curr_ltp - active["entry"]) * active["qty"], 2)
                            f_check = analyze_present_and_future(idx_name, spot, chg_pct, signal, active_trade=active, current_ltp=curr_ltp)
                            if f_check["emergency_exit_now"]:
                                if handler:
                                    handler.cancel_sl_order(active.get("sl_order_id"), is_paper=(mode != "LIVE REAL MONEY"))
                                if mode == "LIVE REAL MONEY" and handler:
                                    handler.place_order(active["exchange"], active["symbol"], active["token"], "SELL", active["qty"], curr_ltp)
                                _bg_close_trade(vault, idx_name, active, curr_ltp, f_check["exit_reason"])
                                del vault["active_trades"][idx_name]
                                lock_single_index(idx_name, seconds=180)
                                lock_single_index(idx_name, seconds=300)
                                save_all_phone_vaults()
                                active = None
                                idx_pnl = 0.0
                            elif active and curr_ltp > active["highest"]:
                                active["highest"] = curr_ltp
                                profit_pct = ((curr_ltp - active["entry"]) / active["entry"]) * 100.0
                                if profit_pct >= 10.0:
                                    # 10%+ profit hote hi kam se kam 7% profit pakka lock!
                                    new_sl = round(curr_ltp * 0.97, 2)
                                elif profit_pct >= 5.0:
                                    # 5%+ profit hote hi kam se kam 2.5% profit pakka lock (ab loss mein nahi jayega)!
                                    new_sl = round(max(active["entry"] * 1.025, curr_ltp * 0.96), 2)
                                else:
                                    new_sl = round(curr_ltp * 0.95, 2)
                                if new_sl > active["sl"]:
                                    active["sl"] = new_sl
                                    _bg_log(vault, f"📈 TRAIL SL UP {active['symbol']}: ₹{new_sl}")
                            if active and curr_ltp <= active["sl"]:
                                if handler:
                                    handler.cancel_sl_order(active.get("sl_order_id"), is_paper=(mode != "LIVE REAL MONEY"))
                                if mode == "LIVE REAL MONEY" and handler:
                                    handler.place_order(active["exchange"], active["symbol"], active["token"], "SELL", active["qty"], curr_ltp)
                                _bg_close_trade(vault, idx_name, active, curr_ltp, "5% SL Exit")
                                del vault["active_trades"][idx_name]
                                lock_single_index(idx_name, seconds=180)
                                save_all_phone_vaults()
                                active = None
                                idx_pnl = 0.0
                    unrealized += idx_pnl

                    # New Order Execution in Background (Even when phone/app is closed)
                    signal = analyze_present_and_future(idx_name, spot, chg_pct, signal)["final_signal"]

                    if not active and vault.get("bot_running") and not vault.get("capital_locked") and is_open and abs(chg_pct) < 8.0 and signal in ["BUY_CE", "BUY_PE"] and not is_index_locked(idx_name)[0] and len(vault["active_trades"]) == 0 and len(vault.get("trade_history", [])) < 6:
                        chosen = ce_c if signal == "BUY_CE" else pe_c
                        entry_ltp = ce_ltp if signal == "BUY_CE" else pe_ltp
                        if chosen and entry_ltp and entry_ltp > 0:
                            qty = chosen["lot_size"]
                            ok_ord, oid = True, "PAPER"
                            if mode == "LIVE REAL MONEY" and handler and getattr(handler, "connected", False):
                                ok_ord, oid = handler.place_order(chosen["exchange"], chosen["symbol"], chosen["token"], "BUY", qty, entry_ltp)
                            if ok_ord:
                                vault["active_trades"][idx_name] = {
                                    "side": "CE" if signal == "BUY_CE" else "PE",
                                    "symbol": chosen["symbol"],
                                    "token": chosen["token"],
                                    "exchange": chosen["exchange"],
                                    "entry": entry_ltp,
                                    "highest": entry_ltp,
                                    "sl": round(entry_ltp * 0.95, 2),
                                    "qty": qty,
                                    "order_id": oid
                                }
                                if handler:
                                    ok_sl, sl_oid, sl_msg = handler.place_hard_sl_order(exch, chosen["symbol"], chosen["token"], qty, vault["active_trades"][idx_name]["sl"], is_paper=(mode != "LIVE REAL MONEY"))
                                    if ok_sl:
                                        vault["active_trades"][idx_name]["sl_order_id"] = sl_oid
                                        _bg_log(vault, sl_msg)
                                _bg_log(vault, f"🟢 {signal} {chosen['symbol']} x{qty} @ ₹{entry_ltp}")
                                save_all_phone_vaults()

                    snapshot[idx_name] = {
                        "spot": spot,
                        "chg_pct": chg_pct,
                        "signal": signal,
                        "ce_ltp": ce_ltp,
                        "pe_ltp": pe_ltp,
                        "idx_pnl": idx_pnl
                    }
                vault["live_snapshot"] = snapshot
                vault["unrealized_pnl"] = round(unrealized, 2)
        except Exception:
            pass
        time.sleep(3)

@st.cache_resource
def start_autonomous_engine():
    t = threading.Thread(target=_autonomous_worker, daemon=True)
    t.start()
    return True
    
