"""Normalisers must accept the shapes the moomoo MCP actually returns (checked 16 Nov 2026)."""
import pandas as pd

from ballast import data


def test_cash_uses_balance_and_total_asset():
    raw = {"ret_code": 0, "data": {"balance": "999996.236", "hold": "0", "total_asset": "999996.236",
                                   "mv": "0", "max_power_long": "1999992.472"}}
    c = data.normalize_cash(raw)
    assert c["cash"] == 999996.236 and c["equity"] == 999996.236
    assert c["buying_power"] == "1999992.472"


def test_positions_long_short_and_option_multiplier_is_not_applied_here():
    raw = {"data": {"positions": [
        {"code": "US.SPY", "qty": "10", "position_side": "LONG", "nominal_price": "745.8", "cost_price": "700"},
        {"code": "US.NVDA", "qty": "5", "position_side": "SHORT", "nominal_price": "159.4"}]}}
    pos, px, rows = data.normalize_positions(raw)
    assert pos == {"SPY": 10, "NVDA": -5}
    assert px == {"SPY": 745.8, "NVDA": 159.4}
    assert rows[0]["symbol"] == "SPY"


def test_quote_stock_quote_shape_nested_pre_and_after():
    raw = {"data": {"quote_list": [
        {"code": "US.SPY", "last_price": 745.7648, "open_price": 749.72, "high_price": 749.82,
         "low_price": 743.31, "volume": 12159568, "prev_close_price": 754.37, "data_time": 1794844105731,
         "data_date": "2026-11-16", "pre_market": {"price": 749.68}, "after_market": {"price": 749.6},
         "overnight": {"price": 752.28}}]}}
    snap = data.normalize_snapshot(raw)
    q = snap["SPY"]
    assert q["last"] == 745.7648 and q["prev_close"] == 754.37
    assert q["pre"] == 749.68 and q["after"] == 749.6 and q["overnight"] == 752.28
    assert q["update_time"] == 1794844105731


def test_market_snapshot_shape_flat_pre_and_after():
    raw = {"data": {"snapshot_list": [
        {"code": "US.NVDA", "last_price": 159.375, "open_price": 159, "high_price": 163, "low_price": 158.11,
         "volume": 118898317, "prev_close_price": 162.85, "pre_price": 159, "after_price": 161.01,
         "update_time": 1794844057186}]}}
    q = data.normalize_snapshot(raw)["NVDA"]
    assert q["last"] == 159.375 and q["pre"] == 159 and q["after"] == 161.01


def test_calendar_half_day_type_is_preserved():
    raw = {"data": {"trading_days": [
        {"time": "2026-11-25", "trade_date_type": "WHOLE", "trade_second": 23400},
        {"time": "2026-11-27", "trade_date_type": "MORNING", "trade_second": 12600}]}}
    cal = data.normalize_calendar(raw)
    assert cal["2026-11-27"] == {"type": "MORNING", "seconds": 12600}


def test_kline_rows_with_time_key_become_daily_bars(tmp_path):
    raw = {"data": {"kline_list": [
        {"date": 20261112, "time_key": 1794459600000, "open": 753.98, "high": 763.04, "low": 753.67,
         "close": 757.12, "volume": 37460594},
        {"date": 20261113, "time_key": 1794546000000, "open": 760.07, "high": 760.12, "low": 747.88,
         "close": 754.37, "volume": 38720038}]}}
    df, path = data.ingest_bars(tmp_path, "SPY", raw)
    assert list(df.columns) == ["open", "high", "low", "close", "volume"]
    assert df.index[0] == pd.Timestamp("2026-11-12") and df.index[-1] == pd.Timestamp("2026-11-13")
    assert path.exists()
