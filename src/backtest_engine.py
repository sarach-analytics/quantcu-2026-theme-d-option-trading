"""
backtest_engine.py
เครื่องยนต์ Backtest สำหรับ Final Project ธีม D: Option Trading (Volatility Risk Premium & Delta Hedging)
- ไร้ Look-Ahead Bias 100% (ตัดสินใจจากข้อมูลปิดวัน t-1 เท่านั้น)
- ใช้ Method ที่เขียนเองจาก options_math.py (BSM + Analytical Greeks + IV Solver)
- เปรียบเทียบ 6 Configurations (3 ความถี่ Delta Hedge x 2 กฎเข้า VRP) เทียบ 2 Baselines (SPY B&H และ Unhedged Short Straddle)
- แยก P&L รายวันตาม Greeks (Delta, Gamma, Vega, Theta) + คำนวณส่วนที่อธิบายไม่ได้ (%)
- ทดสอบ Look-Ahead, Deflated Sharpe Ratio (DSR), ต้นทุน 2 เท่า, ต้นทุนจุดคุ้มทุน, Risk Limit และ Kill Rule
"""
import json
import math
import os
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy.stats import kurtosis as sp_kurtosis
from scipy.stats import norm as sp_norm
from scipy.stats import skew as sp_skew

from options_math import bsm_greeks_scratch, bsm_price_scratch, implied_vol_scratch, verify_against_libraries

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(BASE_DIR, "data", "market_data.csv")
OUT_DIR = os.path.join(BASE_DIR, "outputs")
os.makedirs(OUT_DIR, exist_ok=True)

# ค่าคงที่การออกแบบที่กำหนดล่วงหน้า (Pre-registered BEFORE running Test)
TRAIN_START = "2015-02-02"
TRAIN_END = "2021-12-31"
TEST_START = "2022-01-03"
TEST_END = "2026-12-15"

CRISIS_PERIODS = {
    "COVID_2020_Train": ("2020-02-19", "2020-03-31"),
    "RateHike_2022_Test": ("2022-01-03", "2022-10-31"),
    "TariffShock_2025_Test": ("2025-04-01", "2025-04-30"),
}

INITIAL_CAPITAL = 100_000.0
CONTRACT_MULTIPLIER = 100
CYCLE_DAYS = 21  # 1 เดือน (~21 วันทำการ)
TARGET_NOTIONAL_FRAC = 0.50  # ขาย Straddle ขนาด Notional = 50% ของ Equity (คุมความเสี่ยงฝั่งขาย)
BASE_OPT_SPREAD_RATE = 0.010  # 1.0% ของค่า Premium ต่อขา (Bid-Ask spread ออปชัน SPY ATM)
BASE_OPT_COMM_PER_LEG = 0.65  # $0.65 ต่อสัญญาต่อขา
BASE_HEDGE_COST_RATE = 0.0002  # 2 bps ต่อมูลค่าหุ้น SPY ที่ซื้อ/ขายเพื่อทำ Delta Hedge
VRP_THRESHOLD = 0.02  # เข้าเฉพาะเมื่อ IV(t-1) - RV21(t-1) > 2.0 vol points


def compute_metrics(equity: pd.Series, rf_daily: pd.Series, daily_pnl: Optional[pd.Series] = None) -> Dict[str, float]:
    """คำนวณชุดตัวชี้วัดผลตอบแทนและความเสี่ยง (CAGR, Vol, Sharpe, Sortino, MDD, VaR95, ES95)"""
    rets = equity.pct_change().dropna()
    if len(rets) < 2:
        return {k: 0.0 for k in ["total_return", "cagr", "ann_vol", "sharpe", "sortino", "max_dd", "var_95", "es_95", "daily_sr", "skew", "kurt"]}

    rf_aligned = rf_daily.reindex(rets.index).fillna(0.0) / 252.0
    excess = rets - rf_aligned

    total_ret = float(equity.iloc[-1] / equity.iloc[0] - 1.0)
    years = len(rets) / 252.0
    cagr = float((equity.iloc[-1] / equity.iloc[0]) ** (1.0 / years) - 1.0) if equity.iloc[-1] > 0 else -1.0
    ann_vol = float(rets.std(ddof=1) * math.sqrt(252.0))
    daily_std = float(excess.std(ddof=1))
    daily_sr = float(excess.mean() / daily_std) if daily_std > 1e-12 else 0.0
    sharpe = float(daily_sr * math.sqrt(252.0))

    downside = excess[excess < 0]
    down_std = float(np.sqrt(np.mean(downside ** 2)) * math.sqrt(252.0)) if len(downside) > 0 else 1e-12
    sortino = float((excess.mean() * 252.0) / down_std) if down_std > 1e-12 else 0.0

    cum_max = equity.cummax()
    dd = equity / cum_max - 1.0
    max_dd = float(dd.min())

    var_95 = float(np.percentile(rets, 5))
    tail = rets[rets <= var_95]
    es_95 = float(tail.mean()) if len(tail) > 0 else var_95

    return {
        "total_return": total_ret,
        "cagr": cagr,
        "ann_vol": ann_vol,
        "sharpe": sharpe,
        "sortino": sortino,
        "max_dd": max_dd,
        "var_95": var_95,
        "es_95": es_95,
        "daily_sr": daily_sr,
        "skew": float(sp_skew(rets)),
        "kurt": float(sp_kurtosis(rets, fisher=False)),  # non-excess kurtosis (Normal = 3)
        "n_days": int(len(rets)),
    }


