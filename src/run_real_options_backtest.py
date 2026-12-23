"""
run_real_options_backtest.py
เครื่องยนต์ Backtest ข้อ 3-7 บน "ราคาออปชันจริงจากตลาด" (SPY Real EOD Option Chains 2015-2025)
- ไม่ใช้ VIX สร้างราคาออปชันจำลอง: ทุกสัญญาอ้างอิงวันหมดอายุ (expiration) และ Strike จริงบนกระดาน
- ต้นทุน 2 ฝั่งจริง: ขาย Short ที่ Bid / ซื้อ Long ที่ Ask (Real Bid-Ask Spread) + ค่าคอมมิชชัน $0.65/ขา + หุ้น SPY 2 bps
- Greeks & PnL Attribution: คำนวณ IV ของแต่ละขาจากราคา Mid จริงด้วย implied_vol_scratch() แล้วคำนวณ Greeks ด้วย bsm_greeks_scratch()
- ไร้ Look-Ahead Bias 100%: ตัดสินใจเข้าสัญญาจาก VRP_mkt(t-1) และ IV_mkt(t-1) เท่านั้น
- รันครบ 16 Iterations บน Train (2015-2021) -> เลือกผู้ชนะ -> รัน OOS Test (2022-2025) + 2 Baselines + DSR + Look-Ahead + Cost Stress + Crisis + เทียบผล VIX-Proxy เดิม
"""
import json
import math
import os
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from backtest_engine import (
    BASE_HEDGE_COST_RATE,
    BASE_OPT_COMM_PER_LEG,
    CONTRACT_MULTIPLIER,
    CRISIS_PERIODS,
    INITIAL_CAPITAL,
    TARGET_NOTIONAL_FRAC,
    TRAIN_END,
    TRAIN_START,
    compute_dsr,
    compute_metrics,
)
from options_math import bsm_greeks_scratch, bsm_price_scratch, implied_vol_scratch, verify_against_libraries
from run_iterations_v2 import run_vol_strategy as run_vix_proxy_strategy

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUT_DIR = os.path.join(BASE_DIR, "outputs")
MKT_REAL_PATH = os.path.join(DATA_DIR, "market_data_real_options.csv")
PANEL_PATH = os.path.join(DATA_DIR, "spy_options_panel_2015_2025.parquet")

TEST_START_REAL = "2022-01-03"
TEST_END_REAL = "2025-12-12"


def safe_iv(mid: float, S: float, K: float, T: float, r: float, opt_type: str, fallback: float) -> float:
    if T <= 1e-6 or mid <= 0:
        return fallback
    disc_K = K * math.exp(-r * T)
    intrinsic = max(S - disc_K, 0.0) if opt_type == "call" else max(disc_K - S, 0.0)
    if mid <= intrinsic + 1e-5:
        return fallback
    upper = S if opt_type == "call" else disc_K
    if mid >= upper - 1e-5:
        return fallback
    iv = implied_vol_scratch(mid, S, K, T, r, opt_type, tol=1e-9, max_iter=60)
    if 0.01 <= iv <= 4.0:
        return float(iv)
    return fallback


