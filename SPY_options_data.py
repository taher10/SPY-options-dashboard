"""
SPY ATM Options Dashboard
--------------------------
Streamlit app that fetches the SPY option chain for a user-selected expiry,
identifies the at-the-money (ATM) call and put contracts, and displays:
  - Current ATM contract details (symbol, strike, bid/ask, mid price)
  - Historical close price for each contract (where Yahoo Finance provides it)
  - SPY daily % return bar chart for broader context

Data source: Yahoo Finance via yfinance. Not investment advice.
Run with: streamlit run SPY_options_data.py
"""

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
def get_spy_spot_and_exps() -> tuple[float, list[str]]:
    """Fetch the latest SPY spot price and all available option expiry dates.

    Returns:
        spot: Latest closing price of SPY.
        exps: List of expiry date strings in 'YYYY-MM-DD' format.
    """
    t = yf.Ticker("SPY")
    spot = t.history(period="1d").Close.iloc[-1]
    exps = t.options or []
    return float(spot), exps

def build_occ_symbol(underlying: str, expiry_ymd: str, right: str, strike: float) -> str:
    """Build a standardised OCC option ticker symbol.

    Format: <Underlying(<=6)><YYMMDD><C|P><strike padded to 8 digits, 3 implied decimals>
    Example: SPY 2025-10-17 Call @ 450 -> SPY251017C00450000

    Args:
        underlying: Ticker root, e.g. 'SPY'.
        expiry_ymd: Expiry date string in 'YYYY-MM-DD' format.
        right: 'C' for call or 'P' for put (case-insensitive).
        strike: Strike price as a float, e.g. 450.0.

    Returns:
        OCC-formatted option symbol string.
    """
    dt = dtparse(expiry_ymd)
    yymmdd = dt.strftime("%y%m%d")
    strike_milli = int(round(strike * 1000))
    strike_field = f"{strike_milli:08d}"
    root = underlying.upper()
    right_char = right.upper()[0]
    return f"{root}{yymmdd}{right_char}{strike_field}"

@st.cache_data(ttl=300)
def get_option_chain(expiry_ymd: str) -> pd.DataFrame:
    """Fetch the full SPY option chain for a given expiry date.

    Combines calls and puts into a single DataFrame with a 'type' column
    ('call' or 'put') and an 'expiry' column for reference. Cached for
    5 minutes to reduce redundant API calls.

    Args:
        expiry_ymd: Expiry date string in 'YYYY-MM-DD' format.

    Returns:
        Combined calls + puts DataFrame.
    """
    t = yf.Ticker("SPY")
    oc = t.option_chain(expiry_ymd)
    calls = oc.calls.copy()
    puts  = oc.puts.copy()
    calls["type"] = "call"
    puts["type"]  = "put"
    calls["expiry"] = expiry_ymd
    puts["expiry"]  = expiry_ymd
    return pd.concat([calls, puts], ignore_index=True)

@st.cache_data(ttl=1800)
def get_option_history(option_symbol: str, period: str = "1mo", interval: str = "1d") -> pd.DataFrame:
    """Fetch OHLCV history for a specific option contract by its OCC symbol.

    Note: Yahoo Finance does not always provide historical data for options,
    especially for near-term or illiquid contracts. An empty DataFrame is
    returned in those cases.

    Args:
        option_symbol: OCC-formatted option ticker, e.g. 'SPY260320C00570000'.
        period: Lookback period string accepted by yfinance, e.g. '1mo', '3mo'.
        interval: Bar interval string, e.g. '1d', '1wk'.

    Returns:
        DataFrame with columns [date, Open, High, Low, Close, Volume, symbol],
        or an empty DataFrame if no data is available.
    """
    t = yf.Ticker(option_symbol)
    hist = t.history(period=period, interval=interval)
    if not hist.empty:
        hist = hist.reset_index().rename(columns={"Date": "date"})
        hist["symbol"] = option_symbol
    return hist

def pick_atm(df_chain: pd.DataFrame, spot: float, right: str) -> pd.Series | None:
    """Identify the at-the-money (ATM) contract for a given option type.

    Selection priority:
      1. Contracts with valid bid AND ask (live market quotes).
      2. Contracts with a non-zero lastPrice (stale but usable after hours).
      3. Any contract — nearest strike to spot regardless of quote quality.

    Args:
        df_chain: Combined option chain DataFrame from get_option_chain().
        spot: Current SPY spot price.
        right: 'call' or 'put'.

    Returns:
        A single-row pd.Series for the ATM contract, or None if the chain
        contains no rows for the requested right.
    """
    sub = df_chain[df_chain["type"] == right].copy()
    if sub.empty:
        return None
    sub["mid"] = (sub["bid"].fillna(0) + sub["ask"].fillna(0)) / 2
    valid = sub[(sub["bid"] > 0) & (sub["ask"] > 0)]
    if valid.empty:
        valid = sub[sub["lastPrice"].fillna(0) > 0]
    if valid.empty:
        valid = sub
    row = valid.iloc[(valid["strike"] - spot).abs().argsort()[:1]]
    return row.iloc[0]


def mid_or_last(row: pd.Series) -> float:
    """Return the mid-price of an option if valid bid/ask exist, else lastPrice.

    Args:
        row: A single option row from the option chain DataFrame.

    Returns:
        Mid-price (bid+ask)/2 when both are positive, otherwise lastPrice.
    """
    mid = (row["bid"] + row["ask"]) / 2 if row["bid"] > 0 and row["ask"] > 0 else 0
    return mid if mid > 0 else row.get("lastPrice", 0)


@st.cache_data(ttl=1800)
def get_spy_hist(period: str = "3mo", interval: str = "1d") -> pd.DataFrame:
    """Fetch SPY OHLCV history for use in the returns chart.

    Args:
        period: Lookback period string, e.g. '1mo', '3mo'.
        interval: Bar interval string, e.g. '1d', '1wk'.

    Returns:
        DataFrame with a 'date' column and standard OHLCV columns.
    """
    return (
        yf.Ticker("SPY")
        .history(period=period, interval=interval)
        .reset_index()
        .rename(columns={"Date": "date"})
    )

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

# Percent returns chart
st.subheader("Daily % Returns (Underlying SPY)")

spy_hist = get_spy_hist("3mo", "1d")
if not spy_hist.empty:
    spy_hist["ret_pct"] = spy_hist["Close"].pct_change() * 100
    fig_ret_pct = px.bar(spy_hist, x="date", y="ret_pct", title="SPY Daily Return (%)")
    st.plotly_chart(fig_ret_pct, use_container_width=True)
else:
    st.warning("No SPY history available.")

st.caption("This demo selects **one expiry** and the **current ATM strike** for that expiry, then shows that contract’s historical OHLC (if Yahoo provides it). A rolling daily ATM series requires a paid data source or custom archival.")