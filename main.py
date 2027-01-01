import streamlit as st
import streamlit.components.v1 as components
import base64
import json
from datetime import datetime, time as dtime, timezone, timedelta
from broker_manager import MultiBrokerHandler
from market_engine import MultiIndexLiveEngine, INDEX_CONFIG
from streamlit_autorefresh import st_autorefresh
from trade_vault import get_vault, log_event, record_closed_trade, render_vault_dashboard
from device_guard import init_device_id
from disk_vault import restore_vault_and_broker, save_to_disk
from phone_guard import get_my_phone_vault, save_all_phone_vaults
get_vault = get_my_phone_vault
from autonomous_engine import start_autonomous_engine
from multi_broker_vault import save_broker_profile, render_saved_brokers_manager
from security_daemon import start_background_security_daemon
from future_predictor import analyze_present_and_future
from system_doctor import render_system_health_panel
start_background_security_daemon()


st.set_page_config(page_title="Algo Trading Portal - Institutional Shield", page_icon="🛡️", layout="centered")

def get_market_status():
    utc_now = datetime.now(timezone.utc)
    ist_now = utc_now + timedelta(hours=5, minutes=30)
    current_time = ist_now.time()
    if ist_now.weekday() >= 5:
        return False, "Market Closed (Weekend)", ist_now
    if dtime(9, 15) <= current_time <= dtime(15, 15):
        return True, "Market Open (Active 1-Sec Scanner)", ist_now
    elif current_time < dtime(9, 15):
        return False, "Pre-Market (Waiting for 09:15 AM)", ist_now
    return False, "Market Closed (Post 03:15 PM - Locked)", ist_now

is_market_open, market_msg, ist_now = get_market_status()

defaults = {"broker_connected": False, "selected_broker": "Angel One", "creds": {}, "broker_handler": None, "market_engine": MultiIndexLiveEngine(), "bot_running": False, "capital_locked": False, "lock_reason": "", "danger_alarm": False, "danger_reason": "", "trading_mode": "PAPER (Safe Test)", "max_loss_limit": -1000.0, "lots_per_index": 1, "active_trades": {}, "prev_spots": {}, "realized_pnl": 0.0, "scan_count": 0, "logs": []}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v
# init_device_id()
start_autonomous_engine()
_v = get_my_phone_vault()
restore_vault_and_broker(_v)
st.session_state.capital_locked = _v.get("capital_locked", st.session_state.capital_locked)
st.session_state.lock_reason = _v.get("lock_reason", st.session_state.lock_reason)

st.session_state.bot_running = _v["bot_running"]
st.session_state.active_trades = _v["active_trades"]
st.session_state.realized_pnl = _v["realized_pnl"]
if not st.session_state.broker_connected and _v.get("broker_connected") and _v.get("creds"):
    st.session_state.broker_connected = True
    st.session_state.selected_broker = _v.get("selected_broker", "Angel One")
    st.session_state.creds = _v.get("creds", {})
    if _v.get("broker_handler"):
        st.session_state.broker_handler = _v["broker_handler"]


st.session_state.scan_count += 1

def add_log(msg):
    log_event(msg)
    ts = ist_now.strftime("%H:%M:%S")
    st.session_state.logs.insert(0, f"[{ts}] {msg}")
    st.session_state.logs = st.session_state.logs[:100]

# components.html("<script>const saved=localStorage.getItem('algo_pro_vault');if(saved&&!window.parent.location.search.includes('vault=')){const u=new URL(window.parent.location.href);u.searchParams.set('vault',saved);window.parent.location.replace(u.toString());}</script>", height=0)

if not st.session_state.broker_connected and ("vault" in st.query_params or "session" in st.query_params):
    try:
        raw_b64 = st.query_params.get("vault") or st.query_params.get("session")
        decoded = json.loads(base64.urlsafe_b64decode(raw_b64.encode()).decode())
        b_name = decoded.get("broker_name")
        b_creds = decoded.get("creds", {})
        if b_name and b_creds:
            handler = MultiBrokerHandler(b_name, b_creds)
            ok, msg = handler.connect()
            if ok:
                st.session_state.broker_connected = True
                st.session_state.selected_broker = b_name
                st.session_state.creds = b_creds
                st.session_state.broker_handler = handler
                add_log(f"🔄 Daily Auto-Login Success: {b_name} ({b_creds.get('client_id', '')})")
    except Exception as e:
        add_log(f"Auto-login retry needed: {e}")

