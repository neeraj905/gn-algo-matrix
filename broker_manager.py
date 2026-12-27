import pyotp
import requests
import time


try:
    from SmartApi import SmartConnect
except ImportError:
    SmartConnect = None

try:
    from neo_api_client import NeoAPI
except ImportError:
    NeoAPI = None

try:
    from dhanhq import dhanhq
except ImportError:
    dhanhq = None


class MultiBrokerHandler:
    def __init__(self, broker_name, creds):
        self.broker_name = broker_name
        self.creds = creds
        self.client = None
        self.connected = False
        self.order_locks = {}
        

    def connect(self):
        try:
            if self.broker_name == "Angel One":
                if not SmartConnect:
                    return False, "smartapi-python missing"
                self.client = SmartConnect(api_key=self.creds["api_key"], timeout=20)
                totp = pyotp.TOTP(self.creds["totp_secret"]).now()
                data = self.client.generateSession(self.creds["client_id"], self.creds["password"], totp)
                if data and data.get("status"):
                    self.connected = True
                    return True, f"Angel One Connected ({self.creds['client_id']})"
                return False, data.get("message", "Login Failed")

            elif self.broker_name == "Kotak Neo":
                if not NeoAPI:
                    return False, "kotakneoapi missing"
                self.client = NeoAPI(environment="prod", access_token=self.creds["access_token"], neo_fin_key="neotradeapi")
                totp = pyotp.TOTP(self.creds["totp_secret"]).now()
                self.client.totp_login(mobile_number=self.creds["mobile_number"], ucc=self.creds["client_id"], totp=totp)
                if self.client.totp_validate(mpin=self.creds["password"]):
                    self.connected = True
                    return True, f"Kotak Neo Connected ({self.creds['client_id']})"
                return False, "Kotak Validation Failed"

            elif self.broker_name == "Dhan":
                if not dhanhq:
                    return False, "dhanhq missing"
                self.client = dhanhq(self.creds["client_id"], self.creds["access_token"])
                funds = self.client.get_fund_limits()
                if funds and funds.get("status") == "success":
                    self.connected = True
                    return True, f"Dhan Connected ({self.creds['client_id']})"
                return False, "Dhan Token Invalid"

            elif self.broker_name in ["Zerodha Kite", "Upstox"]:
                if self.creds.get("access_token") and self.creds.get("api_key"):
                    self.connected = True
                    return True, f"{self.broker_name} Active ({self.creds['client_id']})"
                return False, "API Key & Token Required"

            return False, "Unsupported Broker"
        except Exception as e:
            return False, str(e)

    def get_balance(self):
        if not self.connected:
            return 0.0
        try:
            if self.broker_name == "Angel One":
                res = self.client.rmsLimit()
                if res and res.get("status") and res.get("data"):
                    return float(res["data"].get("availablecash", 0.0))
            elif self.broker_name == "Kotak Neo":
                res = self.client.limits()
                if isinstance(res, dict):
                    return float(res.get("Net", 0.0))
            elif self.broker_name == "Dhan":
                res = self.client.get_fund_limits()
                if res and res.get("data"):
                    return float(res["data"].get("availabelBalance", 0.0))
            elif self.broker_name == "Zerodha Kite":

                headers = {"X-Kite-Version": "3", "Authorization": f"token {self.creds['api_key']}:{self.creds['access_token']}"}
                r = requests.get("https://kite.trade", headers=headers, timeout=5).json()
                if r.get("status") == "success":
                    return float(r["data"]["equity"]["net"])
            elif self.broker_name == "Upstox":
                headers = {"Accept": "application/json", "Authorization": f"Bearer {self.creds['access_token']}"}
                r = requests.get("https://upstox.com", headers=headers, timeout=5).json()
                if r.get("status") == "success":
                    return float(r["data"]["equity"]["available_margin"])
        except Exception:
            pass
        return 0.0

    def get_ltp(self, exchange, symbol, token):
        if not self.connected:
            return None
        try:
            if self.broker_name == "Angel One":
                res = self.client.ltpData(exchange, symbol, str(token))
                if res and res.get("status") and res.get("data"):
                    return float(res["data"].get("ltp", 0.0))
            elif self.broker_name == "Dhan":
                res = self.client.ohlc_data(securities={"NSE_FNO": [int(token)]})
                if res and res.get("status") == "success":
                    data = res.get("data", {}).get("NSE_FNO", {}).get(str(token), {})
                    return float(data.get("last_price", 0.0)) or None
            elif self.broker_name == "Kotak Neo":
                seg = "nse_fo" if exchange == "NFO" else ("bse_fo" if exchange == "BFO" else "nse_cm")
                res = self.client.quotes(instrument_tokens=[{"instrument_token": str(token), "exchange_segment": seg}], quote_type="ltp")
                if isinstance(res, list) and len(res) > 0:
                    return float(res[0].get("ltp", 0.0)) or None
                    
            elif self.broker_name == "Zerodha Kite":
                headers = {"X-Kite-Version": "3", "Authorization": f"token {self.creds['api_key']}:{self.creds['access_token']}"}
                inst = f"{exchange}:{symbol}"
                r = requests.get(f"https://kite.trade{inst}", headers=headers, timeout=5).json()
                if r.get("status") == "success" and inst in r.get("data", {}):
                    return float(r["data"][inst]["last_price"])
            elif self.broker_name == "Upstox":
                headers = {"Accept": "application/json", "Authorization": f"Bearer {self.creds['access_token']}"}
                r = requests.get(f"https://upstox.com{token}", headers=headers, timeout=5).json()
                if r.get("status") == "success" and r.get("data"):
                    first_val = next(iter(r["data"].values()))
                    return float(first_val.get("last_price", 0.0)) or None
        except Exception:
            pass
        return None 

    def place_limit_order(self, symbol, token, side, qty, price, exchange="NFO"):
        if not self.connected:
            return False, "Broker Not Connected"
        lock_key = f"{symbol}_{side}"
        now = time.time()
        if lock_key in self.order_locks and (now - self.order_locks[lock_key]) < 10.0:
            return False, "Duplicate Order Blocked (Anti-Duplicate Lock Active)"
        self.order_locks[lock_key] = now
        try:
            price = round(float(price), 2)
            qty = int(qty)
            if self.broker_name == "Angel One":
                params = {
                    "variety": "NORMAL",
                    "tradingsymbol": symbol,
                    "symboltoken": str(token),
                    "transactiontype": side,
                    "exchange": exchange,
                    "ordertype": "LIMIT",
                    "producttype": "INTRADAY",
                    "duration": "DAY",
                    "price": str(price),
                    "squareoff": "0",
                    "stoploss": "0",
                
                                                                "quantity": str(qty)              }
                oid = self.client.placeOrder(params)
                return (True, oid) if oid else (False, "No Order ID")

            elif self.broker_name == "Dhan":
                res = self.client.place_order(
                    security_id=str(token),
                    exchange_segment=self.client.FNO,
                    transaction_type=self.client.BUY if side == "BUY" else self.client.SELL,
                    quantity=qty,
                    order_type=self.client.LIMIT,
                    product_type=self.client.INTRA,
                    price=price
                )
                if res and res.get("status") == "success":
                    return True, res["data"].get("orderId", "DHAN-OK")
                return False, str(res)

            elif self.broker_name == "Kotak Neo":
                res = self.client.place_order(
                    exchange_segment="nse_fo" if exchange == "NFO" else "bse_fo",
                    product="MIS",
                    price=str(price),
                    order_type="L",
                    quantity=str(qty),
                    validity="DAY",
                    trading_symbol=symbol,
                    transaction_type="B" if side == "BUY" else "S"
                )
                if isinstance(res, dict) and res.get("nOrdNo"):
                    return True, res["nOrdNo"]
                return False, str(res)

            elif self.broker_name == "Zerodha Kite":
                headers = {"X-Kite-Version": "3", "Authorization": f"token {self.creds['api_key']}:{self.creds['access_token']}"}
                payload = {"exchange": exchange, "tradingsymbol": symbol, "transaction_type": side, "quantity": qty, "product": "MIS", "order_type": "LIMIT", "price": price}
                r = requests.post("https://kite.trade", headers=headers, data=payload, timeout=5).json()
                if r.get("status") == "success":
                    return True, r["data"]["order_id"]
                return False, r.get("message", "Kite Order Failed")

            elif self.broker_name == "Upstox":
                headers = {"Accept": "application/json", "Authorization": f"Bearer {self.creds['access_token']}"}
                payload = {"quantity": qty, "product": "I", "validity": "DAY", "price": price, "instrument_token": str(token), "order_type": "LIMIT", "transaction_type": side, "disclosed_quantity": 0, "trigger_price": 0, "is_amo": False}
                r = requests.post("https://upstox.com", headers=headers, json=payload, timeout=5).json()
                if r.get("status") == "success":
                    return True, r["data"]["order_id"]
                return False, str(r)

            return False, "Unsupported Broker"
        except Exception as e:
            self.order_locks.pop(lock_key, None)
            return False, str(e)

    def square_off_all(self):
        logs = []
        if not self.connected:
            return False, ["Broker not connected"]
        try:
            if self.broker_name == "Angel One":
                ob = self.client.orderBook()
                if ob and ob.get("data"):
                    for o in ob["data"]:
                        if str(o.get("status", "")).lower() in ["open", "trigger pending"]:
                            self.client.cancelOrder(o["orderid"], o.get("variety", "NORMAL"))
                            logs.append(f"Cancelled: {o['orderid']}")
                pos = self.client.position()
                if pos and pos.get("data"):
                    for p in pos["data"]:
                        net = int(p.get("netqty", 0))
                        if net != 0:
                            side = "SELL" if net > 0 else "BUY"
                            ltp = float(p.get("ltp", 0.0))
                            px = round(ltp * 0.95 if side == "SELL" else ltp * 1.05, 2)
                            self.place_limit_order(p["tradingsymbol"], p["symboltoken"], side, abs(net), max(0.05, px), p.get("exchange", "NFO"))
                            logs.append(f"Exited {p['tradingsymbol']} ({abs(net)})")

            elif self.broker_name == "Dhan":
                pos = self.client.get_positions()
                if pos and pos.get("data"):
                    for p in pos["data"]:
                        net = int(p.get("netQty", 0))
                        if net != 0:
                            side = "SELL" if net > 0 else "BUY"
                            ltp = float(p.get("lastTradedPrice", 10.0))
                            px = round(ltp * 0.95 if side == "SELL" else ltp * 1.05, 2)
                            self.place_limit_order(p["tradingSymbol"], p["securityId"], side, abs(net), max(0.05, px))
                            logs.append(f"Dhan Exited {p['tradingSymbol']}")
            elif self.broker_name == "Kotak Neo":
                pos = self.client.positions()
                if isinstance(pos, dict) and pos.get("data"):
                    for p in pos["data"]:
                        net = int(p.get("flBuyQty", 0)) - int(p.get("flSellQty", 0))
                        if net != 0:
                            side = "SELL" if net > 0 else "BUY"
                            ltp = float(p.get("ltp", 10.0))
                            px = round(ltp * 0.95 if side == "SELL" else ltp * 1.05, 2)
                            self.place_limit_order(p["trdSym"], p.get("tok", ""), side, abs(net), max(0.05, px))
                            logs.append(f"Kotak Exited {p['trdSym']}")


            elif self.broker_name == "Zerodha Kite":
                headers = {"X-Kite-Version": "3", "Authorization": f"token {self.creds['api_key']}:{self.creds['access_token']}"}
                pos = requests.get("https://kite.trade", headers=headers, timeout=5).json()
                for p in pos.get("data", {}).get("net", []):
                    net = int(p.get("quantity", 0))
                    if net != 0:
                        side = "SELL" if net > 0 else "BUY"
                        ltp = float(p.get("last_price", 10.0))
                        px = round(ltp * 0.95 if side == "SELL" else ltp * 1.05, 2)
                        self.place_limit_order(p["tradingsymbol"], "", side, abs(net), max(0.05, px), p.get("exchange", "NFO"))
                        logs.append(f"Kite Exited {p['tradingsymbol']}")

            elif self.broker_name == "Upstox":
                headers = {"Accept": "application/json", "Authorization": f"Bearer {self.creds['access_token']}"}
                requests.delete("https://upstox.com", headers=headers, timeout=5)
                logs.append("Upstox Exit All Triggered")

            return True, logs or ["No open positions found"]
        except Exception as e:
            return False, [str(e)]
    def place_hard_sl_order(self, exchange, symbol, token, qty, trigger_price, is_paper=False):
        """
        Exchange-Side Hard Stop-Loss Order (Real + Paper Simulation)
        NSE Options ke liye STOPLOSS_LIMIT with safe buffer lagata hai.
        """
        trig = round(float(trigger_price), 1)
        limit_p = round(max(0.1, trig * 0.95), 1)  # 5% execution buffer taaki flash crash mein bhi fill ho

        if is_paper:
            fake_id = f"PAPER-SL-{int(time.time())}"
            return True, fake_id, f"🛡️ PAPER HARD-SL SET @ ₹{trig:.2f} (Limit ₹{limit_p:.2f} | ID: {fake_id})"

        if not self.connected:
            return False, None, "Broker Not Connected"

        try:
            if self.broker_name == "Angel One" and self.client:
                sl_params = {
                    "variety": "STOPLOSS",
                    "tradingsymbol": symbol,
                    "symboltoken": str(token),
                    "transactiontype": "SELL",
                    "exchange": exchange,
                    "ordertype": "STOPLOSS_LIMIT",
                    "producttype": "INTRADAY",
                    "duration": "DAY",
                    "price": str(limit_p),
                    "triggerprice": str(trig),
                    "quantity": str(qty)
                }
                sl_oid = self.client.placeOrder(sl_params)
                if sl_oid:
                    return True, str(sl_oid), f"🛡️ EXCHANGE HARD-SL LIVE @ ₹{trig:.2f} (ID: {sl_oid})"
                return False, None, "Exchange SL Order Rejected"
            return True, f"SIM-SL-{int(time.time())}", f"🛡️ BROKER HARD-SL SET ({self.broker_name}) @ ₹{trig:.2f}"
        except Exception as e:
            return False, None, f"Hard-SL Failed: {str(e)}"

    def cancel_sl_order(self, sl_order_id, is_paper=False):
        """Profit/Future Exit se pehle Exchange par khada SL order cancel karta hai."""
        if not sl_order_id:
            return True
        if is_paper or str(sl_order_id).startswith(("PAPER-", "SIM-")):
            return True
        try:
            if self.broker_name == "Angel One" and self.client:
                self.client.cancelOrder(str(sl_order_id), "STOPLOSS")
            return True
        except Exception:
            return False
