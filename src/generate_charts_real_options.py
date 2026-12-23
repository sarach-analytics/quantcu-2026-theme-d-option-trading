"""
generate_charts_real_options.py
สร้างกราฟชุดฉบับแก้ไข (Real Market Option Prices 2015-2025) 6 รูป โทน Institutional Quantitative Research:
  1) real_fig1_iv_vs_vix_rv.png   : IV ตลาดจริง (IV Solver) vs VIX/100 vs RV 21d + VRP จริง vs VRP VIX
  2) real_fig2_pareto_heatmap.png : 16-Iteration Pareto Frontier & 4x4 Heatmap บนราคาออปชันจริง (Train 2015-2021)
  3) real_fig3_oos_comparison.png : OOS Equity & Drawdown (2022-2025) เทียบ Real Winner vs Real I16 vs VIX-Proxy I16 vs Baselines
  4) real_fig4_greeks_real.png    : OOS Greek P&L Attribution บนราคาออปชันจริง
  5) real_fig5_cost_crisis_real.png : Cost Stress + Breakdown ต้นทุนจริง 2 ฝั่ง และผลช่วงวิกฤต 3 เหตุการณ์
  6) real_fig6_skew_solver.png    : Real SPY Volatility Skew จาก IV Solver เทียบสมมติฐาน VIX เดิม (Exp 2024-08-16)
"""
import json
import os

import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from options_math import implied_vol_scratch
from prepare_real_options_data import safe_implied_vol

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUT_DIR = os.path.join(BASE_DIR, "outputs")
FONT_DIR = os.path.join(BASE_DIR, "report", "fonts_research")


def set_research_style():
    for fn in ["IBMPlexSansThai-Regular.ttf", "IBMPlexSansThai-SemiBold.ttf", "IBMPlexSansThai-Bold.ttf"]:
        p = os.path.join(FONT_DIR, fn)
        if os.path.exists(p):
            fm.fontManager.addfont(p)
    plt.rcParams.update({
        "figure.facecolor": "#FFFFFF",
        "axes.facecolor": "#FFFFFF",
        "axes.edgecolor": "#CBD5E1",
        "axes.linewidth": 0.8,
        "axes.labelcolor": "#334155",
        "text.color": "#0F172A",
        "xtick.color": "#475569",
        "ytick.color": "#475569",
        "grid.color": "#E2E8F0",
        "grid.alpha": 0.8,
        "grid.linewidth": 0.6,
        "axes.grid": True,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "font.sans-serif": ["IBM Plex Sans Thai", "DejaVu Sans"],
        "font.family": "sans-serif",
        "font.size": 9.0,
        "axes.titlesize": 10.6,
        "axes.titleweight": "bold",
        "axes.titlepad": 9,
        "figure.dpi": 240,
    })


