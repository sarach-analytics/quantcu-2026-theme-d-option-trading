"""
prepare_real_options_data.py
ดึงและเตรียมข้อมูลราคาออปชันจริงของ SPY (2015-01-02 ถึง 2025-12-12) จากไฟล์
data/raw_options/SPY_options.parquet (ต้นทาง: Philipp D. Dubach options-dataset-hist /
lambdaclass/options_portfolio_backtester Release data-v1, 4:00 PM ET EOD snapshots)

งานที่ทำ:
  1. คำนวณ 30-day ATM Implied Volatility รายวันจากราคาตลาดจริง (Mid = (Bid+Ask)/2)
     ด้วย IV Solver ที่เขียนเอง (implied_vol_scratch ใน options_math.py)
  2. บันทึกตาราง market_data_real_options.csv (รวม SPY, ^VIX, ^IRX, RV_21d, IV_mkt_solver, VRP_mkt)
  3. บันทึกตัวอย่างสัญญาจริง (4 ขาของ Iron Butterfly) พร้อม Newton-Raphson Iteration Trace
     ตั้งแต่ราคาตลาดจริง (Bid/Ask/Mid) จนถึงค่า IV ที่ Solver คำนวณได้
  4. สกัดชุดสัญญาจริงช่วง DTE 0-45 วัน และ Strike ภายใน ±15% ของ SPY เพื่อใช้รัน Backtest ข้อ 3-7
     อย่างรวดเร็วและตรวจสอบได้ทุกสัญญา (data/spy_options_panel_2015_2025.parquet)
"""
import json
import math
import os
from datetime import datetime, timezone

import duckdb
import numpy as np
import pandas as pd

from options_math import bsm_greeks_scratch, bsm_price_scratch, implied_vol_scratch

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUT_DIR = os.path.join(BASE_DIR, "outputs")
RAW_OPT_PATH = os.path.join(DATA_DIR, "raw_options", "SPY_options.parquet")
RAW_UND_PATH = os.path.join(DATA_DIR, "raw_options", "SPY_underlying.parquet")
MKT_PATH = os.path.join(DATA_DIR, "market_data.csv")

os.makedirs(OUT_DIR, exist_ok=True)


def solve_iv_with_trace(
    market_price: float,
    S: float,
    K: float,
    T: float,
    r: float,
    option_type: str,
    tol: float = 1e-12,
    max_iter: int = 80,
):
    """รัน Newton-Raphson + Bisection fallback พร้อมบันทึกค่าในแต่ละรอบสำหรับแสดงในรายงาน"""
    low, high = 1e-6, 5.0
    sigma = 0.25
    trace = []

    for it in range(max_iter):
        price = bsm_price_scratch(S, K, T, r, sigma, option_type)
        diff = price - market_price
        vega = bsm_greeks_scratch(S, K, T, r, sigma, option_type)["vega"]
        trace.append({
            "iter": it,
            "sigma": sigma,
            "bsm_price": price,
            "diff": diff,
            "vega": vega,
        })
        if abs(diff) < tol:
            break
        if diff > 0:
            high = min(high, sigma)
        else:
            low = max(low, sigma)
        if vega > 1e-10:
            next_sigma = sigma - diff / vega
            if low < next_sigma < high:
                sigma = next_sigma
                continue
        sigma = 0.5 * (low + high)
        if (high - low) < tol:
            break

    return sigma, trace


def safe_implied_vol(mid: float, S: float, K: float, T: float, r: float, opt_type: str) -> float:
    """ตรวจสอบ No-Arbitrage intrinsic bound ก่อนเรียก implied_vol_scratch"""
    if T <= 0 or mid <= 0 or S <= 0 or K <= 0:
        return np.nan
    disc_K = K * math.exp(-r * T)
    intrinsic = max(S - disc_K, 0.0) if opt_type == "call" else max(disc_K - S, 0.0)
    if mid <= intrinsic + 1e-6:
        return np.nan
    upper = S if opt_type == "call" else disc_K
    if mid >= upper - 1e-6:
        return np.nan
    iv = implied_vol_scratch(mid, S, K, T, r, opt_type)
    if iv <= 1e-4 or iv >= 4.9:
        return np.nan
    return float(iv)


