import streamlit as st
import pandas as pd
import plotly.express as px
import yfinance as yf
from datetime import datetime, timedelta, timezone
from dateutil.parser import parse as dtparse

st.set_page_config(page_title="SPY Options (ATM) – 1M", layout="wide")

st.title("🛠️ SPY ATM Options – Last 1 Month")

# -----------------------------
# Helpers
# -----------------------------
@st.cache_data(ttl=1800)
def get_spy_spot_and_exps():
    t = yf.Ticker("SPY")
    spot = t.history(period="1d").Close.iloc[-1]
    exps = t.options or []  # list of 'YYYY-MM-DD' strings
    return float(spot), exps

def build_occ_symbol(underlying: str, expiry_ymd: str, right: str, strike: float) -> str:
    """
    OCC Option Symbol: Underlying(<=6) + YYMMDD + C/P + strike(8 digits, 3 implied decimals)
    E.g., SPY 2025-10-17 450C -> SPY251017C00450000
    """
    dt = dtparse(expiry_ymd)
    yymmdd = dt.strftime("%y%m%d")
    # strike with 3 decimals, zero-padded to 8 digits (e.g., 450.00 -> 00450000)
    strike_milli = int(round(strike * 1000))
    strike_field = f"{strike_milli:08d}"
    root = underlying.upper()
    right_char = right.upper()[0]  # 'C' or 'P'
    return f"{root}{yymmdd}{right_char}{strike_field}"

@st.cache_data(ttl=300)
def get_option_chain(expiry_ymd: str) -> pd.DataFrame:
    t = yf.Ticker("SPY")
    oc = t.option_chain(expiry_ymd)
    # add expiry for reference & type column
    calls = oc.calls.copy()
    puts  = oc.puts.copy()
    calls["type"] = "call"
    puts["type"]  = "put"
    calls["expiry"] = expiry_ymd
    puts["expiry"]  = expiry_ymd
    df = pd.concat([calls, puts], ignore_index=True)
    return df

@st.cache_data(ttl=1800)
def get_option_history(option_symbol: str, period: str="1mo", interval: str="1d") -> pd.DataFrame:
    t = yf.Ticker(option_symbol)
    hist = t.history(period=period, interval=interval)
    if not hist.empty:
        hist = hist.reset_index().rename(columns={"Date":"date"})
        hist["symbol"] = option_symbol
    return hist

def pick_atm(df_chain: pd.DataFrame, spot: float, right: str) -> pd.Series | None:
    sub = df_chain[df_chain["type"] == right].copy()
    if sub.empty:
        return None
    sub["mid"] = (sub["bid"].fillna(0) + sub["ask"].fillna(0)) / 2
    # Prefer contracts with valid bid & ask; fall back to lastPrice; then take nearest strike
    valid = sub[(sub["bid"] > 0) & (sub["ask"] > 0)]
    if valid.empty:
        valid = sub[sub["lastPrice"].fillna(0) > 0]
    if valid.empty:
        valid = sub
    # ATM = strike closest to spot
    row = valid.iloc[(valid["strike"] - spot).abs().argsort()[:1]]
    return row.iloc[0]

# -----------------------------
# UI Controls
# -----------------------------
with st.sidebar:
    st.header("Controls")
    spot, expiries = get_spy_spot_and_exps()
    st.write(f"**SPY Spot:** {spot:,.2f}")

    if not expiries:
        st.error("No expiries found from Yahoo. Try again later.")
        st.stop()

    # Focus expiries within ~45 days to keep it relevant
    today = datetime.now(timezone.utc).date()
    exps_within_45 = []
    for e in expiries:
        try:
            d = dtparse(e).date()
            if (d - today).days >= 0 and (d - today).days <= 45:
                exps_within_45.append(e)
        except Exception:
            pass
    exp_choices = exps_within_45 if exps_within_45 else expiries

    expiry = st.selectbox("Choose expiry", exp_choices, index=0)
    period = st.selectbox("History period (for the chosen contract)", ["1mo","3mo"], index=0)
    interval = st.selectbox("Interval", ["1d","1wk"], index=0)

