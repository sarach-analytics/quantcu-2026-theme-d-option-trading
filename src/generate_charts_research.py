"""
generate_charts_research.py
สร้างกราฟ 6 รูปโทน Institutional Quantitative Research (สไตล์ AQR / Goldman Sachs Research / JPM):
พื้นหลังขาวนวล #FFFFFF / #FAFBFD · เส้นคม Oxford Navy #0F2537 · Teal #0D9488 · Terracotta #C2410C · Burgundy #BE123C
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(BASE_DIR, "data", "market_data.csv")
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
        "font.size": 9.2,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.titlepad": 10,
        "figure.dpi": 240,
    })


def main():
    df = pd.read_csv(DATA_PATH)
    df["dt"] = pd.to_datetime(df["date"])
    eq = pd.read_csv(os.path.join(OUT_DIR, "test_equity_curves_v2.csv"))
    eq["dt"] = pd.to_datetime(eq["date"])
    with open(os.path.join(OUT_DIR, "results_summary_v2.json"), encoding="utf-8") as f:
        res = json.load(f)

    set_research_style()
    NAVY = "#0F2537"
    TEAL = "#0D9488"
    TERRA = "#C2410C"
    BURG = "#BE123C"
    SLATE = "#64748B"
    INDIGO = "#4338CA"
    GOLD = "#B45309"

    # 1) Pareto Frontier (16 Iterations)
    fig, ax = plt.subplots(figsize=(8.6, 4.4))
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
        size = 165 if name == sel else 65
        edge = TEAL if name == sel else "#FFFFFF"
        lw = 2.4 if name == sel else 0.8
        ax.scatter(x, y, s=size, c=color, marker=marker, edgecolors=edge, linewidths=lw, zorder=5 if name == sel else 3)
        if name in [sel, "I10_IBF_1D_VRP", "I08_STR_band15_VRP", "I03_STR_3D_All", "I05_STR_5D_All"]:
            dx = 0.35 if x < 9.5 else -2.5
            dy = 0.05 if name != "I10_IBF_1D_VRP" else -0.16
            lbl = f"WINNER: {name}\n(SR {y:.2f}, MDD -{x:.2f}%)" if name == sel else f"{name} ({y:.2f})"
            ax.annotate(lbl, (x, y), xytext=(x + dx, y + dy), fontsize=8.0,
                        fontweight="bold" if name == sel else "normal",
                        color=TEAL if name == sel else "#334155",
                        arrowprops=dict(arrowstyle="-", color="#94A3B8", lw=0.7))

    b_spy = res["train_baselines"]["SPY"]
    b_unh = res["train_baselines"]["Unhedged_Short_Straddle"]
    ax.scatter(abs(b_unh["max_dd"]) * 100, b_unh["sharpe"], s=95, c=INDIGO, marker="X", zorder=4, label="Baseline: Unhedged Straddle")
    ax.annotate(f"Unhedged ({b_unh['sharpe']:.2f})", (abs(b_unh["max_dd"]) * 100, b_unh["sharpe"]),
                xytext=(abs(b_unh["max_dd"]) * 100 - 2.3, b_unh["sharpe"] - 0.17), fontsize=7.8, color=INDIGO)

    ax.scatter([], [], c=NAVY, marker="D", s=60, label="Iron Butterfly + VRP/VIX Filter")
    ax.scatter([], [], c=NAVY, marker="o", s=60, label="Iron Butterfly (Always)")
    ax.scatter([], [], c=TERRA, marker="D", s=60, label="ATM Straddle + VRP/VIX Filter")
    ax.scatter([], [], c=TERRA, marker="o", s=60, label="ATM Straddle (Always)")
    ax.axhline(b_spy["sharpe"], color=TERRA, ls="--", lw=1.0, alpha=0.8, label=f"Baseline: SPY B&H (SR {b_spy['sharpe']:.2f}, MDD -33.7%)")

    ax.set_xlabel("Train Max Drawdown Magnitude (%, Lower is Better  ←)")
    ax.set_ylabel("Train Annualized Sharpe Ratio (Higher is Better  ↑)")
    ax.set_title("16-Iteration Pareto Frontier (Train 2015–2021)")
    ax.set_xlim(0.5, 13.0)
    ax.set_ylim(0.55, 2.85)
    ax.legend(loc="upper right", fontsize=7.4, frameon=True, facecolor="#FAFBFD", edgecolor="#CBD5E1")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "res_fig1_pareto.png"))
    plt.close()

    # 2) Heatmap 4x4
    row_keys = [("straddle", "always"), ("straddle", "vrp_regime"), ("iron_butterfly", "always"), ("iron_butterfly", "vrp_regime")]
    row_lbls = ["ATM Straddle\n(Always)", "ATM Straddle\n(VRP > 2%, VIX ≤ 30%)", "Iron Butterfly\n(Always)", "Iron Butterfly\n(VRP > 2%, VIX ≤ 30%)"]
    col_keys = ["5D", "3D", "1D", "band15"]
    col_lbls = ["Weekly\n(5D)", "Every 3D\n(3D)", "Daily\n(1D)", "Delta-Band\n(|Delta| > 15 sh)"]
    mat = np.zeros((4, 4))
    mdd_mat = np.zeros((4, 4))
    for r_i, (st, en) in enumerate(row_keys):
        for c_i, hm in enumerate(col_keys):
            for obj in cfgs.values():
                if obj["structure"] == st and obj["entry_mode"] == en and obj["hedge_mode"] == hm:
                    mat[r_i, c_i] = obj["metrics"]["sharpe"]
                    mdd_mat[r_i, c_i] = obj["metrics"]["max_dd"] * 100

    fig, ax = plt.subplots(figsize=(7.6, 4.2))
    im = ax.imshow(mat, cmap="PuBu", aspect="auto", vmin=0.85, vmax=2.65)
    ax.set_xticks(range(4)); ax.set_xticklabels(col_lbls, fontsize=8.8, fontweight="bold")
    ax.set_yticks(range(4)); ax.set_yticklabels(row_lbls, fontsize=8.5, fontweight="bold")
    ax.grid(False)
    for r_i in range(4):
        for c_i in range(4):
            val = mat[r_i, c_i]
            mdd = mdd_mat[r_i, c_i]
            txt_col = "#0F172A" if val < 1.80 else "#FFFFFF"
            star = " (WIN)" if (r_i == 3 and c_i == 3) else ""
            ax.text(c_i, r_i, f"SR {val:.2f}{star}\n(MDD {mdd:.1f}%)", ha="center", va="center",
                    color=txt_col, fontsize=8.6, fontweight="bold" if (r_i == 3 and c_i == 3) else "normal")
    cbar = plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("Train Sharpe Ratio", color="#334155")
    ax.set_title("16-Iteration Matrix: Structure, Filter & Hedge Rule")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "res_fig2_heatmap.png"))
    plt.close()

    # 3) OOS Test Equity & Drawdown
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8.8, 4.6), sharex=True, gridspec_kw={"height_ratios": [2.2, 1.1]})
    te_m = res["test_selected_continue"]["metrics"]
    ax1.plot(eq["dt"], eq["selected_continue"] / 1000, color=NAVY, lw=2.1, label=f"Winner: I16 IBF + Delta-Band + VRP (SR {te_m['sharpe']:.2f}, MDD {te_m['max_dd']*100:.2f}%)")
    ax1.plot(eq["dt"], eq["baseline_unhedged"] / 1000, color=INDIGO, lw=1.2, ls="--", label=f"Baseline 2: Unhedged Straddle (SR {res['test_baselines']['Unhedged_Short_Straddle']['sharpe']:.2f})")
    ax1.plot(eq["dt"], eq["baseline_spy"] / 1000, color=TERRA, lw=1.2, alpha=0.85, label=f"Baseline 1: SPY Buy-and-Hold (SR {res['test_baselines']['SPY']['sharpe']:.2f}, MDD -24.5%)")
    ax1.axvspan(pd.to_datetime("2022-01-03"), pd.to_datetime("2022-10-31"), color="#64748B", alpha=0.10)
    ax1.axvspan(pd.to_datetime("2025-04-01"), pd.to_datetime("2025-04-30"), color=BURG, alpha=0.12)
    ax1.set_ylabel("Portfolio Equity ($K)")
    ax1.set_title("Out-of-Sample Test (2022–2026): I16 Winner vs. Baselines")
    ax1.legend(loc="upper left", fontsize=7.8, frameon=True, facecolor="#FAFBFD", edgecolor="#CBD5E1")

    for col, c, ls, lbl in [
        ("selected_continue", NAVY, "-", "I16 Winner"),
        ("baseline_unhedged", INDIGO, "--", "Unhedged"),
        ("baseline_spy", TERRA, "-", "SPY B&H"),
    ]:
        dd = (eq[col] / eq[col].cummax() - 1.0) * 100
        ax2.plot(eq["dt"], dd, color=c, ls=ls, lw=1.2, label=lbl)
    k_dd = res["risk_rules"]["kill_dd_limit"] * 100
    ax2.axhline(k_dd, color=BURG, ls=":", lw=1.3, label=f"Kill Rule ({k_dd:.2f}%)")
    ax2.set_ylabel("Drawdown (%)")
    ax2.legend(loc="lower right", fontsize=7.6, ncol=2, frameon=True, facecolor="#FAFBFD", edgecolor="#CBD5E1")
    ax2.xaxis.set_major_locator(mdates.YearLocator(1))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "res_fig3_oos_equity.png"))
    plt.close()

    # 4) Greek P&L Attribution
    ga = res["test_selected_continue"]["greek_attribution"]
    labels = ["Theta\n(Decay)", "Gamma\n(Convexity)", "Vega\n(Vol)", "Delta\n(Residual)", "Explained\nSum", "Unexplained\n(Higher-Ord)", "Actual\nOpt+Hedge"]
    vals = [ga["theta_pnl"], ga["gamma_pnl"], ga["vega_pnl"], ga["delta_pnl"], ga["explained_sum"], ga["unexplained_net"], ga["actual_opt_hedge_pnl"]]
    cols = [TEAL if v >= 0 else BURG for v in vals[:4]] + [NAVY, SLATE, GOLD]
    fig, ax = plt.subplots(figsize=(8.6, 3.9))
    bars = ax.bar(labels, [v / 1000 for v in vals], color=cols, width=0.56, edgecolor="#0F172A", linewidth=0.4)
    ax.axhline(0, color="#334155", lw=0.9)
    for b, v in zip(bars, vals):
        y = v / 1000
        va = "bottom" if y >= 0 else "top"
        off = 1.4 if y >= 0 else -1.6
        ax.text(b.get_x() + b.get_width() / 2, y + off, f"${v:,.0f}", ha="center", va=va, fontsize=8.3, fontweight="bold", color="#0F172A")
    ax.set_ylabel("Cumulative P&L ($K)")
    ax.set_title(f"OOS Greek P&L Attribution (Unexplained Daily Abs: {ga['unexplained_abs_pct_of_daily_abs']:.2f}%)")
    ax.set_ylim(min(vals)/1000 - 12, max(vals)/1000 + 14)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "res_fig4_greeks.png"))
    plt.close()

    # 5) IV vs RV & VRP
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8.8, 4.4), sharex=True, gridspec_kw={"height_ratios": [2.2, 1.0]})
    sub = df.dropna(subset=["rv_21d"])
    ax1.plot(sub["dt"], sub["iv_vix"] * 100, color=NAVY, lw=1.15, label="Implied Volatility (CBOE ^VIX)")
    ax1.plot(sub["dt"], sub["rv_21d"] * 100, color=TERRA, lw=0.95, alpha=0.85, label="Realized Volatility (SPY 21d)")
    ax1.axhline(30, color=BURG, ls=":", lw=1.0, label="VIX Regime Cap (30%)")
    ax1.axvline(pd.to_datetime("2022-01-03"), color="#0F172A", ls="--", lw=1.0, label="Train/Test Split")
    ax1.set_ylabel("Annual Vol (%)")
    ax1.set_title("Implied vs. Realized Volatility & VRP (Positive 84.5% of Days, Avg +3.50 pts)")
    ax1.legend(loc="upper right", fontsize=7.8, frameon=True, facecolor="#FAFBFD", edgecolor="#CBD5E1")
    vrp_p = sub["vrp"] * 100
    ax2.fill_between(sub["dt"], vrp_p, 0, where=(vrp_p >= 0), color=TEAL, alpha=0.45)
    ax2.fill_between(sub["dt"], vrp_p, 0, where=(vrp_p < 0), color=BURG, alpha=0.55)
    ax2.axhline(2.0, color=GOLD, ls=":", lw=0.9)
    ax2.set_ylabel("VRP (%)")
    ax2.xaxis.set_major_locator(mdates.YearLocator(2))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "res_fig5_iv_rv.png"))
    plt.close()

    # 6) Cost Stress & Crisis
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.8, 3.8))
    cs = res["cost_stress"]
    cx = ["0x", "1x Base", "2x Stress", f"Breakeven\n({cs['breakeven_mult']:.2f}x)"]
    cy = [cs["cost_0x_sharpe"], cs["cost_1x_sharpe"], cs["cost_2x_sharpe"], cs["best_baseline_sharpe"]]
    b1 = ax1.bar(cx, cy, color=[TEAL, NAVY, GOLD, INDIGO], width=0.54)
    ax1.axhline(cs["best_baseline_sharpe"], color=INDIGO, ls="--", lw=1.0)
    for b, v in zip(b1, cy):
        ax1.text(b.get_x() + b.get_width()/2, v + 0.04, f"{v:.2f}", ha="center", fontsize=8.5, fontweight="bold", color="#0F172A")
    ax1.set_title("Cost Stress & Breakeven (OOS)")
    ax1.set_ylabel("OOS Sharpe Ratio")
    ax1.set_ylim(0, 1.85)

    cr = res["crisis_periods"]
    c_lbls = ["COVID-19\n(2020 Train)", "Rate-Hike\n(2022 Test)", "Tariff Shock\n(Apr 2025)"]
    s_ret = [cr["COVID_2020_Train"]["strategy_ret"]*100, cr["RateHike_2022_Test"]["strategy_ret"]*100, cr["TariffShock_2025_Test"]["strategy_ret"]*100]
    p_ret = [cr["COVID_2020_Train"]["spy_ret"]*100, cr["RateHike_2022_Test"]["spy_ret"]*100, cr["TariffShock_2025_Test"]["spy_ret"]*100]
    x_pos = np.arange(3)
    w = 0.35
    ax2.bar(x_pos - w/2, s_ret, width=w, color=NAVY, label="I16 Winner")
    ax2.bar(x_pos + w/2, p_ret, width=w, color=TERRA, label="SPY B&H")
    ax2.axhline(0, color="#334155", lw=0.9)
    for i in range(3):
        ax2.text(x_pos[i] - w/2, s_ret[i] + (0.6 if s_ret[i] >= 0 else -1.9), f"{s_ret[i]:+.1f}%", ha="center", fontsize=7.8, fontweight="bold", color=NAVY)
        ax2.text(x_pos[i] + w/2, p_ret[i] + (0.6 if p_ret[i] >= 0 else -1.9), f"{p_ret[i]:+.1f}%", ha="center", fontsize=7.8, fontweight="bold", color=TERRA)
    ax2.set_xticks(x_pos); ax2.set_xticklabels(c_lbls, fontsize=8.3)
    ax2.set_title("Crisis Resilience: Strategy vs. SPY")
    ax2.set_ylabel("Sub-Period Return (%)")
    ax2.set_ylim(-28, 6)
    ax2.legend(loc="lower right", fontsize=7.8, frameon=True, facecolor="#FAFBFD", edgecolor="#CBD5E1")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "res_fig6_cost_crisis.png"))
    plt.close()

    print("Generated all 6 Institutional Research Light charts in outputs/")


if __name__ == "__main__":
    main()