def main():
    set_research_style()
    NAVY = "#0F2537"
    TEAL = "#0D9488"
    TERRA = "#C2410C"
    BURG = "#BE123C"
    SLATE = "#64748B"
    INDIGO = "#4338CA"
    GOLD = "#B45309"

    df = pd.read_csv(os.path.join(DATA_DIR, "market_data_real_options.csv"))
    df["dt"] = pd.to_datetime(df["date"])
    eq = pd.read_csv(os.path.join(OUT_DIR, "test_equity_curves_real_options.csv"))
    eq["dt"] = pd.to_datetime(eq["date"])
    with open(os.path.join(OUT_DIR, "results_summary_real_options.json"), encoding="utf-8") as f:
        res = json.load(f)
    with open(os.path.join(OUT_DIR, "iv_solver_real_contract_demo.json"), encoding="utf-8") as f:
        demo = json.load(f)

    # 1) IV_mkt (Solver) vs VIX/100 vs RV21 + VRP comparison
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8.8, 4.7), sharex=True, gridspec_kw={"height_ratios": [1.55, 1.0]})
    ax1.plot(df["dt"], df["iv_vix"] * 100, color=SLATE, lw=0.95, ls="--", alpha=0.85, label=f"VIX / 100 (Proxy เดิม, เฉลี่ย {demo['summary_stats_2015_2025']['mean_iv_vix']*100:.2f}%)")
    ax1.plot(df["dt"], df["iv_mkt_atm"] * 100, color=NAVY, lw=1.15, label=f"Real SPY 30D ATM IV จาก Solver (เฉลี่ย {demo['summary_stats_2015_2025']['mean_iv_mkt']*100:.2f}%)")
    ax1.plot(df["dt"], df["rv_21d"] * 100, color=TERRA, lw=0.95, alpha=0.85, label=f"21-Day Realized Vol (RV, เฉลี่ย {demo['summary_stats_2015_2025']['mean_rv_21d']*100:.2f}%)")
    ax1.axvline(pd.to_datetime("2022-01-03"), color="#334155", ls=":", lw=1.1)
    ax1.text(pd.to_datetime("2022-02-15"), 72, "OOS Test →", fontsize=8.0, color="#334155", fontweight="bold")
    ax1.set_ylabel("Volatility (% ต่อปี)")
    ax1.set_title("เปรียบเทียบ 30-Day ATM IV จากราคาตลาดจริง (IV Solver) vs. VIX/100 และ RV 21 วัน (2015–2025)")
    ax1.legend(loc="upper right", fontsize=7.6, frameon=True, facecolor="#FAFBFD", edgecolor="#CBD5E1")

    vrp_m = df["vrp_mkt"] * 100
    vrp_v = df["vrp"] * 100
    ax2.fill_between(df["dt"], 0, vrp_m, where=(vrp_m >= 0), color=TEAL, alpha=0.45, label=f"Real VRP > 0 ({demo['summary_stats_2015_2025']['pct_days_vrp_mkt_pos']*100:.1f}% ของวัน, เฉลี่ย {demo['summary_stats_2015_2025']['mean_vrp_mkt']*100:+.2f}%)")
    ax2.fill_between(df["dt"], 0, vrp_m, where=(vrp_m < 0), color=BURG, alpha=0.45, label="Real VRP < 0")
    ax2.plot(df["dt"], vrp_v, color=SLATE, lw=0.75, ls="--", alpha=0.7, label=f"VIX VRP เดิม (เฉลี่ย {demo['summary_stats_2015_2025']['mean_vrp_vix']*100:+.2f}%)")
    ax2.axhline(2.0, color=NAVY, ls=":", lw=0.9, label="Entry Filter (+2.0%)")
    ax2.axhline(0.0, color="#334155", lw=0.7)
    ax2.set_ylabel("VRP (% pts)")
    ax2.set_ylim(-45, 28)
    ax2.legend(loc="lower left", fontsize=7.3, ncol=2, frameon=True, facecolor="#FAFBFD", edgecolor="#CBD5E1")
    ax2.xaxis.set_major_locator(mdates.YearLocator(1))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "real_fig1_iv_vs_vix_rv.png"))
    plt.close()

    # 2) Pareto Frontier + 4x4 Heatmap (Real Options Train 2015-2021)
    fig, (axL, axR) = plt.subplots(1, 2, figsize=(9.4, 4.1), gridspec_kw={"width_ratios": [1.15, 1.0]})
    cfgs = res["train_configs"]
    sel = res["selected_config"]
    for name, obj in cfgs.items():
        m = obj["metrics"]
        x = abs(m["max_dd"]) * 100
        y = m["sharpe"]
        is_ibf = obj["structure"] == "iron_butterfly"
        is_vrp = obj["entry_mode"] == "vrp_regime"
        color = NAVY if is_ibf else TERRA
        marker = "D" if is_vrp else "o"
        size = 150 if name == sel else (105 if name == "I16_IBF_band15_VRP" else 55)
        edge = TEAL if name == sel else (BURG if name == "I16_IBF_band15_VRP" else "#FFFFFF")
        lw = 2.2 if name in [sel, "I16_IBF_band15_VRP"] else 0.7
        axL.scatter(x, y, s=size, c=color, marker=marker, edgecolors=edge, linewidths=lw, zorder=5 if name == sel else 3)
        if name == sel:
            axL.annotate(f"WINNER: {name}\n(SR {y:+.2f}, MDD -{x:.2f}%)", (x, y), xytext=(x + 1.1, y - 0.05),
                         fontsize=7.6, fontweight="bold", color=TEAL, arrowprops=dict(arrowstyle="-", color=TEAL, lw=0.8))
        elif name == "I16_IBF_band15_VRP":
            axL.annotate(f"I16 เดิม (Real)\n(SR {y:+.2f}, MDD -{x:.2f}%)", (x, y), xytext=(x + 1.0, y - 0.25),
                         fontsize=7.4, fontweight="bold", color=BURG, arrowprops=dict(arrowstyle="-", color=BURG, lw=0.8))
        elif name == "I14_IBF_5D_VRP":
            axL.annotate(f"I14_IBF_5D_VRP ({y:+.2f})", (x, y), xytext=(x + 1.3, y + 0.02),
                         fontsize=7.1, color=NAVY, arrowprops=dict(arrowstyle="-", color="#94A3B8", lw=0.7))

    axL.axhline(0.0, color="#334155", ls="--", lw=0.8)
    axL.scatter([], [], c=TERRA, marker="D", s=50, label="ATM Straddle + VRP Filter")
    axL.scatter([], [], c=TERRA, marker="o", s=50, label="ATM Straddle (Always)")
    axL.scatter([], [], c=NAVY, marker="D", s=50, label="Iron Butterfly + VRP Filter")
    axL.scatter([], [], c=NAVY, marker="o", s=50, label="Iron Butterfly (Always)")
    axL.set_xlabel("Train Max Drawdown (%, ต่ำกว่าดีกว่า ←)")
    axL.set_ylabel("Train Annualized Sharpe Ratio")
    axL.set_title("Pareto Frontier บนราคาจริง (Train 2015–2021)")
    axL.set_xlim(1.5, 15.0)
    axL.set_ylim(-0.62, 0.35)
    axL.legend(loc="lower right", fontsize=6.9, frameon=True, facecolor="#FAFBFD", edgecolor="#CBD5E1")

    row_keys = [("straddle", "always"), ("straddle", "vrp_regime"), ("iron_butterfly", "always"), ("iron_butterfly", "vrp_regime")]
    row_lbls = ["Straddle\n(Always)", "Straddle\n(VRP Filter)", "Iron Bfly\n(Always)", "Iron Bfly\n(VRP Filter)"]
    col_keys = ["5D", "3D", "1D", "band15"]
    col_lbls = ["5D", "3D", "1D", "Band15"]
    mat = np.zeros((4, 4))
    for r_i, (st, en) in enumerate(row_keys):
        for c_i, hm in enumerate(col_keys):
            for obj in cfgs.values():
                if obj["structure"] == st and obj["entry_mode"] == en and obj["hedge_mode"] == hm:
                    mat[r_i, c_i] = obj["metrics"]["sharpe"]
    im = axR.imshow(mat, cmap="RdBu", aspect="auto", vmin=-0.55, vmax=0.35)
    axR.set_xticks(range(4)); axR.set_xticklabels(col_lbls, fontsize=8.3, fontweight="bold")
    axR.set_yticks(range(4)); axR.set_yticklabels(row_lbls, fontsize=8.0, fontweight="bold")
    axR.grid(False)
    for r_i in range(4):
        for c_i in range(4):
            val = mat[r_i, c_i]
            txt_col = "#FFFFFF" if (val < -0.35 or val > 0.18) else "#0F172A"
            tag = "\n(WIN)" if (r_i == 1 and c_i == 0) else ("\n(I16)" if (r_i == 3 and c_i == 3) else "")
            axR.text(c_i, r_i, f"{val:+.2f}{tag}", ha="center", va="center", color=txt_col, fontsize=8.0, fontweight="bold" if tag else "normal")
    cbar = plt.colorbar(im, ax=axR, fraction=0.048, pad=0.03)
    cbar.set_label("Train Sharpe", fontsize=8.0)
    axR.set_title("16-Iteration Matrix (ราคาตลาดจริง)")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "real_fig2_pareto_heatmap.png"))
    plt.close()

    # 3) OOS Test Comparison (2022-2025): Real Winner vs Real I16 vs VIX-Proxy I16 vs Baselines
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8.8, 4.7), sharex=True, gridspec_kw={"height_ratios": [2.1, 1.1]})
    m_win = res["test_selected_continue"]["metrics"]
    m_i16_r = res["test_i16_real"]["metrics"]
    m_i16_v = res["vix_proxy_same_period_comparison"]["test_i16_vix"]["metrics"]
    m_spy = res["test_baselines"]["SPY"]
    m_unh = res["test_baselines"]["Unhedged_Short_Straddle"]

    ax1.plot(eq["dt"], eq["real_selected_continue"] / 1000, color=NAVY, lw=2.2, label=f"Real Winner: I06 Straddle 5D+VRP (SR {m_win['sharpe']:+.2f}, MDD {m_win['max_dd']*100:.2f}%)")
    ax1.plot(eq["dt"], eq["real_i16_continue"] / 1000, color=BURG, lw=1.6, label=f"Real I16: Iron Butterfly Band15+VRP (SR {m_i16_r['sharpe']:+.2f}, MDD {m_i16_r['max_dd']*100:.2f}%)")
    ax1.plot(eq["dt"], eq["vix_proxy_i16_continue"] / 1000, color=TEAL, lw=1.3, ls="--", label=f"VIX-Proxy I16 เดิม (ช่วงเดียวกัน, SR {m_i16_v['sharpe']:+.2f})")
    ax1.plot(eq["dt"], eq["baseline_spy"] / 1000, color=TERRA, lw=1.1, alpha=0.8, label=f"Baseline: SPY B&H (SR {m_spy['sharpe']:+.2f}, MDD {m_spy['max_dd']*100:.1f}%)")
    ax1.plot(eq["dt"], eq["baseline_unhedged_real"] / 1000, color=INDIGO, lw=1.0, ls=":", label=f"Baseline: Unhedged Straddle Real (SR {m_unh['sharpe']:+.2f})")
    ax1.axvspan(pd.to_datetime("2022-01-03"), pd.to_datetime("2022-10-31"), color="#64748B", alpha=0.09)
    ax1.axvspan(pd.to_datetime("2025-04-01"), pd.to_datetime("2025-04-30"), color=BURG, alpha=0.11)
    ax1.set_ylabel("Portfolio Equity ($K)")
    ax1.set_title("Out-of-Sample Test (2022–2025): ราคาออปชันจริง (I06, I16) เทียบ VIX-Proxy เดิม และ Baselines")
    ax1.legend(loc="upper left", fontsize=7.3, frameon=True, facecolor="#FAFBFD", edgecolor="#CBD5E1")

    for col, c, ls, lbl in [
        ("real_selected_continue", NAVY, "-", "Real Winner (I06)"),
        ("real_i16_continue", BURG, "-", "Real I16"),
        ("baseline_unhedged_real", INDIGO, ":", "Unhedged Real"),
        ("baseline_spy", TERRA, "-", "SPY B&H"),
    ]:
        dd = (eq[col] / eq[col].cummax() - 1.0) * 100
        ax2.plot(eq["dt"], dd, color=c, ls=ls, lw=1.2, label=lbl)
    k_dd = res["risk_rules"]["kill_dd_limit"] * 100
    ax2.axhline(k_dd, color=BURG, ls="--", lw=1.0, label=f"Kill Rule ({k_dd:.2f}%)")
    ax2.set_ylabel("Drawdown (%)")
    ax2.legend(loc="lower right", fontsize=7.2, ncol=3, frameon=True, facecolor="#FAFBFD", edgecolor="#CBD5E1")
    ax2.xaxis.set_major_locator(mdates.YearLocator(1))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "real_fig3_oos_comparison.png"))
    plt.close()

    # 4) Greek P&L Attribution (Real Options Test)
    ga = res["test_selected_continue"]["greek_attribution"]
    labels = ["Theta\n(Time Decay)", "Gamma\n(Convexity)", "Vega\n(Vol Change)", "Delta\n(Residual)", "Explained\nSum", "Unexplained\n(Higher-Ord)", "Actual\nOpt+Hedge"]
    vals = [ga["theta_pnl"], ga["gamma_pnl"], ga["vega_pnl"], ga["delta_pnl"], ga["explained_sum"], ga["unexplained_net"], ga["actual_opt_hedge_pnl"]]
    cols = [TEAL if v >= 0 else BURG for v in vals[:4]] + [NAVY, SLATE, GOLD]
    fig, ax = plt.subplots(figsize=(8.6, 3.8))
    bars = ax.bar(labels, [v / 1000 for v in vals], color=cols, width=0.56, edgecolor="#0F172A", linewidth=0.4)
    ax.axhline(0, color="#334155", lw=0.9)
    for b, v in zip(bars, vals):
        y = v / 1000
        va = "bottom" if y >= 0 else "top"
        off = 1.3 if y >= 0 else -1.6
        ax.text(b.get_x() + b.get_width() / 2, y + off, f"${v:+,.0f}", ha="center", va=va, fontsize=8.0, fontweight="bold", color="#0F172A")
    ax.set_ylabel("Cumulative P&L ($K)")
    ax.set_title(f"OOS Greek P&L Attribution บนราคาจริง — I06_STR_5D_VRP (Unexplained Daily Abs: {ga['unexplained_abs_pct_of_daily_abs']:.2f}%)")
    ax.set_ylim(min(vals) / 1000 - 8, max(vals) / 1000 + 9)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "real_fig4_greeks_real.png"))
    plt.close()

    # 5) Cost Stress & Crisis Sub-periods
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.0, 3.8), gridspec_kw={"width_ratios": [1.0, 1.15]})
    cs = res["cost_stress"]
    mults = ["0×\n(Mid-Price)", "1×\n(Real Bid-Ask\n+Comm+Hedge)", "2×\n(Stress 2×)"]
    srs = [cs["cost_0x_sharpe"], cs["cost_1x_sharpe"], cs["cost_2x_sharpe"]]
    b1 = ax1.bar(mults, srs, color=[TEAL, NAVY, GOLD], width=0.48, edgecolor="#0F172A", linewidth=0.4)
    ax1.axhline(0.0, color="#334155", lw=0.8)
    ax1.axhline(cs["best_baseline_sharpe"], color=TERRA, ls="--", lw=1.1, label=f"SPY B&H (SR {cs['best_baseline_sharpe']:.2f})")
    for b, v in zip(b1, srs):
        ax1.text(b.get_x() + b.get_width() / 2, v + 0.02, f"{v:+.3f}", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax1.set_ylabel("Test Annualized Sharpe Ratio")
    ax1.set_title(f"Cost Stress (BE vs SR=0: {cs['breakeven_vs_zero_mult']:.2f}×)")
    ax1.set_ylim(0, max(srs + [cs["best_baseline_sharpe"]]) + 0.14)
    ax1.legend(loc="upper right", fontsize=7.6, frameon=True, facecolor="#FAFBFD", edgecolor="#CBD5E1")

    cr = res["crisis_periods"]
    c_names = ["COVID 2020\n(Train)", "Rate Hike 2022\n(Test)", "Tariff Shock\nApr 2025 (Test)"]
    keys = ["COVID_2020_Train", "RateHike_2022_Test", "TariffShock_2025_Test"]
    x = np.arange(len(keys))
    w = 0.25
    s_ret = [cr[k]["strategy_ret"] * 100 for k in keys]
    u_ret = [cr[k]["unhedged_ret"] * 100 for k in keys]
    b_ret = [cr[k]["spy_ret"] * 100 for k in keys]
    ax2.bar(x - w, s_ret, width=w, color=NAVY, label="Real Winner (I06)")
    ax2.bar(x, u_ret, width=w, color=INDIGO, label="Unhedged Real")
    ax2.bar(x + w, b_ret, width=w, color=TERRA, label="SPY B&H")
    ax2.axhline(0, color="#334155", lw=0.8)
    for i_k in range(len(keys)):
        ax2.text(x[i_k] - w, s_ret[i_k] + (0.6 if s_ret[i_k] >= 0 else -1.8), f"{s_ret[i_k]:+.1f}%", ha="center", fontsize=7.2, fontweight="bold", color=NAVY)
        ax2.text(x[i_k] + w, b_ret[i_k] - 1.8, f"{b_ret[i_k]:+.1f}%", ha="center", fontsize=7.2, color=TERRA)
    ax2.set_xticks(x); ax2.set_xticklabels(c_names, fontsize=8.0)
    ax2.set_ylabel("Sub-Period Total Return (%)")
    ax2.set_title("ผลตอบแทนช่วงวิกฤต 3 เหตุการณ์ (ราคาจริง)")
    ax2.set_ylim(-28, 6)
    ax2.legend(loc="lower right", fontsize=7.3, frameon=True, facecolor="#FAFBFD", edgecolor="#CBD5E1")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "real_fig5_cost_crisis_real.png"))
    plt.close()

    # 6) Real Volatility Skew from IV Solver vs Old VIX-Proxy Assumption (2024-07-19, Exp 2024-08-16)
    con = duckdb.connect()
    S_d = demo["demo_underlying_close"]
    r_d = demo["demo_rf_rate"]
    vix_d = demo["demo_vix_pct"]
    chain = con.execute(f"""
        SELECT strike, type, bid, ask, mid, dte, vendor_iv
        FROM '{os.path.join(DATA_DIR, 'spy_options_panel_2015_2025.parquet')}'
        WHERE date = '{demo['demo_contract_date']}' AND expiration = '{demo['demo_expiration']}'
          AND bid > 0.03 AND ask > bid
          AND strike BETWEEN {S_d*0.88} AND {S_d*1.12}
        ORDER BY strike
    """).df()
    # ใช้ OTM Put สำหรับ K <= S และ OTM Call สำหรับ K > S (มาตรฐานสร้าง Volatility Smile)
    otm = chain[((chain["type"] == "put") & (chain["strike"] <= S_d)) | ((chain["type"] == "call") & (chain["strike"] > S_d))].copy()
    otm["iv_sol"] = [
        safe_implied_vol(row.mid, S_d, row.strike, row.dte / 365.0, r_d, row.type) * 100.0
        for row in otm.itertuples(index=False)
    ]
    otm = otm.dropna(subset=["iv_sol"])
    otm["moneyness_pct"] = (otm["strike"] / S_d - 1.0) * 100.0

    fig, ax = plt.subplots(figsize=(8.6, 3.7))
    ax.plot(otm["moneyness_pct"], otm["iv_sol"], color=NAVY, lw=2.0, marker="o", ms=3.2, label="Real Market IV Smile (คำนวณด้วย IV Solver จากราคา Mid จริง)")
    ax.plot(otm["moneyness_pct"], otm["vendor_iv"] * 100, color=SLATE, lw=1.0, ls=":", label="Vendor IV (อ้างอิงจากชุดข้อมูล)")
    # แสดงจุดสมมติฐาน VIX-Proxy เดิม: Put Wing -10% = 1.15*VIX, ATM = 1.0*VIX, Call Wing +10% = 0.95*VIX
    ax.plot([-10, 0, 10], [vix_d * 1.15, vix_d, vix_d * 0.95], color=BURG, lw=1.8, ls="--", marker="s", ms=6.5,
            label=f"สมมติฐาน VIX-Proxy เดิม (Put 1.15×={vix_d*1.15:.1f}%, ATM={vix_d:.1f}%, Call 0.95×={vix_d*0.95:.1f}%)")
    ax.axvline(0, color="#94A3B8", ls=":", lw=0.9)
    # ไฮไลต์ 3 จุดสำคัญ
    put_w = otm.iloc[(otm["moneyness_pct"] - (-10.0)).abs().argsort()[:1]].iloc[0]
    atm_pt = otm.iloc[(otm["moneyness_pct"]).abs().argsort()[:1]].iloc[0]
    ax.annotate(f"Put Wing จริง (-10%)\nIV = {put_w['iv_sol']:.1f}% (~1.74× ATM)", (put_w["moneyness_pct"], put_w["iv_sol"]),
                xytext=(-8.2, put_w["iv_sol"] + 1.5), fontsize=7.8, fontweight="bold", color=NAVY,
                arrowprops=dict(arrowstyle="->", color=NAVY, lw=0.8))
    ax.annotate(f"ATM จริง = {atm_pt['iv_sol']:.1f}%\n(ต่ำกว่า VIX {vix_d:.1f}%)", (atm_pt["moneyness_pct"], atm_pt["iv_sol"]),
                xytext=(1.8, atm_pt["iv_sol"] - 1.5), fontsize=7.8, fontweight="bold", color=TEAL,
                arrowprops=dict(arrowstyle="->", color=TEAL, lw=0.8))
    ax.set_xlabel("Moneyness: (Strike / SPY − 1) × 100 (%)")
    ax.set_ylabel("Implied Volatility (% ต่อปี)")
    ax.set_title(f"Volatility Skew ตลาดจริง (SPY {demo['demo_contract_date']}, Exp {demo['demo_expiration']}, DTE 28d) เทียบสมมติฐาน VIX เดิม")
    ax.legend(loc="upper right", fontsize=7.5, frameon=True, facecolor="#FAFBFD", edgecolor="#CBD5E1")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "real_fig6_skew_solver.png"))
    plt.close()

    print("Generated all 6 real-options research charts in outputs/real_fig*.png")


if __name__ == "__main__":
    main()