st.caption("Data via Yahoo Finance (yfinance). Note: This fetches **one specific ATM contract’s** history, not a daily-rolling ATM time series.")

# -----------------------------
# Data Fetch
# -----------------------------
chain = get_option_chain(expiry)
if chain.empty:
    st.error("Empty option chain for the selected expiry.")
    st.stop()

atm_call = pick_atm(chain, spot, "call")
atm_put  = pick_atm(chain, spot, "put")

if atm_call is None or atm_put is None:
    st.error("Could not identify ATM call/put with valid quotes. Try another expiry.")
    st.stop()

# Build OCC symbols
call_symbol = build_occ_symbol("SPY", expiry, "C", atm_call["strike"])
put_symbol  = build_occ_symbol("SPY", expiry, "P", atm_put["strike"])

# histories
call_hist = get_option_history(call_symbol, period=period, interval=interval)
put_hist  = get_option_history(put_symbol,  period=period, interval=interval)

# -----------------------------
# Display
# -----------------------------
col0, col1, col2 = st.columns([1.2, 1, 1])
with col0:
    st.subheader("Selected ATM Contracts")
    def mid_or_last(row):
        mid = (row["bid"] + row["ask"]) / 2 if row["bid"] > 0 and row["ask"] > 0 else 0
        return mid if mid > 0 else row.get("lastPrice", 0)

    info = pd.DataFrame([
        {"contract": "CALL", "expiry": expiry, "strike": atm_call["strike"], "symbol": call_symbol, "mid_now": mid_or_last(atm_call)},
        {"contract": "PUT",  "expiry": expiry, "strike": atm_put["strike"],  "symbol": put_symbol,  "mid_now": mid_or_last(atm_put)},
    ])
    st.dataframe(info, hide_index=True)

with col1:
    st.metric("ATM Call Strike", f"{atm_call['strike']:.2f}")
    st.metric("Bid / Ask (Call)", f"{atm_call['bid']:.2f} / {atm_call['ask']:.2f}")

with col2:
    st.metric("ATM Put Strike", f"{atm_put['strike']:.2f}")
    st.metric("Bid / Ask (Put)", f"{atm_put['bid']:.2f} / {atm_put['ask']:.2f}")

st.divider()

# Price charts
st.subheader(f"Price History (Last {period})")

if not call_hist.empty:
    fig_c = px.line(call_hist, x="date", y="Close", title=f"{call_symbol} Close")
    st.plotly_chart(fig_c, use_container_width=True)
else:
    st.warning("No historical data for the ATM Call contract (Yahoo limitation).")

if not put_hist.empty:
    fig_p = px.line(put_hist, x="date", y="Close", title=f"{put_symbol} Close")
    st.plotly_chart(fig_p, use_container_width=True)
else:
    st.warning("No historical data for the ATM Put contract (Yahoo limitation).")

# Percent returns chart (Remove $ returns as requested)
st.subheader("Daily % Returns (Underlying SPY)")

@st.cache_data(ttl=1800)
def get_spy_hist(period: str = "3mo", interval: str = "1d"):
    df = yf.Ticker("SPY").history(period=period, interval=interval).reset_index().rename(columns={"Date":"date"})
    return df

spy_hist = get_spy_hist("3mo", "1d")
if not spy_hist.empty:
    spy_hist["ret_pct"] = spy_hist["Close"].pct_change() * 100
    fig_ret_pct = px.bar(spy_hist, x="date", y="ret_pct", title="SPY Daily Return (%)")
    st.plotly_chart(fig_ret_pct, use_container_width=True)
else:
    st.warning("No SPY history available.")

st.caption("This demo selects **one expiry** and the **current ATM strike** for that expiry, then shows that contract’s historical OHLC (if Yahoo provides it). A rolling daily ATM series requires a paid data source or custom archival.")