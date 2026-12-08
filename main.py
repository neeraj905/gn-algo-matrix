import streamlit as st
import streamlit.components.v1 as components
import base64, json
from datetime import datetime, time as dtime, timezone, timedelta
from broker_manager import MultiBrokerHandler
from market_engine import MultiIndexLiveEngine, INDEX_CONFIG
from streamlit_autorefresh import st_autorefresh

st.set_page_config(page_title="Algo Trading Portal - Institutional Shield", page_icon="🛡️", layout="centered")

def get_market_status():
    ist_now = datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)
    ct = ist_now.time()
    if ist_now.weekday() >= 5:
        return False, "Market Closed (Weekend)", ist_now
    if dtime(9, 15) <= ct <= dtime(15, 15):
        return True, "Market Open (Active 1-Sec Scanner)", ist_now
    elif ct < dtime(9, 15):
        return False, "Pre-Market (Waiting for 09:15 AM)", ist_now
    return False, "Market Closed (Post 03:15 PM - Locked)", ist_now

is_market_open, market_msg, ist_now = get_market_status()

defaults = {"broker_connected": False, "selected_broker": "Angel One", "creds": {}, "broker_handler": None, "market_engine": MultiIndexLiveEngine(), "bot_running": False, "capital_locked": False, "lock_reason": "", "danger_alarm": False, "danger_reason": "", "trading_mode": "PAPER (Safe Test)", "max_loss_limit": -1000.0, "lots_per_index": 1, "active_trades": {}, "prev_spots": {}, "realized_pnl": 0.0, "scan_count": 0, "logs": []}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

st.session_state.scan_count += 1

def add_log(msg):
    ts = ist_now.strftime("%H:%M:%S")
    st.session_state.logs.insert(0, f"[{ts}] {msg}")
    st.session_state.logs = st.session_state.logs[:100]

components.html("<script>const saved=localStorage.getItem('algo_pro_vault');if(saved&&!window.parent.location.search.includes('vault=')){const u=new URL(window.parent.location.href);u.searchParams.set('vault',saved);window.parent.location.replace(u.toString());}</script>", height=0)

if not st.session_state.broker_connected and ("vault" in st.query_params or "session" in st.query_params):
    try:
        raw_b64 = st.query_params.get("vault") or st.query_params.get("session")
        decoded = json.loads(base64.urlsafe_b64decode(raw_b64.encode()).decode())
        b_name, b_creds = decoded.get("broker_name"), decoded.get("creds", {})
        if b_name and b_creds:
            handler = MultiBrokerHandler(b_name, b_creds)
            ok, msg = handler.connect()
            if ok:
                st.session_state.broker_connected, st.session_state.selected_broker, st.session_state.creds, st.session_state.broker_handler = True, b_name, b_creds, handler
                add_log(f"🔄 Daily Auto-Login Success: {b_name}")
    except Exception as e:
        add_log(f"Auto-login retry: {e}")

def trigger_danger_alarm(reason):
    st.session_state.danger_alarm, st.session_state.danger_reason = True, reason
    components.html("<script>try{const c=new(window.AudioContext||window.webkitAudioContext)();const o=c.createOscillator();const g=c.createGain();o.type='sawtooth';o.frequency.setValueAtTime(980,c.currentTime);o.frequency.exponentialRampToValueAtTime(420,c.currentTime+0.6);g.gain.setValueAtTime(0.4,c.currentTime);o.connect(g);g.connect(c.destination);o.start();o.stop(c.currentTime+0.9);}catch(e){}</script>", height=0)

def execute_emergency_square_off(reason="Emergency Button Pressed"):
    st.session_state.bot_running, st.session_state.capital_locked, st.session_state.lock_reason, st.session_state.active_trades = False, True, reason, {}
    trigger_danger_alarm(reason)
    add_log(f"🚨 EMERGENCY EXIT ALL: {reason}")
    if st.session_state.broker_connected and st.session_state.broker_handler and st.session_state.trading_mode == "LIVE REAL MONEY":
        ok, res_logs = st.session_state.broker_handler.square_off_all()
        for item in res_logs:
            add_log(f"Broker Exit: {item}")

if ist_now.time() >= dtime(15, 15) and st.session_state.bot_running:
    execute_emergency_square_off("03:15 PM Auto Market Close Square-Off")

st.markdown("""<style>[data-stale='true']{opacity:1!important;transition:none!important;}.stApp{background-color:#0F172A!important;color:#F8FAFC!important;}header[data-testid='stHeader'],[data-testid='stToolbar'],[data-testid='stDecoration']{display:none!important;}.stApp p,.stApp span,.stApp label,.stApp div,h1,h2,h3,[data-testid="stMetricValue"]{color:#F8FAFC!important;}[data-testid="stMetricLabel"] p{color:#94A3B8!important;font-size:0.75rem!important;}[data-testid="stMetricValue"]{font-size:1.2rem!important;font-weight:700!important;}.portal-header{background:linear-gradient(90deg,#1E293B,#0F172A);border-left:4px solid #38BDF8;padding:12px 14px;border-radius:8px;margin-bottom:12px;}.shield-box{background:#1E293B;border:1px solid #334155;border-radius:12px;padding:12px;margin-bottom:10px;}.danger-beacon{background:#7F1D1D;border:2px solid #EF4444;color:#FECACA!important;padding:14px;border-radius:12px;text-align:center;font-weight:bold;margin-bottom:12px;}.idx-card{background:#1E293B;border:1px solid #334155;border-radius:10px;padding:12px;margin-bottom:10px;}</style>""", unsafe_allow_html=True)

