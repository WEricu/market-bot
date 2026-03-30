#!/usr/bin/env python3
"""Daily Market Report Bot"""

import os, sys, requests, pytz
from datetime import datetime, timedelta

try:
    import yfinance as yf
except ImportError:
    print("pip install yfinance"); sys.exit(1)

BOT_TK = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT   = os.environ.get("TELEGRAM_CHAT_ID", "")
TW_TZ  = pytz.timezone("Asia/Taipei")
SPECIAL_COINS = {"pudgy-penguins": "PENGU"}


def yf_price(symbol):
    try:
        h = yf.Ticker(symbol).history(period="1d", interval="1h")
        if h.empty: return None, None
        cur = float(h["Close"].iloc[-1])
        ref = float(h["Close"].iloc[-12]) if len(h) >= 12 else float(h["Open"].iloc[0])
        return cur, (cur - ref) / ref * 100
    except Exception as e:
        print(f"[yf] {symbol}: {e}"); return None, None


def coingecko():
    try:
        r = requests.get(
            "https://api.coingecko.com/api/v3/coins/markets",
            params={"vs_currency":"usd","order":"market_cap_desc",
                    "per_page":20,"page":1,
                    "price_change_percentage":"24h","sparkline":"false"},
            timeout=15)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"[CoinGecko] {e}"); return []


def single_coin(cid):
    try:
        r = requests.get(
            "https://api.coingecko.com/api/v3/simple/price",
            params={"ids":cid,"vs_currencies":"usd","include_24hr_change":"true"},
            timeout=10)
        r.raise_for_status()
        d = r.json()
        if cid in d:
            return {"current_price":d[cid]["usd"],
                    "price_change_percentage_24h":d[cid].get("usd_24h_change")}
    except Exception as e:
        print(f"[single_coin] {cid}: {e}")
    return None


def fear_greed():
    try:
        r = requests.get("https://api.alternative.me/fng/", timeout=10)
        r.raise_for_status()
        d = r.json()["data"][0]
        return d["value"], d["value_classification"]
    except Exception as e:
        print(f"[FearGreed] {e}"); return None, None


def fp(p):
    if p is None:  return "N/A"
    if p >= 10000: return f"{p:,.0f}"
    if p >= 1000:  return f"{p:,.1f}"
    if p >= 1:     return f"{p:,.2f}"
    return f"{p:.5f}"


def ch(c):
    if c is None: return "    ─   "
    arrow = "\u25b2" if c >= 0 else "\u25bc"
    return f"{arrow}{abs(c):5.2f}%"


def row(name, p, c, w=13):
    if p is None:
        return f"{name:<{w}}  {'N/A':>10}   {'    ─   '}"
    return f"{name:<{w}}  {fp(p):>10}   {ch(c)}"


def tbl(rows):
    return "<code>" + "\n".join(rows) + "</code>"


