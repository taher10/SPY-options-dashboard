"""
SPY Daily Returns Dashboard
----------------------------
Streamlit app that displays SPY ETF closing price and daily returns
(in both dollar and percentage terms) for a user-selected time period
and bar interval.

Data source: Yahoo Finance via yfinance. Not investment advice.
Run with: streamlit run Streamlit_test.py
"""

import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.express as px

st.set_page_config(page_title="SPY Returns", layout="wide")
st.title("📊 SPY Daily Returns Dashboard")

# Sidebar controls
period = st.sidebar.selectbox("Period", ["1mo", "3mo", "6mo", "1y", "2y"], index=2)
interval = st.sidebar.selectbox("Interval", ["1d", "1wk", "1mo"], index=0)

@st.cache_data(ttl=3600)
def get_spy_data(period: str, interval: str) -> pd.DataFrame:
    """Fetch SPY OHLCV history from Yahoo Finance.

    Results are cached for 1 hour to avoid redundant API calls when the
    user interacts with other controls.

    Args:
        period: Lookback period string accepted by yfinance, e.g. '1mo', '1y'.
        interval: Bar interval string, e.g. '1d', '1wk', '1mo'.

    Returns:
        DataFrame with a 'date' column and standard OHLCV columns.
    """
    df = yf.Ticker("SPY").history(period=period, interval=interval)
    df = df.reset_index().rename(columns={"Date": "date"})
    return df

df = get_spy_data(period, interval)
if df.empty:
    st.warning("No data returned. Try a different period/interval.")
    st.stop()

df["ret_$"] = df["Close"].diff()
df["ret_%"] = df["Close"].pct_change() * 100

st.subheader("Closing Price")
st.plotly_chart(px.line(df, x="date", y="Close", title="SPY Close"), use_container_width=True)

col1, col2 = st.columns(2)
with col1:
    st.subheader("Daily Return ($)")
    st.plotly_chart(px.bar(df, x="date", y="ret_$", title="Δ Close ($)"), use_container_width=True)
with col2:
    st.subheader("Daily Return (%)")
    st.plotly_chart(px.bar(df, x="date", y="ret_%", title="Δ Close (%)"), use_container_width=True)

st.caption("Data source: Yahoo Finance via yfinance. Not investment advice.")