class RealOptionChainStore:
    """โหลดและดัชนี Option Chain จริงของ SPY เพื่อให้ค้นหาสัญญาและราคาจริงได้แบบ O(1)"""

    def __init__(self, panel_path: str):
        df = pd.read_parquet(
            panel_path,
            columns=["date", "expiration", "dte", "contract_id", "type", "strike", "bid", "ask", "mid"],
        )
        # สร้าง lookup รายวัน: quote_map[(date, exp, type, strike)] = (bid, ask, mid, contract_id)
        self.quote_map: Dict[Tuple[str, str, str, float], Tuple[float, float, float, str]] = {}
        dates = df["date"].values
        exps = df["expiration"].values
        types = df["type"].values
        strikes = df["strike"].values
        bids = df["bid"].values
        asks = df["ask"].values
        mids = df["mid"].values
        cids = df["contract_id"].values
        for i in range(len(df)):
            self.quote_map[(dates[i], exps[i], types[i], float(strikes[i]))] = (
                float(bids[i]),
                float(asks[i]),
                float(mids[i]),
                str(cids[i]),
            )

        # สร้าง index สำหรับเลือกสัญญาวันเปิดรอบ (DTE 22..40 วัน, bid > 0, ask > bid)
        sub = df[(df["dte"] >= 22) & (df["dte"] <= 40) & (df["bid"] > 0) & (df["ask"] > df["bid"])]
        self.entry_index: Dict[str, Dict[str, Dict[str, List[float]]]] = {}
        self.exp_dte_map: Dict[Tuple[str, str], int] = {}
        for (d, exp, dte), grp in sub.groupby(["date", "expiration", "dte"], sort=False):
            calls = sorted(grp[grp["type"] == "call"]["strike"].unique().tolist())
            puts = sorted(grp[grp["type"] == "put"]["strike"].unique().tolist())
            if calls and puts:
                self.entry_index.setdefault(d, {})[exp] = {"call": calls, "put": puts}
                self.exp_dte_map[(d, exp)] = int(dte)

    def select_real_contracts(self, date_str: str, S: float, structure: str) -> Optional[Dict[str, object]]:
        """เลือกวันหมดอายุและ Strike จริงที่มีอยู่บนกระดาน ณ วัน date_str"""
        exps = self.entry_index.get(date_str)
        if not exps:
            return None

        # เลือก expiration ที่ DTE ใกล้ 30 วันปฏิทินที่สุด และมีทั้ง ATM call/put (และ wings ถ้าเป็น IBF)
        sorted_exps = sorted(exps.keys(), key=lambda e: (abs(self.exp_dte_map[(date_str, e)] - 30), e))
        for exp in sorted_exps:
            calls = exps[exp]["call"]
            puts = exps[exp]["put"]
            both = sorted(set(calls).intersection(puts))
            if not both:
                continue
            K_atm = min(both, key=lambda k: abs(k - S))
            if abs(K_atm - S) / S > 0.025:
                continue

            legs = [
                {"role": "short_atm_call", "type": "call", "strike": K_atm, "side": -1},
                {"role": "short_atm_put", "type": "put", "strike": K_atm, "side": -1},
            ]
            if structure == "iron_butterfly":
                K_pw = min(puts, key=lambda k: abs(k - S * 0.90))
                K_cw = min(calls, key=lambda k: abs(k - S * 1.10))
                if K_pw >= K_atm or K_cw <= K_atm:
                    continue
                legs.append({"role": "long_put_wing", "type": "put", "strike": K_pw, "side": +1})
                legs.append({"role": "long_call_wing", "type": "call", "strike": K_cw, "side": +1})

            # ดึง quote จริงครบทุกขา
            ok = True
            for leg in legs:
                q = self.quote_map.get((date_str, exp, leg["type"], leg["strike"]))
                if q is None or q[0] <= 0 or q[1] < q[0]:
                    ok = False
                    break
                leg["bid"], leg["ask"], leg["mid"], leg["contract_id"] = q
            if ok:
                return {
                    "expiration": exp,
                    "dte": self.exp_dte_map[(date_str, exp)],
                    "K_atm": K_atm,
                    "legs": legs,
                }
        return None