def main():
    print("1) Loading market_data.csv (SPY, VIX, IRX, RV21) & SPY_underlying.parquet...")
    mkt = pd.read_csv(MKT_PATH)
    con = duckdb.connect()

    # ใช้ราคาปิด SPY ที่ตรงกับชุดข้อมูลออปชัน (SPY_underlying.parquet) เพื่อให้ S ตรงเวลา snapshot 4:00 PM ET
    und = con.execute(f"""
        SELECT date, close AS spy_opt_close, adjusted_close AS spy_opt_adj_close
        FROM '{RAW_UND_PATH}'
        WHERE date >= '2015-01-02' AND date <= '2025-12-12'
        ORDER BY date
    """).df()

    df = mkt.merge(und, on="date", how="inner").sort_values("date").reset_index(drop=True)
    # ตรวจความสอดคล้องของราคาปิด SPY ระหว่าง Yahoo Finance และ SPY_underlying.parquet
    max_spy_diff = float(np.max(np.abs(df["spy_close"] - df["spy_opt_close"])))
    print(f"   Matched {len(df)} trading days ({df['date'].iloc[0]} -> {df['date'].iloc[-1]}), max |SPY_YF - SPY_OPT| = ${max_spy_diff:.4f}")

    # 2) สกัด Panel ของออปชันจริงช่วง DTE 0-45 วัน และ Strike ภายใน ±15% ของ SPY
    print("2) Extracting real SPY option panel (DTE 0-45d, Strike within ±15% of SPY) via DuckDB...")
    con.register("mkt_dates", df[["date", "spy_opt_close", "rf_rate"]])
    panel_path = os.path.join(DATA_DIR, "spy_options_panel_2015_2025.parquet")
    con.execute(f"""
        COPY (
            SELECT
                strftime(o.date, '%Y-%m-%d') AS date,
                strftime(o.expiration, '%Y-%m-%d') AS expiration,
                DATEDIFF('day', o.date, o.expiration) AS dte,
                o.contract_id,
                o.type,
                o.strike,
                o.bid,
                o.ask,
                0.5 * (o.bid + o.ask) AS mid,
                o.last,
                o.volume,
                o.open_interest,
                CAST(o.implied_volatility AS DOUBLE) AS vendor_iv
            FROM '{RAW_OPT_PATH}' o
            INNER JOIN mkt_dates m
                ON strftime(o.date, '%Y-%m-%d') = m.date
            WHERE DATEDIFF('day', o.date, o.expiration) BETWEEN 0 AND 45
              AND o.strike BETWEEN m.spy_opt_close * 0.85 AND m.spy_opt_close * 1.15
              AND o.ask > 0
              AND o.ask >= o.bid
        ) TO '{panel_path}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    panel_size_mb = os.path.getsize(panel_path) / (1024 * 1024)
    n_panel_rows = con.execute(f"SELECT COUNT(*) FROM '{panel_path}'").fetchone()[0]
    print(f"   Saved {n_panel_rows:,} contract-day rows ({panel_size_mb:.1f} MB) to {panel_path}")

    # 3) คำนวณ 30-day ATM Implied Volatility รายวันจากราคาตลาดจริงด้วย IV Solver ของเราเอง
    print("3) Computing daily 30-day ATM IV from real market Mid prices using implied_vol_scratch()...")
    atm_candidates = con.execute(f"""
        WITH ranked_exp AS (
            SELECT
                p.date,
                p.expiration,
                p.dte,
                ROW_NUMBER() OVER (PARTITION BY p.date ORDER BY ABS(p.dte - 30), p.dte) AS exp_rn
            FROM (
                SELECT DISTINCT date, expiration, dte
                FROM '{panel_path}'
                WHERE dte BETWEEN 20 AND 45 AND bid > 0 AND ask > bid
            ) p
        ),
        best_exp AS (
            SELECT date, expiration, dte FROM ranked_exp WHERE exp_rn = 1
        ),
        pairs AS (
            SELECT
                c.date,
                c.expiration,
                c.dte,
                c.strike,
                m.spy_opt_close AS S,
                m.rf_rate AS r,
                c.contract_id AS call_id,
                c.bid AS call_bid,
                c.ask AS call_ask,
                c.mid AS call_mid,
                c.vendor_iv AS call_vendor_iv,
                p.contract_id AS put_id,
                p.bid AS put_bid,
                p.ask AS put_ask,
                p.mid AS put_mid,
                p.vendor_iv AS put_vendor_iv,
                ROW_NUMBER() OVER (PARTITION BY c.date ORDER BY ABS(c.strike - m.spy_opt_close), c.strike) AS k_rn
            FROM '{panel_path}' c
            INNER JOIN '{panel_path}' p
                ON c.date = p.date AND c.expiration = p.expiration AND c.strike = p.strike
            INNER JOIN best_exp be
                ON c.date = be.date AND c.expiration = be.expiration
            INNER JOIN mkt_dates m
                ON c.date = m.date
            WHERE c.type = 'call' AND p.type = 'put'
              AND c.bid > 0 AND p.bid > 0
              AND c.ask > c.bid AND p.ask > p.bid
        )
        SELECT * FROM pairs WHERE k_rn = 1 ORDER BY date
    """).df()

    iv_c_list, iv_p_list, iv_atm_list = [], [], []
    spread_c_pct, spread_p_pct = [], []
    for row in atm_candidates.itertuples(index=False):
        T = row.dte / 365.0
        iv_c = safe_implied_vol(row.call_mid, row.S, row.strike, T, row.r, "call")
        iv_p = safe_implied_vol(row.put_mid, row.S, row.strike, T, row.r, "put")
        iv_c_list.append(iv_c)
        iv_p_list.append(iv_p)
        if not np.isnan(iv_c) and not np.isnan(iv_p):
            iv_atm_list.append(0.5 * (iv_c + iv_p))
        elif not np.isnan(iv_c):
            iv_atm_list.append(iv_c)
        elif not np.isnan(iv_p):
            iv_atm_list.append(iv_p)
        else:
            iv_atm_list.append(np.nan)
        spread_c_pct.append((row.call_ask - row.call_bid) / row.call_mid)
        spread_p_pct.append((row.put_ask - row.put_bid) / row.put_mid)

    atm_candidates["iv_call_solver"] = iv_c_list
    atm_candidates["iv_put_solver"] = iv_p_list
    atm_candidates["iv_mkt_atm"] = iv_atm_list
    atm_candidates["call_spread_pct"] = spread_c_pct
    atm_candidates["put_spread_pct"] = spread_p_pct

    # รวมกับ market_data.csv
    keep_cols = [
        "date", "expiration", "dte", "strike", "call_id", "call_bid", "call_ask", "call_mid",
        "put_id", "put_bid", "put_ask", "put_mid", "call_vendor_iv", "put_vendor_iv",
        "iv_call_solver", "iv_put_solver", "iv_mkt_atm", "call_spread_pct", "put_spread_pct",
    ]
    df_out = df.merge(atm_candidates[keep_cols], on="date", how="left")
    # ffill เฉพาะวันที่หา ATM IV ไม่ได้ (ถ้ามี) ห้าม bfill
    n_iv_na = int(df_out["iv_mkt_atm"].isna().sum())
    df_out["iv_mkt_atm"] = df_out["iv_mkt_atm"].ffill()
    df_out["vrp_mkt"] = df_out["iv_mkt_atm"] - df_out["rv_21d"]

    out_csv = os.path.join(DATA_DIR, "market_data_real_options.csv")
    df_out.to_csv(out_csv, index=False)

    valid_vrp = df_out.dropna(subset=["vrp_mkt", "vrp"])
    corr_iv_vix = float(valid_vrp["iv_mkt_atm"].corr(valid_vrp["iv_vix"]))
    mean_iv_mkt = float(valid_vrp["iv_mkt_atm"].mean())
    mean_iv_vix = float(valid_vrp["iv_vix"].mean())
    mean_rv = float(valid_vrp["rv_21d"].mean())
    mean_vrp_mkt = float(valid_vrp["vrp_mkt"].mean())
    mean_vrp_vix = float(valid_vrp["vrp"].mean())
    pos_vrp_mkt = float((valid_vrp["vrp_mkt"] > 0).mean())
    pos_vrp_vix = float((valid_vrp["vrp"] > 0).mean())
    med_spread_pct = float(0.5 * (atm_candidates["call_spread_pct"].median() + atm_candidates["put_spread_pct"].median()))
    print(f"   Saved {len(df_out)} rows to {out_csv} (missing raw ATM IV before ffill: {n_iv_na})")
    print(f"   Corr(IV_mkt_solver, VIX/100) = {corr_iv_vix:.4f}")
    print(f"   Mean IV_mkt = {mean_iv_mkt*100:.2f}% vs VIX = {mean_iv_vix*100:.2f}% vs RV21 = {mean_rv*100:.2f}%")
    print(f"   Mean VRP_mkt = {mean_vrp_mkt*100:+.2f}% (pos {pos_vrp_mkt*100:.1f}%) vs VRP_vix = {mean_vrp_vix*100:+.2f}% (pos {pos_vrp_vix*100:.1f}%)")
    print(f"   Median ATM full Bid-Ask spread / Mid = {med_spread_pct*100:.2f}% (half-spread = {med_spread_pct*50:.2f}%)")

    # 4) สร้างตัวอย่างการคำนวณ IV จากราคาตลาดจริง 4 ขาของ Iron Butterfly จริง (วัน 2024-07-19, Exp 2024-08-16 — DTE 28 วัน)
    print("4) Generating real-contract IV solver walkthrough (4 legs of an actual SPY Iron Butterfly)...")
    demo_date = "2024-07-19"
    demo_row = df_out[df_out["date"] == demo_date].iloc[0]
    S_demo = float(demo_row["spy_opt_close"])
    r_demo = float(demo_row["rf_rate"])
    demo_exp = "2024-08-16"

    chain_demo = con.execute(f"""
        SELECT * FROM '{panel_path}'
        WHERE date = '{demo_date}' AND expiration = '{demo_exp}'
          AND bid > 0 AND ask > bid
        ORDER BY strike, type
    """).df()

    # หา Strike จริง: ATM ใกล้ S_demo, Put Wing ใกล้ 0.90*S_demo, Call Wing ใกล้ 1.10*S_demo
    strikes_both = sorted(
        set(chain_demo[chain_demo["type"] == "call"]["strike"]).intersection(
            set(chain_demo[chain_demo["type"] == "put"]["strike"])
        )
    )
    K_atm = min(strikes_both, key=lambda k: abs(k - S_demo))
    put_strikes = sorted(chain_demo[chain_demo["type"] == "put"]["strike"].unique())
    call_strikes = sorted(chain_demo[chain_demo["type"] == "call"]["strike"].unique())
    K_pw = min(put_strikes, key=lambda k: abs(k - S_demo * 0.90))
    K_cw = min(call_strikes, key=lambda k: abs(k - S_demo * 1.10))

    legs_spec = [
        ("Short ATM Call", "call", K_atm, -1),
        ("Short ATM Put", "put", K_atm, -1),
        ("Long OTM Put Wing (~-10%)", "put", K_pw, +1),
        ("Long OTM Call Wing (~+10%)", "call", K_cw, +1),
    ]
    demo_legs = []
    for label, otype, K_val, side in legs_spec:
        sub = chain_demo[(chain_demo["type"] == otype) & (chain_demo["strike"] == K_val)].iloc[0]
        T_val = float(sub["dte"]) / 365.0
        mid_val = float(sub["mid"])
        iv_sol, trace = solve_iv_with_trace(mid_val, S_demo, float(K_val), T_val, r_demo, otype)
        g_sol = bsm_greeks_scratch(S_demo, float(K_val), T_val, r_demo, iv_sol, otype)
        bsm_check = bsm_price_scratch(S_demo, float(K_val), T_val, r_demo, iv_sol, otype)
        demo_legs.append({
            "role": label,
            "side": side,
            "contract_id": str(sub["contract_id"]),
            "date": demo_date,
            "expiration": demo_exp,
            "dte_calendar": int(sub["dte"]),
            "T_years": round(T_val, 6),
            "type": otype,
            "strike": float(K_val),
            "underlying_close": S_demo,
            "rf_rate": r_demo,
            "bid": float(sub["bid"]),
            "ask": float(sub["ask"]),
            "mid": mid_val,
            "last": float(sub["last"]),
            "volume": int(sub["volume"]),
            "open_interest": int(sub["open_interest"]),
            "half_spread_pct": float((sub["ask"] - sub["bid"]) / (2.0 * mid_val) * 100.0),
            "iv_solver": float(iv_sol),
            "iv_vendor": float(sub["vendor_iv"]),
            "iv_diff_vs_vendor_vol_pts": float((iv_sol - sub["vendor_iv"]) * 100.0),
            "bsm_reprice_at_iv_solver": float(bsm_check),
            "reprice_abs_err": float(abs(bsm_check - mid_val)),
            "n_iterations": len(trace) - 1,
            "greeks": g_sol,
            "iteration_trace": trace,
        })

    demo_out = {
        "source": {
            "dataset": "Historical SPY End-of-Day Options Chains (options-dataset-hist by Philipp D. Dubach, mirrored via lambdaclass/options_portfolio_backtester Release data-v1)",
            "url": "https://github.com/lambdaclass/options_portfolio_backtester/releases/tag/data-v1",
            "snapshot_time": "4:00 PM ET (End-of-Day)",
            "coverage_used": f"{df_out['date'].iloc[0]} to {df_out['date'].iloc[-1]} ({len(df_out)} trading days, {n_panel_rows:,} filtered contract-day rows)",
            "price_convention": "Mid = (Bid + Ask)/2 for IV inversion & daily MTM; executable Bid (sell) / Ask (buy) for real two-sided entry/exit transaction costs",
            "time_convention": "T = calendar DTE / 365.0; r = US 13-week T-Bill (^IRX) yield",
        },
        "summary_stats_2015_2025": {
            "n_days": int(len(valid_vrp)),
            "corr_iv_mkt_vs_vix": corr_iv_vix,
            "mean_iv_mkt": mean_iv_mkt,
            "mean_iv_vix": mean_iv_vix,
            "mean_rv_21d": mean_rv,
            "mean_vrp_mkt": mean_vrp_mkt,
            "mean_vrp_vix": mean_vrp_vix,
            "pct_days_vrp_mkt_pos": pos_vrp_mkt,
            "pct_days_vrp_vix_pos": pos_vrp_vix,
            "median_atm_full_spread_pct": med_spread_pct,
            "median_atm_half_spread_pct": med_spread_pct / 2.0,
        },
        "demo_contract_date": demo_date,
        "demo_expiration": demo_exp,
        "demo_underlying_close": S_demo,
        "demo_rf_rate": r_demo,
        "demo_vix_pct": float(demo_row["vix_close"]),
        "demo_legs": demo_legs,
    }
    demo_json_path = os.path.join(OUT_DIR, "iv_solver_real_contract_demo.json")
    with open(demo_json_path, "w", encoding="utf-8") as f:
        json.dump(demo_out, f, ensure_ascii=False, indent=2)
    print(f"   Saved real-contract IV solver walkthrough to {demo_json_path}")
    for leg in demo_legs:
        print(
            f"   {leg['role']:28s} | {leg['contract_id']} | K={leg['strike']:5.1f} | "
            f"Bid/Ask={leg['bid']:.2f}/{leg['ask']:.2f} (Mid={leg['mid']:.2f}) | "
            f"IV_solver={leg['iv_solver']*100:.2f}% (vendor={leg['iv_vendor']*100:.2f}%, iters={leg['n_iterations']})"
        )


if __name__ == "__main__":
    main()