def trigger_danger_alarm(reason):
    st.session_state.danger_alarm = True
    st.session_state.danger_reason = reason
    components.html("<script>try{const c=new(window.AudioContext||window.webkitAudioContext)();const o=c.createOscillator();const g=c.createGain();o.type='sawtooth';o.frequency.setValueAtTime(980,c.currentTime);o.frequency.exponentialRampToValueAtTime(420,c.currentTime+0.6);g.gain.setValueAtTime(0.4,c.currentTime);o.connect(g);g.connect(c.destination);o.start();o.stop(c.currentTime+0.9);}catch(e){}</script>", height=0)

def trigger_capital_lock(reason):
    st.session_state.bot_running = False
    get_vault()["bot_running"] = False
    st.session_state.capital_locked = True
    st.session_state.lock_reason = reason
    trigger_danger_alarm(f"CAPITAL LOCKED: {reason}")
    add_log(f"🔒 AUTO CAPITAL LOCK: {reason}")

def execute_emergency_square_off(reason="Emergency Button Pressed"):
    st.session_state.bot_running = False
    get_vault()["bot_running"] = False
    st.session_state.capital_locked = True
    st.session_state.lock_reason = reason
    for _idx, _t in list(st.session_state.active_trades.items()):
        _exit_px = _t.get("highest", _t["entry"])
        _pnl = round((_exit_px - _t["entry"]) * _t["qty"], 2)
        st.session_state.realized_pnl += _pnl
        record_closed_trade(_idx, _t["symbol"], _t["side"], _t["qty"], _t["entry"], _exit_px, _pnl, reason)
        add_log(f"🏁 AUTO CLOSE {_t['symbol']} @ ₹{_exit_px} | P&L: ₹{_pnl:+.2f}")
    st.session_state.active_trades.clear()
    get_vault()["active_trades"].clear()
    trigger_danger_alarm(reason)
    add_log(f"🚨 EMERGENCY EXIT ALL: {reason}")
    if st.session_state.broker_connected and st.session_state.broker_handler:
        if st.session_state.trading_mode == "LIVE REAL MONEY":
            ok, res_logs = st.session_state.broker_handler.square_off_all()
            for item in res_logs:
                add_log(f"Broker Exit: {item}")
        else:
            add_log("✅ Paper Trading positions closed safely.")

if ist_now.time() >= dtime(15, 15) and (st.session_state.bot_running or len(st.session_state.active_trades) > 0):
    execute_emergency_square_off("03:15 PM Auto Market Close Square-Off")
if is_market_open and st.session_state.capital_locked and "03:15 PM" in st.session_state.lock_reason:
    st.session_state.capital_locked = False
    st.session_state.lock_reason = ""
    add_log("🔓 09:15 AM Market Open: Daily Lock Auto-Removed")
# st_autorefresh(interval=4000, key="live_market_heartbeat")

css_code = """<style>
[data-stale='true']{opacity:1 !important;transition:none !important;}
.stApp{background-color:#0F172A;color:#F8FAFC;}
[data-stale='true'],[data-testid='stVerticalBlock'],.element-container{opacity:1!important;transition:none!important;filter:none!important;}

pre, code,label p,[data-testid="stRadio"] label p {color:#F8FAFC !important; font-weight:600 !important;}
[data-testid="stMetricValue"] div {color:#38BDF8 !important; font-weight:700 !important;}
[data-testid="stMetricLabel"] p {color:#94A3B8 !important;}
.shield-box{background:linear-gradient(135deg,#1E293B 0%,#0F172A 100%);border:1px solid #334155;border-left:4px solid #38BDF8;border-radius:12px;padding:14px 16px;margin-bottom:14px;box-shadow:0 4px 12px rgba(0,0,0,0.3);}
.danger-beacon{background:linear-gradient(90deg,#7F1D1D,#991B1B);border:2px solid #EF4444;color:#FECACA;padding:14px;border-radius:12px;text-align:center;font-weight:bold;margin-bottom:14px;}
.idx-box{background:#1E293B;border:1px solid #334155;border-radius:10px;padding:12px 14px;margin-bottom:10px;}
button[kind="secondary"] p {color:#0F172A !important; font-weight:700 !important;}
</style>"""
st.markdown(css_code, unsafe_allow_html=True)

