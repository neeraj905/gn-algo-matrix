import streamlit as st
import streamlit.components.v1 as components
import base64, json
from datetime import datetime, time as dtime, timezone, timedelta
from broker_manager import MultiBrokerHandler
from market_engine import MultiIndexLiveEngine, INDEX_CONFIG
from streamlit_autorefresh import st_autorefresh

st.set_page_config(page_title="Algo Trading Portal", page_icon="🛡️", layout="centered")

def get_market_status():
    ist_now = datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)
    ct = ist_now.time()
    if ist_now.weekday() >= 5:
        return False, "Market Closed (Weekend)", ist_now
    if dtime(9, 15) <= ct <= dtime(15, 15):
        return True, "Market Open (1-Sec Scanner Active)", ist_now
    if ct < dtime(9, 15):
        return False, "Pre-Market (Waiting 09:15 AM)", ist_now
    return False, "Market Closed (Post 03:15 PM)", ist_now

is_market_open, market_msg, ist_now = get_market_status()

defaults = {
    "broker_connected": False, "selected_broker": "Angel One", "creds": {},
    "broker_handler": None, "market_engine": MultiIndexLiveEngine(),
    "bot_running": False, "capital_locked": False, "lock_reason": "",
    "danger_alarm": False, "danger_reason": "", "trading_mode": "PAPER (Safe Test)",
    "max_loss_limit": -1000.0, "lots_per_index": 1, "active_trades": {},
    "prev_spots": {}, "realized_pnl": 0.0, "logs": []
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

def add_log(msg):
    st.session_state.logs.insert(0, f"[{ist_now.strftime('%H:%M:%S')}] {msg}")
    st.session_state.logs = st.session_state.logs[:100]

components.html("<script>const s=localStorage.getItem('algo_pro_vault');if(s&&!window.parent.location.search.includes('vault=')){const u=new URL(window.parent.location.href);u.searchParams.set('vault',s);window.parent.location.replace(u.toString());}</script>", height=0)

if not st.session_state.broker_connected and "vault" in st.query_params:
    try:
        dec = json.loads(base64.urlsafe_b64decode(st.query_params["vault"].encode()).decode())
        h = MultiBrokerHandler(dec["broker_name"], dec["creds"])
        ok, _ = h.connect()
        if ok:
            st.session_state.broker_connected, st.session_state.selected_broker = True, dec["broker_name"]
            st.session_state.creds, st.session_state.broker_handler = dec["creds"], h
    except Exception:
        pass

def trigger_danger_alarm(reason):
    st.session_state.danger_alarm, st.session_state.danger_reason = True, reason
    components.html("<script>try{const c=new(window.AudioContext||window.webkitAudioContext)();const o=c.createOscillator();o.frequency.value=880;o.connect(c.destination);o.start();o.stop(c.currentTime+0.7);}catch(e){}</script>", height=0)

def execute_emergency_square_off(reason="Emergency Exit"):
    st.session_state.bot_running, st.session_state.capital_locked = False, True
    st.session_state.lock_reason, st.session_state.active_trades = reason, {}
    trigger_danger_alarm(reason)
    add_log(f"🚨 EMERGENCY EXIT: {reason}")
    if st.session_state.broker_connected and st.session_state.broker_handler and st.session_state.trading_mode == "LIVE REAL MONEY":
        _, res = st.session_state.broker_handler.square_off_all()
        for r in res:
            add_log(f"Broker: {r}")

if ist_now.time() >= dtime(15, 15) and st.session_state.bot_running:
    execute_emergency_square_off("03:15 PM Auto Close")

st.markdown("<style>.stApp{background:#0F172A!important;color:#F8FAFC!important;}header,[data-testid='stToolbar']{display:none!important;}.stApp p,.stApp span,.stApp label,.stApp div,[data-testid='stMetricValue']{color:#F8FAFC!important;}[data-testid='stMetricLabel'] p{color:#94A3B8!important;}.box{background:#1E293B;border:1px solid #334155;border-radius:10px;padding:12px;margin-bottom:10px;}</style>", unsafe_allow_html=True)

st.markdown('<div class="box" style="border-left:4px solid #38BDF8;"><b style="font-size:1.3rem;color:#38BDF8!important;">🛡️ ALGO TRADING PORTAL</b><br><span style="font-size:0.8rem;color:#94A3B8!important;">Multi-Broker Paper & Real Auto Trading</span></div>', unsafe_allow_html=True)

if st.session_state.danger_alarm:
    st.error(f"🚨 DANGER ALERT: {st.session_state.danger_reason}")
    a1, a2 = st.columns(2)
    if a1.button("🛑 EXIT ALL", type="primary", use_container_width=True):
        execute_emergency_square_off("Alarm Exit")
        st.rerun()
    if a2.button("🔕 Siren Band", use_container_width=True):
        st.session_state.danger_alarm = False
        st.rerun()

menu = st.radio("Menu", ["📡 Live Scanner", "🔑 Broker Settings", "📜 Logs"], horizontal=True, label_visibility="collapsed")

u_title = f"{st.session_state.selected_broker.upper()} ({st.session_state.creds.get('client_id','')})" if st.session_state.broker_connected else "GUEST / UNCONNECTED"
st.markdown(f'<div class="box"><b>👤 {u_title}</b><br><span style="color:#38BDF8!important;font-size:0.85rem;">Mode: {st.session_state.trading_mode}</span></div>', unsafe_allow_html=True)

if is_market_open:
    st.success(f"🟢 {market_msg}")
else:
    st.warning(f"🟠 {market_msg}")

try:
    real_bal = st.session_state.broker_handler.get_balance() if st.session_state.broker_connected else 5000.0
except Exception:
    real_bal = 5000.0

tot_bal = 10000.0 if (st.session_state.trading_mode == "PAPER (Safe Test)" and real_bal < 5000.0) else real_bal
risk_cap = tot_bal * 0.50
has_cap = tot_bal >= 5000.0

c1, c2, c3 = st.columns(3)
c1.metric("BALANCE", f"₹{tot_bal:,.0f}")
c2.metric("50% RISK", f"₹{risk_cap:,.0f}")
c3.metric("50% SAFE", f"₹{risk_cap:,.0f}")

if menu != "🔑 Broker Settings":
    st_autorefresh(interval=1000, limit=None, key="scanner_tick")

if menu == "🔑 Broker Settings":
    st.subheader("⚙️ Mode & Risk Settings")
    st.session_state.trading_mode = st.radio("Mode", ["PAPER (Safe Test)", "LIVE REAL MONEY"], index=0 if st.session_state.trading_mode == "PAPER (Safe Test)" else 1, horizontal=True)
    st.session_state.lots_per_index = st.number_input("Lots Per Index", 1, 20, int(st.session_state.lots_per_index))
    st.session_state.max_loss_limit = st.number_input("Max Loss Limit (₹)", value=float(st.session_state.max_loss_limit), step=100.0)
    st.subheader("🔑 Connect Broker")
    brokers = ["Angel One", "Kotak Neo", "Dhan", "Zerodha Kite", "Upstox"]
    b_choice = st.selectbox("Broker", brokers, index=brokers.index(st.session_state.selected_broker) if st.session_state.selected_broker in brokers else 0)
    prev, creds = st.session_state.creds, {}
    if b_choice == "Angel One":
        creds["client_id"] = st.text_input("Client ID", prev.get("client_id", ""))
        creds["api_key"] = st.text_input("API Key", prev.get("api_key", ""), type="password")
        creds["password"] = st.text_input("MPIN", prev.get("password", ""), type="password")
        creds["totp_secret"] = st.text_input("TOTP Secret", prev.get("totp_secret", ""), type="password")
    elif b_choice == "Kotak Neo":
        creds["client_id"] = st.text_input("UCC ID", prev.get("client_id", ""))
        creds["mobile_number"] = st.text_input("Mobile", prev.get("mobile_number", ""))
        creds["access_token"] = st.text_input("Access Token", prev.get("access_token", ""), type="password")
        creds["password"] = st.text_input("MPIN", prev.get("password", ""), type="password")
        creds["totp_secret"] = st.text_input("TOTP Secret", prev.get("totp_secret", ""), type="password")
    elif b_choice == "Dhan":
        creds["client_id"] = st.text_input("Dhan ID", prev.get("client_id", ""))
        creds["access_token"] = st.text_input("Access Token", prev.get("access_token", ""), type="password")
    else:
        creds["client_id"] = st.text_input("User ID", prev.get("client_id", ""))
        creds["api_key"] = st.text_input("API Key", prev.get("api_key", ""), type="password")
        creds["access_token"] = st.text_input("Access Token", prev.get("access_token", ""), type="password")
    b1, b2 = st.columns(2)
    if b1.button("✅ Connect Broker", type="primary", use_container_width=True):
        h = MultiBrokerHandler(b_choice, creds)
        ok, msg = h.connect()
        if ok:
            st.session_state.broker_connected, st.session_state.selected_broker = True, b_choice
            st.session_state.creds, st.session_state.broker_handler = creds, h
            b64 = base64.urlsafe_b64encode(json.dumps({"broker_name": b_choice, "creds": creds}).encode()).decode()
            components.html(f"<script>localStorage.setItem('algo_pro_vault','{b64}');</script>", height=0)
            add_log(f"✅ Connected: {b_choice}")
            st.rerun()
        else:
            st.error(f"Failed: {msg}")
    if st.session_state.broker_connected and b2.button("🔌 Disconnect", use_container_width=True):
        components.html("<script>localStorage.removeItem('algo_pro_vault');</script>", height=0)
        st.session_state.broker_connected, st.session_state.bot_running, st.session_state.creds, st.session_state.broker_handler = False, False, {}, None
        st.rerun()

elif menu == "📜 Logs":
    st.subheader("📜 Execution Logs")
    for l in st.session_state.logs or ["No logs yet."]:
        st.text(l)

else:
    st.subheader("🤖 Auto Bot Controls")
    if st.session_state.capital_locked:
        st.error(f"🔒 LOCKED: {st.session_state.lock_reason}")
        if st.button("🔓 Unlock", use_container_width=True):
            st.session_state.capital_locked = False
            st.rerun()
    else:
        k1, k2 = st.columns(2)
        if not st.session_state.bot_running:
            if k1.button("▶️ START BOT", type="primary", use_container_width=True):
                if st.session_state.trading_mode == "LIVE REAL MONEY" and (not st.session_state.broker_connected or not has_cap):
                    st.error("Connect Broker & ₹5,000 min balance required!")
                else:
                    st.session_state.bot_running = True
                    add_log("🚀 BOT STARTED")
                    st.rerun()
        else:
            if k1.button("⏸️ STOP BOT", use_container_width=True):
                st.session_state.bot_running = False
                add_log("⏸️ BOT STOPPED")
                st.rerun()
        if k2.button("🚨 EXIT ALL", use_container_width=True):
            execute_emergency_square_off("Emergency Button")
            st.rerun()

    st.subheader("📡 Live Market Scanner")
    eng, hnd = st.session_state.market_engine, st.session_state.broker_handler
    un_pnl = 0.0
    for idx in INDEX_CONFIG.keys():
        try:
            spot, chg = eng.get_live_spot_and_change(idx)
        except Exception as e:
            st.error(f"{idx} Error: {e}")
            spot, chg = 0.0, 0.0
        col_c = "#22C55E" if chg >= 0 else "#EF4444"
        sig = eng.evaluate_signal(chg)
        ce_c, pe_c = eng.get_atm_option_contracts(idx, spot) if spot else (None, None)
        ce_ltp = hnd.get_ltp(ce_c["exchange"], ce_c["symbol"], ce_c["token"]) if (hnd and ce_c) else None
        pe_ltp = hnd.get_ltp(pe_c["exchange"], pe_c["symbol"], pe_c["token"]) if (hnd and pe_c) else None
        if st.session_state.trading_mode == "PAPER (Safe Test)" and spot:
            ce_ltp = ce_ltp or round(max(12.0, 24.0 + chg * 8.0), 2)
            pe_ltp = pe_ltp or round(max(12.0, 24.0 - chg * 8.0), 2)
        act = st.session_state.active_trades.get(idx)
        pnl = 0.0
        if act:
            ltp = ce_ltp if act["side"] == "CE" else pe_ltp
            if ltp:
                pnl = round((ltp - act["entry"]) * act["qty"], 2)
                if ltp > act["highest"]:
                    act["highest"] = ltp
                    act["sl"] = max(act["sl"], round(ltp * 0.95, 2))
                if ltp <= act["sl"]:
                    if st.session_state.trading_mode == "LIVE REAL MONEY" and hnd:
                        hnd.place_limit_order(act["symbol"], act["token"], "SELL", act["qty"], max(0.05, round(ltp * 0.98, 2)), act["exchange"])
                    st.session_state.realized_pnl += pnl
                    add_log(f"🛑 SL EXIT {act['symbol']} P&L: ₹{pnl}")
                    del st.session_state.active_trades[idx]
                    act, pnl = None, 0.0
        un_pnl += pnl
        used = sum(t["entry"] * t["qty"] for t in st.session_state.active_trades.values())
        if not act and st.session_state.bot_running and not st.session_state.capital_locked and abs(chg) < 2.5 and (is_market_open or st.session_state.trading_mode == "PAPER (Safe Test)") and sig in ["BUY_CE", "BUY_PE"]:
            ch = ce_c if sig == "BUY_CE" else pe_c
            e_ltp = ce_ltp if sig == "BUY_CE" else pe_ltp
            if ch and e_ltp and e_ltp > 5.0:
                qty = ch["lot_size"] * int(st.session_state.lots_per_index)
                if e_ltp * qty <= max(0.0, risk_cap - used):
                    ok, oid = (hnd.place_limit_order(ch["symbol"], ch["token"], "BUY", qty, round(e_ltp * 1.02, 2), ch["exchange"]) if (st.session_state.trading_mode == "LIVE REAL MONEY" and hnd) else (True, "PAPER"))
                    if ok:
                        st.session_state.active_trades[idx] = {"side": "CE" if sig == "BUY_CE" else "PE", "symbol": ch["symbol"], "token": ch["token"], "exchange": ch["exchange"], "entry": e_ltp, "highest": e_ltp, "sl": round(e_ltp * 0.95, 2), "qty": qty}
                        add_log(f"🟢 {sig} {ch['symbol']} @ ₹{e_ltp}")
        badge = f"ACTIVE: {act['symbol']} | ₹{pnl:+.2f}" if act else f"Signal: {sig}"
        st.markdown(f'<div class="box"><b>{idx}</b> <span style="float:right;color:{col_c}!important;">{spot or 0:,.2f} ({chg:+.2f}%)</span><br><small>CE: ₹{ce_ltp or 0} | PE: ₹{pe_ltp or 0} | {badge}</small></div>', unsafe_allow_html=True)

    m1, m2 = st.columns(2)
    m1.metric("REALIZED P&L", f"₹{st.session_state.realized_pnl:+,.2f}")
    m2.metric("UNREALIZED P&L", f"₹{un_pnl:+,.2f}")
    if st.session_state.bot_running and (st.session_state.realized_pnl + un_pnl) <= st.session_state.max_loss_limit:
        execute_emergency_square_off("Max Daily Loss Hit")
        st.rerun()

st.markdown("---\n<div style='text-align:center;color:#64748B;font-size:0.75rem;'>🛡️ Algo Trading Portal • Institutional Shield</div>", unsafe_allow_html=True)
