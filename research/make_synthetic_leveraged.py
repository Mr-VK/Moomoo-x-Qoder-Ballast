"""Backtest-only: build 3x ETF bars from their underlying (daily reset, 1%/yr fees) into data/bars.
Live trading uses the real TQQQ/UPRO/... bars from yfinance, which overwrite these files."""
import sys
import pandas as pd
MAP = {"TQQQ": "QQQ", "UPRO": "SPY", "TNA": "IWM", "TECL": "XLK", "FAS": "XLF"}
folder = sys.argv[1] if len(sys.argv) > 1 else "data/bars"
for lev, u in MAP.items():
    d = pd.read_csv(f"{folder}/{u}.csv", parse_dates=["date"]).set_index("date")
    pc = d["close"].shift()
    r = (3 * (d["close"] / pc - 1) - 0.01 / 252).fillna(0)
    close = 100 * (1 + r).cumprod()
    prev = close.shift().fillna(100)
    out = pd.DataFrame({"open": prev * (1 + 3 * (d["open"] / pc - 1).fillna(0)),
                        "high": prev * (1 + 3 * (d["high"] / pc - 1).fillna(0)),
                        "low": prev * (1 + 3 * (d["low"] / pc - 1).fillna(0)),
                        "close": close, "volume": d["volume"]})
    out[["high"]] = out[["high", "open", "close"]].max(axis=1).to_frame("high")
    out[["low"]] = out[["low", "open", "close"]].min(axis=1).to_frame("low")
    out.index.name = "date"
    out.reset_index().to_csv(f"{folder}/{lev}.csv", index=False)
    print(lev, "from", u, len(out))
