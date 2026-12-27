import math
import statistics

def run_4_layer_broker_formula(spot_history, current_spot, base_signal):
    """
    4-Layer Institutional Python Engine:
    1. Statistical Z-Score (Operator Trap vs Real Move)
    2. Linear Regression Slope (True Trend Angle)
    3. Calculus Velocity & Jerk (Smart Money Reversal)
    4. Multi-Engine Consensus Score (0 to 100%)
    """
    prices = [float(p[1]) for p in spot_history] + [float(current_spot)]
    if len(prices) < 6:
        return {
            "consensus_signal": base_signal,
            "power_score": 60,
            "broker_action": "📡 4-Layer Engine: Institutional data scan ho raha hai...",
            "force_exit": False
        }

    window = prices[-12:]
    n = len(window)

    # LAYER 1: Statistical Z-Score Coding
    mean_p = statistics.mean(window)
    std_p = statistics.stdev(window) if n > 1 else 0.0
    z_score = (current_spot - mean_p) / std_p if std_p > 0 else 0.0
    range_pct = ((max(window) - min(window)) / current_spot) * 100.0
    if range_pct < 0.08:
        return {
            "consensus_signal": "SIDEWAYS",
            "power_score": 25,
            "broker_action": f"😴 CHOPPY RANGE ({range_pct:.2f}%): Market ek jagah atka hai, trade roka gaya",
            "force_exit": False
        }

    # LAYER 2: Linear Regression Slope (ML Trend Line)
    x_vals = list(range(n))
    x_mean = sum(x_vals) / n
    num = sum((x_vals[i] - x_mean) * (window[i] - mean_p) for i in range(n))
    den = sum((x_vals[i] - x_mean) ** 2 for i in range(n))
    slope = (num / den) if den > 0 else 0.0
    norm_slope = (slope / current_spot) * 10000.0  # Normalized basis points

    # LAYER 3: Calculus Velocity & Acceleration (Operator Buying/Selling Pressure)
    v1 = window[-3] - window[-6]
    v2 = window[-1] - window[-3]
    jerk = v2 - v1

    # LAYER 4: 4-Engine Consensus Matrix (Bade Brokers Ki Chaal Pehchanna)
    score = 50
    action_msg = "⚖️ NEUTRAL: Bade players abhi shant hain"
    final_sig = "SIDEWAYS"
    force_exit = False

    if base_signal == "BUY_CE":
        if z_score > 0.4 and norm_slope > 0.15 and v2 > 0:
            score = min(98, int(70 + abs(z_score) * 10))
            final_sig = "BUY_CE"
            action_msg = f"🏦 INSTITUTIONAL BUYING: Bade brokers CALL kharid rahe hain (Z:{z_score:.2f} | Power:{score}%)"
        elif z_score > 2.4 and jerk < 0:
            score = 20
            final_sig = "SIDEWAYS"
            force_exit = True
            action_msg = "🪤 OPERATOR TRAP DETECTED: Upar le jaakar selling shuru, turant Exit!"
        else:
            score = 40
            final_sig = "SIDEWAYS"
            action_msg = "⏳ WEAK CALL: Bade players ka support nahi mila, trade roka gaya"

    elif base_signal == "BUY_PE":
        if z_score < -0.4 and norm_slope < -0.15 and v2 < 0:
            score = min(98, int(70 + abs(z_score) * 10))
            final_sig = "BUY_PE"
            action_msg = f"🏦 INSTITUTIONAL SELLING: Bade brokers PUT/Short bana rahe hain (Z:{z_score:.2f} | Power:{score}%)"
        elif z_score < -2.4 and jerk > 0:
            score = 20
            final_sig = "SIDEWAYS"
            force_exit = True
            action_msg = "🪤 OPERATOR SHORT-TRAP: Neeche gira kar buying shuru, turant Exit!"
        else:
            score = 40
            final_sig = "SIDEWAYS"
            action_msg = "⏳ WEAK PUT: Bade players ka dabav kam hai, trade roka gaya"

    return {
        "consensus_signal": final_sig,
        "power_score": score,
        "broker_action": action_msg,
        "force_exit": force_exit
    }
