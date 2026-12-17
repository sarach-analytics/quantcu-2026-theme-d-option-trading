"""
run_iterations_v2.py
ขยายการทดลองเป็น 16 Iterations ในช่วง Train (2015-2021) เพื่อพิสูจน์อย่างเป็นระบบว่าทำไมกลยุทธ์ที่เลือกถึงดีที่สุด:
  - Structure (2):  ATM Straddle vs ATM Iron Butterfly (Short ATM Straddle + Long ±10% OTM Wings)
  - Hedge Rule (4): Daily (1D), Every 3D, Weekly (5D), Delta-Band (|Net Δ| > 15 shares)
  - Entry Rule (2): Always vs VRP_Regime (VRP_{t-1} > 2% และ VIX_{t-1} <= 30%)
คำนวณ Deflated Sharpe Ratio (DSR) ใหม่โดยนับครบทั้ง N = 16 Configurations
รันช่วง Test (2022-2026) ครั้งเดียวสำหรับผู้ชนะจาก Train + เทียบ 2 Baselines + Stress Tests ครบทุกข้อ
"""
import json
import math
import os
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from backtest_engine import (
    BASE_HEDGE_COST_RATE,
    BASE_OPT_COMM_PER_LEG,
    BASE_OPT_SPREAD_RATE,
    CONTRACT_MULTIPLIER,
    CRISIS_PERIODS,
    CYCLE_DAYS,
    DATA_PATH,
    INITIAL_CAPITAL,
    OUT_DIR,
    TARGET_NOTIONAL_FRAC,
    TEST_END,
    TEST_START,
    TRAIN_END,
    TRAIN_START,
    compute_dsr,
    compute_metrics,
)
from options_math import bsm_greeks_scratch, bsm_price_scratch, verify_against_libraries