st.markdown(
    f"<div style='text-align:center;padding:6px 0 10px 0;'>"
    f"<div style='font-size:1.85rem;font-weight:900;color:#FACC15;letter-spacing:1px;'>ALGO TRADING PORTAL</div>"
    f"<div style='font-size:0.82rem;color:#94A3B8;margin-top:4px;'>1-Sec Live Scanner #{st.session_state.scan_count} • 5% Trailing Profit & Capital Lock Shield</div>"
    f"</div>",
    unsafe_allow_html=True
)

menu_option = st.radio("Navigation", ["📊 Live Dashboard", "🔑 Broker Account Settings", "📜 Execution Logs"], horizontal=True, label_visibility="collapsed")
st.markdown("<hr style='border:0.5px solid #334155;margin:8px 0 14px 0;'>", unsafe_allow_html=True)

if st.session_state.danger_alarm:
    st.markdown(f'<div class="danger-beacon">🚨 KHATRE KI GHANTI / DANGER ALERT 🚨<br><span style="font-size:0.9rem;">{st.session_state.danger_reason}</span></div>', unsafe_allow_html=True)
    c_al1, c_al2 = st.columns(2)
    with c_al1:
        if st.button("🛑 SABHI ORDERS EXIT KAREIN", type="primary", use_container_width=True):
            execute_emergency_square_off("User Triggered Emergency Exit From Alarm!")
            st.rerun()
    with c_al2:
        if st.button("🔕 Sirf Siren Band Karein", use_container_width=True):
            st.session_state.danger_alarm = False
            st.session_state.danger_reason = ""
            st.rerun()

if st.session_state.broker_connected:
    user_title = f"{st.session_state.selected_broker.upper()} • {st.session_state.creds.get('client_id', '')}"
    user_sub = f"Mode: {st.session_state.trading_mode} | 1-Sec Scanner Active"
else:
    user_title = "GUEST / UNCONNECTED"
    user_sub = "Upar '🔑 Broker Account Settings' par tap karke apna broker jodein"

st.markdown(f'<div class="shield-box"><div style="font-size:0.75rem;color:#94A3B8;">ACTIVE USER & BROKER</div><div style="font-size:1.1rem;font-weight:bold;color:#F8FAFC;">👤 {user_title}</div><div style="font-size:0.85rem;color:#38BDF8;">{user_sub}</div></div>', unsafe_allow_html=True)
if ist_now.strftime("%Y-%m-%d") in {"2026-01-26", "2026-03-03", "2026-03-26", "2026-03-31", "2026-04-03", "2026-04-14", "2026-05-01", "2026-08-15", "2026-09-14", "2026-10-02", "2026-10-20", "2026-11-08", "2026-11-24", "2026-12-25"}:
    is_market_open = False
    market_msg = "Market Closed (NSE/BSE Exchange Holiday)"
    
if is_market_open:
    st.success(f"🟢 {market_msg}")
else:
    st.warning(f"🟠 {market_msg}")

real_bal = st.session_state.broker_handler.get_balance() if st.session_state.broker_connected else 5000.0
# real_bal = st.session_state.broker_handler.get_live_funds() if (st.session_state.broker_connected and st.session_state.broker_handler and is_market_open) else 10000.0
total_balance = (10000.0 + st.session_state.realized_pnl) if st.session_state.trading_mode == "PAPER (Safe Test)" else real_bal

risk_cap = total_balance * 0.50
safe_reserve = total_balance * 0.50
has_min_capital = total_balance >= 5000.0

col1, col2, col3 = st.columns(3)
col1.metric("TOTAL BALANCE", f"₹{total_balance:,.2f}")
col2.metric("50% RISK CAP", f"₹{risk_cap:,.2f}")
col3.metric("50% SAFE RESERVE", f"₹{safe_reserve:,.2f}")

if st.session_state.broker_connected and not has_min_capital:
    st.error("⚠️ Minimum ₹5,000 Capital Zaroori Hai (Abhi balance ₹5,000 se kam hai — Live Trading locked).")