def build():
    now   = datetime.now(TW_TZ)
    since = (now - timedelta(hours=12)).strftime("%H:%M")
    until = now.strftime("%H:%M")
    date  = now.strftime("%Y/%m/%d")
    L     = []

    L += [
        "\U0001f4ca <b>\u6bcf\u65e5\u5e02\u5834\u65e5\u5831</b>",
        "\u2501" * 22,
        f"\U0001f4c5 {date}   \U0001f551 {until} TST",
        f"\U0001f504 Past 12h  ( {since} \u2192 {until} )",
        "",
    ]

    L.append("\U0001f1fa\U0001f1f8  <b>\u7f8e\u3000\u80a1</b>")
    rows = []
    for sym, name in [("^GSPC","S&P 500"),("^IXIC","NASDAQ"),
                      ("^DJI","Dow Jones"),("^RUT","Russell 2K"),("^VIX","VIX")]:
        p, c = yf_price(sym)
        rows.append(row(name, p, c))
    L += [tbl(rows), ""]

    L.append("\U0001f1f9\U0001f1fc  <b>\u53f0\u3000\u80a1</b>")
    rows = []
    for sym, name in [("^TWII","\u52a0\u6b0a\u6307\u6578"),("0050.TW","0050"),
                      ("2330.TW","\u53f0\u7a4d\u96fb"),("2317.TW","\u9d3f\u6d77")]:
        p, c = yf_price(sym)
        rows.append(row(name, p, c))
    L += [tbl(rows), ""]

    L.append("\U0001f947  <b>\u8cb4\u91d1\u5c6c</b>  <i>USD / oz</i>")
    rows = []
    for sym, name in [("GC=F","Gold"),("SI=F","Silver"),
                      ("PL=F","Platinum"),("PA=F","Palladium")]:
        p, c = yf_price(sym)
        rows.append(row(name, p, c))
    L += [tbl(rows), ""]

    L.append("\u26fd  <b>\u80fd\u3000\u6e90</b>  <i>USD</i>")
    rows = []
    for sym, name in [("CL=F","WTI Crude"),("BZ=F","Brent Crude"),
                      ("NG=F","Nat Gas"),("HG=F","Copper")]:
        p, c = yf_price(sym)
        rows.append(row(name, p, c))
    L += [tbl(rows), ""]

    L.append("\U0001fa99  <b>\u5e63\u3000\u5708</b>")

    fg_val, _ = fear_greed()
    if fg_val:
        v = int(fg_val)
        filled = round(v / 10)
        bar = "\u2588" * filled + "\u2591" * (10 - filled)
        if v < 25:   mood = "\U0001f631 \u6975\u5ea6\u6050\u61fc"
        elif v < 45: mood = "\U0001f628 \u6050\u61fc"
        elif v < 55: mood = "\U0001f610 \u4e2d\u7acb"
        elif v < 75: mood = "\U0001f60a \u8ca2\u5a6a"
        else:        mood = "\U0001f911 \u6975\u5ea6\u8ca2\u5a6a"
        L.append(f"<code>F&G  {bar}  {v:>3}/100</code>  {mood}")
        L.append("")

    coins = coingecko()
    seen  = set()
    hdr   = f"{'#':>2}  {'Symbol':<7} {'Price USD':>11}   {'24h'}"
    sep   = "\u2500" * 34
    rows  = [hdr, sep]
    for i, coin in enumerate(coins[:10], 1):
        sym = coin["symbol"].upper()
        p   = coin.get("current_price") or 0
        c   = coin.get("price_change_percentage_24h")
        seen.add(coin["id"])
        rows.append(f"{i:>2}  {sym:<7} {fp(p):>11}   {ch(c)}")
    L += [tbl(rows)]

    extras = []
    for cid, label in SPECIAL_COINS.items():
        if cid in seen: continue
        found = next((x for x in coins if x["id"] == cid), None) or single_coin(cid)
        if found:
            p = found.get("current_price") or 0
            c = found.get("price_change_percentage_24h")
            extras.append(f"   {label:<8} {fp(p):>11}   {ch(c)}")
    if extras:
        L += ["", "\u2b50  <b>Special Watch</b>", tbl(extras)]

    L += [
        "",
        "\u2501" * 22,
        "\U0001f916 <i>Market Bot  \u00b7  Yahoo Finance / CoinGecko</i>",
    ]

    return "\n".join(L)


def send(text):
    if not BOT_TK or not CHAT:
        print("Missing env vars"); return False
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{BOT_TK}/sendMessage",
            json={"chat_id":CHAT,"text":text,
                  "parse_mode":"HTML",
                  "disable_web_page_preview":True},
            timeout=15)
        r.raise_for_status()
        return True
    except Exception as e:
        print(f"Telegram error: {e}"); return False


if __name__ == "__main__":
    print("Generating report...")
    report = build()
    print(report)
    if BOT_TK and CHAT:
        ok = send(report)
        print("Sent!" if ok else "Send FAILED")
        if not ok: sys.exit(1)
    else:
        print("No Telegram credentials — dry run only")