def run_vol_strategy(
    df: pd.DataFrame,
    structure: str,          # "straddle" | "iron_butterfly"
    hedge_mode: str,         # "1D" | "3D" | "5D" | "band15" | "none"
    entry_mode: str,         # "always" | "vrp_regime"
    cost_mult: float = 1.0,
    lookahead_shift: int = 0,
    kill_dd_limit: Optional[float] = None,
    daily_loss_limit: Optional[float] = None,
    capture_sample_cycle: bool = False,
) -> Dict[str, object]:
    n_rows = len(df)
    dates = df["date"].values
    S_arr = df["spy_close"].values
    iv_arr = df["iv_vix"].values
    r_arr = df["rf_rate"].values
    vrp_arr = df["vrp"].values

    equity_hist = np.zeros(n_rows)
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

    in_pos = False
    n_contracts = 0
    K = 0.0
    K_put_wing = 0.0
    K_call_wing = 0.0
    days_left = 0
    days_in_cycle = 0
    hedge_shares = 0.0
    prev_opt_val = 0.0
    prev_opt_delta_sh = prev_opt_gamma_sh = prev_opt_vega_sh = prev_opt_theta_sh = 0.0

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

    def price_and_greeks_bundle(S, K_atm, K_pw, K_cw, T, r, iv, n_c):
        """คำนวณมูลค่าและ Greeks รวมของโครงสร้าง (Signed: Short Straddle +/- Long OTM Wings)"""
        c_atm = bsm_price_scratch(S, K_atm, T, r, iv, "call")
        p_atm = bsm_price_scratch(S, K_atm, T, r, iv, "put")
        gc_a = bsm_greeks_scratch(S, K_atm, T, r, iv, "call")
        gp_a = bsm_greeks_scratch(S, K_atm, T, r, iv, "put")

        val = -(c_atm + p_atm)
        dlt = -(gc_a["delta"] + gp_a["delta"])
        gam = -(gc_a["gamma"] + gp_a["gamma"])
        veg = -(gc_a["vega"] + gp_a["vega"])
        tht = -(gc_a["theta_annual"] + gp_a["theta_annual"])
        gross_prem = c_atm + p_atm
        legs = 2

        if structure == "iron_butterfly":
            # เพิ่ม Long Wing ±10% OTM (ปรับ skew เล็กน้อย: Put wing IV สูงกว่า ATM 15%, Call wing ต่ำกว่า 5%)
            iv_pw = iv * 1.15
            iv_cw = iv * 0.95
            c_w = bsm_price_scratch(S, K_cw, T, r, iv_cw, "call")
            p_w = bsm_price_scratch(S, K_pw, T, r, iv_pw, "put")
            gc_w = bsm_greeks_scratch(S, K_cw, T, r, iv_cw, "call")
            gp_w = bsm_greeks_scratch(S, K_pw, T, r, iv_pw, "put")
            val += (c_w + p_w)
            dlt += (gc_w["delta"] + gp_w["delta"])
            gam += (gc_w["gamma"] + gp_w["gamma"])
            veg += (gc_w["vega"] + gp_w["vega"])
            tht += (gc_w["theta_annual"] + gp_w["theta_annual"])
            gross_prem += (c_w + p_w)
            legs = 4

        mult = n_c * CONTRACT_MULTIPLIER
        return val * mult, dlt * mult, gam * mult, veg * mult, tht * mult, gross_prem * mult, legs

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

        cash += cash * (r_prev / 252.0)

        if in_pos:
            days_left -= 1
            days_in_cycle += 1
            T_now = max(days_left / 252.0, 0.0)

            opt_val_now, opt_delta_now, opt_gamma_now, opt_vega_now, opt_theta_now, _, _ = price_and_greeks_bundle(
                S, K, K_put_wing, K_call_wing, T_now, r, iv, n_contracts
            )
            opt_pnl = opt_val_now - prev_opt_val
            hedge_pnl = hedge_shares * (S - S_prev)

            dS = S - S_prev
            d_iv = iv - iv_prev
            dt = 1.0 / 252.0
            d_pnl = (prev_opt_delta_sh + hedge_shares) * dS
            g_pnl = 0.5 * prev_opt_gamma_sh * (dS ** 2)
            v_pnl = prev_opt_vega_sh * d_iv
            th_pnl = prev_opt_theta_sh * dt

            if days_left <= 0:
                close_h_cost = abs(hedge_shares) * S * hedge_cost_rate
                cash += opt_val_now + hedge_pnl - close_h_cost
                day_cost += close_h_cost

                if recording_sample:
                    sample_cycle_rows.append({
                        "day": days_in_cycle, "date": str(dates[i]), "spy": round(S, 2),
                        "iv_pct": round(iv * 100, 2), "days_left": 0,
                        "opt_delta_pre": round(prev_opt_delta_sh, 2),
                        "hedge_shares_trade": round(-hedge_shares, 2),
                        "hedge_price": round(S, 2), "hedge_cost": round(close_h_cost, 2),
                        "residual_delta": 0.0, "note": "Expiry & Close",
                    })
                    recording_sample = False

                in_pos = False
                n_contracts = 0
                hedge_shares = 0.0
                prev_opt_val = prev_opt_delta_sh = prev_opt_gamma_sh = prev_opt_vega_sh = prev_opt_theta_sh = 0.0
            else:
                cash += hedge_pnl
                net_delta_pre = opt_delta_now + hedge_shares
                do_hedge = False
                if hedge_mode == "1D":
                    do_hedge = True
                elif hedge_mode == "3D" and (days_in_cycle % 3 == 0):
                    do_hedge = True
                elif hedge_mode == "5D" and (days_in_cycle % 5 == 0):
                    do_hedge = True
                elif hedge_mode == "band15" and abs(net_delta_pre) > 15.0:
                    do_hedge = True

                shares_traded = 0.0
                h_cost = 0.0
                if do_hedge:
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
                        "day": days_in_cycle, "date": str(dates[i]), "spy": round(S, 2),
                        "iv_pct": round(iv * 100, 2), "days_left": days_left,
                        "opt_delta_pre": round(opt_delta_now, 2),
                        "hedge_shares_trade": round(shares_traded, 2),
                        "hedge_price": round(S, 2), "hedge_cost": round(h_cost, 2),
                        "residual_delta": round(resid_delta, 2),
                        "note": "Rebalance" if abs(shares_traded) > 0 else "Hold",
                    })

                prev_opt_val = opt_val_now
                prev_opt_delta_sh = opt_delta_now
                prev_opt_gamma_sh = opt_gamma_now
                prev_opt_vega_sh = opt_vega_now
                prev_opt_theta_sh = opt_theta_now

        equity = cash + prev_opt_val
        day_ret = (equity - equity_hist[i - 1]) / equity_hist[i - 1] if equity_hist[i - 1] > 0 else 0.0
        if daily_loss_limit is not None and day_ret < daily_loss_limit:
            limit_breaches += 1

        peak_equity = max(peak_equity, equity)
        if kill_dd_limit is not None and (not killed) and (equity / peak_equity - 1.0) < kill_dd_limit:
            killed = True
            kill_date = str(dates[i])
            if in_pos:
                c_opt = abs(prev_opt_val) * opt_spread_rate + (2.0 * n_contracts * opt_comm)
                c_h = abs(hedge_shares) * S * hedge_cost_rate
                cash += prev_opt_val - c_opt - c_h
                day_cost += c_opt + c_h
                in_pos = False
                n_contracts = 0
                hedge_shares = 0.0
                prev_opt_val = prev_opt_delta_sh = prev_opt_gamma_sh = prev_opt_vega_sh = prev_opt_theta_sh = 0.0
                equity = cash

        if (not in_pos) and (not killed) and (i + CYCLE_DAYS < n_rows):
            sig_idx = min(max(i - 1 + lookahead_shift, 0), n_rows - 1)
            vrp_sig = float(vrp_arr[sig_idx])
            iv_sig = float(iv_arr[sig_idx])
            should_enter = (entry_mode == "always") or (vrp_sig > 0.02 and iv_sig <= 0.30)

            if should_enter and equity > 10_000.0:
                K = S
                K_put_wing = S * 0.90
                K_call_wing = S * 1.10
                T0 = CYCLE_DAYS / 252.0
                n_contracts = max(1, int(round((equity * TARGET_NOTIONAL_FRAC) / (S * CONTRACT_MULTIPLIER))))
                val0, d0, g0, v0, th0, gross_p0, n_legs = price_and_greeks_bundle(
                    S, K, K_put_wing, K_call_wing, T0, r, iv, n_contracts
                )
                net_prem_received = -val0
                entry_opt_cost = gross_p0 * opt_spread_rate + (n_legs * n_contracts * opt_comm)
                init_hedge_shares = round(-d0) if hedge_mode != "none" else 0.0
                init_h_cost = abs(init_hedge_shares) * S * hedge_cost_rate

                cash += net_prem_received - entry_opt_cost - init_h_cost
                day_cost += entry_opt_cost + init_h_cost
                prev_opt_val = val0
                hedge_shares = init_hedge_shares
                prev_opt_delta_sh, prev_opt_gamma_sh, prev_opt_vega_sh, prev_opt_theta_sh = d0, g0, v0, th0
                days_left = CYCLE_DAYS
                days_in_cycle = 0
                in_pos = True
                total_trades += 1
                equity = cash + prev_opt_val

                if capture_sample_cycle and len(sample_cycle_rows) == 0 and str(dates[i]) >= "2024-07-01":
                    recording_sample = True
                    sample_cycle_rows.append({
                        "day": 0, "date": str(dates[i]), "spy": round(S, 2),
                        "iv_pct": round(iv * 100, 2), "days_left": CYCLE_DAYS,
                        "opt_delta_pre": round(d0, 2), "hedge_shares_trade": round(init_hedge_shares, 2),
                        "hedge_price": round(S, 2), "hedge_cost": round(init_h_cost, 2),
                        "residual_delta": round(d0 + init_hedge_shares, 2),
                        "note": f"Entry Short {n_contracts}x {structure} (K={K:.2f})",
                    })

        equity_hist[i] = equity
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

    sum_actual = float(np.sum(actual_opt_hedge_hist))
    sum_delta = float(np.sum(delta_pnl_hist))
    sum_gamma = float(np.sum(gamma_pnl_hist))
    sum_vega = float(np.sum(vega_pnl_hist))
    sum_theta = float(np.sum(theta_pnl_hist))
    sum_explained = sum_delta + sum_gamma + sum_vega + sum_theta
    daily_unexp = actual_opt_hedge_hist - (delta_pnl_hist + gamma_pnl_hist + vega_pnl_hist + theta_pnl_hist)
    abs_act = float(np.sum(np.abs(actual_opt_hedge_hist)))
    unexp_abs_pct = float(np.sum(np.abs(daily_unexp)) / abs_act * 100.0) if abs_act > 1e-9 else 0.0
    unexp_net_pct = float(abs(sum_actual - sum_explained) / abs(sum_actual) * 100.0) if abs(sum_actual) > 1e-9 else 0.0
    active_mask = np.abs(actual_opt_hedge_hist) > 0

    return {
        "metrics": metrics,
        "equity": eq_s,
        "total_trades": total_trades,
        "total_hedges": total_hedges,
        "total_costs": float(np.sum(cost_hist)),
        "limit_breaches": limit_breaches,
        "kill_triggered": killed,
        "kill_date": kill_date,
        "mean_abs_resid_delta": float(np.mean(np.abs(resid_delta_hist[active_mask]))) if np.any(active_mask) else 0.0,
        "greek_attribution": {
            "actual_opt_hedge_pnl": sum_actual,
            "delta_pnl": sum_delta,
            "gamma_pnl": sum_gamma,
            "vega_pnl": sum_vega,
            "theta_pnl": sum_theta,
            "explained_sum": sum_explained,
            "unexplained_net": sum_actual - sum_explained,
            "unexplained_abs_pct_of_daily_abs": unexp_abs_pct,
            "unexplained_net_pct_of_net": unexp_net_pct,
        },
        "sample_cycle": sample_cycle_rows,
    }