if menu_option != "🔑 Broker Account Settings":
    st_autorefresh(interval=3000, limit=None, key="live_1sec_scanner_refresh")

if menu_option == "🔑 Broker Account Settings":
    st.subheader("⚙️ Trading Mode & Risk Limits")
    st.session_state.trading_mode = st.radio("Trading Mode", ["PAPER (Safe Test)", "LIVE REAL MONEY"], index=0 if st.session_state.trading_mode == "PAPER (Safe Test)" else 1, horizontal=True)
    get_vault()["trading_mode"] = st.session_state.trading_mode
    st.session_state.lots_per_index = st.number_input("Lots Per Index", min_value=1, max_value=20, value=int(st.session_state.lots_per_index))
    st.session_state.max_loss_limit = st.number_input("Max Daily Loss Alarm Limit (₹)", value=float(st.session_state.max_loss_limit), step=100.0)
    st.markdown("---")
    render_saved_brokers_manager()
    st.subheader("🔑 Select & Connect Your Broker")
    brokers_list = ["Angel One", "Kotak Neo", "Dhan", "Zerodha Kite", "Upstox"]
    default_idx = brokers_list.index(st.session_state.selected_broker) if st.session_state.selected_broker in brokers_list else 0
    chosen_broker = st.selectbox("Apna Broker Chunein", brokers_list, index=default_idx)
    prev = st.session_state.creds
    new_creds = {}
    if chosen_broker == "Angel One":
        new_creds["client_id"] = st.text_input("Angel Client ID", value=prev.get("client_id", ""))
        new_creds["api_key"] = st.text_input("SmartAPI Key", value=prev.get("api_key", ""), type="password")
        new_creds["password"] = st.text_input("MPIN / Password", value=prev.get("password", ""), type="password")
        new_creds["totp_secret"] = st.text_input("TOTP Secret Key", value=prev.get("totp_secret", ""), type="password")
    elif chosen_broker == "Kotak Neo":
        new_creds["client_id"] = st.text_input("Kotak UCC (Client ID)", value=prev.get("client_id", ""))
        new_creds["mobile_number"] = st.text_input("Registered Mobile (+91...)", value=prev.get("mobile_number", ""))
        new_creds["access_token"] = st.text_input("Neo Access Token", value=prev.get("access_token", ""), type="password")
        new_creds["password"] = st.text_input("MPIN", value=prev.get("password", ""), type="password")
        new_creds["totp_secret"] = st.text_input("TOTP Secret Key", value=prev.get("totp_secret", ""), type="password")
    elif chosen_broker == "Dhan":
        new_creds["client_id"] = st.text_input("Dhan Client ID", value=prev.get("client_id", ""))
        new_creds["access_token"] = st.text_input("Dhan Access Token", value=prev.get("access_token", ""), type="password")
    elif chosen_broker in ["Zerodha Kite", "Upstox"]:
        new_creds["client_id"] = st.text_input(f"{chosen_broker} User ID", value=prev.get("client_id", ""))
        new_creds["api_key"] = st.text_input("API Key", value=prev.get("api_key", ""), type="password")
        new_creds["access_token"] = st.text_input("Daily Access Token", value=prev.get("access_token", ""), type="password")

    c_btn1, c_btn2 = st.columns(2)
    with c_btn1:
        if st.button("✅ Connect & Save Broker", type="primary", use_container_width=True):
            handler = MultiBrokerHandler(chosen_broker, new_creds)
            ok, msg = handler.connect()
            if ok:
                st.session_state.broker_connected = True
                st.session_state.selected_broker = chosen_broker
                st.session_state.creds = new_creds
                st.session_state.broker_handler = handler
                get_vault()["broker_handler"] = handler
                get_vault()["trading_mode"] = st.session_state.trading_mode
                get_vault()["broker_connected"] = True
                get_vault()["selected_broker"] = chosen_broker
                get_vault()["creds"] = new_creds
                save_to_disk(get_vault())
                save_all_phone_vaults()
                save_broker_profile(chosen_broker, new_creds, handler)

                b64_vault = base64.urlsafe_b64encode(json.dumps({"broker_name": chosen_broker, "creds": new_creds}).encode()).decode()
                components.html(f"<script>localStorage.setItem('algo_pro_vault', '{b64_vault}');</script>", height=0)
                add_log(f"✅ Connected: {chosen_broker} ({new_creds.get('client_id', '')})")
                st.success(f"Connected: {msg}")
                st.rerun()
            else:
                st.error(f"Connection Failed: {msg}")
    with c_btn2:
        if st.session_state.broker_connected:
            if st.button("🔌 Disconnect Broker", use_container_width=True):
                components.html("<script>localStorage.removeItem('algo_pro_vault');</script>", height=0)
                st.session_state.broker_connected = False
                st.session_state.creds = {}
                st.session_state.broker_handler = None
                get_vault()["broker_connected"] = False
                get_vault()["creds"] = {}
                get_vault()["broker_handler"] = None
                save_to_disk(get_vault())
                get_vault()["trading_mode"] = st.session_state.trading_mode
                save_all_phone_vaults()
                st.rerun()
                