def compute_dsr(selected_daily_sr: float, all_daily_srs: List[float], n_obs: int, skew_val: float, kurt_val: float) -> Dict[str, float]:
    """
    คำนวณ Deflated Sharpe Ratio (DSR) ตามสูตร Bailey & López de Prado (2014)
    ใช้ non-annualized (daily) Sharpe ratio และนับจำนวน Configuration ที่ลองทั้งหมด N
    """
    N = len(all_daily_srs)
    var_sr = float(np.var(all_daily_srs, ddof=1)) if N > 1 else 0.0
    euler_gamma = 0.5772156649

    if N > 1 and var_sr > 0:
        sr0 = math.sqrt(var_sr) * (
            (1.0 - euler_gamma) * sp_norm.ppf(1.0 - 1.0 / N)
            + euler_gamma * sp_norm.ppf(1.0 - 1.0 / (N * math.e))
        )
    else:
        sr0 = 0.0

    denom_inner = max(1.0 - skew_val * selected_daily_sr + ((kurt_val - 1.0) / 4.0) * (selected_daily_sr ** 2), 1e-12)
    z_stat = ((selected_daily_sr - sr0) * math.sqrt(max(n_obs - 1, 1))) / math.sqrt(denom_inner)
    dsr_prob = float(sp_norm.cdf(z_stat))

    return {
        "n_trials": N,
        "var_daily_sr": var_sr,
        "sr0_daily": sr0,
        "sr0_annualized": sr0 * math.sqrt(252.0),
        "selected_sr_annualized": selected_daily_sr * math.sqrt(252.0),
        "z_stat": float(z_stat),
        "dsr": dsr_prob,
    }


