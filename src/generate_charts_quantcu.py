"""
generate_charts_quantcu.py
สร้างกราฟ 6 รูปในธีมเดียวกับเอกสาร Final Project.pdf (QuantCU Bootcamp 2026):
- พื้นหลังขาวสะอาด #FFFFFF
- พาเลตสีเดียวกับตัวอย่างหน้า 10-11: QuantCU Purple #5B3A70 · Steel Blue #2E75B6 · Warm Orange #D97736 · Crimson #B83254 · Teal #2A8C82
- Output: outputs/quantcu_fig1..6.png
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


def set_quantcu_style():
    for fn in ["IBMPlexSansThai-Regular.ttf", "IBMPlexSansThai-SemiBold.ttf", "IBMPlexSansThai-Bold.ttf"]:
        p = os.path.join(FONT_DIR, fn)
        if os.path.exists(p):
            fm.fontManager.addfont(p)
    plt.rcParams.update({
        "figure.facecolor": "#FFFFFF",
        "axes.facecolor": "#FFFFFF",
        "axes.edgecolor": "#CBD5E1",
        "axes.linewidth": 0.75,
        "axes.labelcolor": "#334155",
        "text.color": "#1E293B",
        "xtick.color": "#475569",
        "ytick.color": "#475569",
        "grid.color": "#E2E8F0",
        "grid.alpha": 0.85,
        "grid.linewidth": 0.55,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "font.sans-serif": ["IBM Plex Sans Thai", "DejaVu Sans"],
        "font.family": "sans-serif",
        "font.size": 9.0,
        "axes.titlesize": 10.5,
        "axes.titleweight": "bold",
        "axes.titlepad": 9,
        "figure.dpi": 240,
    })


def main():
    df = pd.read_csv(DATA_PATH)
    df["dt"] = pd.to_datetime(df["date"])
    eq = pd.read_csv(os.path.join(OUT_DIR, "test_equity_curves_v2.csv"))
    eq["dt"] = pd.to_datetime(eq["date"])
    with open(os.path.join(OUT_DIR, "results_summary_v2.json"), encoding="utf-8") as f:
        res = json.load(f)

    set_quantcu_style()
    PURPLE = "#5B3A70"
    PURPLE_LIGHT = "#8C6BB1"
    BLUE = "#2E75B6"
    ORANGE = "#D97736"
    CRIMSON = "#B83254"
    TEAL = "#2A8C82"
    SLATE = "#64748B"

    # 1) IV vs RV & VRP
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8.4, 4.1), sharex=True, gridspec_kw={"height_ratios": [2.2, 1.0]})
    sub = df.dropna(subset=["rv_21d"])
    ax1.plot(sub["dt"], sub["iv_vix"] * 100, color=PURPLE, lw=1.25, label="Implied Volatility (CBOE ^VIX)")
    ax1.plot(sub["dt"], sub["rv_21d"] * 100, color=ORANGE, lw=0.95, alpha=0.88, label="Realized Volatility (SPY 21 วัน)")
    ax1.axhline(30, color=CRIMSON, ls=":", lw=1.0, label="เกณฑ์ VIX ≤ 30%")
    ax1.axvline(pd.to_datetime("2022-01-03"), color="#334155", ls="--", lw=1.0, label="เริ่มช่วง Test (ม.ค. 2022)")
    ax1.set_ylabel("ความผันผวนต่อปี (%)")
    ax1.set_title("Implied Volatility (^VIX) เทียบ Realized Volatility (SPY 21 วัน) และ VRP ปี 2015–2026", color=PURPLE)
    ax1.legend(loc="upper right", fontsize=7.6, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")
    vrp_p = sub["vrp"] * 100
    ax2.fill_between(sub["dt"], vrp_p, 0, where=(vrp_p >= 0), color=PURPLE_LIGHT, alpha=0.45, label="VRP > 0")
    ax2.fill_between(sub["dt"], vrp_p, 0, where=(vrp_p < 0), color=CRIMSON, alpha=0.50, label="VRP < 0")
    ax2.axhline(2.0, color=BLUE, ls=":", lw=0.9, label="เกณฑ์เข้า VRP > 2%")
    ax2.set_ylabel("VRP (%)")
    ax2.xaxis.set_major_locator(mdates.YearLocator(2))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "quantcu_fig1_iv_rv.png"))
    plt.close()

    # 2) Pareto Frontier (16 Configurations)
    fig, ax = plt.subplots(figsize=(8.4, 4.1))
    ax.grid(True, axis="both", color="#E2E8F0", lw=0.55)
    cfgs = res["train_configs"]
    sel = res["selected_config"]
    for name, obj in cfgs.items():
        m = obj["metrics"]
        x = abs(m["max_dd"]) * 100
        y = m["sharpe"]
        is_ibf = obj["structure"] == "iron_butterfly"
        is_vrp = obj["entry_mode"] == "vrp_regime"
        color = PURPLE if is_ibf else ORANGE
        marker = "D" if is_vrp else "o"
        size = 155 if name == sel else 60
        edge = BLUE if name == sel else "#FFFFFF"
        lw = 2.2 if name == sel else 0.8
        ax.scatter(x, y, s=size, c=color, marker=marker, edgecolors=edge, linewidths=lw, zorder=5 if name == sel else 3)
        if name in [sel, "I10_IBF_1D_VRP", "I08_STR_band15_VRP", "I03_STR_3D_All", "I05_STR_5D_All"]:
            dx = 0.35 if x < 9.5 else -2.5
            dy = 0.05 if name != "I10_IBF_1D_VRP" else -0.17
            lbl = f"เลือก: {name}\n(SR {y:.2f}, MDD -{x:.2f}%)" if name == sel else f"{name} ({y:.2f})"
            ax.annotate(lbl, (x, y), xytext=(x + dx, y + dy), fontsize=7.8,
                        fontweight="bold" if name == sel else "normal",
                        color=PURPLE if name == sel else "#334155",
                        arrowprops=dict(arrowstyle="-", color="#94A3B8", lw=0.7))

    b_spy = res["train_baselines"]["SPY"]
    b_unh = res["train_baselines"]["Unhedged_Short_Straddle"]
    ax.scatter(abs(b_unh["max_dd"]) * 100, b_unh["sharpe"], s=90, c=BLUE, marker="X", zorder=4, label="Baseline: Unhedged Straddle")
    ax.annotate(f"Unhedged ({b_unh['sharpe']:.2f})", (abs(b_unh["max_dd"]) * 100, b_unh["sharpe"]),
                xytext=(abs(b_unh["max_dd"]) * 100 - 2.3, b_unh["sharpe"] - 0.17), fontsize=7.6, color=BLUE)

    ax.scatter([], [], c=PURPLE, marker="D", s=55, label="Iron Butterfly + VRP/VIX Filter")
    ax.scatter([], [], c=PURPLE, marker="o", s=55, label="Iron Butterfly (Always)")
    ax.scatter([], [], c=ORANGE, marker="D", s=55, label="ATM Straddle + VRP/VIX Filter")
    ax.scatter([], [], c=ORANGE, marker="o", s=55, label="ATM Straddle (Always)")
    ax.axhline(b_spy["sharpe"], color=ORANGE, ls="--", lw=1.0, alpha=0.85, label=f"Baseline: SPY B&H (SR {b_spy['sharpe']:.2f}, MDD -33.7%)")

    ax.set_xlabel("ขนาด Max Drawdown ช่วง Train (%, ยิ่งน้อยยิ่งดี ←)")
    ax.set_ylabel("Sharpe Ratio ช่วง Train (ยิ่งสูงยิ่งดี ↑)")
    ax.set_title("เปรียบเทียบ Sharpe Ratio และ Max Drawdown ของทั้ง 16 Configurations (ช่วง Train 2015–2021)", color=PURPLE)
    ax.set_xlim(0.5, 13.0)
    ax.set_ylim(0.55, 2.85)
    ax.legend(loc="upper right", fontsize=7.3, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "quantcu_fig2_pareto.png"))
    plt.close()

    # 3) Heatmap 4x4 (Purples colormap matching QuantCU theme)
    row_keys = [("straddle", "always"), ("straddle", "vrp_regime"), ("iron_butterfly", "always"), ("iron_butterfly", "vrp_regime")]
    row_lbls = ["ATM Straddle\n(Always)", "ATM Straddle\n(VRP>2%, VIX≤30%)", "Iron Butterfly\n(Always)", "Iron Butterfly\n(VRP>2%, VIX≤30%)"]
    col_keys = ["5D", "3D", "1D", "band15"]
    col_lbls = ["รายสัปดาห์\n(5D)", "ทุก 3 วัน\n(3D)", "รายวัน\n(1D)", "Delta-Band\n(|Delta| > 15 หุ้น)"]
    mat = np.zeros((4, 4))
    mdd_mat = np.zeros((4, 4))
    for r_i, (st, en) in enumerate(row_keys):
        for c_i, hm in enumerate(col_keys):
            for obj in cfgs.values():
                if obj["structure"] == st and obj["entry_mode"] == en and obj["hedge_mode"] == hm:
                    mat[r_i, c_i] = obj["metrics"]["sharpe"]
                    mdd_mat[r_i, c_i] = obj["metrics"]["max_dd"] * 100

    fig, ax = plt.subplots(figsize=(7.6, 3.9))
    im = ax.imshow(mat, cmap="Purples", aspect="auto", vmin=0.85, vmax=2.65)
    ax.set_xticks(range(4)); ax.set_xticklabels(col_lbls, fontsize=8.5, fontweight="bold")
    ax.set_yticks(range(4)); ax.set_yticklabels(row_lbls, fontsize=8.2, fontweight="bold")
    ax.grid(False)
    for r_i in range(4):
        for c_i in range(4):
            val = mat[r_i, c_i]
            mdd = mdd_mat[r_i, c_i]
            txt_col = "#1E293B" if val < 1.80 else "#FFFFFF"
            star = " (เลือก)" if (r_i == 3 and c_i == 3) else ""
            ax.text(c_i, r_i, f"SR {val:.2f}{star}\n(MDD {mdd:.1f}%)", ha="center", va="center",
                    color=txt_col, fontsize=8.4, fontweight="bold" if (r_i == 3 and c_i == 3) else "normal")
    cbar = plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("Sharpe Ratio ช่วง Train", color="#334155")
    ax.set_title("ตารางความร้อน (Heatmap) เปรียบเทียบ Sharpe Ratio ครบ 16 Configurations (ช่วง Train)", color=PURPLE)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "quantcu_fig3_heatmap.png"))
    plt.close()

    # 4) OOS Test Equity & Drawdown (matching page 10 style: Purple / Orange / Blue + open circle kill rule)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8.4, 4.4), sharex=True, gridspec_kw={"height_ratios": [2.2, 1.1]})
    te_m = res["test_selected_continue"]["metrics"]
    ax1.plot(eq["dt"], eq["selected_continue"] / 1000, color=PURPLE, lw=2.0,
             label=f"{sel} (เลือก · SR {te_m['sharpe']:.2f}, MDD {te_m['max_dd']*100:.2f}%)")
    ax1.plot(eq["dt"], eq["baseline_unhedged"] / 1000, color=ORANGE, lw=1.3, ls="--",
             label=f"Unhedged Straddle (SR {res['test_baselines']['Unhedged_Short_Straddle']['sharpe']:.2f})")
    ax1.plot(eq["dt"], eq["baseline_spy"] / 1000, color=BLUE, lw=1.3, alpha=0.9,
             label=f"SPY Buy-and-Hold (SR {res['test_baselines']['SPY']['sharpe']:.2f}, MDD -24.5%)")
    ax1.axvspan(pd.to_datetime("2022-01-03"), pd.to_datetime("2022-10-31"), color="#64748B", alpha=0.09)
    ax1.axvspan(pd.to_datetime("2025-04-01"), pd.to_datetime("2025-04-30"), color=CRIMSON, alpha=0.10)

    # Mark Kill Rule point like Page 10 of Final Project.pdf
    kill_dt = pd.to_datetime(res["test_selected_kill"]["kill_date"])
    kill_row = eq.loc[eq["dt"] == kill_dt]
    if not kill_row.empty:
        ky = kill_row["selected_continue"].iloc[0] / 1000
        ax1.scatter([kill_dt], [ky], s=48, facecolors="#FFFFFF", edgecolors=PURPLE, linewidths=1.6, zorder=6)
        ax1.annotate("kill rule ทำงาน ก.ย. 2022", (kill_dt, ky),
                     xytext=(kill_dt + pd.Timedelta(days=60), ky - 11),
                     fontsize=7.6, color=PURPLE,
                     arrowprops=dict(arrowstyle="-", color=PURPLE, lw=0.8))

    ax1.set_ylabel("มูลค่าพอร์ต ($K)")
    ax1.set_title("มูลค่าพอร์ตและ Drawdown ช่วง Test (2022–2026) หลังหักต้นทุน เทียบกับ Baselines", color=PURPLE)
    ax1.legend(loc="upper left", fontsize=7.6, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")

    for col, c, ls, lbl in [
        ("selected_continue", PURPLE, "-", "แบบที่เลือก (I16)"),
        ("baseline_unhedged", ORANGE, "--", "Unhedged"),
        ("baseline_spy", BLUE, "-", "SPY B&H"),
    ]:
        dd = (eq[col] / eq[col].cummax() - 1.0) * 100
        ax2.plot(eq["dt"], dd, color=c, ls=ls, lw=1.25, label=lbl)
    k_dd = res["risk_rules"]["kill_dd_limit"] * 100
    ax2.axhline(k_dd, color=CRIMSON, ls=":", lw=1.2, label=f"Kill Rule ({k_dd:.2f}%)")
    ax2.set_ylabel("Drawdown (%)")
    ax2.legend(loc="lower right", fontsize=7.4, ncol=2, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")
    ax2.xaxis.set_major_locator(mdates.YearLocator(1))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "quantcu_fig4_oos_equity.png"))
    plt.close()

    # 5) Cost Stress & Crisis
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.4, 3.6))
    cs = res["cost_stress"]
    cx = ["0×", "1× ฐาน", "2× Stress", f"จุดคุ้มทุน\n({cs['breakeven_mult']:.2f}×)"]
    cy = [cs["cost_0x_sharpe"], cs["cost_1x_sharpe"], cs["cost_2x_sharpe"], cs["best_baseline_sharpe"]]
    b1 = ax1.bar(cx, cy, color=[PURPLE_LIGHT, PURPLE, ORANGE, BLUE], width=0.52)
    ax1.axhline(cs["best_baseline_sharpe"], color=BLUE, ls="--", lw=1.0)
    for b, v in zip(b1, cy):
        ax1.text(b.get_x() + b.get_width()/2, v + 0.04, f"{v:.2f}", ha="center", fontsize=8.3, fontweight="bold", color="#1E293B")
    ax1.set_title("ทดสอบความอ่อนไหวต่อต้นทุน (ช่วง Test)", color=PURPLE)
    ax1.set_ylabel("Sharpe Ratio ช่วง Test")
    ax1.set_ylim(0, 1.85)

    cr = res["crisis_periods"]
    c_lbls = ["COVID-19\n(2020 Train)", "ดอกเบี้ยขาขึ้น\n(2022 Test)", "Tariff Shock\n(เม.ย. 2025)"]
    s_ret = [cr["COVID_2020_Train"]["strategy_ret"]*100, cr["RateHike_2022_Test"]["strategy_ret"]*100, cr["TariffShock_2025_Test"]["strategy_ret"]*100]
    p_ret = [cr["COVID_2020_Train"]["spy_ret"]*100, cr["RateHike_2022_Test"]["spy_ret"]*100, cr["TariffShock_2025_Test"]["spy_ret"]*100]
    x_pos = np.arange(3)
    w = 0.35
    ax2.bar(x_pos - w/2, s_ret, width=w, color=PURPLE, label="แบบที่เลือก (I16)")
    ax2.bar(x_pos + w/2, p_ret, width=w, color=BLUE, label="SPY B&H")
    ax2.axhline(0, color="#334155", lw=0.85)
    for i in range(3):
        ax2.text(x_pos[i] - w/2, s_ret[i] + (0.6 if s_ret[i] >= 0 else -1.9), f"{s_ret[i]:+.1f}%", ha="center", fontsize=7.6, fontweight="bold", color=PURPLE)
        ax2.text(x_pos[i] + w/2, p_ret[i] + (0.6 if p_ret[i] >= 0 else -1.9), f"{p_ret[i]:+.1f}%", ha="center", fontsize=7.6, fontweight="bold", color=BLUE)
    ax2.set_xticks(x_pos); ax2.set_xticklabels(c_lbls, fontsize=8.0)
    ax2.set_title("ผลตอบแทนช่วงวิกฤตเทียบกับ SPY", color=PURPLE)
    ax2.set_ylabel("ผลตอบแทนช่วงวิกฤต (%)")
    ax2.set_ylim(-28, 6)
    ax2.legend(loc="lower right", fontsize=7.5, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "quantcu_fig5_cost_crisis.png"))
    plt.close()

    # 6) Greek P&L Attribution
    ga = res["test_selected_continue"]["greek_attribution"]
    labels = ["Theta\n(เวลา)", "Gamma\n(ความโค้ง)", "Vega\n(Vol)", "Delta\n(คงเหลือ)", "รวมอธิบายได้", "อธิบายไม่ได้\n(อันดับสูง)", "P&L จริง\n(Opt+Hedge)"]
    vals = [ga["theta_pnl"], ga["gamma_pnl"], ga["vega_pnl"], ga["delta_pnl"], ga["explained_sum"], ga["unexplained_net"], ga["actual_opt_hedge_pnl"]]
    cols = [TEAL if v >= 0 else CRIMSON for v in vals[:4]] + [PURPLE, SLATE, BLUE]
    fig, ax = plt.subplots(figsize=(8.4, 3.7))
    bars = ax.bar(labels, [v / 1000 for v in vals], color=cols, width=0.54, edgecolor="#1E293B", linewidth=0.35)
    ax.axhline(0, color="#334155", lw=0.85)
    for b, v in zip(bars, vals):
        y = v / 1000
        va = "bottom" if y >= 0 else "top"
        off = 1.4 if y >= 0 else -1.7
        ax.text(b.get_x() + b.get_width() / 2, y + off, f"${v:,.0f}", ha="center", va=va, fontsize=8.0, fontweight="bold", color="#1E293B")
    ax.set_ylabel("กำไร-ขาดทุนสะสม ($K)")
    ax.set_title(f"การแยก P&L ตาม Greeks ช่วง Test (ส่วนที่อธิบายไม่ได้รายวัน: {ga['unexplained_abs_pct_of_daily_abs']:.2f}%)", color=PURPLE)
    ax.set_ylim(min(vals)/1000 - 12, max(vals)/1000 + 14)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "quantcu_fig6_greeks.png"))
    plt.close()

    print("Generated all 6 QuantCU-theme charts in outputs/")


if __name__ == "__main__":
    main()
