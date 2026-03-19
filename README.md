# Quantitative Research — SPY Dashboards

Two Streamlit apps for exploring SPY ETF price data and options.

---

## Apps

### 1. `Streamlit_test.py` — SPY Daily Returns Dashboard

Displays SPY closing price and daily returns (in $ and %) for a configurable time window.

**Sidebar controls**
| Control | Options | Default |
|---------|---------|---------|
| Period | 1mo, 3mo, 6mo, 1y, 2y | 6mo |
| Interval | 1d, 1wk, 1mo | 1d |

**Charts**
- SPY closing price (line)
- Daily return in $ (bar)
- Daily return in % (bar)

```bash
streamlit run Streamlit_test.py
```

---

### 2. `SPY_options_data.py` — SPY ATM Options Dashboard

Fetches the SPY option chain for a user-selected expiry, identifies the at-the-money (ATM) call and put, and shows their price history alongside SPY's own daily return chart.

**Sidebar controls**
| Control | Description |
|---------|-------------|
| Choose expiry | Expiries within the next 45 days |
| History period | 1mo or 3mo lookback for the contract |
| Interval | 1d or 1wk bars |

**Panels**
- ATM contract summary table (symbol, strike, mid price)
- Bid / Ask metrics for call and put
- Historical close price chart per contract (when Yahoo provides it)
- SPY daily % return bar chart

```bash
streamlit run SPY_options_data.py
```

> **Note:** This tracks one fixed ATM contract over time, not a rolling daily ATM series. A rolling series requires a paid data source or a custom archival setup.

---

## Project Structure

```
.
├── Streamlit_test.py       # SPY price & returns dashboard
├── SPY_options_data.py     # SPY ATM options dashboard
├── requirements.txt        # Pinned Python dependencies
├── .gitignore
└── README.md
```

---

## Setup

**Prerequisites:** Python 3.11+

```bash
# 1. Clone the repo
git clone https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
cd YOUR_REPO_NAME

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate      # macOS / Linux
# .venv\Scripts\activate       # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run either app
streamlit run Streamlit_test.py
streamlit run SPY_options_data.py
```

---

## Dependencies

| Package | Version |
|---------|---------|
| streamlit | 1.50.0 |
| yfinance | 0.2.66 |
| pandas | 2.3.2 |
| plotly | 6.3.0 |
| python-dateutil | 2.9.0.post0 |

---

## Data Source

All market data is sourced from **Yahoo Finance** via the [`yfinance`](https://github.com/ranaroussi/yfinance) library. This is a free, unofficial API — data may be delayed or unavailable outside market hours.

**Not investment advice.**