def run_straddle_backtest(
    df: pd.DataFrame,
    hedge_freq: Optional[int],  # 1=Daily, 3=Every 3D, 5=Weekly, None=Unhedged
    use_vrp_filter: bool,
    cost_mult: float = 1.0,
    lookahead_shift: int = 0,  # 0 = ปกติ (ใช้ t-1), +2 = จงใจเลื่อนไปดู t+1 เพื่อทดสอบ Look-Ahead
    kill_dd_limit: Optional[float] = None,
    daily_loss_limit: Optional[float] = None,
    capture_sample_cycle: bool = False,
) -> Dict[str, object]:
    """
    จำลองการขาย 1-Month ATM Straddle บน SPY แบบทำ Delta Hedge ตามความถี่ที่กำหนด
    และบันทึกการแยก P&L ตาม Greeks ทุกวันทำการ
    """
    n_rows = len(df)
    dates = df["date"].values
    S_arr = df["spy_close"].values
    iv_arr = df["iv_vix"].values
    rv_arr = df["rv_21d"].values
    r_arr = df["rf_rate"].values
    vrp_arr = df["vrp"].values

    equity_hist = np.zeros(n_rows)
    daily_pnl_hist = np.zeros(n_rows)
    delta_pnl_hist = np.zeros(n_rows)
    gamma_pnl_hist = np.zeros(n_rows)
    vega_pnl_hist = np.zeros(n_rows)
    theta_pnl_hist = np.zeros(n_rows)
    actual_opt_hedge_hist = np.zeros(n_rows)
    cost_hist = np.zeros(n_rows)
    resid_delta_hist = np.zeros(n_rows)

    cash = INITIAL_CAPITAL
    equity = INITIAL_CAPITAL
    peak_equity = INITIAL_CAPITAL
    equity_hist[0] = equity

    # สถานะปัจจุบัน
    in_pos = False
    n_contracts = 0
    K = 0.0
    days_left = 0
    days_in_cycle = 0
    hedge_shares = 0.0
    prev_opt_val = 0.0
    prev_opt_delta_sh = 0.0
    prev_opt_gamma_sh = 0.0
    prev_opt_vega_sh = 0.0
    prev_opt_theta_sh = 0.0

    killed = False
    kill_date = None
    limit_breaches = 0
    total_trades = 0
    total_hedges = 0
    sample_cycle_rows = []
    recording_sample = False

    opt_spread_rate = BASE_OPT_SPREAD_RATE * cost_mult
    opt_comm = BASE_OPT_COMM_PER_LEG * cost_mult
    hedge_cost_rate = BASE_HEDGE_COST_RATE * cost_mult

    for i in range(1, n_rows):
        S = float(S_arr[i])
        S_prev = float(S_arr[i - 1])
        iv = float(iv_arr[i])
        iv_prev = float(iv_arr[i - 1])
        r = float(r_arr[i])
        r_prev = float(r_arr[i - 1])

        day_cost = 0.0
        opt_pnl = 0.0
        hedge_pnl = 0.0
        d_pnl = g_pnl = v_pnl = th_pnl = 0.0

        # ดอกเบี้ยจากเงินสดคงเหลือ (ใช้ดอกเบี้ยวันก่อนหน้า r_prev)
        interest_pnl = cash * (r_prev / 252.0)
        cash += interest_pnl

        if in_pos:
            days_left -= 1
            days_in_cycle += 1
            T_now = max(days_left / 252.0, 0.0)

            # คำนวณมูลค่าออปชัน ณ วันนี้ด้วย Method ที่เขียนเอง
            c_now = bsm_price_scratch(S, K, T_now, r, iv, "call")
            p_now = bsm_price_scratch(S, K, T_now, r, iv, "put")
            opt_val_now = -n_contracts * CONTRACT_MULTIPLIER * (c_now + p_now)

            # P&L จริงของฝั่งออปชัน + หุ้น Hedge
            opt_pnl = opt_val_now - prev_opt_val
            hedge_pnl = hedge_shares * (S - S_prev)

            # แยก P&L ตาม Greeks จากค่า Greeks ของวันก่อนหน้า (t-1)
            dS = S - S_prev
            d_iv = iv - iv_prev
            dt = 1.0 / 252.0
            net_delta_prev = prev_opt_delta_sh + hedge_shares
            d_pnl = net_delta_prev * dS
            g_pnl = 0.5 * prev_opt_gamma_sh * (dS ** 2)
            v_pnl = prev_opt_vega_sh * d_iv
            th_pnl = prev_opt_theta_sh * dt

            if days_left <= 0:
                # ครบกำหนดสัญญา (Expiry) -> ชำระราคาและปิดหุ้น Hedge ทั้งหมด
                cash += opt_val_now  # opt_val_now <= 0 (จ่าย Intrinsic value)
                close_hedge_cost = abs(hedge_shares) * S * hedge_cost_rate
                cash += hedge_shares * (S - S_prev)  # mark-to-market cash settle
                # ปรับเงินสดคืนจากการปิดหุ้น (ใช้ระบบ P&L settlement บน Margin/Cash equity)
                cash -= close_hedge_cost
                day_cost += close_hedge_cost

                if recording_sample:
                    sample_cycle_rows.append({
                        "day": days_in_cycle,
                        "date": str(dates[i]),
                        "spy": round(S, 2),
                        "iv_pct": round(iv * 100, 2),
                        "days_left": 0,
                        "opt_delta_pre": round(prev_opt_delta_sh, 2),
                        "hedge_shares_trade": round(-hedge_shares, 2),
                        "hedge_price": round(S, 2),
                        "hedge_cost": round(close_hedge_cost, 2),
                        "residual_delta": 0.0,
                        "note": "Expiry & Close",
                    })
                    recording_sample = False

                in_pos = False
                n_contracts = 0
                hedge_shares = 0.0
                prev_opt_val = 0.0
                prev_opt_delta_sh = prev_opt_gamma_sh = prev_opt_vega_sh = prev_opt_theta_sh = 0.0
            else:
                # ยังไม่ครบอายุ -> อัปเดต Greeks วันนี้และทำ Delta Hedge ตามความถี่ที่กำหนด
                cash += hedge_pnl
                gc = bsm_greeks_scratch(S, K, T_now, r, iv, "call")
                gp = bsm_greeks_scratch(S, K, T_now, r, iv, "put")
                opt_delta_now = -n_contracts * CONTRACT_MULTIPLIER * (gc["delta"] + gp["delta"])
                opt_gamma_now = -n_contracts * CONTRACT_MULTIPLIER * (gc["gamma"] + gp["gamma"])
                opt_vega_now = -n_contracts * CONTRACT_MULTIPLIER * (gc["vega"] + gp["vega"])
                opt_theta_now = -n_contracts * CONTRACT_MULTIPLIER * (gc["theta_annual"] + gp["theta_annual"])

                shares_traded = 0.0
                h_cost = 0.0
                if hedge_freq is not None and (days_in_cycle % hedge_freq == 0):
                    target_shares = round(-opt_delta_now)
                    shares_traded = target_shares - hedge_shares
                    if abs(shares_traded) > 0:
                        h_cost = abs(shares_traded) * S * hedge_cost_rate
                        cash -= h_cost
                        day_cost += h_cost
                        hedge_shares = target_shares
                        total_hedges += 1

                resid_delta = opt_delta_now + hedge_shares
                resid_delta_hist[i] = resid_delta

                if recording_sample:
                    sample_cycle_rows.append({
                        "day": days_in_cycle,
                        "date": str(dates[i]),
                        "spy": round(S, 2),
                        "iv_pct": round(iv * 100, 2),
                        "days_left": days_left,
                        "opt_delta_pre": round(opt_delta_now, 2),
                        "hedge_shares_trade": round(shares_traded, 2),
                        "hedge_price": round(S, 2),
                        "hedge_cost": round(h_cost, 2),
                        "residual_delta": round(resid_delta, 2),
                        "note": "Rebalance" if abs(shares_traded) > 0 else "Hold",
                    })

                prev_opt_val = opt_val_now
                prev_opt_delta_sh = opt_delta_now
                prev_opt_gamma_sh = opt_gamma_now
                prev_opt_vega_sh = opt_vega_now
                prev_opt_theta_sh = opt_theta_now

        # คำนวณ Equity ณ สิ้นวัน i ก่อนเปิดไม้ใหม่
        equity = cash + prev_opt_val
        day_total_pnl = equity - equity_hist[i - 1]
        day_ret = day_total_pnl / equity_hist[i - 1] if equity_hist[i - 1] > 0 else 0.0

        # ตรวจ Daily Loss Limit และ Kill Rule
        if daily_loss_limit is not None and day_ret < daily_loss_limit:
            limit_breaches += 1

        peak_equity = max(peak_equity, equity)
        curr_dd = equity / peak_equity - 1.0
        if kill_dd_limit is not None and (not killed) and curr_dd < kill_dd_limit:
            killed = True
            kill_date = str(dates[i])
            if in_pos:
                # ปิดสถานะฉุกเฉินเมื่อ Kill Rule ทำงาน
                close_opt_cost = abs(prev_opt_val) * opt_spread_rate + (2.0 * n_contracts * opt_comm)
                close_h_cost = abs(hedge_shares) * S * hedge_cost_rate
                cash += prev_opt_val - close_opt_cost - close_h_cost
                day_cost += close_opt_cost + close_h_cost
                in_pos = False
                n_contracts = 0
                hedge_shares = 0.0
                prev_opt_val = 0.0
                prev_opt_delta_sh = prev_opt_gamma_sh = prev_opt_vega_sh = prev_opt_theta_sh = 0.0
                equity = cash

        # ตัดสินใจเปิดสถานะใหม่ (ถ้าไม่มีสถานะ และยังไม่โดน Kill)
        if (not in_pos) and (not killed) and (i + CYCLE_DAYS < n_rows):
            sig_idx = min(max(i - 1 + lookahead_shift, 0), n_rows - 1)
            vrp_sig = float(vrp_arr[sig_idx])
            should_enter = (not use_vrp_filter) or (vrp_sig > VRP_THRESHOLD)

            if should_enter and equity > 10_000.0:
                K = S
                T0 = CYCLE_DAYS / 252.0
                n_contracts = max(1, int(round((equity * TARGET_NOTIONAL_FRAC) / (S * CONTRACT_MULTIPLIER))))
                c0 = bsm_price_scratch(S, K, T0, r, iv, "call")
                p0 = bsm_price_scratch(S, K, T0, r, iv, "put")
                premium_received = n_contracts * CONTRACT_MULTIPLIER * (c0 + p0)
                entry_opt_cost = premium_received * opt_spread_rate + (2.0 * n_contracts * opt_comm)

                gc0 = bsm_greeks_scratch(S, K, T0, r, iv, "call")
                gp0 = bsm_greeks_scratch(S, K, T0, r, iv, "put")
                opt_delta0 = -n_contracts * CONTRACT_MULTIPLIER * (gc0["delta"] + gp0["delta"])
                opt_gamma0 = -n_contracts * CONTRACT_MULTIPLIER * (gc0["gamma"] + gp0["gamma"])
                opt_vega0 = -n_contracts * CONTRACT_MULTIPLIER * (gc0["vega"] + gp0["vega"])
                opt_theta0 = -n_contracts * CONTRACT_MULTIPLIER * (gc0["theta_annual"] + gp0["theta_annual"])

                init_hedge_shares = round(-opt_delta0) if hedge_freq is not None else 0.0
                init_hedge_cost = abs(init_hedge_shares) * S * hedge_cost_rate

                cash += premium_received - entry_opt_cost - init_hedge_cost
                day_cost += entry_opt_cost + init_hedge_cost
                prev_opt_val = -premium_received
                hedge_shares = init_hedge_shares
                prev_opt_delta_sh = opt_delta0
                prev_opt_gamma_sh = opt_gamma0
                prev_opt_vega_sh = opt_vega0
                prev_opt_theta_sh = opt_theta0
                days_left = CYCLE_DAYS
                days_in_cycle = 0
                in_pos = True
                total_trades += 1
                equity = cash + prev_opt_val

                # บันทึกตัวอย่างการ Hedge 1 รอบจริงใน Test (เลือกช่วงที่เห็นการปรับชัด)
                if capture_sample_cycle and len(sample_cycle_rows) == 0 and str(dates[i]) >= "2024-07-01":
                    recording_sample = True
                    sample_cycle_rows.append({
                        "day": 0,
                        "date": str(dates[i]),
                        "spy": round(S, 2),
                        "iv_pct": round(iv * 100, 2),
                        "days_left": CYCLE_DAYS,
                        "opt_delta_pre": round(opt_delta0, 2),
                        "hedge_shares_trade": round(init_hedge_shares, 2),
                        "hedge_price": round(S, 2),
                        "hedge_cost": round(init_hedge_cost, 2),
                        "residual_delta": round(opt_delta0 + init_hedge_shares, 2),
                        "note": f"Entry Short {n_contracts}x ATM Straddle (K={K:.2f})",
                    })

        equity_hist[i] = equity
        daily_pnl_hist[i] = equity - equity_hist[i - 1]
        delta_pnl_hist[i] = d_pnl
        gamma_pnl_hist[i] = g_pnl
        vega_pnl_hist[i] = v_pnl
        theta_pnl_hist[i] = th_pnl
        actual_opt_hedge_hist[i] = opt_pnl + hedge_pnl
        cost_hist[i] = day_cost

    idx = pd.to_datetime(df["date"])
    eq_s = pd.Series(equity_hist, index=idx)
    rf_s = pd.Series(df["rf_rate"].values, index=idx)
    metrics = compute_metrics(eq_s, rf_s)

    # สรุป Greek P&L Attribution
    sum_actual = float(np.sum(actual_opt_hedge_hist))
    sum_delta = float(np.sum(delta_pnl_hist))
    sum_gamma = float(np.sum(gamma_pnl_hist))
    sum_vega = float(np.sum(vega_pnl_hist))
    sum_theta = float(np.sum(theta_pnl_hist))
    sum_explained = sum_delta + sum_gamma + sum_vega + sum_theta
    daily_unexplained = actual_opt_hedge_hist - (delta_pnl_hist + gamma_pnl_hist + vega_pnl_hist + theta_pnl_hist)
    abs_actual_sum = float(np.sum(np.abs(actual_opt_hedge_hist)))
    unexplained_abs_pct = float(np.sum(np.abs(daily_unexplained)) / abs_actual_sum * 100.0) if abs_actual_sum > 1e-9 else 0.0
    unexplained_net_pct = float(abs(sum_actual - sum_explained) / abs(sum_actual) * 100.0) if abs(sum_actual) > 1e-9 else 0.0

    # Residual Delta statistics (active days)
    active_mask = np.abs(actual_opt_hedge_hist) > 0
    mean_abs_resid_delta = float(np.mean(np.abs(resid_delta_hist[active_mask]))) if np.any(active_mask) else 0.0
    max_abs_resid_delta = float(np.max(np.abs(resid_delta_hist[active_mask]))) if np.any(active_mask) else 0.0

    return {
        "metrics": metrics,
        "equity": eq_s,
        "total_trades": total_trades,
        "total_hedges": total_hedges,
        "total_costs": float(np.sum(cost_hist)),
        "limit_breaches": limit_breaches,
        "kill_triggered": killed,
        "kill_date": kill_date,
        "mean_abs_resid_delta": mean_abs_resid_delta,
        "max_abs_resid_delta": max_abs_resid_delta,
        "greek_attribution": {
            "actual_opt_hedge_pnl": sum_actual,
            "delta_pnl": sum_delta,
            "gamma_pnl": sum_gamma,
            "vega_pnl": sum_vega,
            "theta_pnl": sum_theta,
            "explained_sum": sum_explained,
            "unexplained_net": sum_actual - sum_explained,
            "unexplained_abs_pct_of_daily_abs": unexplained_abs_pct,
            "unexplained_net_pct_of_net": unexplained_net_pct,
        },
        "sample_cycle": sample_cycle_rows,
    }


