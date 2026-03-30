#!/usr/bin/env python3
"""
Daily Market Report Bot
Sends a market report to Telegram every day at 9:30 AM Taiwan Time.
Covers: US stocks, TW stocks, precious metals, energy, crypto.
"""

import os
import sys
import requests
import pytz
from datetime import datetime, timedelta

try:
    import yfinance as yf
except ImportError:
    print("Please install yfinance: pip install yfinance")
    sys.exit(1)

BOT_TK = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT   = os.environ.get("TELEGRAM_CHAT_ID", "")
TW_TZ  = pytz.timezone("Asia/Taipei")

SPECIAL_COINS = {
    "pudgy-penguins": "PENGU",
}


def arrow(change):
    if change is None:
        return "-"
    em = "U0001f7e2" if change >= 0 else "U0001f534"
    return f"{em} {change:+.2f}%"


def yf_price(symbol):
    try:
        t = yf.Ticker(symbol)
        h = t.history(period="1d", interval="1h")
        if h.empty:
            return None, None
        cur = float(h["Close"].iloc[-1])
        ref = float(h["Close"].iloc[-12]) if len(h) >= 12 else float(h["Open"].iloc[0])
        return cur, (cur - ref) / ref * 100
    except Exception as e:
        print(f"[yf] {symbol}: {e}")
        return None, None


def coingecko():
    url = "https://api.coingecko.com/api/v3/coins/markets"
    p = {"vs_currency": "usd", "order": "market_cap_desc",
         "per_page": 20, "page": 1,
         "price_change_percentage": "24h", "sparkline": "false"}
    try:
        r = requests.get(url, params=p, timeout=15)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"[CoinGecko] {e}")
        return []


def single_coin(coin_id):
    url = "https://api.coingecko.com/api/v3/simple/price"
    p = {"ids": coin_id, "vs_currencies": "usd", "include_24hr_change": "true"}
    try:
        r = requests.get(url, params=p, timeout=10)
        r.raise_for_status()
        d = r.json()
        if coin_id in d:
            return {"id": coin_id, "symbol": coin_id,
                    "current_price": d[coin_id]["usd"],
                    "price_change_percentage_24h": d[coin_id].get("usd_24h_change")}
    except Exception as e:
        print(f"[CoinGecko single] {coin_id}: {e}")
    return None


def fear_greed():
    try:
        r = requests.get("https://api.alternative.me/fng/", timeout=10)
        r.raise_for_status()
        d = r.json()["data"][0]
        return d["value"], d["value_classification"]
    except Exception as e:
        print(f"[FearGreed] {e}")
        return None, None


def fp(price):
    if price >= 1000: return f"{price:,.2f}"
    if price >= 1:    return f"{price:,.3f}"
    return f"{price:.6f}"


def build():
    now   = datetime.now(TW_TZ)
    since = (now - timedelta(hours=12)).strftime("%H:%M")
    until = now.strftime("%H:%M")
    date  = now.strftime("%Y/%m/%d")
    L = []
    L += [f"U0001f4ca <b>Market Report — {date}</b>",
          f"U0001f550 Past 12h ({since} ➡ {until} TST)", ""]

    L.append("U0001f1faU0001f1f8 <b>US Markets</b>")
    for sym, name in [("^GSPC", "S&P 500"), ("^IXIC", "NASDAQ"),
                      ("^DJI", "Dow Jones"), ("^RUT", "Russell 2000"), ("^VIX", "VIX")]:
        p, c = yf_price(sym)
        L.append(f"  {name}: <code>{fp(p) if p else 'N/A'}</code>  {arrow(c)}")
    L.append("")

    L.append("U0001f1f9U0001f1fc <b>Taiwan Stocks</b>")
    for sym, name in [("^TWII", "TAIEX"), ("0050.TW", "0050"),
                      ("2330.TW", "TSMC"), ("2317.TW", "Foxconn")]:
        p, c = yf_price(sym)
        L.append(f"  {name}: <code>{fp(p) if p else 'N/A'}</code>  {arrow(c)}")
    L.append("")

    L.append("U0001f947 <b>Precious Metals (USD/oz)</b>")
    for sym, name in [("GC=F", "Gold"), ("SI=F", "Silver"),
                      ("PL=F", "Platinum"), ("PA=F", "Palladium")]:
        p, c = yf_price(sym)
        L.append(f"  {name}: <code>${fp(p) if p else 'N/A'}</code>  {arrow(c)}")
    L.append("")

    L.append("⛽ <b>Energy (USD)</b>")
    for sym, name in [("CL=F", "WTI Crude"), ("BZ=F", "Brent Crude"),
                      ("NG=F", "Nat Gas"), ("HG=F", "Copper")]:
        p, c = yf_price(sym)
        L.append(f"  {name}: <code>${fp(p) if p else 'N/A'}</code>  {arrow(c)}")
    L.append("")

    L.append("U0001fa99 <b>Crypto</b>")
    fg_val, fg_cls = fear_greed()
    if fg_val:
        v = int(fg_val)
        if v < 25:   em = "U0001f631 Extreme Fear"
        elif v < 45: em = "U0001f628 Fear"
        elif v < 55: em = "U0001f610 Neutral"
        elif v < 75: em = "U0001f60a Greed"
        else:        em = "U0001f911 Extreme Greed"
        L.append(f"  Fear & Greed: <b>{fg_val}/100</b>  {em}")
        L.append("")

    coins = coingecko()
    seen  = set()
    L.append("  <b>Top 10 by Market Cap (24h)</b>")
    for i, coin in enumerate(coins[:10], 1):
        sym = coin["symbol"].upper()
        p   = coin.get("current_price") or 0
        c   = coin.get("price_change_percentage_24h")
        seen.add(coin["id"])
        L.append(f"  {i:>2}. {sym:<6} <code>${fp(p)}</code>  {arrow(c)}")

    extras = []
    for cid, label in SPECIAL_COINS.items():
        if cid in seen: continue
        found = next((x for x in coins if x["id"] == cid), None) or single_coin(cid)
        if found:
            p = found.get("current_price") or 0
            c = found.get("price_change_percentage_24h")
            extras.append(f"  {label}: <code>${fp(p)}</code>  {arrow(c)}")
    if extras:
        L += ["", "  <b>Special Watch</b>"] + extras

    L += ["", "━" * 20,
          "U0001f916 Market Bot  |  Yahoo Finance / CoinGecko"]
    return "\n".join(L)


def send(text):
    if not BOT_TK or not CHAT:
        print("Missing env vars")
        return False
    url = f"https://api.telegram.org/bot{BOT_TK}/sendMessage"
    try:
        r = requests.post(url, json={"chat_id": CHAT, "text": text,
                                     "parse_mode": "HTML",
                                     "disable_web_page_preview": True}, timeout=15)
        r.raise_for_status()
        return True
    except Exception as e:
        print(f"Telegram error: {e}")
        return False


if __name__ == "__main__":
    print("Generating market report...")
    report = build()
    print(report)
    if BOT_TK and CHAT:
        ok = send(report)
        print("Sent!" if ok else "Send failed")
        if not ok: sys.exit(1)
    else:
        print("No Telegram credentials, skipping send")