def main():
    df = pd.read_csv(DATA_PATH)
    df_train = df[(df["date"] >= TRAIN_START) & (df["date"] <= TRAIN_END)].reset_index(drop=True)
    df_test = df[(df["date"] >= TEST_START) & (df["date"] <= TEST_END)].reset_index(drop=True)

    verif = verify_against_libraries()

    # 16 Iterations: 2 Structures x 4 Hedge Rules x 2 Entry Modes
    grid = []
    idx_num = 1
    for struct in ["straddle", "iron_butterfly"]:
        for h_mode in ["1D", "3D", "5D", "band15"]:
            for e_mode in ["always", "vrp_regime"]:
                name = f"I{idx_num:02d}_{'STR' if struct=='straddle' else 'IBF'}_{h_mode}_{'All' if e_mode=='always' else 'VRP'}"
                grid.append((name, struct, h_mode, e_mode))
                idx_num += 1

    train_results = {}
    train_daily_srs = []
    print("=== RUNNING 16 ITERATIONS ON TRAIN (2015-2021) ===")
    for name, struct, h_mode, e_mode in grid:
        res = run_vol_strategy(df_train, struct, h_mode, e_mode, cost_mult=1.0)
        m = res["metrics"]
        train_results[name] = {
            "structure": struct, "hedge_mode": h_mode, "entry_mode": e_mode,
            "metrics": m, "total_trades": res["total_trades"],
            "total_hedges": res["total_hedges"], "total_costs": res["total_costs"],
            "mean_abs_resid_delta": res["mean_abs_resid_delta"],
        }
        train_daily_srs.append(m["daily_sr"])
        print(f"  {name:22s} | SR={m['sharpe']:+.3f} | CAGR={m['cagr']*100:+.2f}% | Vol={m['ann_vol']*100:.2f}% | MDD={m['max_dd']*100:.2f}% | Hedges={res['total_hedges']:4d} | Cost=${res['total_costs']:6,.0f}")

    # Baselines
    spy_tr_eq = pd.Series(INITIAL_CAPITAL * (df_train["spy_adj_close"].values / df_train["spy_adj_close"].values[0]), index=pd.to_datetime(df_train["date"]))
    rf_tr_s = pd.Series(df_train["rf_rate"].values, index=pd.to_datetime(df_train["date"]))
    base_spy_tr = compute_metrics(spy_tr_eq, rf_tr_s)
    base_unh_tr = run_vol_strategy(df_train, "straddle", "none", "always", cost_mult=1.0)

    # เลือกผู้ชนะจาก Train (สูงสุดใน Sharpe Ratio หลังหักต้นทุน โดยคุม Train MDD > -10%)
    eligible = [k for k, v in train_results.items() if v["metrics"]["max_dd"] > -0.10]
    best_name = max(eligible, key=lambda k: train_results[k]["metrics"]["sharpe"])
    best = train_results[best_name]
    print(f"\n>>> WINNER FROM 16 ITERATIONS (TRAIN): {best_name} (SR={best['metrics']['sharpe']:+.3f}, MDD={best['metrics']['max_dd']*100:.2f}%)")

    daily_loss_limit = best["metrics"]["es_95"]
    kill_dd_limit = max(best["metrics"]["max_dd"], -0.15)

    # รันช่วง TEST (OOS) ครั้งเดียวสำหรับผู้ชนะ
    te_cont = run_vol_strategy(
        df_test, best["structure"], best["hedge_mode"], best["entry_mode"],
        cost_mult=1.0, kill_dd_limit=None, daily_loss_limit=daily_loss_limit, capture_sample_cycle=True
    )
    te_kill = run_vol_strategy(
        df_test, best["structure"], best["hedge_mode"], best["entry_mode"],
        cost_mult=1.0, kill_dd_limit=kill_dd_limit, daily_loss_limit=daily_loss_limit
    )

    spy_te_eq = pd.Series(INITIAL_CAPITAL * (df_test["spy_adj_close"].values / df_test["spy_adj_close"].values[0]), index=pd.to_datetime(df_test["date"]))
    rf_te_s = pd.Series(df_test["rf_rate"].values, index=pd.to_datetime(df_test["date"]))
    base_spy_te = compute_metrics(spy_te_eq, rf_te_s)
    base_unh_te = run_vol_strategy(df_test, "straddle", "none", "always", cost_mult=1.0)

    print(f"\n=== TEST (OOS 2022-2026) ===")
    print(f"  Winner ({best_name}) | SR={te_cont['metrics']['sharpe']:+.3f} | CAGR={te_cont['metrics']['cagr']*100:+.2f}% | Vol={te_cont['metrics']['ann_vol']*100:.2f}% | MDD={te_cont['metrics']['max_dd']*100:.2f}% | Hedges={te_cont['total_hedges']} | Cost=${te_cont['total_costs']:,.0f}")
    print(f"  Baseline SPY         | SR={base_spy_te['sharpe']:+.3f} | CAGR={base_spy_te['cagr']*100:+.2f}% | MDD={base_spy_te['max_dd']*100:.2f}%")
    print(f"  Baseline Unhedged    | SR={base_unh_te['metrics']['sharpe']:+.3f} | CAGR={base_unh_te['metrics']['cagr']*100:+.2f}% | MDD={base_unh_te['metrics']['max_dd']*100:.2f}%")

    # Look-ahead test (both winner AND a VRP-filtered sibling to demonstrate signal shift effect)
    te_la = run_vol_strategy(df_test, best["structure"], best["hedge_mode"], best["entry_mode"], cost_mult=1.0, lookahead_shift=2)
    te_vrp_norm = run_vol_strategy(df_test, best["structure"], best["hedge_mode"], "vrp_regime", cost_mult=1.0, lookahead_shift=0)
    te_vrp_la = run_vol_strategy(df_test, best["structure"], best["hedge_mode"], "vrp_regime", cost_mult=1.0, lookahead_shift=2)

    # DSR with N = 16 trials!
    dsr_tr = compute_dsr(best["metrics"]["daily_sr"], train_daily_srs, best["metrics"]["n_days"], best["metrics"]["skew"], best["metrics"]["kurt"])
    dsr_te = compute_dsr(te_cont["metrics"]["daily_sr"], train_daily_srs, te_cont["metrics"]["n_days"], te_cont["metrics"]["skew"], te_cont["metrics"]["kurt"])
    print(f"  DSR (N=16) | Train={dsr_tr['dsr']*100:.2f}% (z={dsr_tr['z_stat']:+.2f}) | Test={dsr_te['dsr']*100:.2f}% (z={dsr_te['z_stat']:+.2f})")

    # Cost stress & breakeven
    te_c0 = run_vol_strategy(df_test, best["structure"], best["hedge_mode"], best["entry_mode"], cost_mult=0.0)
    te_c2 = run_vol_strategy(df_test, best["structure"], best["hedge_mode"], best["entry_mode"], cost_mult=2.0)
    best_base_sr = max(base_spy_te["sharpe"], base_unh_te["metrics"]["sharpe"])
    best_base_name = "SPY Buy-and-Hold" if base_spy_te["sharpe"] >= base_unh_te["metrics"]["sharpe"] else "Unhedged Short Straddle"
    lo, hi = 0.0, 20.0
    for _ in range(25):
        mid = 0.5 * (lo + hi)
        sr_m = run_vol_strategy(df_test, best["structure"], best["hedge_mode"], best["entry_mode"], cost_mult=mid)["metrics"]["sharpe"]
        if sr_m > best_base_sr:
            lo = mid
        else:
            hi = mid
    be_mult = 0.5 * (lo + hi)
    print(f"  Cost Stress | 0x={te_c0['metrics']['sharpe']:+.3f} | 1x={te_cont['metrics']['sharpe']:+.3f} | 2x={te_c2['metrics']['sharpe']:+.3f} | Breakeven={be_mult:.2f}x")

    # Crisis sub-periods
    tr_win_full = run_vol_strategy(df_train, best["structure"], best["hedge_mode"], best["entry_mode"], cost_mult=1.0)
    crisis = {}
    for cname, (cs, ce) in CRISIS_PERIODS.items():
        if cname.endswith("Train"):
            e1, e2, e3 = tr_win_full["equity"].loc[cs:ce], spy_tr_eq.loc[cs:ce], base_unh_tr["equity"].loc[cs:ce]
        else:
            e1, e2, e3 = te_cont["equity"].loc[cs:ce], spy_te_eq.loc[cs:ce], base_unh_te["equity"].loc[cs:ce]
        crisis[cname] = {
            "start": cs, "end": ce,
            "strategy_ret": float(e1.iloc[-1]/e1.iloc[0] - 1), "strategy_mdd": float((e1/e1.cummax()-1).min()),
            "spy_ret": float(e2.iloc[-1]/e2.iloc[0] - 1), "spy_mdd": float((e2/e2.cummax()-1).min()),
            "unhedged_ret": float(e3.iloc[-1]/e3.iloc[0] - 1), "unhedged_mdd": float((e3/e3.cummax()-1).min()),
        }

    # Save v2 outputs
    pd.DataFrame({
        "date": te_cont["equity"].index.strftime("%Y-%m-%d"),
        "selected_continue": te_cont["equity"].values,
        "selected_kill": te_kill["equity"].values,
        "baseline_spy": spy_te_eq.values,
        "baseline_unhedged": base_unh_te["equity"].values,
    }).to_csv(os.path.join(OUT_DIR, "test_equity_curves_v2.csv"), index=False)

    out_v2 = {
        "dates": {"train": [TRAIN_START, TRAIN_END], "test": [TEST_START, TEST_END]},
        "verification": verif,
        "train_configs": train_results,
        "train_baselines": {"SPY": base_spy_tr, "Unhedged_Short_Straddle": base_unh_tr["metrics"]},
        "selected_config": best_name,
        "risk_rules": {"daily_loss_limit": daily_loss_limit, "kill_dd_limit": kill_dd_limit},
        "test_selected_continue": {
            "metrics": te_cont["metrics"], "total_trades": te_cont["total_trades"],
            "total_hedges": te_cont["total_hedges"], "total_costs": te_cont["total_costs"],
            "limit_breaches": te_cont["limit_breaches"], "mean_abs_resid_delta": te_cont["mean_abs_resid_delta"],
            "greek_attribution": te_cont["greek_attribution"], "sample_cycle": te_cont["sample_cycle"],
        },
        "test_selected_kill": {
            "metrics": te_kill["metrics"], "kill_triggered": te_kill["kill_triggered"],
            "kill_date": te_kill["kill_date"], "limit_breaches": te_kill["limit_breaches"],
        },
        "test_baselines": {"SPY": base_spy_te, "Unhedged_Short_Straddle": base_unh_te["metrics"]},
        "lookahead_test": {
            "winner_normal_sr": te_cont["metrics"]["sharpe"],
            "winner_lookahead_sr": te_la["metrics"]["sharpe"],
            "vrp_sibling_normal_sr": te_vrp_norm["metrics"]["sharpe"],
            "vrp_sibling_lookahead_sr": te_vrp_la["metrics"]["sharpe"],
        },
        "dsr": {"train": dsr_tr, "test": dsr_te},
        "cost_stress": {
            "cost_0x_sharpe": te_c0["metrics"]["sharpe"],
            "cost_1x_sharpe": te_cont["metrics"]["sharpe"],
            "cost_2x_sharpe": te_c2["metrics"]["sharpe"],
            "cost_2x_cagr": te_c2["metrics"]["cagr"],
            "best_baseline_name": best_base_name,
            "best_baseline_sharpe": best_base_sr,
            "breakeven_mult": be_mult,
        },
        "crisis_periods": crisis,
    }
    with open(os.path.join(OUT_DIR, "results_summary_v2.json"), "w", encoding="utf-8") as f:
        json.dump(out_v2, f, ensure_ascii=False, indent=2)
    print("\nSaved 16-iteration results to outputs/results_summary_v2.json")


if __name__ == "__main__":
    main()
