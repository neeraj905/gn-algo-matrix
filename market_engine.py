import requests
import yfinance as yf
from datetime import datetime

SCRIP_MASTER_URL = "https://angelbroking.com"

INDEX_CONFIG = {
    "NIFTY": {
        "yf_ticker": "^NSEI",
        "exch_seg": "NFO",
        "step": 50,
        "lot_size": 75,
        "spot_token": "99926000",
        "spot_exch": "NSE",
        "spot_sym": "Nifty 50"
    },
    "BANKNIFTY": {
        "yf_ticker": "^NSEBANK",
        "exch_seg": "NFO",
        "step": 100,
        "lot_size": 30,
        "spot_token": "99926009",
        "spot_exch": "NSE",
        "spot_sym": "Nifty Bank"
    },
    "FINNIFTY": {
        "yf_ticker": "NIFTY_FIN_SERVICE.NS",
        "exch_seg": "NFO",
        "step": 50,
        "lot_size": 65,
        "spot_token": "99926037",
        "spot_exch": "NSE",
        "spot_sym": "Nifty Fin Service"
    },
    "MIDCPNIFTY": {
        "yf_ticker": "^NSEMDCP50",
        "exch_seg": "NFO",
        "step": 25,
        "lot_size": 120,
        "spot_token": "99926074",
        "spot_exch": "NSE",
        "spot_sym": "NIFTY MID SELECT"
    },
    "SENSEX": {
        "yf_ticker": "^BSESN",
        "exch_seg": "BFO",
        "step": 100,
        "lot_size": 20,
        "spot_token": "99919000",
        "spot_exch": "BSE",
        "spot_sym": "SENSEX"
    }
}


class MultiIndexLiveEngine:
    def __init__(self):
        self.scrip_data = []
        self.last_loaded_date = None

    def load_scrip_master(self):
        today = datetime.now().strftime("%Y-%m-%d")
        if self.scrip_data and self.last_loaded_date == today:
            return True
        try:
            resp = requests.get(SCRIP_MASTER_URL, timeout=10)
            if resp.status_code == 200:
                raw = resp.json()
                target_names = set(INDEX_CONFIG.keys())
                self.scrip_data = [
                    item for item in raw
                    if item.get("instrumenttype") == "OPTIDX" and item.get("name") in target_names
                ]
                self.last_loaded_date = today
                return True
        except Exception as e:
            print(f"Scrip Master Load Error: {e}")
        return False

    def get_live_spot_and_change(self, index_name, broker_handler=None):
        cfg = INDEX_CONFIG[index_name]
        spot = None
        day_change_pct = 0.0

        if broker_handler and getattr(broker_handler, "connected", False):
            if hasattr(broker_handler, "get_ltp"):
                spot = broker_handler.get_ltp(cfg["spot_exch"], cfg["spot_sym"], cfg["spot_token"])

        try:
            ticker = yf.Ticker(cfg["yf_ticker"])
            hist = ticker.history(period="1d", interval="5m")
            if not hist.empty:
                open_px = float(hist["Open"].iloc[0])
                last_px = float(hist["Close"].iloc[-1])
                if not spot:
                    spot = last_px
                if open_px > 0 and spot:
                    day_change_pct = ((spot - open_px) / open_px) * 100.0
        except Exception:
            pass

        return round(spot, 2) if spot else None, round(day_change_pct, 3)

    def get_atm_option_contracts(self, index_name, spot_price):
        if not spot_price or not self.load_scrip_master():
            return None, None

        cfg = INDEX_CONFIG[index_name]
        step = cfg["step"]
        atm_strike = round(spot_price / step) * step
        target_strike_val = atm_strike * 100

        now = datetime.now()
        matching = []
        for item in self.scrip_data:
            if item.get("name") == index_name and item.get("exch_seg") == cfg["exch_seg"]:
                try:
                    strike_num = float(item.get("strike", 0))
                    if abs(strike_num - target_strike_val) < 1:
                        exp_dt = datetime.strptime(item["expiry"], "%d%b%Y")
                        if exp_dt.date() >= now.date():
                            matching.append((exp_dt, item))
                except Exception:
                    continue

        if not matching:
            return None, None

        matching.sort(key=lambda x: x[0])
        nearest_exp = matching[0][0]

        ce_contract = None
        pe_contract = None
        for exp_dt, item in matching:
            if exp_dt == nearest_exp:
                sym = item.get("symbol", "")
                if sym.endswith("CE"):
                    ce_contract = {
                        "symbol": sym,
                        "token": item["token"],
                        "exchange": cfg["exch_seg"],
                        "strike": atm_strike,
                        "lot_size": int(item.get("lotsize", cfg["lot_size"]))
                    }
                elif sym.endswith("PE"):
                    pe_contract = {
                        "symbol": sym,
                        "token": item["token"],
                        "exchange": cfg["exch_seg"],
                        "strike": atm_strike,
                        "lot_size": int(item.get("lotsize", cfg["lot_size"]))
                    }
        return ce_contract, pe_contract

    def evaluate_signal(self, day_change_pct):
        if abs(day_change_pct) < 0.18:
            return "SIDEWAYS"
        elif day_change_pct >= 0.18:
            return "BUY_CE"
        else:
            return "BUY_PE"
    def ai_signal_filter(self, day_change_pct, index_name):
        try:
            cfg = INDEX_CONFIG[index_name]
            hist = yf.Ticker(cfg["yf_ticker"]).history(period="2d", interval="5m")
            if hist.empty or len(hist) < 22:
                return self.evaluate_signal(day_change_pct)

            close = hist["Close"]
            ema9 = close.ewm(span=9, adjust=False).mean().iloc[-1]
            ema21 = close.ewm(span=21, adjust=False).mean().iloc[-1]

            delta = close.diff()
            gain = delta.clip(lower=0).rolling(14).mean().iloc[-1]
            loss = (-delta.clip(upper=0)).rolling(14).mean().iloc[-1]
            rs = gain / loss if loss != 0 else 100
            rsi = 100 - (100 / (1 + rs))

            bull_score = 35 if day_change_pct >= 0.18 else 0
            bear_score = 35 if day_change_pct <= -0.18 else 0

            if ema9 > ema21:
                bull_score += 35
            elif ema9 < ema21:
                bear_score += 35

            if 52 <= rsi <= 72:
                bull_score += 30
            elif 28 <= rsi <= 48:
                bear_score += 30

            if bull_score >= 70:
                return "BUY_CE"
            elif bear_score >= 70:
                return "BUY_PE"
            return "SIDEWAYS"
        except Exception:
            return self.evaluate_signal(day_change_pct)
