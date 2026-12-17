"""
download_data.py
ดึงข้อมูลตลาดจริงจาก Yahoo Finance (SPY, ^GSPC, ^VIX, ^IRX) ตั้งแต่ 2015-01-02 ถึง 2026-12-15
และบันทึกพร้อม Metadata (แหล่งที่มา วันที่ดาวน์โหลด และสถานะการปรับเงินปันผล/แตกหุ้น)
รันซ้ำได้ 100% จากศูนย์จนได้ไฟล์ data/market_data.csv
"""
import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)


def fetch_yahoo_daily(symbol: str, start_ts: int = 1420070400, end_ts: int = 1797379200) -> pd.DataFrame:
    """ดึงข้อมูลราคารายวันจาก Yahoo Finance v8 Chart API"""
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}"
        f"?period1={start_ts}&period2={end_ts}&interval=1d&events=div,splits"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    result = payload["chart"]["result"][0]
    timestamps = result["timestamp"]
    quote = result["indicators"]["quote"][0]
    adjclose = result["indicators"].get("adjclose", [{}])[0].get("adjclose", quote["close"])

    dates = [datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d") for ts in timestamps]
    df = pd.DataFrame({
        "date": dates,
        "close": quote["close"],
        "adj_close": adjclose,
    })
    df = df.dropna(subset=["close"]).drop_duplicates(subset=["date"]).sort_values("date")
    return df


def main():
    print("Downloading real market data from Yahoo Finance...")
    spy = fetch_yahoo_daily("SPY").rename(columns={"close": "spy_close", "adj_close": "spy_adj_close"})
    gspc = fetch_yahoo_daily("^GSPC")[["date", "close"]].rename(columns={"close": "spx_close"})
    vix = fetch_yahoo_daily("^VIX")[["date", "close"]].rename(columns={"close": "vix_close"})
    irx = fetch_yahoo_daily("^IRX")[["date", "close"]].rename(columns={"close": "irx_yield_pct"})

    df = spy.merge(gspc, on="date", how="inner").merge(vix, on="date", how="inner").merge(irx, on="date", how="left")
    df = df.sort_values("date").reset_index(drop=True)

    # ใช้ ffill() เท่านั้นสำหรับวันหยุดตลาดพันธบัตรที่ ^IRX ว่าง (ห้ามใช้ bfill() เพื่อกัน Look-Ahead Bias)
    df["irx_yield_pct"] = df["irx_yield_pct"].ffill()
    df = df.dropna(subset=["spy_close", "spy_adj_close", "vix_close", "irx_yield_pct"]).reset_index(drop=True)

    # คำนวณ Log Return และ Realized Volatility ย้อนหลัง 21 วันทำการ (ใช้เฉพาะข้อมูลอดีตถึงวัน t)
    df["spy_ret"] = df["spy_adj_close"].pct_change()
    df["spy_log_ret"] = np.log(df["spy_adj_close"] / df["spy_adj_close"].shift(1))
    df["rv_21d"] = df["spy_log_ret"].rolling(window=21, min_periods=21).std(ddof=1) * np.sqrt(252.0)
    df["iv_vix"] = df["vix_close"] / 100.0
    df["rf_rate"] = np.maximum(df["irx_yield_pct"] / 100.0, 0.0)
    df["vrp"] = df["iv_vix"] - df["rv_21d"]

    out_csv = os.path.join(DATA_DIR, "market_data.csv")
    df.to_csv(out_csv, index=False)

    meta = {
        "downloaded_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "source": "Yahoo Finance Chart API v8 (https://query1.finance.yahoo.com/v8/finance/chart/)",
        "symbols": {
            "SPY": "SPDR S&P 500 ETF Trust — ใช้ adj_close (ปรับเงินปันผลและแตกหุ้นแล้ว) สำหรับผลตอบแทน Buy-and-Hold และใช้ close สำหรับราคาเทรด/Strike ออปชัน",
            "^GSPC": "S&P 500 Index — ดัชนีอ้างอิง (Price Index)",
            "^VIX": "CBOE Volatility Index — ค่า Implied Volatility 30 วันของออปชัน S&P 500 (หน่วย % ต่อปี)",
            "^IRX": "US 13-Week Treasury Bill Yield — อัตราดอกเบี้ยไร้ความเสี่ยง r (ใช้ ffill เฉพาะวันหยุดตลาดพันธบัตร ไม่ใช้ bfill)",
        },
        "row_count": int(len(df)),
        "first_date": str(df["date"].iloc[0]),
        "last_date": str(df["date"].iloc[-1]),
        "missing_values_after_clean": {k: int(v) for k, v in df.isna().sum().items()},
    }
    meta_path = os.path.join(DATA_DIR, "metadata.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    print(f"Saved {len(df)} rows ({meta['first_date']} -> {meta['last_date']}) to {out_csv}")


if __name__ == "__main__":
    main()