def main():
    df = pd.read_csv(DATA_PATH)
    df_train = df[(df["date"] >= TRAIN_START) & (df["date"] <= TRAIN_END)].reset_index(drop=True)
    df_test = df[(df["date"] >= TEST_START) & (df["date"] <= TEST_END)].reset_index(drop=True)

    print(f"Train: {df_train['date'].iloc[0]} -> {df_train['date'].iloc[-1]} ({len(df_train)} days)")
    print(f"Test:  {df_test['date'].iloc[0]} -> {df_test['date'].iloc[-1]} ({len(df_test)} days)")

    # 1) ตรวจสอบ Method ที่เขียนเองเทียบกับ SciPy, Put-Call Parity, Binomial Tree, Monte Carlo
    verif = verify_against_libraries()
    print("Verification max err (BSM vs SciPy):", verif["max_abs_err_bsm_price_vs_scipy"])
    print("Verification max err (IV vs Brentq):", verif["max_abs_err_iv_solver_vs_brentq"])
    print("Verification max err (Put-Call Parity):", verif["max_abs_err_put_call_parity"])

    # 2) รัน 6 Configurations ในช่วง TRAIN (3 Hedge Freq x 2 Entry Filter)
    configs = [
        ("C1_Daily_Always", 1, False),
        ("C2_Daily_VRP", 1, True),
        ("C3_Every3D_Always", 3, False),
        ("C4_Every3D_VRP", 3, True),
        ("C5_Weekly_Always", 5, False),
        ("C6_Weekly_VRP", 5, True),
    ]

    train_results = {}
    train_daily_srs = []
    for name, h_freq, use_vrp in configs:
        res = run_straddle_backtest(df_train, hedge_freq=h_freq, use_vrp_filter=use_vrp, cost_mult=1.0)
        train_results[name] = {
            "hedge_freq": h_freq,
            "use_vrp_filter": use_vrp,
            "metrics": res["metrics"],
            "total_trades": res["total_trades"],
            "total_hedges": res["total_hedges"],
            "total_costs": res["total_costs"],
            "mean_abs_resid_delta": res["mean_abs_resid_delta"],
        }
        train_daily_srs.append(res["metrics"]["daily_sr"])
        print(f"  [TRAIN] {name:18s} | Sharpe={res['metrics']['sharpe']:+.3f} | CAGR={res['metrics']['cagr']*100:+.2f}% | MDD={res['metrics']['max_dd']*100:.2f}%")

    # Baselines ในช่วง TRAIN
    spy_train_eq = pd.Series(INITIAL_CAPITAL * (df_train["spy_adj_close"].values / df_train["spy_adj_close"].values[0]), index=pd.to_datetime(df_train["date"]))
    rf_train_s = pd.Series(df_train["rf_rate"].values, index=pd.to_datetime(df_train["date"]))
    base_spy_train = compute_metrics(spy_train_eq, rf_train_s)
    base_unhedged_train = run_straddle_backtest(df_train, hedge_freq=None, use_vrp_filter=False, cost_mult=1.0)
    print(f"  [TRAIN] Baseline_SPY       | Sharpe={base_spy_train['sharpe']:+.3f} | CAGR={base_spy_train['cagr']*100:+.2f}% | MDD={base_spy_train['max_dd']*100:.2f}%")
    print(f"  [TRAIN] Baseline_Unhedged  | Sharpe={base_unhedged_train['metrics']['sharpe']:+.3f} | CAGR={base_unhedged_train['metrics']['cagr']*100:+.2f}% | MDD={base_unhedged_train['metrics']['max_dd']*100:.2f}%")

    # เลือก Configuration ที่ดีที่สุดจากช่วง TRAIN (ตัดสินใจด้วย Sharpe Ratio หลังหักต้นทุนใน Train เท่านั้น)
    best_name = max(train_results.keys(), key=lambda k: train_results[k]["metrics"]["sharpe"])
    best_cfg = train_results[best_name]
    print(f"\n>>> Selected from TRAIN: {best_name} (Sharpe={best_cfg['metrics']['sharpe']:+.3f})")

    # ตั้ง Risk Limit และ Kill Rule จากช่วง TRAIN ก่อนแตะช่วง TEST
    daily_loss_limit = best_cfg["metrics"]["es_95"]  # 95% Daily Expected Shortfall ใน Train
    kill_dd_limit = min(best_cfg["metrics"]["max_dd"], -0.10)  # ถ้า Drawdown ทะลุ Train MDD (หรืออย่างน้อย -10%) ให้หยุด
    # กรณี Train MDD ลึกกว่า -10% ใช้ 1.0 x Train MDD แต่ไม่เกิน -15% เพื่อคุมความเสี่ยงฝั่งขายออปชัน
    kill_dd_limit = max(best_cfg["metrics"]["max_dd"], -0.15)
    print(f">>> Pre-registered Risk Limits: Daily Loss Limit = {daily_loss_limit*100:.2f}%, Kill Rule DD = {kill_dd_limit*100:.2f}%")

    # 3) รันช่วง TEST (OOS) ครั้งเดียวสำหรับ Configuration ที่เลือก (ทั้งแบบเดินต่อจนจบ และแบบหยุดตาม Kill Rule)
    test_continue = run_straddle_backtest(
        df_test,
        hedge_freq=best_cfg["hedge_freq"],
        use_vrp_filter=best_cfg["use_vrp_filter"],
        cost_mult=1.0,
        kill_dd_limit=None,
        daily_loss_limit=daily_loss_limit,
        capture_sample_cycle=True,
    )
    test_kill = run_straddle_backtest(
        df_test,
        hedge_freq=best_cfg["hedge_freq"],
        use_vrp_filter=best_cfg["use_vrp_filter"],
        cost_mult=1.0,
        kill_dd_limit=kill_dd_limit,
        daily_loss_limit=daily_loss_limit,
        capture_sample_cycle=False,
    )

    # Baselines ในช่วง TEST
    spy_test_eq = pd.Series(INITIAL_CAPITAL * (df_test["spy_adj_close"].values / df_test["spy_adj_close"].values[0]), index=pd.to_datetime(df_test["date"]))
    rf_test_s = pd.Series(df_test["rf_rate"].values, index=pd.to_datetime(df_test["date"]))
    base_spy_test = compute_metrics(spy_test_eq, rf_test_s)
    base_unhedged_test = run_straddle_backtest(df_test, hedge_freq=None, use_vrp_filter=False, cost_mult=1.0)

    print(f"\n[TEST] Selected ({best_name}) Continue | Sharpe={test_continue['metrics']['sharpe']:+.3f} | CAGR={test_continue['metrics']['cagr']*100:+.2f}% | MDD={test_continue['metrics']['max_dd']*100:.2f}%")
    print(f"[TEST] Selected ({best_name}) KillRule | Sharpe={test_kill['metrics']['sharpe']:+.3f} | Kill={test_kill['kill_triggered']} ({test_kill['kill_date']}) | Breaches={test_continue['limit_breaches']}")
    print(f"[TEST] Baseline_SPY                    | Sharpe={base_spy_test['sharpe']:+.3f} | CAGR={base_spy_test['cagr']*100:+.2f}% | MDD={base_spy_test['max_dd']*100:.2f}%")
    print(f"[TEST] Baseline_Unhedged               | Sharpe={base_unhedged_test['metrics']['sharpe']:+.3f} | CAGR={base_unhedged_test['metrics']['cagr']*100:+.2f}% | MDD={base_unhedged_test['metrics']['max_dd']*100:.2f}%")

    # 4) ตรวจ Look-Ahead Bias (จงใจเลื่อนสัญญาณไปข้างหน้า 1 งวด คือจาก t-1 ไป t+1)
    test_lookahead = run_straddle_backtest(
        df_test,
        hedge_freq=best_cfg["hedge_freq"],
        use_vrp_filter=best_cfg["use_vrp_filter"],
        cost_mult=1.0,
        lookahead_shift=2,  # เดิมใช้ i-1 -> เลื่อนเป็น i+1 (เห็นอนาคต 1 วันทำการ)
    )
    train_lookahead = run_straddle_backtest(
        df_train,
        hedge_freq=best_cfg["hedge_freq"],
        use_vrp_filter=best_cfg["use_vrp_filter"],
        cost_mult=1.0,
        lookahead_shift=2,
    )

    # 5) Deflated Sharpe Ratio (DSR) โดยนับทุก Configuration ที่ลอง (N=6)
    dsr_train = compute_dsr(
        best_cfg["metrics"]["daily_sr"],
        train_daily_srs,
        best_cfg["metrics"]["n_days"],
        best_cfg["metrics"]["skew"],
        best_cfg["metrics"]["kurt"],
    )
    # สำหรับ Test DSR ใช้ variance ของ trials จาก Train (ตามหลัก OOS ไม่แอบรันทุก config ใน Test)
    dsr_test = compute_dsr(
        test_continue["metrics"]["daily_sr"],
        train_daily_srs,
        test_continue["metrics"]["n_days"],
        test_continue["metrics"]["skew"],
        test_continue["metrics"]["kurt"],
    )

    # 6) ทดสอบต้นทุน 2 เท่า และหาต้นทุนจุดคุ้มทุน (Breakeven Cost Multiplier เทียบ Best Baseline ใน Test)
    test_cost_0x = run_straddle_backtest(df_test, hedge_freq=best_cfg["hedge_freq"], use_vrp_filter=best_cfg["use_vrp_filter"], cost_mult=0.0)
    test_cost_2x = run_straddle_backtest(df_test, hedge_freq=best_cfg["hedge_freq"], use_vrp_filter=best_cfg["use_vrp_filter"], cost_mult=2.0)
    best_baseline_test_sr = max(base_spy_test["sharpe"], base_unhedged_test["metrics"]["sharpe"])
    best_baseline_name = "SPY Buy-and-Hold" if base_spy_test["sharpe"] >= base_unhedged_test["metrics"]["sharpe"] else "Unhedged Short Straddle"

    breakeven_mult = None
    if test_cost_0x["metrics"]["sharpe"] < best_baseline_test_sr:
        breakeven_note = f"แพ้ {best_baseline_name} (Sharpe {best_baseline_test_sr:.3f}) ตั้งแต่ต้นทุน 0x (ได้ Sharpe {test_cost_0x['metrics']['sharpe']:.3f})"
    else:
        lo, hi = 0.0, 20.0
        for _ in range(25):
            mid = 0.5 * (lo + hi)
            sr_mid = run_straddle_backtest(df_test, hedge_freq=best_cfg["hedge_freq"], use_vrp_filter=best_cfg["use_vrp_filter"], cost_mult=mid)["metrics"]["sharpe"]
            if sr_mid > best_baseline_test_sr:
                lo = mid
            else:
                hi = mid
        breakeven_mult = 0.5 * (lo + hi)
        breakeven_note = f"ต้นทุนจุดคุ้มทุนอยู่ที่ {breakeven_mult:.2f}x ของต้นทุนฐาน (Option spread {BASE_OPT_SPREAD_RATE*breakeven_mult*100:.2f}%, Hedge {BASE_HEDGE_COST_RATE*breakeven_mult*10000:.1f} bps)"

    # 7) ผลช่วงวิกฤต (Crisis Sub-periods)
    crisis_summary = {}
    for cname, (c_start, c_end) in CRISIS_PERIODS.items():
        if cname.endswith("Train"):
            sub_df = df_train[(df_train["date"] >= c_start) & (df_train["date"] <= c_end)]
            eq_strat = run_straddle_backtest(df_train, hedge_freq=best_cfg["hedge_freq"], use_vrp_filter=best_cfg["use_vrp_filter"], cost_mult=1.0)["equity"].loc[c_start:c_end]
            eq_spy = spy_train_eq.loc[c_start:c_end]
            eq_unh = base_unhedged_train["equity"].loc[c_start:c_end]
        else:
            eq_strat = test_continue["equity"].loc[c_start:c_end]
            eq_spy = spy_test_eq.loc[c_start:c_end]
            eq_unh = base_unhedged_test["equity"].loc[c_start:c_end]
        crisis_summary[cname] = {
            "start": c_start,
            "end": c_end,
            "strategy_ret": float(eq_strat.iloc[-1] / eq_strat.iloc[0] - 1.0),
            "strategy_mdd": float((eq_strat / eq_strat.cummax() - 1.0).min()),
            "spy_ret": float(eq_spy.iloc[-1] / eq_spy.iloc[0] - 1.0),
            "spy_mdd": float((eq_spy / eq_spy.cummax() - 1.0).min()),
            "unhedged_ret": float(eq_unh.iloc[-1] / eq_unh.iloc[0] - 1.0),
            "unhedged_mdd": float((eq_unh / eq_unh.cummax() - 1.0).min()),
        }

    # บันทึก Equity Curves สำหรับพล็อตกราฟ
    eq_df = pd.DataFrame({
        "date": test_continue["equity"].index.strftime("%Y-%m-%d"),
        "selected_continue": test_continue["equity"].values,
        "selected_kill": test_kill["equity"].values,
        "baseline_spy": spy_test_eq.values,
        "baseline_unhedged": base_unhedged_test["equity"].values,
    })
    eq_df.to_csv(os.path.join(OUT_DIR, "test_equity_curves.csv"), index=False)

    # บันทึกผลลัพธ์ JSON ครบทุกตัวเลข
    summary = {
        "dates": {"train": [TRAIN_START, TRAIN_END], "test": [TEST_START, TEST_END]},
        "verification": verif,
        "train_configs": train_results,
        "train_baselines": {"SPY": base_spy_train, "Unhedged_Short_Straddle": base_unhedged_train["metrics"]},
        "selected_config": best_name,
        "risk_rules": {"daily_loss_limit": daily_loss_limit, "kill_dd_limit": kill_dd_limit},
        "test_selected_continue": {
            "metrics": test_continue["metrics"],
            "total_trades": test_continue["total_trades"],
            "total_hedges": test_continue["total_hedges"],
            "total_costs": test_continue["total_costs"],
            "limit_breaches": test_continue["limit_breaches"],
            "mean_abs_resid_delta": test_continue["mean_abs_resid_delta"],
            "max_abs_resid_delta": test_continue["max_abs_resid_delta"],
            "greek_attribution": test_continue["greek_attribution"],
            "sample_cycle": test_continue["sample_cycle"],
        },
        "test_selected_kill": {
            "metrics": test_kill["metrics"],
            "kill_triggered": test_kill["kill_triggered"],
            "kill_date": test_kill["kill_date"],
            "limit_breaches": test_kill["limit_breaches"],
        },
        "test_baselines": {"SPY": base_spy_test, "Unhedged_Short_Straddle": base_unhedged_test["metrics"]},
        "lookahead_test": {
            "train_normal_sharpe": best_cfg["metrics"]["sharpe"],
            "train_lookahead_sharpe": train_lookahead["metrics"]["sharpe"],
            "test_normal_sharpe": test_continue["metrics"]["sharpe"],
            "test_lookahead_sharpe": test_lookahead["metrics"]["sharpe"],
        },
        "dsr": {"train": dsr_train, "test": dsr_test},
        "cost_stress": {
            "cost_0x_sharpe": test_cost_0x["metrics"]["sharpe"],
            "cost_1x_sharpe": test_continue["metrics"]["sharpe"],
            "cost_2x_sharpe": test_cost_2x["metrics"]["sharpe"],
            "cost_2x_cagr": test_cost_2x["metrics"]["cagr"],
            "best_baseline_name": best_baseline_name,
            "best_baseline_sharpe": best_baseline_test_sr,
            "breakeven_mult": breakeven_mult,
            "breakeven_note": breakeven_note,
        },
        "crisis_periods": crisis_summary,
    }
    with open(os.path.join(OUT_DIR, "results_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print("\nSaved complete results to outputs/results_summary.json")


if __name__ == "__main__":
    main()