def run_real_vol_strategy(
    df: pd.DataFrame,
    store: RealOptionChainStore,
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
    dt_objs = pd.to_datetime(df["date"]).values
    S_arr = df["spy_opt_close"].values
    iv_mkt_arr = df["iv_mkt_atm"].values
    r_arr = df["rf_rate"].values
    vrp_mkt_arr = df["vrp_mkt"].values

    equity_hist = np.zeros(n_rows)
    delta_pnl_hist = np.zeros(n_rows)
    gamma_pnl_hist = np.zeros(n_rows)
    vega_pnl_hist = np.zeros(n_rows)
    theta_pnl_hist = np.zeros(n_rows)
    actual_opt_hedge_hist = np.zeros(n_rows)
    cost_hist = np.zeros(n_rows)
    opt_spread_cost_hist = np.zeros(n_rows)
    opt_comm_cost_hist = np.zeros(n_rows)
    hedge_cost_hist = np.zeros(n_rows)
    resid_delta_hist = np.zeros(n_rows)

    cash = INITIAL_CAPITAL
    equity = INITIAL_CAPITAL
    peak_equity = INITIAL_CAPITAL
    equity_hist[0] = equity

    in_pos = False
    n_contracts = 0
    active_exp = ""
    active_exp_dt = None
    active_legs: List[Dict[str, object]] = []
    days_in_cycle = 0
    hedge_shares = 0.0
    prev_opt_val = 0.0
    prev_leg_states: List[Dict[str, float]] = []

    killed = False
    kill_date = None
    limit_breaches = 0
    total_trades = 0
    total_hedges = 0
    fallback_quote_days = 0
    total_leg_days = 0
    sample_cycle_rows = []
    sample_cycle_meta = None
    recording_sample = False

    opt_comm = BASE_OPT_COMM_PER_LEG * cost_mult
    hedge_cost_rate = BASE_HEDGE_COST_RATE * cost_mult

    def evaluate_legs_mtm(date_str: str, exp_str: str, T_now: float, S: float, r: float, fallback_iv: float, legs, prev_states, n_c: int):
        nonlocal fallback_quote_days, total_leg_days
        mult = n_c * CONTRACT_MULTIPLIER
        total_val = 0.0
        total_delta = 0.0
        new_states = []
        for idx_l, leg in enumerate(legs):
            total_leg_days += 1
            otype = leg["type"]
            K = leg["strike"]
            side = leg["side"]
            prev_iv = prev_states[idx_l]["iv"] if prev_states else fallback_iv

            if T_now <= 0.0:
                mid = max(S - K, 0.0) if otype == "call" else max(K - S, 0.0)
                bid, ask = mid, mid
                iv_leg = prev_iv
            else:
                q = store.quote_map.get((date_str, exp_str, otype, K))
                if q is not None and q[2] > 0:
                    bid, ask, mid, _ = q
                    iv_leg = safe_iv(mid, S, K, T_now, r, otype, prev_iv)
                else:
                    fallback_quote_days += 1
                    iv_leg = prev_iv
                    mid = bsm_price_scratch(S, K, T_now, r, iv_leg, otype)
                    bid, ask = mid * 0.99, mid * 1.01

            g = bsm_greeks_scratch(S, K, T_now, r, iv_leg, otype)
            total_val += side * mid * mult
            total_delta += side * g["delta"] * mult
            new_states.append({
                "mid": mid,
                "bid": bid,
                "ask": ask,
                "iv": iv_leg,
                "delta": side * g["delta"] * mult,
                "gamma": side * g["gamma"] * mult,
                "vega": side * g["vega"] * mult,
                "theta_annual": side * g["theta_annual"] * mult,
            })
        return total_val, total_delta, new_states

    for i in range(1, n_rows):
        d_str = str(dates[i])
        S = float(S_arr[i])
        S_prev = float(S_arr[i - 1])
        iv_mkt = float(iv_mkt_arr[i])
        r = float(r_arr[i])
        r_prev = float(r_arr[i - 1])
        cal_dt_days = max(int((dt_objs[i] - dt_objs[i - 1]) / np.timedelta64(1, "D")), 1)
        dt_yr = cal_dt_days / 365.0

        day_cost = 0.0
        opt_pnl = 0.0
        hedge_pnl = 0.0
        d_pnl = g_pnl = v_pnl = th_pnl = 0.0

        cash += cash * (r_prev * dt_yr)

        if in_pos:
            days_in_cycle += 1
            dte_now = int((active_exp_dt - dt_objs[i]) / np.timedelta64(1, "D"))
            T_now = max(dte_now / 365.0, 0.0)
            is_expiry = dte_now <= 0

            opt_val_now, opt_delta_now, cur_states = evaluate_legs_mtm(
                d_str, active_exp, T_now, S, r, iv_mkt, active_legs, prev_leg_states, n_contracts
            )
            opt_pnl = opt_val_now - prev_opt_val
            hedge_pnl = hedge_shares * (S - S_prev)

            # Greeks PnL Attribution แยกรายขาจาก IV จริงของแต่ละขา
            dS = S - S_prev
            prev_opt_delta_tot = sum(st["delta"] for st in prev_leg_states)
            prev_opt_gamma_tot = sum(st["gamma"] for st in prev_leg_states)
            prev_opt_theta_tot = sum(st["theta_annual"] for st in prev_leg_states)
            d_pnl = (prev_opt_delta_tot + hedge_shares) * dS
            g_pnl = 0.5 * prev_opt_gamma_tot * (dS ** 2)
            v_pnl = sum(prev_leg_states[j]["vega"] * (cur_states[j]["iv"] - prev_leg_states[j]["iv"]) for j in range(len(cur_states)))
            th_pnl = prev_opt_theta_tot * dt_yr

            if is_expiry:
                close_h_cost = abs(hedge_shares) * S * hedge_cost_rate
                cash += opt_val_now + hedge_pnl - close_h_cost
                day_cost += close_h_cost
                hedge_cost_hist[i] += close_h_cost

                if recording_sample:
                    sample_cycle_rows.append({
                        "day": days_in_cycle,
                        "date": d_str,
                        "spy": round(S, 2),
                        "iv_atm_pct": round(0.5 * (cur_states[0]["iv"] + cur_states[1]["iv"]) * 100, 2),
                        "dte": 0,
                        "opt_mtm_usd": round(opt_val_now, 2),
                        "opt_delta_pre": round(prev_opt_delta_tot, 2),
                        "hedge_shares_trade": round(-hedge_shares, 2),
                        "hedge_price": round(S, 2),
                        "hedge_cost": round(close_h_cost, 2),
                        "residual_delta": 0.0,
                        "daily_pnl": round(opt_pnl + hedge_pnl - close_h_cost, 2),
                        "note": "Expiry & Settle",
                    })
                    recording_sample = False

                in_pos = False
                n_contracts = 0
                hedge_shares = 0.0
                prev_opt_val = 0.0
                prev_leg_states = []
                active_legs = []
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
                        hedge_cost_hist[i] += h_cost
                        hedge_shares = target_shares
                        total_hedges += 1

                resid_delta = opt_delta_now + hedge_shares
                resid_delta_hist[i] = resid_delta

                if recording_sample:
                    sample_cycle_rows.append({
                        "day": days_in_cycle,
                        "date": d_str,
                        "spy": round(S, 2),
                        "iv_atm_pct": round(0.5 * (cur_states[0]["iv"] + cur_states[1]["iv"]) * 100, 2),
                        "dte": dte_now,
                        "opt_mtm_usd": round(opt_val_now, 2),
                        "opt_delta_pre": round(opt_delta_now, 2),
                        "hedge_shares_trade": round(shares_traded, 2),
                        "hedge_price": round(S, 2),
                        "hedge_cost": round(h_cost, 2),
                        "residual_delta": round(resid_delta, 2),
                        "daily_pnl": round(opt_pnl + hedge_pnl - h_cost, 2),
                        "note": "Rebalance" if abs(shares_traded) > 0 else "Hold",
                    })

                prev_opt_val = opt_val_now
                prev_leg_states = cur_states

        equity = cash + prev_opt_val
        day_ret = (equity - equity_hist[i - 1]) / equity_hist[i - 1] if equity_hist[i - 1] > 0 else 0.0
        if daily_loss_limit is not None and day_ret < daily_loss_limit:
            limit_breaches += 1

        peak_equity = max(peak_equity, equity)
        if kill_dd_limit is not None and (not killed) and (equity / peak_equity - 1.0) < kill_dd_limit:
            killed = True
            kill_date = d_str
            if in_pos:
                # ปิดสถานะก่อนกำหนดด้วย Real Bid-Ask (ซื้อคืน Short ที่ Ask, ขาย Long ที่ Bid)
                mult = n_contracts * CONTRACT_MULTIPLIER
                close_spread_cost = sum(
                    0.5 * (st["ask"] - st["bid"]) * mult * cost_mult for st in prev_leg_states
                )
                close_comm = len(active_legs) * n_contracts * opt_comm
                c_h = abs(hedge_shares) * S * hedge_cost_rate
                cash += prev_opt_val - close_spread_cost - close_comm - c_h
                day_cost += close_spread_cost + close_comm + c_h
                opt_spread_cost_hist[i] += close_spread_cost
                opt_comm_cost_hist[i] += close_comm
                hedge_cost_hist[i] += c_h
                in_pos = False
                n_contracts = 0
                hedge_shares = 0.0
                prev_opt_val = 0.0
                prev_leg_states = []
                active_legs = []
                equity = cash

        # เปิดรอบใหม่เมื่อไม่มีสถานะและยังมีข้อมูลข้างหน้าพอจบ cycle (~35 วันทำการ)
        if (not in_pos) and (not killed) and (i + 25 < n_rows):
            sig_idx = min(max(i - 1 + lookahead_shift, 0), n_rows - 1)
            vrp_sig = float(vrp_mkt_arr[sig_idx])
            iv_sig = float(iv_mkt_arr[sig_idx])
            should_enter = (entry_mode == "always") or (
                (not np.isnan(vrp_sig)) and (vrp_sig > 0.02) and (iv_sig <= 0.30)
            )

            if should_enter and equity > 10_000.0:
                sel_c = store.select_real_contracts(d_str, S, structure)
                if sel_c is not None:
                    active_exp = str(sel_c["expiration"])
                    active_exp_dt = pd.to_datetime(active_exp).to_datetime64()
                    active_legs = sel_c["legs"]
                    dte0 = int(sel_c["dte"])
                    T0 = dte0 / 365.0
                    n_contracts = max(1, int(round((equity * TARGET_NOTIONAL_FRAC) / (S * CONTRACT_MULTIPLIER))))
                    mult = n_contracts * CONTRACT_MULTIPLIER

                    # คำนวณ MTM ที่ Mid และ Real Bid-Ask Slippage จริงทั้ง 2 ฝั่ง
                    val0, d0, st0 = evaluate_legs_mtm(
                        d_str, active_exp, T0, S, r, iv_mkt, active_legs, [], n_contracts
                    )
                    # ต้นทุน Bid-Ask จริง: ขายที่ Bid (เสีย Mid-Bid) ซื้อที่ Ask (เสีย Ask-Mid) = 0.5*(Ask-Bid) ต่อขา
                    entry_spread_cost = sum(
                        0.5 * (leg["ask"] - leg["bid"]) * mult * cost_mult for leg in active_legs
                    )
                    entry_comm_cost = len(active_legs) * n_contracts * opt_comm
                    init_hedge_shares = round(-d0) if hedge_mode != "none" else 0.0
                    init_h_cost = abs(init_hedge_shares) * S * hedge_cost_rate

                    net_prem_mid = -val0
                    cash += net_prem_mid - entry_spread_cost - entry_comm_cost - init_h_cost
                    day_cost += entry_spread_cost + entry_comm_cost + init_h_cost
                    opt_spread_cost_hist[i] += entry_spread_cost
                    opt_comm_cost_hist[i] += entry_comm_cost
                    hedge_cost_hist[i] += init_h_cost

                    prev_opt_val = val0
                    prev_leg_states = st0
                    hedge_shares = init_hedge_shares
                    days_in_cycle = 0
                    in_pos = True
                    total_trades += 1
                    equity = cash + prev_opt_val

                    if capture_sample_cycle and len(sample_cycle_rows) == 0 and d_str >= "2024-07-01":
                        recording_sample = True
                        sample_cycle_meta = {
                            "entry_date": d_str,
                            "expiration": active_exp,
                            "dte_entry": dte0,
                            "n_contracts": n_contracts,
                            "net_credit_mid_usd": round(net_prem_mid, 2),
                            "entry_bid_ask_cost_usd": round(entry_spread_cost, 2),
                            "entry_comm_cost_usd": round(entry_comm_cost, 2),
                            "net_credit_exec_usd": round(net_prem_mid - entry_spread_cost - entry_comm_cost, 2),
                            "legs": [
                                {
                                    "role": leg["role"],
                                    "contract_id": leg["contract_id"],
                                    "type": leg["type"],
                                    "strike": leg["strike"],
                                    "side": leg["side"],
                                    "bid": leg["bid"],
                                    "ask": leg["ask"],
                                    "mid": leg["mid"],
                                    "iv_solver_pct": round(st0[j]["iv"] * 100, 2),
                                }
                                for j, leg in enumerate(active_legs)
                            ],
                        }
                        sample_cycle_rows.append({
                            "day": 0,
                            "date": d_str,
                            "spy": round(S, 2),
                            "iv_atm_pct": round(0.5 * (st0[0]["iv"] + st0[1]["iv"]) * 100, 2),
                            "dte": dte0,
                            "opt_mtm_usd": round(val0, 2),
                            "opt_delta_pre": round(d0, 2),
                            "hedge_shares_trade": round(init_hedge_shares, 2),
                            "hedge_price": round(S, 2),
                            "hedge_cost": round(init_h_cost, 2),
                            "residual_delta": round(d0 + init_hedge_shares, 2),
                            "daily_pnl": round(-(entry_spread_cost + entry_comm_cost + init_h_cost), 2),
                            "note": f"Entry {n_contracts}x {structure} (Exp {active_exp}, K={sel_c['K_atm']:.0f})",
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
        "cost_breakdown": {
            "option_bid_ask_spread": float(np.sum(opt_spread_cost_hist)),
            "option_commission": float(np.sum(opt_comm_cost_hist)),
            "stock_hedge_cost": float(np.sum(hedge_cost_hist)),
        },
        "fallback_quote_days": fallback_quote_days,
        "total_leg_days": total_leg_days,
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
        "sample_cycle_meta": sample_cycle_meta,
        "sample_cycle": sample_cycle_rows,
    }


def main():
    print("Loading real SPY option panel into memory...")
    df = pd.read_csv(MKT_REAL_PATH)
    store = RealOptionChainStore(PANEL_PATH)
    print(f"Loaded {len(store.quote_map):,} contract-day quotes across {len(store.entry_index):,} entry dates.")

    df_train = df[(df["date"] >= TRAIN_START) & (df["date"] <= TRAIN_END)].reset_index(drop=True)
    df_test = df[(df["date"] >= TEST_START_REAL) & (df["date"] <= TEST_END_REAL)].reset_index(drop=True)

    verif = verify_against_libraries()

    # 16 Iterations: 2 Structures x 4 Hedge Rules x 2 Entry Modes (SAME GRID AS VIX VERSION)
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
    print("\n=== RUNNING 16 ITERATIONS ON REAL SPY OPTIONS — TRAIN (2015-2021) ===")
    for name, struct, h_mode, e_mode in grid:
        res = run_real_vol_strategy(df_train, store, struct, h_mode, e_mode, cost_mult=1.0)
        m = res["metrics"]
        train_results[name] = {
            "structure": struct,
            "hedge_mode": h_mode,
            "entry_mode": e_mode,
            "metrics": m,
            "total_trades": res["total_trades"],
            "total_hedges": res["total_hedges"],
            "total_costs": res["total_costs"],
            "cost_breakdown": res["cost_breakdown"],
            "mean_abs_resid_delta": res["mean_abs_resid_delta"],
        }
        train_daily_srs.append(m["daily_sr"])
        print(
            f"  {name:22s} | SR={m['sharpe']:+.3f} | CAGR={m['cagr']*100:+.2f}% | "
            f"Vol={m['ann_vol']*100:.2f}% | MDD={m['max_dd']*100:.2f}% | "
            f"Trades={res['total_trades']:2d} | Hedges={res['total_hedges']:4d} | Cost=${res['total_costs']:6,.0f}"
        )

    # Baselines (Train)
    spy_tr_eq = pd.Series(
        INITIAL_CAPITAL * (df_train["spy_adj_close"].values / df_train["spy_adj_close"].values[0]),
        index=pd.to_datetime(df_train["date"]),
    )
    rf_tr_s = pd.Series(df_train["rf_rate"].values, index=pd.to_datetime(df_train["date"]))
    base_spy_tr = compute_metrics(spy_tr_eq, rf_tr_s)
    base_unh_tr = run_real_vol_strategy(df_train, store, "straddle", "none", "always", cost_mult=1.0)

    # เลือกผู้ชนะจาก Train (สูงสุดใน Sharpe Ratio หลังหักต้นทุน โดยคุม Train MDD > -10%)
    eligible = [k for k, v in train_results.items() if v["metrics"]["max_dd"] > -0.10]
    best_name = max(eligible, key=lambda k: train_results[k]["metrics"]["sharpe"])
    best = train_results[best_name]
    print(f"\n>>> REAL-OPTIONS WINNER FROM 16 ITERATIONS (TRAIN): {best_name} (SR={best['metrics']['sharpe']:+.3f}, MDD={best['metrics']['max_dd']*100:.2f}%)")

    daily_loss_limit = best["metrics"]["es_95"]
    kill_dd_limit = max(best["metrics"]["max_dd"], -0.15)

    # รันช่วง TEST (OOS 2022-2025) ครั้งเดียวสำหรับผู้ชนะ
    te_cont = run_real_vol_strategy(
        df_test, store, best["structure"], best["hedge_mode"], best["entry_mode"],
        cost_mult=1.0, kill_dd_limit=None, daily_loss_limit=daily_loss_limit, capture_sample_cycle=True,
    )
    te_kill = run_real_vol_strategy(
        df_test, store, best["structure"], best["hedge_mode"], best["entry_mode"],
        cost_mult=1.0, kill_dd_limit=kill_dd_limit, daily_loss_limit=daily_loss_limit,
    )
    # ถ้าผู้ชนะไม่ใช่ I16 ให้รัน I16 บน Real Options ใน Test ด้วยเพื่อเปรียบเทียบตรงกับรายงานเดิม
    te_i16_real = (
        te_cont
        if best_name == "I16_IBF_band15_VRP"
        else run_real_vol_strategy(df_test, store, "iron_butterfly", "band15", "vrp_regime", cost_mult=1.0, capture_sample_cycle=True)
    )

    # รัน VIX-Proxy เดิมบนช่วงเวลาเดียวกันเป๊ะ (2022-01-03 ถึง 2025-12-12) เพื่อเปรียบเทียบ Apples-to-Apples!
    vix_tr_i16 = run_vix_proxy_strategy(df_train, "iron_butterfly", "band15", "vrp_regime", cost_mult=1.0)
    vix_te_i16 = run_vix_proxy_strategy(df_test, "iron_butterfly", "band15", "vrp_regime", cost_mult=1.0)
    vix_te_win = run_vix_proxy_strategy(df_test, best["structure"], best["hedge_mode"], best["entry_mode"], cost_mult=1.0)

    spy_te_eq = pd.Series(
        INITIAL_CAPITAL * (df_test["spy_adj_close"].values / df_test["spy_adj_close"].values[0]),
        index=pd.to_datetime(df_test["date"]),
    )
    rf_te_s = pd.Series(df_test["rf_rate"].values, index=pd.to_datetime(df_test["date"]))
    base_spy_te = compute_metrics(spy_te_eq, rf_te_s)
    base_unh_te = run_real_vol_strategy(df_test, store, "straddle", "none", "always", cost_mult=1.0)

    print(f"\n=== REAL-OPTIONS TEST (OOS {TEST_START_REAL} to {TEST_END_REAL}) ===")
    print(f"  Winner ({best_name}) | SR={te_cont['metrics']['sharpe']:+.3f} | CAGR={te_cont['metrics']['cagr']*100:+.2f}% | Vol={te_cont['metrics']['ann_vol']*100:.2f}% | MDD={te_cont['metrics']['max_dd']*100:.2f}% | Trades={te_cont['total_trades']} | Hedges={te_cont['total_hedges']} | Cost=${te_cont['total_costs']:,.0f}")
    if best_name != "I16_IBF_band15_VRP":
        print(f"  I16 (Real Options)   | SR={te_i16_real['metrics']['sharpe']:+.3f} | CAGR={te_i16_real['metrics']['cagr']*100:+.2f}% | MDD={te_i16_real['metrics']['max_dd']*100:.2f}% | Trades={te_i16_real['total_trades']} | Cost=${te_i16_real['total_costs']:,.0f}")
    print(f"  VIX-Proxy I16 (same) | SR={vix_te_i16['metrics']['sharpe']:+.3f} | CAGR={vix_te_i16['metrics']['cagr']*100:+.2f}% | MDD={vix_te_i16['metrics']['max_dd']*100:.2f}% | Trades={vix_te_i16['total_trades']} | Cost=${vix_te_i16['total_costs']:,.0f}")
    print(f"  Baseline SPY         | SR={base_spy_te['sharpe']:+.3f} | CAGR={base_spy_te['cagr']*100:+.2f}% | MDD={base_spy_te['max_dd']*100:.2f}%")
    print(f"  Baseline Unhedged    | SR={base_unh_te['metrics']['sharpe']:+.3f} | CAGR={base_unh_te['metrics']['cagr']*100:+.2f}% | MDD={base_unh_te['metrics']['max_dd']*100:.2f}%")

    # Look-Ahead Test
    te_la = run_real_vol_strategy(df_test, store, best["structure"], best["hedge_mode"], best["entry_mode"], cost_mult=1.0, lookahead_shift=2)
    te_vrp_norm = run_real_vol_strategy(df_test, store, best["structure"], best["hedge_mode"], "vrp_regime", cost_mult=1.0, lookahead_shift=0)
    te_vrp_la = run_real_vol_strategy(df_test, store, best["structure"], best["hedge_mode"], "vrp_regime", cost_mult=1.0, lookahead_shift=2)

    # DSR with N = 16 trials
    dsr_tr = compute_dsr(best["metrics"]["daily_sr"], train_daily_srs, best["metrics"]["n_days"], best["metrics"]["skew"], best["metrics"]["kurt"])
    dsr_te = compute_dsr(te_cont["metrics"]["daily_sr"], train_daily_srs, te_cont["metrics"]["n_days"], te_cont["metrics"]["skew"], te_cont["metrics"]["kurt"])
    print(f"  DSR (N=16) | Train={dsr_tr['dsr']*100:.2f}% (z={dsr_tr['z_stat']:+.2f}) | Test={dsr_te['dsr']*100:.2f}% (z={dsr_te['z_stat']:+.2f})")

    # Cost Stress (0x, 1x, 2x) & Breakeven vs Best Baseline (and vs SR=0)
    te_c0 = run_real_vol_strategy(df_test, store, best["structure"], best["hedge_mode"], best["entry_mode"], cost_mult=0.0)
    te_c2 = run_real_vol_strategy(df_test, store, best["structure"], best["hedge_mode"], best["entry_mode"], cost_mult=2.0)
    best_base_sr = max(base_spy_te["sharpe"], base_unh_te["metrics"]["sharpe"])
    best_base_name = "SPY Buy-and-Hold" if base_spy_te["sharpe"] >= base_unh_te["metrics"]["sharpe"] else "Unhedged Short Straddle"

    # Breakeven vs 0 (gross profit exhaustion) and vs best baseline
    def find_breakeven(target_sr: float) -> float:
        if te_c0["metrics"]["sharpe"] <= target_sr:
            return 0.0
        lo, hi = 0.0, 20.0
        for _ in range(20):
            mid = 0.5 * (lo + hi)
            sr_m = run_real_vol_strategy(df_test, store, best["structure"], best["hedge_mode"], best["entry_mode"], cost_mult=mid)["metrics"]["sharpe"]
            if sr_m > target_sr:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)

    be_vs_base = find_breakeven(best_base_sr)
    be_vs_zero = find_breakeven(0.0)
    print(f"  Cost Stress | 0x={te_c0['metrics']['sharpe']:+.3f} | 1x={te_cont['metrics']['sharpe']:+.3f} | 2x={te_c2['metrics']['sharpe']:+.3f} | BE(vs 0)={be_vs_zero:.2f}x | BE(vs Base)={be_vs_base:.2f}x")
    print(f"  Cost Breakdown (Test 1x) | Spread=${te_cont['cost_breakdown']['option_bid_ask_spread']:,.0f} | Comm=${te_cont['cost_breakdown']['option_commission']:,.0f} | Hedge=${te_cont['cost_breakdown']['stock_hedge_cost']:,.0f}")
    ga = te_cont["greek_attribution"]
    print(f"  Greek Attribution (Test) | Theta={ga['theta_pnl']:+,.0f} | Gamma={ga['gamma_pnl']:+,.0f} | Vega={ga['vega_pnl']:+,.0f} | Delta={ga['delta_pnl']:+,.0f} | Actual={ga['actual_opt_hedge_pnl']:+,.0f} | UnexpDailyAbs={ga['unexplained_abs_pct_of_daily_abs']:.2f}%")

    # Crisis Sub-periods
    tr_win_full = run_real_vol_strategy(df_train, store, best["structure"], best["hedge_mode"], best["entry_mode"], cost_mult=1.0)
    crisis = {}
    for cname, (cs, ce) in CRISIS_PERIODS.items():
        if cname.endswith("Train"):
            e1, e2, e3 = tr_win_full["equity"].loc[cs:ce], spy_tr_eq.loc[cs:ce], base_unh_tr["equity"].loc[cs:ce]
        else:
            e1, e2, e3 = te_cont["equity"].loc[cs:ce], spy_te_eq.loc[cs:ce], base_unh_te["equity"].loc[cs:ce]
        crisis[cname] = {
            "start": cs, "end": ce,
            "strategy_ret": float(e1.iloc[-1] / e1.iloc[0] - 1), "strategy_mdd": float((e1 / e1.cummax() - 1).min()),
            "spy_ret": float(e2.iloc[-1] / e2.iloc[0] - 1), "spy_mdd": float((e2 / e2.cummax() - 1).min()),
            "unhedged_ret": float(e3.iloc[-1] / e3.iloc[0] - 1), "unhedged_mdd": float((e3 / e3.cummax() - 1).min()),
        }

    # Save equity curves CSV
    pd.DataFrame({
        "date": te_cont["equity"].index.strftime("%Y-%m-%d"),
        "real_selected_continue": te_cont["equity"].values,
        "real_selected_kill": te_kill["equity"].values,
        "real_i16_continue": te_i16_real["equity"].values,
        "vix_proxy_i16_continue": vix_te_i16["equity"].values,
        "vix_proxy_winner_continue": vix_te_win["equity"].values,
        "baseline_spy": spy_te_eq.values,
        "baseline_unhedged_real": base_unh_te["equity"].values,
    }).to_csv(os.path.join(OUT_DIR, "test_equity_curves_real_options.csv"), index=False)

    out_real = {
        "dates": {"train": [TRAIN_START, TRAIN_END], "test": [TEST_START_REAL, TEST_END_REAL]},
        "verification": verif,
        "train_configs": train_results,
        "train_baselines": {"SPY": base_spy_tr, "Unhedged_Short_Straddle": base_unh_tr["metrics"]},
        "selected_config": best_name,
        "risk_rules": {"daily_loss_limit": daily_loss_limit, "kill_dd_limit": kill_dd_limit},
        "test_selected_continue": {
            "metrics": te_cont["metrics"],
            "total_trades": te_cont["total_trades"],
            "total_hedges": te_cont["total_hedges"],
            "total_costs": te_cont["total_costs"],
            "cost_breakdown": te_cont["cost_breakdown"],
            "fallback_quote_days": te_cont["fallback_quote_days"],
            "total_leg_days": te_cont["total_leg_days"],
            "limit_breaches": te_cont["limit_breaches"],
            "mean_abs_resid_delta": te_cont["mean_abs_resid_delta"],
            "greek_attribution": te_cont["greek_attribution"],
            "sample_cycle_meta": te_cont["sample_cycle_meta"],
            "sample_cycle": te_cont["sample_cycle"],
        },
        "test_selected_kill": {
            "metrics": te_kill["metrics"],
            "kill_triggered": te_kill["kill_triggered"],
            "kill_date": te_kill["kill_date"],
            "limit_breaches": te_kill["limit_breaches"],
        },
        "test_i16_real": {
            "metrics": te_i16_real["metrics"],
            "total_trades": te_i16_real["total_trades"],
            "total_hedges": te_i16_real["total_hedges"],
            "total_costs": te_i16_real["total_costs"],
            "cost_breakdown": te_i16_real["cost_breakdown"],
            "greek_attribution": te_i16_real["greek_attribution"],
            "sample_cycle_meta": te_i16_real["sample_cycle_meta"],
            "sample_cycle": te_i16_real["sample_cycle"],
        },
        "vix_proxy_same_period_comparison": {
            "train_i16_vix": {"metrics": vix_tr_i16["metrics"], "total_trades": vix_tr_i16["total_trades"], "total_costs": vix_tr_i16["total_costs"]},
            "test_i16_vix": {
                "metrics": vix_te_i16["metrics"],
                "total_trades": vix_te_i16["total_trades"],
                "total_hedges": vix_te_i16["total_hedges"],
                "total_costs": vix_te_i16["total_costs"],
                "greek_attribution": vix_te_i16["greek_attribution"],
            },
            "test_winner_vix": {
                "metrics": vix_te_win["metrics"],
                "total_trades": vix_te_win["total_trades"],
                "total_hedges": vix_te_win["total_hedges"],
                "total_costs": vix_te_win["total_costs"],
                "greek_attribution": vix_te_win["greek_attribution"],
            },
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
            "cost_0x_cagr": te_c0["metrics"]["cagr"],
            "cost_1x_sharpe": te_cont["metrics"]["sharpe"],
            "cost_2x_sharpe": te_c2["metrics"]["sharpe"],
            "cost_2x_cagr": te_c2["metrics"]["cagr"],
            "best_baseline_name": best_base_name,
            "best_baseline_sharpe": best_base_sr,
            "breakeven_vs_zero_mult": be_vs_zero,
            "breakeven_vs_baseline_mult": be_vs_base,
        },
        "crisis_periods": crisis,
    }
    out_path = os.path.join(OUT_DIR, "results_summary_real_options.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out_real, f, ensure_ascii=False, indent=2)
    print(f"\nSaved real-options results to {out_path}")


if __name__ == "__main__":
    main()
