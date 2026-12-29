import time
import math
from institutional_formula import run_4_layer_broker_formula
import streamlit as st

@st.cache_resource
def get_price_memory():
    return {"ticks": {}, "index_locks": {}}

def is_index_locked(idx_name):
    mem = get_price_memory()
    lock_until = mem["index_locks"].get(idx_name, 0)
    now = time.time()
    if now < lock_until:
        rem = int(lock_until - now)
        return True, f"🛡️ Index Shield Active ({rem}s bache hain - Sideways/Reversal se surakshit)"
    return False, ""

def lock_single_index(idx_name, seconds=300):
    mem = get_price_memory()
    mem["index_locks"][idx_name] = time.time() + seconds

def analyze_present_and_future(idx_name, current_spot, chg_pct, base_signal, active_trade=None, current_ltp=None):
    """
    Master Vartman + Future Reversal & Profit-Protection Radar
    """
    mem = get_price_memory()
    now = time.time()
    ticks_map = mem["ticks"]
    if idx_name not in ticks_map:
        ticks_map[idx_name] = []

    hist = ticks_map[idx_name]
    is_glitch = (
        current_spot is None
        or math.isnan(float(current_spot))
        or float(current_spot) <= 100
        or abs(float(chg_pct)) >= 8.0
        or (len(hist) >= 1 and hist[-1][1] > 0 and abs((float(current_spot) - hist[-1][1]) / hist[-1][1]) * 100.0 >= 1.2)
    )
    if is_glitch:
        lock_single_index(idx_name, seconds=600)
        return {
            "future": "☣️ AUTO-EXTENDING LOCK: Gadbad jaari hai, jab tak normal nahi hoga lock nahi khulega!",
            "future_score": 0,
            "allow_trade": False,
            "final_signal": "SIDEWAYS",
            "emergency_exit_now": True if active_trade else False,
            "exit_reason": "☣️ Virus / Flash Spike Auto-Lock Exit"
        }
    hist.append((now, float(current_spot)))
    # Pichhle 2.5 minute ki live raftar track karein
    hist[:] = [x for x in hist if now - x[0] <= 150]

    locked, lock_msg = is_index_locked(idx_name)
    if locked:
        return {
            "future": lock_msg,
            "future_score": 20,
            "allow_trade": False,
            "final_signal": "SIDEWAYS",
            "emergency_exit_now": False,
            "exit_reason": ""
        }

    if len(hist) < 4:
        return {
            "future": "🔮 Future Radar: Live raftar scan ho rahi hai...",
            "future_score": 55,
            "allow_trade": True,
            "final_signal": base_signal,
            "emergency_exit_now": False,
            "exit_reason": ""
        }

    # Velocity & Acceleration (Agle pal market kidhar jayega)
    mid = len(hist) // 2
    old_speed = hist[mid][1] - hist[0][1]
    new_speed = hist[-1][1] - hist[mid][1]
    accel = new_speed - old_speed

    # Jhatka / Sideways Hulchul Detection (Tezi se upar-neeche palatna)
    is_whipsaw = (old_speed > 0 and new_speed < -abs(old_speed) * 0.8) or (old_speed < 0 and new_speed > abs(old_speed) * 0.8)

    # 1. AGAR TRADE CHAL RAHA HAI TOH PROFIT-LOCK & REVERSAL EXIT CHECK KAREIN
    emergency_exit = False
    exit_reason = ""
    if active_trade and current_ltp:
        in_profit = current_ltp > active_trade["entry"]
        side = active_trade["side"]

        if side == "CE" and new_speed < 0 and accel < 0:
            if in_profit:
                emergency_exit = True
                exit_reason = "🔮 Future Profit-Lock: Market girne se pehle CALL profit book!"
            elif is_whipsaw:
                emergency_exit = True
                exit_reason = "⚡ Future Sideways/Crash Alert: CALL ko nuksan se bachaya!"
        elif side == "PE" and new_speed > 0 and accel > 0:
            if in_profit:
                emergency_exit = True
                exit_reason = "🔮 Future Profit-Lock: Market upar palatne se pehle PUT profit book!"
            elif is_whipsaw:
                emergency_exit = True
                exit_reason = "⚡ Future Sideways/Bounce Alert: PUT ko nuksan se bachaya!"

    # 2. NAYE TRADE KE LIYE FUTURE PREDICTION
    if is_whipsaw:
        future_txt = "⚡ FUTURE HULCHUL ALERT: Market palat raha hai, is index par 5-min Suraksha Lock"
        score = 25
        allow = False
    elif base_signal == "BUY_CE":
        if new_speed > 0 and accel >= 0:
            future_txt = "🚀 FUTURE STRONG UP: Raftar aur tezi se badh rahi hai (High Win)"
            score = 88
            allow = True
        elif new_speed <= 0 and accel < 0:
            future_txt = "⚠️ FUTURE REVERSAL WARNING: Upar ki raftar ruk gayi, neeche gir sakta hai"
            score = 30
            allow = False
        else:
            future_txt = "➡️ FUTURE STEADY UP: Halka upar ka momentum bana hua hai"
            score = 68
            allow = True
    elif base_signal == "BUY_PE":
        if new_speed < 0 and accel <= 0:
            future_txt = "🔻 FUTURE STRONG DOWN: Girawat aur tez ho rahi hai (High Win)"
            score = 88
            allow = True
        elif new_speed >= 0 and accel > 0:
            future_txt = "⚠️ FUTURE BOUNCE WARNING: Girawat tham gayi, upar palat sakta hai"
            score = 30
            allow = False
        else:
            future_txt = "➡️ FUTURE STEADY DOWN: Halka neeche ka dabav bana hua hai"
            score = 68
            allow = True
    else:
        future_txt = "⏸️ FUTURE SIDEWAYS: Market abhi shant hai, sahi trend ka intezar"
        score = 45
        allow = False
    inst = run_4_layer_broker_formula(hist, current_spot, base_signal if allow else "SIDEWAYS")
    if inst["force_exit"] and active_trade:
        emergency_exit = True
        exit_reason = inst["broker_action"]
    if allow and inst["consensus_signal"] == "SIDEWAYS":
        allow = False
        future_txt = inst["broker_action"]
        score = inst["power_score"]
    elif allow:
        future_txt = f"{future_txt} | {inst['broker_action']}"
        score = max(score, inst["power_score"])
    if emergency_exit and active_trade and current_ltp and "VIRUS" not in str(exit_reason).upper() and "GLITCH" not in str(exit_reason).upper():
        if float(current_ltp) < float(active_trade.get("entry", 0)) * 1.03:
            emergency_exit = False

    return {
        "future": future_txt,
        "future_score": score,
        "allow_trade": allow,
        "final_signal": base_signal if allow else "SIDEWAYS",
        "emergency_exit_now": emergency_exit,
        "exit_reason": exit_reason
    }
    