elif menu_option == "📜 Execution Logs":
    render_vault_dashboard()
    # st.subheader("📜 Live 1-Sec Scanner & Execution Logs")
    # for log in st.session_state.logs or ["Abhi koi log nahi hai."]:
        # st.text(log)

else:
    st.subheader("📡 1-Second Live Market Scanner (All 5 Indices)")
    c_sl, c_tg = st.columns(2)
    sl_val = c_sl.number_input("🛡️ Trailing SL % (Default 5%)", min_value=2.0, max_value=50.0, value=float(get_vault().get("custom_sl_pct", 5.0)), step=1.0)
    tg_val = c_tg.number_input("🎯 Profit Target %", min_value=5.0, max_value=200.0, value=float(get_vault().get("custom_target_pct", 30.0)), step=5.0)
    if sl_val != get_vault().get("custom_sl_pct") or tg_val != get_vault().get("custom_target_pct"):
        get_vault()["custom_sl_pct"] = sl_val
        get_vault()["custom_target_pct"] = tg_val
        save_all_phone_vaults()      
    if st.session_state.capital_locked:
        st.error(f"🔒 CAPITAL LOCKED: {st.session_state.lock_reason}")
        if st.button("🔓 Unlock Capital", use_container_width=True):
            st.session_state.capital_locked = False
            st.session_state.lock_reason = ""
            st.rerun()
    else:
        b_c1, b_c2 = st.columns(2)
        with b_c1:
            if not st.session_state.bot_running:
                if st.button("▶️ START AUTO BOT", type="primary", use_container_width=True):
                    st.session_state.bot_running = True  
                    get_vault()["bot_running"] = True
                    add_log(f"🚀 Bot Started ({st.session_state.trading_mode})")
                    st.rerun()
            else:
                if st.button("⏸️ STOP AUTO BOT", use_container_width=True):
                    st.session_state.bot_running = False
                    get_vault()["bot_running"] = False
                    add_log("⏸️ Bot Stopped")
                    st.rerun()
        with b_c2:
            if st.button("🚨 EMERGENCY EXIT ALL", use_container_width=True):
                execute_emergency_square_off("Emergency Button Pressed")
                st.rerun()

    engine = st.session_state.market_engine
    handler = st.session_state.broker_handler
    unrealized_pnl = 0.0
    sideways_count = 0
    crash_indices = []
    glitch_indices = []

    for idx_name in INDEX_CONFIG.keys():
        snap = get_vault().get("live_snapshot", {}).get(idx_name)
        if snap:
            spot, chg_pct = snap["spot"], snap["chg_pct"]
            signal, ce_ltp, pe_ltp = snap["signal"], snap["ce_ltp"], snap["pe_ltp"]
            ce_contract, pe_contract = None, None

        else:
            spot, chg_pct = engine.get_live_spot_and_change(idx_name, handler)
        # spot, chg_pct = engine.get_live_spot_and_change(idx_name, handler)
        prev_spot = st.session_state.prev_spots.get(idx_name, spot)
        spot = spot or prev_spot
        if spot:
            st.session_state.prev_spots[idx_name] = spot
        tick_up = (spot >= prev_spot) if (spot and prev_spot) else True
        num_color = "#22C55E" if (chg_pct >= 0 and tick_up) else "#EF4444"
        arrow = "▲" if chg_pct >= 0 else "▼"
        is_glitch = abs(chg_pct) >= 15.0
        is_idx_crash = (-15.0 < chg_pct <= -2.5) or (3.5 <= chg_pct < 15.0)
        if is_glitch:
            glitch_indices.append(idx_name)
        elif is_idx_crash:
            crash_indices.append(f"{idx_name} ({chg_pct:+.2f}%)")
        # if not snap:
        signal = engine.ai_signal_filter(chg_pct, idx_name)
        if signal == "SIDEWAYS":
            sideways_count += 1
        ce_contract, pe_contract = engine.get_atm_option_contracts(idx_name, spot) if spot else (None, None)
        ce_sym = ce_contract["symbol"] if ce_contract else f"{idx_name} ATM CE"
        pe_sym = pe_contract["symbol"] if pe_contract else f"{idx_name} ATM PE"
        ce_ltp = handler.get_ltp(ce_contract["exchange"], ce_sym, ce_contract["token"]) if (handler and hasattr(handler, "get_ltp") and ce_contract) else None
        pe_ltp = handler.get_ltp(pe_contract["exchange"], pe_sym, pe_contract["token"]) if (handler and hasattr(handler, "get_ltp") and pe_contract) else None

        if st.session_state.trading_mode == "PAPER (Safe Test)" and spot:
            step = INDEX_CONFIG[idx_name]["step"]
            atm = round(spot / step) * step
            lot = INDEX_CONFIG[idx_name]["lot_size"]
            exch = INDEX_CONFIG[idx_name]["exch_seg"]
            if not ce_contract:
                ce_contract = {"symbol": f"{idx_name} {atm} CE (PAPER)", "token": "0000", "exchange": exch, "strike": atm, "lot_size": lot}
            if not pe_contract:
                pe_contract = {"symbol": f"{idx_name} {atm} PE (PAPER)", "token": "0000", "exchange": exch, "strike": atm, "lot_size": lot}
            if not ce_ltp:
                ce_ltp = round(max(12.0, 24.0 + (chg_pct * 8.0)), 2)
            if not pe_ltp:
                pe_ltp = round(max(12.0, 24.0 - (chg_pct * 8.0)), 2)
                

        active = st.session_state.active_trades.get(idx_name)
        idx_pnl = 0.0
        if active:
            curr_ltp = ce_ltp if active["side"] == "CE" else pe_ltp
            if curr_ltp:
                idx_pnl = round((curr_ltp - active["entry"]) * active["qty"], 2)
                if curr_ltp > active["highest"]:
                    active["highest"] = curr_ltp
                    new_sl = round(curr_ltp * 0.95, 2)
                    if new_sl > active["sl"]:
                        active["sl"] = new_sl
                        add_log(f"📈 TRAIL SL UP {active['symbol']}: New SL ₹{active['sl']}")
                if curr_ltp <= active["sl"]:
                    if st.session_state.trading_mode == "LIVE REAL MONEY" and handler:
                        ok_exit, exit_res = handler.place_limit_order(active["symbol"], active["token"], "SELL", active["qty"], max(0.05, curr_ltp * 0.98), active["exchange"])
                        if not ok_exit:
                            trigger_danger_alarm(f"EXIT FAILED ({active['symbol']}): {exit_res}")
                    st.session_state.realized_pnl += idx_pnl
                    record_closed_trade(idx_name, active["symbol"], active["side"], active["qty"], active["entry"], curr_ltp, idx_pnl, "5% SL Exit")
                    add_log(f"🛑 5% SL EXIT {active['symbol']} @ ₹{curr_ltp} | P&L: ₹{idx_pnl}")
                    del st.session_state.active_trades[idx_name]
                    active = None
                    idx_pnl = 0.0
        unrealized_pnl += idx_pnl

        used_budget = sum(t["entry"] * t["qty"] for t in st.session_state.active_trades.values())
        remaining_budget = max(0.0, risk_cap - used_budget)
        if not active and st.session_state.bot_running and not st.session_state.capital_locked and (not is_glitch) and (not is_idx_crash) and is_market_open and signal in ["BUY_CE", "BUY_PE"]:
            if st.session_state.trading_mode == "LIVE REAL MONEY" and not has_min_capital:
                add_log("⚠️ Minimum ₹5,000 balance nahi hai — order skipped.")
            else:
                chosen = ce_contract if signal == "BUY_CE" else pe_contract
                entry_ltp = ce_ltp if signal == "BUY_CE" else pe_ltp
                if chosen and entry_ltp and entry_ltp > 5.0:
                    qty = chosen["lot_size"] * int(st.session_state.lots_per_index)
                    trade_cost = entry_ltp * qty
                    if trade_cost <= remaining_budget:
                        order_ok = True
                        oid = "PAPER"
                        if st.session_state.trading_mode == "LIVE REAL MONEY" and handler:
                            order_ok, oid = handler.place_limit_order(chosen["symbol"], chosen["token"], "BUY", qty, round(entry_ltp * 1.02, 2), chosen["exchange"])
                        if order_ok:
                            st.session_state.active_trades[idx_name] = {"side": "CE" if signal == "BUY_CE" else "PE", "symbol": chosen["symbol"], "token": chosen["token"], "exchange": chosen["exchange"], "entry": entry_ltp, "highest": entry_ltp, "sl": round(entry_ltp * 0.95, 2), "qty": qty, "order_id": oid}
                            get_my_phone_vault()["active_trades"][idx_name] = st.session_state.active_trades[idx_name]
                            add_log(f"🟢 {signal} {chosen['symbol']} x{qty} @ ₹{entry_ltp}")
                        else:
                            trigger_danger_alarm(f"ORDER FAILED ({chosen['symbol']}): {oid}")

        status_line = f"🟢 BUY {active['symbol']} @ ₹{active['entry']} | Live: ₹{curr_ltp} | SL: ₹{active['sl']} | P&L: ₹{idx_pnl:+.2f}" if active else f"Signal: {signal}"
        st.markdown(f'<div class="idx-box"><div style="display:flex;justify-content:space-between;"><span style="font-weight:bold;color:#F8FAFC;">{idx_name}</span><span style="font-weight:bold;color:{num_color};">{spot or 0:,.2f} ({arrow} {chg_pct:+.2f}%)</span></div><div style="font-size:0.82rem;color:#94A3B8;margin-top:4px;">{ce_sym}: ₹{ce_ltp or 0} | {pe_sym}: ₹{pe_ltp or 0}</div><div style="font-size:0.8rem;color:#38BDF8;margin-top:4px;">{status_line}</div></div>', unsafe_allow_html=True)
        _f_rep = analyze_present_and_future(idx_name, spot, chg_pct, signal)
        st.caption(f"🔮 {_f_rep['future']} (Score: {_f_rep['future_score']}%)")

    p_col1, p_col2 = st.columns(2)
    p_col1.metric("REALIZED P&L", f"₹{st.session_state.realized_pnl:+,.2f}")
    p_col2.metric("UNREALIZED P&L", f"₹{unrealized_pnl:+,.2f}")
    _tot_trades = len(get_my_phone_vault().get("trade_history", []))
    _est_brokerage = _tot_trades * 40.0
    _est_gst_tax = round(_tot_trades * 18.0, 2)
    _total_charges = round(_est_brokerage + _est_gst_tax, 2)
    _net_after_tax = round(st.session_state.realized_pnl - _total_charges, 2)
    b_col1, b_col2, b_col3 = st.columns(3)
    b_col1.metric("🧾 BROKERAGE (₹40/Trade)", f"₹{_est_brokerage:.2f}", f"{_tot_trades} Trades")
    b_col2.metric("🏛️ GST + STT TAX", f"₹{_est_gst_tax:.2f}", "18% GST + Govt Tax")
    b_col3.metric("💰 ASLI NET P&L", f"₹{_net_after_tax:+.2f}", f"Total Kharch: ₹{_total_charges:.2f}")

    if st.session_state.bot_running and (st.session_state.realized_pnl + unrealized_pnl) <= st.session_state.max_loss_limit:
        execute_emergency_square_off("Max Daily Loss Limit Hit")
        st.rerun()

    if st.session_state.bot_running and len(crash_indices) >= 2:
        trigger_capital_lock(f"Multi-Index Crash: {', '.join(crash_indices)}")
        st.rerun()

st.markdown("<div style='text-align:center;color:#64748B;font-size:0.75rem;margin-top:16px;'>🛡️ Institutional Shield • Algo Trading Portal</div>", unsafe_allow_html=True)
render_system_health_panel()