st.markdown('<div class="portal-header"><div style="font-size:1.35rem;font-weight:800;color:#38BDF8 !important;">🛡️ ALGO TRADING PORTAL</div><div style="font-size:0.78rem;color:#94A3B8 !important;">Institutional Shield • Multi-Broker Auto System</div></div>', unsafe_allow_html=True)

if st.session_state.danger_alarm:
    st.markdown(f'<div class="danger-beacon">🚨 KHATRE KI GHANTI / DANGER ALERT 🚨<br><span style="font-size:0.9rem;">{st.session_state.danger_reason}</span></div>', unsafe_allow_html=True)
    c_al1, c_al2 = st.columns(2)
    if c_al1.button("🛑 SABHI ORDERS EXIT KAREIN", type="primary", use_container_width=True):
        execute_emergency_square_off("User Triggered Emergency Exit!")
        st.rerun()
    if c_al2.button("🔕 Sirf Siren Band Karein", use_container_width=True):
        st.session_state.danger_alarm, st.session_state.danger_reason = False, ""
        st.rerun()

menu_option = st.radio("Navigation", ["📡 Live Scanner & Bot", "🔑 Broker Account Settings", "📜 Execution Logs"], horizontal=True, label_visibility="collapsed")

user_title = f"{st.session_state.selected_broker.upper()} • {st.session_state.creds.get('client_id', '')}" if st.session_state.broker_connected else "GUEST / UNCONNECTED"
user_sub = f"Mode: {st.session_state.trading_mode} | 1-Sec Scanner Active" if st.session_state.broker_connected else "Upar '🔑 Broker Account Settings' par tap karke apna broker jodein"
st.markdown(f'<div class="shield-box"><div style="font-size:0.75rem;color:#94A3B8 !important;">ACTIVE USER & BROKER</div><div style="font-size:1.05rem;font-weight:bold;color:#F8FAFC !important;">👤 {user_title}</div><div style="font-size:0.82rem;color:#38BDF8 !important;">{user_sub}</div></div>', unsafe_allow_html=True)

if is_market_open:
    st.success(f"🟢 {market_msg}")
else:
    st.warning(f"🟠 {market_msg}")

try:
    real_bal = st.session_state.broker_handler.get_balance() if st.session_state.broker_connected else 5000.0
except Exception:
    real_bal = 5000.0

total_balance = 10000.0 if (st.session_state.trading_mode == "PAPER (Safe Test)" and real_bal < 5000.0) else real_bal
risk_cap, safe_reserve, has_min_capital = total_balance * 0.50, total_balance * 0.50, total_balance >= 5000.0

col1, col2, col3 = st.columns(3)
col1.metric("TOTAL BALANCE", f"₹{total_balance:,.2f}")
col2.metric("50% RISK CAP", f"₹{risk_cap:,.2f}")
col3.metric("50% SAFE RESERVE", f"₹{safe_reserve:,.2f}")

if st.session_state.broker_connected and not has_min_capital:
    st.error("⚠️ Minimum ₹5,000 Capital Zaroori Hai — Live Trading locked.")

if menu_option != "🔑 Broker Account Settings":
    st_autorefresh(interval=1000, limit=None, key="live_1sec_scanner_refresh")

if menu_option == "🔑 Broker Account Settings":
    st.subheader("⚙️ Trading Mode & Risk Limits")
    st.session_state.trading_mode = st.radio("Trading Mode", ["PAPER (Safe Test)", "LIVE REAL MONEY"], index=0 if st.session_state.trading_mode == "PAPER (Safe Test)" else 1, horizontal=True)
    st.session_state.lots_per_index = st.number_input("Lots Per Index", min_value=1, max_value=20, value=int(st.session_state.lots_per_index))
    st.session_state.max_loss_limit = st.number_input("Max Daily Loss Alarm Limit (₹)", value=float(st.session_state.max_loss_limit), step=100.0)
    st.markdown("---")
    st.subheader("🔑 Select & Connect Your Broker")
    brokers_list = ["Angel One", "Kotak Neo", "Dhan", "Zerodha Kite", "Upstox"]
    default_idx = brokers_list.index(st.session_state.selected_broker) if st.session_state.selected_broker in brokers_list else 0
    chosen_broker = st.selectbox("Apna Broker Chunein", brokers_list, index=default_idx)
    prev, new_creds = st.session_state.creds, {}
    if chosen_broker == "Angel One":
        new_creds["client_id"] = st.text_input("Angel Client ID", value=prev.get("client_id", ""))
        new_creds["api_key"] = st.text_input("SmartAPI Key", value=prev.get("api_key", ""), type="password")
        new_creds["password"] = st.text_input("MPIN / Password", value=prev.get("password", ""), type="password")
        new_creds["totp_secret"] = st.text_input("TOTP Secret Key", value=prev.get("totp_secret", ""), type="password")
    elif chosen_broker == "Kotak Neo":
        new_creds["client_id"] = st.text_input("Kotak UCC", value=prev.get("client_id", ""))
        new_creds["mobile_number"] = st.text_input("Mobile (+91...)", value=prev.get("mobile_number", ""))
        new_creds["access_token"] = st.text_input("Neo Access Token", value=prev.get("access_token", ""), type="password")
        new_creds["password"] = st.text_input("MPIN", value=prev.get("password", ""), type="password")
        new_creds["totp_secret"] = st.text_input("TOTP Secret Key", value=prev.get("totp_secret", ""), type="password")
    elif chosen_broker == "Dhan":
    
