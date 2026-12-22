"""
build_report_v5.py
สร้างรายงาน Final Project ธีม D: Option Trading ฉบับสมบูรณ์ v5
- ต่อยอดดีไซน์ Institutional Quantitative Research Paper (IBM Plex Sans Thai + IBM Plex Mono) จาก v4
- เพิ่มการอ้างอิงบทเรียน (Module 01–02, 03, 05, 06, 07, 12, 13) และ "เหตุผลที่เลือกใช้วิธีนี้ (Why this, not alternatives)"
  แทรกในทุกหัวข้อสำคัญ + ตาราง Course-to-Design Rationale Map ฉบับเต็มสำหรับตอบคำถามกรรมการ
- Output: report/QuantCU_2026_Final_Project_Theme_D_Final.pdf
"""
import json
import os

import pandas as pd
import weasyprint

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUT_DIR = os.path.join(BASE_DIR, "outputs")
REP_DIR = os.path.join(BASE_DIR, "report")
FONT_DIR = os.path.join(REP_DIR, "fonts_research")


def pct(x: float, sign: bool = False) -> str:
    return f"{x*100:+.2f}%" if sign else f"{x*100:.2f}%"


def main():
    with open(os.path.join(OUT_DIR, "results_summary_v2.json"), encoding="utf-8") as f:
        res = json.load(f)
    with open(os.path.join(DATA_DIR, "metadata.json"), encoding="utf-8") as f:
        meta = json.load(f)
    df = pd.read_csv(os.path.join(DATA_DIR, "market_data.csv"))
    df_vrp = df.dropna(subset=["vrp"])
    vrp_mean = df_vrp["vrp"].mean() * 100
    vrp_pos_pct = (df_vrp["vrp"] > 0).mean() * 100

    v = res["verification"]
    bc = v["benchmark_contract"]
    sel = res["selected_config"]
    tr_sel = res["train_configs"][sel]
    tr_spy = res["train_baselines"]["SPY"]
    tr_unh = res["train_baselines"]["Unhedged_Short_Straddle"]
    te_cont = res["test_selected_continue"]
    te_kill = res["test_selected_kill"]
    te_spy = res["test_baselines"]["SPY"]
    te_unh = res["test_baselines"]["Unhedged_Short_Straddle"]
    ga = te_cont["greek_attribution"]
    dsr_tr = res["dsr"]["train"]
    dsr_te = res["dsr"]["test"]
    cs = res["cost_stress"]
    la = res["lookahead_test"]
    cr = res["crisis_periods"]
    rr = res["risk_rules"]

    struct_map = {"straddle": "ATM Straddle", "iron_butterfly": "Iron Butterfly (±10%)"}
    hedge_map = {
        "1D": "ทุกวัน (1D)",
        "3D": "ทุก 3 วัน (3D)",
        "5D": "รายสัปดาห์ (5D)",
        "band15": "Delta-Band |Δ|>15",
    }
    entry_map = {"always": "Always Short", "vrp_regime": "VRP>2% & VIX≤30%"}

    cfg_rows_html = ""
    for k, obj in res["train_configs"].items():
        m = obj["metrics"]
        mark = ' <span class="badge-win">★</span>' if k == sel else ""
        cfg_rows_html += f"""
        <tr{' class="highlight"' if k == sel else ''}>
          <td class="mono">{k}{mark}</td>
          <td>{struct_map[obj['structure']]}</td>
          <td>{hedge_map[obj['hedge_mode']]}</td>
          <td>{entry_map[obj['entry_mode']]}</td>
          <td class="num">{m['sharpe']:+.3f}</td>
          <td class="num">{pct(m['cagr'], True)}</td>
          <td class="num">{pct(m['ann_vol'])}</td>
          <td class="num">{pct(m['max_dd'])}</td>
          <td class="num">{obj['total_hedges']:,}</td>
          <td class="num">${obj['total_costs']:,.0f}</td>
        </tr>"""

    i01 = res["train_configs"]["I01_STR_1D_All"]
    i09 = res["train_configs"]["I09_IBF_1D_All"]
    i10 = res["train_configs"]["I10_IBF_1D_VRP"]
    i16 = res["train_configs"]["I16_IBF_band15_VRP"]

    sample_rows_html = ""
    for row in te_cont["sample_cycle"]:
        is_key = (
            row["day"] == 0
            or row["days_left"] == 0
            or row["note"] == "Rebalance"
            or row["date"] == "2024-08-05"
        )
        if is_key:
            hl = ' class="shock-row"' if row["date"] == "2024-08-05" else ""
            note_txt = row["note"]
            if row["date"] == "2024-08-05":
                note_txt = "Hold · VIX 38.57% (ปีก IBF กันหางลบ)"
            sample_rows_html += f"""
            <tr{hl}>
              <td class="num">{row['day']}</td>
              <td class="mono">{row['date']}</td>
              <td class="num">${row['spy']:.2f}</td>
              <td class="num">{row['iv_pct']:.2f}%</td>
              <td class="num">{row['days_left']}</td>
              <td class="num">{row['opt_delta_pre']:+.2f}</td>
              <td class="num">{row['hedge_shares_trade']:+.0f}</td>
              <td class="num">${row['hedge_price']:.2f}</td>
              <td class="num">${row['hedge_cost']:.2f}</td>
              <td class="num">{row['residual_delta']:+.2f}</td>
              <td>{note_txt}</td>
            </tr>"""

    n_test_days = te_cont["metrics"]["n_days"]
    n_train_days = tr_sel["metrics"]["n_days"]
    la_diff = la["winner_lookahead_sr"] - la["winner_normal_sr"]

    html = f"""<!DOCTYPE html>
<html lang="th">
<head>
<meta charset="utf-8" />
<style>
@font-face {{
  font-family: 'IBM Plex Sans Thai';
  src: url('file://{FONT_DIR}/IBMPlexSansThai-Regular.ttf') format('truetype');
  font-weight: 400; font-style: normal;
}}
@font-face {{
  font-family: 'IBM Plex Sans Thai';
  src: url('file://{FONT_DIR}/IBMPlexSansThai-Medium.ttf') format('truetype');
  font-weight: 500; font-style: normal;
}}
@font-face {{
  font-family: 'IBM Plex Sans Thai';
  src: url('file://{FONT_DIR}/IBMPlexSansThai-SemiBold.ttf') format('truetype');
  font-weight: 600; font-style: normal;
}}
@font-face {{
  font-family: 'IBM Plex Sans Thai';
  src: url('file://{FONT_DIR}/IBMPlexSansThai-Bold.ttf') format('truetype');
  font-weight: 700; font-style: normal;
}}
@font-face {{
  font-family: 'IBM Plex Mono';
  src: url('file://{FONT_DIR}/IBMPlexMono-Regular.ttf') format('truetype');
  font-weight: 400; font-style: normal;
}}
@font-face {{
  font-family: 'IBM Plex Mono';
  src: url('file://{FONT_DIR}/IBMPlexMono-SemiBold.ttf') format('truetype');
  font-weight: 600; font-style: normal;
}}

@page {{
  size: A4;
  margin: 19mm 18.5mm 18.5mm 18.5mm;
  @top-left {{
    content: "QUANTCU BOOTCAMP 2026  ·  THEME D: OPTION TRADING";
    font-family: 'IBM Plex Mono', monospace;
    font-size: 7.5pt;
    color: #64748b;
    letter-spacing: 0.4px;
  }}
  @top-right {{
    content: "QUANTITATIVE RESEARCH REPORT";
    font-family: 'IBM Plex Mono', monospace;
    font-size: 7.5pt;
    color: #0d9488;
    font-weight: 600;
  }}
  @bottom-left {{
    content: "Volatility Risk Premium & Adaptive Delta-Band Hedging (SPY 2015–2026)";
    font-family: 'IBM Plex Sans Thai', sans-serif;
    font-size: 8pt;
    color: #94a3b8;
  }}
  @bottom-right {{
    content: counter(page);
    font-family: 'IBM Plex Mono', monospace;
    font-size: 8.5pt;
    font-weight: 600;
    color: #0f2537;
  }}
}}
@page :first {{
  margin: 0;
  @top-left {{ content: none; }}
  @top-right {{ content: none; }}
  @bottom-left {{ content: none; }}
  @bottom-right {{ content: none; }}
}}

body {{
  font-family: 'IBM Plex Sans Thai', sans-serif;
  font-size: 9.7pt;
  line-height: 1.5;
  color: #1e293b;
  margin: 0;
}}

code, .mono {{
  font-family: 'IBM Plex Mono', monospace;
  font-size: 8.3pt;
}}
code {{
  background: #f1f5f9;
  color: #0f2537;
  padding: 1px 4px;
  border-radius: 3px;
  font-weight: 600;
}}

/* Module Citation Pill */
.mod-pill {{
  display: inline-block;
  font-family: 'IBM Plex Mono', monospace;
  font-size: 7.4pt;
  font-weight: 600;
  color: #0f766e;
  background: #e6f7f5;
  border: 0.6px solid #99f6e4;
  padding: 1px 6px;
  border-radius: 99px;
  vertical-align: middle;
  margin-left: 6px;
  letter-spacing: 0.2px;
}}

/* Rationale Callout */
.why-box {{
  background: #f8fafc;
  border: 1px solid #cbd5e1;
  border-left: 3.5px solid #0f2537;
  border-radius: 5px;
  padding: 7px 11px;
  margin: 6px 0 9px 0;
  font-size: 9pt;
  line-height: 1.46;
  page-break-inside: avoid;
}}
.why-box .why-title {{
  font-family: 'IBM Plex Mono', monospace;
  font-size: 7.8pt;
  font-weight: 600;
  color: #0d9488;
  letter-spacing: 0.5px;
  margin-bottom: 3px;
}}

/* Institutional Magazine Cover Page */
.cover {{
  page-break-after: always;
  width: 210mm;
  height: 297mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  background: #fafbfd;
  box-sizing: border-box;
}}
.cover-hero {{
  background: #0f2537;
  color: #ffffff;
  padding: 25mm 22mm 19mm 22mm;
  border-bottom: 4px solid #0d9488;
}}
.cover-eyebrow {{
  font-family: 'IBM Plex Mono', monospace;
  font-size: 9pt;
  font-weight: 600;
  color: #5eead4;
  letter-spacing: 1.4px;
  margin-bottom: 7mm;
}}
.cover-hero h1 {{
  font-size: 22pt;
  font-weight: 700;
  line-height: 1.28;
  margin: 0 0 6mm 0;
  color: #ffffff;
}}
.cover-hero .en-sub {{
  font-size: 11.5pt;
  font-weight: 400;
  color: #cbd5e1;
  line-height: 1.45;
  margin: 0;
}}
.cover-body {{
  padding: 13mm 22mm 15mm 22mm;
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}}
.cover-kpis {{
  display: flex;
  gap: 5mm;
  margin-bottom: 9mm;
}}
.ckpi {{
  flex: 1;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-top: 3px solid #0d9488;
  border-radius: 6px;
  padding: 4.5mm 5mm;
}}
.ckpi.navy {{ border-top-color: #0f2537; }}
.ckpi .v {{
  font-family: 'IBM Plex Mono', monospace;
  font-size: 18pt;
  font-weight: 600;
  color: #0f2537;
  line-height: 1.1;
}}
.ckpi .l {{
  font-size: 8.5pt;
  color: #64748b;
  margin-top: 2mm;
}}
.cover-abstract {{
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-left: 3.5px solid #0f2537;
  border-radius: 6px;
  padding: 6mm 7mm;
  margin-bottom: 9mm;
}}
.cover-abstract .ab-title {{
  font-family: 'IBM Plex Mono', monospace;
  font-size: 8.5pt;
  font-weight: 600;
  color: #0d9488;
  letter-spacing: 0.8px;
  margin-bottom: 2.5mm;
}}
.cover-abstract p {{
  font-size: 9.4pt;
  line-height: 1.5;
  color: #334155;
  margin: 0;
}}
.cover-meta {{
  border-top: 1.5px solid #0f2537;
  padding-top: 5mm;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 2.5mm 8mm;
  font-size: 9pt;
  color: #334155;
}}
.cover-meta div strong {{
  color: #0f2537;
  font-weight: 600;
}}

/* Section Headings */
h2 {{
  font-size: 12.6pt;
  font-weight: 700;
  color: #0f2537;
  border-bottom: 1.5px solid #0f2537;
  padding-bottom: 3px;
  margin: 15px 0 8px 0;
  page-break-after: avoid;
}}
h2 .num-tag {{
  font-family: 'IBM Plex Mono', monospace;
  color: #0d9488;
  margin-right: 6px;
}}
h3 {{
  font-size: 10.4pt;
  font-weight: 600;
  color: #0f2537;
  margin: 10px 0 4px 0;
  page-break-after: avoid;
}}
p {{
  margin: 0 0 6.5px 0;
  text-align: justify;
}}
ul, ol {{
  margin: 3px 0 7px 0;
  padding-left: 18px;
}}
li {{
  margin-bottom: 3px;
}}

/* Callout Boxes */
.exec-box {{
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-left: 3.5px solid #0d9488;
  border-radius: 5px;
  padding: 9px 13px;
  margin: 6px 0 9px 0;
}}
.warn-box {{
  background: #fff1f2;
  border: 1px solid #fecdd3;
  border-left: 3.5px solid #be123c;
  border-radius: 5px;
  padding: 8px 13px;
  margin: 7px 0 9px 0;
}}

/* Inline KPI Strip */
.kpi-strip {{
  display: flex;
  gap: 8px;
  margin: 7px 0 10px 0;
  page-break-inside: avoid;
}}
.kpi-card {{
  flex: 1;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-top: 2.5px solid #0d9488;
  border-radius: 5px;
  padding: 6px 9px;
}}
.kpi-card.navy {{ border-top-color: #0f2537; }}
.kpi-card .k-val {{
  font-family: 'IBM Plex Mono', monospace;
  font-size: 12.8pt;
  font-weight: 600;
  color: #0f2537;
  line-height: 1.15;
}}
.kpi-card .k-lbl {{
  font-size: 7.7pt;
  color: #64748b;
  margin-top: 2px;
}}

/* Booktabs Institutional Tables */
table {{
  width: 100%;
  border-collapse: collapse;
  margin: 6px 0 9px 0;
  font-size: 8.2pt;
  line-height: 1.35;
  page-break-inside: avoid;
  border-top: 1.5px solid #0f2537;
  border-bottom: 1.5px solid #0f2537;
}}
th {{
  background: #f8fafc;
  color: #0f2537;
  font-weight: 600;
  padding: 5px 6px;
  text-align: left;
  border-bottom: 1px solid #0f2537;
}}
td {{
  padding: 4px 6px;
  border-bottom: 0.5px solid #e2e8f0;
  vertical-align: top;
}}
tr:nth-child(even) {{ background: #fbfcfd; }}
tr.highlight {{
  background: #ecfdf5 !important;
  font-weight: 600;
}}
tr.shock-row {{
  background: #fff1f2 !important;
  font-weight: 600;
}}
td.num, th.num {{
  text-align: right;
  font-family: 'IBM Plex Mono', monospace;
  font-size: 7.9pt;
}}
.badge-win {{
  color: #0d9488;
  font-weight: 700;
}}

/* Figures */
.fig {{
  text-align: center;
  margin: 7px 0 10px 0;
  page-break-inside: avoid;
}}
.fig img {{
  width: 96%;
  max-height: 100mm;
  object-fit: contain;
  border: 0.75px solid #e2e8f0;
  border-radius: 4px;
}}
.fig .cap {{
  font-size: 8.1pt;
  color: #475569;
  margin-top: 3.5px;
}}

.page-break {{ page-break-before: always; }}
.ref-list {{ font-size: 8.7pt; line-height: 1.48; color: #334155; }}
</style>
</head>
<body>

<!-- COVER PAGE -->
<div class="cover">
  <div class="cover-hero">
    <div class="cover-eyebrow">QUANTCU BOOTCAMP 2026  ·  FINAL PROJECT  ·  THEME D: OPTION TRADING</div>
    <h1>การเก็บเกี่ยว Volatility Risk Premium ด้วยกลยุทธ์ Short Iron Butterfly แบบ Adaptive Delta-Band Hedge บนดัชนี S&amp;P 500</h1>
    <p class="en-sub">Harvesting the Volatility Risk Premium via Regime-Filtered, Delta-Band Hedged Iron Butterflies on SPY (2015–2026)</p>
  </div>

  <div class="cover-body">
    <div>
      <div class="cover-kpis">
        <div class="ckpi">
          <div class="v">{te_cont['metrics']['sharpe']:+.2f}</div>
          <div class="l">OOS Test Sharpe (3.4× SPY)</div>
        </div>
        <div class="ckpi">
          <div class="v">{pct(te_cont['metrics']['max_dd'])}</div>
          <div class="l">OOS Max Drawdown</div>
        </div>
        <div class="ckpi navy">
          <div class="v">{cs['breakeven_mult']:.2f}×</div>
          <div class="l">Breakeven Cost</div>
        </div>
        <div class="ckpi navy">
          <div class="v">6 บทหลัก</div>
          <div class="l">Course Modules Applied</div>
        </div>
      </div>

      <div class="cover-abstract">
        <div class="ab-title">RESEARCH ABSTRACT</div>
        <p>งานวิจัยนี้บูรณาการองค์ความรู้หลักจาก <strong>QuantCU BootCamp 2026</strong> (บท 01–02, 03, 05, 06, 07, 12 และ 13) เพื่อทดสอบการเก็บเกี่ยว Volatility Risk Premium (VRP) บน <code>SPY</code> ปี 2015–2026 โดยเปรียบเทียบ 16 Configurations ในช่วง Train (2015–2021) ครอบคลุม 3 มิติ (โครงสร้างออปชัน, วิธี Delta Hedge และกฎคัดจังหวะด้วย VRP/VIX) แล้วเลือกผู้ชนะเพียง 1 เดียวคือ <code>{sel}</code> ไปรันครั้งเดียวในช่วง Out-of-Sample Test (2022–2026) ได้ Sharpe <strong>{te_cont['metrics']['sharpe']:+.3f}</strong>, Max DD <strong>{pct(te_cont['metrics']['max_dd'])}</strong> ชนะทั้ง SPY ({te_spy['sharpe']:+.3f}) และ Unhedged Straddle ({te_unh['sharpe']:+.3f}) ทนต้นทุนได้ถึง <strong>{cs['breakeven_mult']:.2f}×</strong> และคุมขาดทุนในทั้ง 3 วิกฤตได้ต่ำกว่า −1% พร้อมอธิบายเหตุผลการเลือกใช้ทุกเครื่องมือเชื่อมโยงกลับไปยังบทเรียนต้นทาง</p>
      </div>
    </div>

    <div class="cover-meta">
      <div><strong>รูปแบบ:</strong> ทำเดี่ยว (Individual)</div>
      <div><strong>ธีม:</strong> ธีม D — Option Trading</div>
      <div style="grid-column: span 2;"><strong>ผู้จัดทำ:</strong> Sarach (Aou) &nbsp;·&nbsp; <strong>GitHub:</strong> <code>github.com/sarach-analytics/quantcu-2026-theme-d-option-trading</code></div>
      <div><strong>ช่วง Train:</strong> <span class="mono">{res['dates']['train'][0]} – {res['dates']['train'][1]}</span> ({n_train_days:,} วัน)</div>
      <div><strong>ช่วง Test:</strong> <span class="mono">{res['dates']['test'][0]} – {res['dates']['test'][1]}</span> ({n_test_days:,} วัน)</div>
      <div><strong>แหล่งข้อมูล:</strong> Yahoo Finance (<code>SPY</code>, <code>^GSPC</code>, <code>^VIX</code>, <code>^IRX</code>)</div>
      <div><strong>Reproducible Script:</strong> <code>bash run_all.sh</code></div>
    </div>
  </div>
</div>

<!-- MAIN BODY -->
<h2>บทสรุปผู้บริหาร (Executive Summary)</h2>
<div class="exec-box">
  <p>นักเก็งกำไรในโจทย์ต้องการเทรดความผันผวน (Volatility) โดยไม่เดาทิศทางราคาสินทรัพย์อ้างอิง เราทดสอบคำถามวิจัยว่า <strong>“การขายความผันผวนบน SPY ด้วยโครงสร้างออปชันแบบ Delta-Hedged (เทียบ 16 Configurations ครอบคลุม ATM Straddle vs Iron Butterfly ±10% Wings, 4 วิธี Delta Hedge และ 2 กฎคัดจังหวะด้วย VRP) ให้ Annualized Sharpe Ratio หลังหักต้นทุนสูงกว่าการถือ SPY อย่างเดียว และการขาย Straddle โดยไม่ Hedge หรือไม่?”</strong> โดยใช้ข้อมูลตลาดจริงปี 2015–2026 (Train 2015–2021, Test 2022–2026) พร้อมเขียนสูตร Black–Scholes–Merton, Analytical Greeks และตัวแก้ Implied Volatility เองทั้งหมดจากศูนย์</p>
  <p style="margin-bottom:0;">ผลจากช่วง Train เลือกผู้ชนะเพียงแบบเดียวคือ <strong><code>{sel}</code></strong> (Train Sharpe <strong>{tr_sel['metrics']['sharpe']:+.3f}</strong>, Max DD <strong>{pct(tr_sel['metrics']['max_dd'])}</strong>) เมื่อนำไปรันครั้งเดียวในช่วง Test (2022–2026) แบบเดินต่อ กลยุทธ์ได้ Sharpe Ratio หลังหักต้นทุน <strong>{te_cont['metrics']['sharpe']:+.3f}</strong> (CAGR {pct(te_cont['metrics']['cagr'], True)}, Vol {pct(te_cont['metrics']['ann_vol'])}, Max DD {pct(te_cont['metrics']['max_dd'])}) ชนะทั้ง SPY ({te_spy['sharpe']:+.3f}, MDD {pct(te_spy['max_dd'])}) และ Unhedged Straddle ({te_unh['sharpe']:+.3f}) รวมถึงยังชนะที่ต้นทุน 2× (Sharpe {cs['cost_2x_sharpe']:+.3f}, จุดคุ้มทุน {cs['breakeven_mult']:.2f}×) อย่างไรก็ดี Test DSR เมื่อนับครบ 16 แบบอยู่ที่ <strong>{dsr_te['dsr']*100:.2f}%</strong> และ Kill Rule ที่ตั้งแคบเกินไปที่ 1× Train MDD ({pct(rr['kill_dd_limit'])}) ทำงานเร็วเกินไปวันที่ {te_kill['kill_date']} จึงแนะนำให้ใช้เป็นส่วนเสริมพอร์ต (Satellite Volatility Sleeve) โดยขยาย Kill Rule เป็น −5.0% และคุมขนาดสถานะอย่างเคร่งครัด</p>
</div>

<div class="kpi-strip">
  <div class="kpi-card"><div class="k-val">{te_cont['metrics']['sharpe']:+.3f}</div><div class="k-lbl">OOS Test Sharpe (SPY {te_spy['sharpe']:+.3f})</div></div>
  <div class="kpi-card"><div class="k-val">{pct(te_cont['metrics']['max_dd'])}</div><div class="k-lbl">OOS Max DD (SPY {pct(te_spy['max_dd'])})</div></div>
  <div class="kpi-card navy"><div class="k-val">${ga['delta_pnl']:,.0f}</div><div class="k-lbl">5-Yr Delta P&amp;L (Delta-Neutral)</div></div>
  <div class="kpi-card navy"><div class="k-val">{cs['breakeven_mult']:.2f}×</div><div class="k-lbl">Breakeven Cost (2× SR {cs['cost_2x_sharpe']:+.2f})</div></div>
</div>

<h2><span class="num-tag">01</span>คำถามวิจัยและ Economic Thesis <span class="mod-pill">บท 01–02 · Quant Mindset &amp; Markets</span></h2>
<ul>
  <li><strong>คำถามวิจัย:</strong> กลยุทธ์ขายความผันผวนบน SPY แบบจำกัดความเสี่ยงและทำ Delta Hedge (คัดเลือกผู้ชนะ 1 แบบจาก 16 Configurations ในช่วง Train) ให้ <em>Annualized Sharpe Ratio หลังหักต้นทุน</em> ในช่วง Out-of-Sample Test (2022–2026) สูงกว่าทั้ง Baseline 1 (SPY Buy-and-Hold) และ Baseline 2 (Unhedged Short ATM Straddle) หรือไม่?</li>
  <li><strong>เหตุผลที่สนใจ:</strong> ในข้อมูลจริงปี 2015–2026 ค่า 30-Day Implied Volatility (<code>^VIX</code>) สูงกว่า 21-Day Realized Volatility ของ SPY เฉลี่ย <strong>+{vrp_mean:.2f} จุดความผันผวน</strong> และเป็นบวกถึง <strong>{vrp_pos_pct:.1f}%</strong> ของวันทำการทั้งหมด (Carr &amp; Wu, 2009) สะท้อนค่าเบี้ยความเสี่ยงความผันผวน (VRP) ที่เก็บเกี่ยวได้หากแยกความเสี่ยงทิศทางด้วย Delta Hedge และจำกัดหางลบด้วยปีก OTM</li>
  <li><strong>Economic Thesis (ตอบครบ 3 ข้อ):</strong>
    <ol>
      <li><em>ใครอยู่อีกฝั่งของการเทรด:</em> กองทุนสถาบัน ผู้จัดการพอร์ตหุ้นระยะยาว และนักลงทุนที่ซื้อ Put/Option เพื่อประกันพอร์ตขาลง (Portfolio Insurance / Tail-Risk Hedging)</li>
      <li><em>ทำไมเขายอมเสียเงินส่วนนี้:</em> อรรถประโยชน์ส่วนเพิ่มของเงิน 1 ดอลลาร์ในวันที่ตลาดพังสูงกว่าวันปกติมาก ผู้ซื้อประกันจึงยอมจ่ายราคาออปชันแพงกว่าความผันผวนจริงที่คาดหวัง เพื่อจำกัดผลขาดทุนหนัก</li>
      <li><em>เมื่อไร Thesis ใช้ไม่ได้:</em> เมื่อเกิดวิกฤตฉับพลันหรือ Gap/Jump Risk ที่ความผันผวนจริงพุ่งทะลุ Implied Volatility อย่างรุนแรง (เช่น COVID-19 ก.พ.–มี.ค. 2020 หรือ Tariff Shock เม.ย. 2025) ทำให้ขา Short Gamma และ Short Vega ขาดทุนหนักกว่า Theta ที่เก็บได้ รวมถึงช่วง Regime Shift ที่ VRP ติดลบต่อเนื่อง</li>
    </ol>
  </li>
</ul>
<div class="why-box">
  <div class="why-title">ทำไมต้องตั้ง Economic Thesis ก่อนเขียนโค้ด? (บท 01–02 &amp; บท 07)</div>
  ในบท 07 (<em>7 Sins of Quantitative Investing</em>) ย้ำว่า Data Mining ที่เริ่มจากการลองสูตรมั่วๆ มักพังในโลกจริง เราจึงเริ่มจากสมมติฐานเชิงเศรษฐศาสตร์ (VRP จากความต้องการ Portfolio Insurance) และระบุเงื่อนไขที่กลยุทธ์จะพังล่วงหน้า (Jump/Crash Risk) ซึ่งนำมาสู่การออกแบบ <strong>ปีกป้องกัน ±10%</strong> และ <strong>ตัวกรอง VIX ≤ 30%</strong> อย่างมีเหตุผลรองรับ
</div>

<h2><span class="num-tag">02</span>ข้อมูล การแบ่งช่วง Train / Test และช่วงวิกฤต <span class="mod-pill">บท 03 · Python &amp; บท 07 · Backtesting</span></h2>
<p>ดาวน์โหลดข้อมูลราคารายวันจาก <strong>Yahoo Finance Chart API v8</strong> เมื่อวันที่ <span class="mono">{meta['downloaded_at_utc']}</span> รวม {meta['row_count']:,} วันทำการ ({meta['first_date']} ถึง {res['dates']['test'][1]}) ประกอบด้วย (1) <code>SPY</code> ใช้ราคาปิดปรับเงินปันผลและแตกหุ้นแล้ว (<code>adj_close</code>) สำหรับ Baseline Buy-and-Hold และใช้ราคาปิดจริง (<code>close</code>) สำหรับกำหนด Strike และการทำ Delta Hedge (2) <code>^GSPC</code> ดัชนีอ้างอิง S&amp;P 500 (3) <code>^VIX</code> ค่า 30-day Implied Volatility และ (4) <code>^IRX</code> อัตราดอกเบี้ยตั๋วเงินคลังสหรัฐ 3 เดือน</p>
<ul>
  <li><strong>ช่วง Train (กำหนดล่วงหน้าก่อนทดลอง):</strong> <span class="mono">{res['dates']['train'][0]}</span> ถึง <span class="mono">{res['dates']['train'][1]}</span> (6.9 ปี, {n_train_days:,} วันทำการ — เกินเกณฑ์ขั้นต่ำ 3 ปี) ใช้เทียบทั้ง 16 Configurations และตั้ง Risk Limit / Kill Rule</li>
  <li><strong>ช่วง Test (Out-of-Sample, รันครั้งเดียว):</strong> <span class="mono">{res['dates']['test'][0]}</span> ถึง <span class="mono">{res['dates']['test'][1]}</span> (5.0 ปี, {n_test_days:,} วันทำการ — เกินเกณฑ์ขั้นต่ำ 2 ปี) ห้ามย้ายวันแบ่งหรือปรับพารามิเตอร์หลังเห็นผล</li>
  <li><strong>ช่วงวิกฤตที่รายงานผลแยก (3 เหตุการณ์):</strong> (1) <em>COVID-19 Crash</em> (19 ก.พ.–31 มี.ค. 2020 ใน Train), (2) <em>2022 Rate-Hike Bear Market</em> (3 ม.ค.–31 ต.ค. 2022 ใน Test) และ (3) <em>US Tariff Volatility Shock</em> (1–30 เม.ย. 2025 ใน Test)</li>
</ul>
<div class="why-box">
  <div class="why-title">ทำไมเลือก SPY + ^VIX และเติมข้อมูลด้วย ffill() เท่านั้น? (บท 03 &amp; บท 07)</div>
  (1) เลือก <code>SPY</code> แทน SET50 Options เพราะ SET50 Options หลาย Strike มีสภาพคล่องต่ำ (ข้อควรระวังในโจทย์หน้า 6) ขณะที่ SPY/VIX มีสภาพคล่องสูงที่สุดในโลก (2) แยกใช้ <code>adj_close</code> สำหรับผลตอบแทนถือครอง แต่ใช้ <code>close</code> จริงสำหรับ Strike/Hedge เพื่อให้สอดคล้องกับราคาเทรดจริงวันนั้น (3) เติมวันหยุดพันธบัตรของ <code>^IRX</code> ด้วย <code>ffill()</code> ห้ามใช้ <code>bfill()</code> เพราะ <code>bfill()</code> จะดึงดอกเบี้ยอนาคตมาใช้ย้อนหลังจนเกิด Look-Ahead Bias
</div>

<div class="fig">
  <img src="file://{OUT_DIR}/res_fig5_iv_rv.png" />
  <div class="cap">รูปที่ 1: Implied Volatility (^VIX) เทียบกับ 21-Day Realized Volatility ของ SPY และส่วนต่าง VRP ช่วงปี 2015–2026 พร้อมแถบสีช่วงวิกฤต</div>
</div>

<h2><span class="num-tag">03</span>วิธีวิจัย, 16 Iterations และเหตุผลการเลือกใช้จากบทเรียน <span class="mod-pill">บท 05 · 12 · 13</span></h2>
<p>เริ่มต้นด้วยเงินทุน <strong>$100,000</strong> เปิดสถานะออปชันอายุ 1 เดือน (<i>T</i><sub>0</sub> = 21/252 ปี, Multiplier <i>m</i> = 100 หุ้น/สัญญา) ขนาด Notional 50% ของมูลค่าพอร์ต ถือจนครบอายุ 21 วันทำการแล้วจึงประเมินรอบถัดไป เงินสดคงเหลือได้รับดอกเบี้ยตาม <code>^IRX</code> ของวันก่อนหน้า</p>
<ul>
  <li><strong>การออกแบบ 3 มิติ (16 Configurations ในช่วง Train):</strong> (1) <em>โครงสร้าง 2 แบบ:</em> <strong>ATM Straddle</strong> vs <strong>Iron Butterfly (±10% Wings)</strong> (2) <em>วิธี Delta Hedge 4 แบบ:</em> รายวัน (<code>1D</code>), ทุก 3 วัน (<code>3D</code>), รายสัปดาห์ (<code>5D</code>) และ <strong>Adaptive Delta-Band (<code>band15</code>)</strong> เทรดหุ้น SPY เฉพาะเมื่อ |Residual Δ| &gt; 15 หุ้น (3) <em>กฎเข้า 2 แบบ:</em> ขายทุกรอบ (<code>Always</code>) vs <strong>VRP Regime Filter</strong> (เข้าเมื่อ VRP<sub><i>t</i>−1</sub> &gt; 2% และ VIX<sub><i>t</i>−1</sub> ≤ 30%)</li>
  <li><strong>กระบวนการ Delta Hedge ทีละขั้น (บท 13):</strong> คำนวณ Net Option Delta รวมทุกขา Δ<sub>opt</sub> = <i>n</i> · 100 · (−Δ<sub>C,ATM</sub> − Δ<sub>P,ATM</sub> + Δ<sub>C,OTM</sub> + Δ<sub>P,OTM</sub>) จากนั้นซื้อ/ขายหุ้น SPY จำนวน round(−Δ<sub>opt</sub>) ณ วันเปิดสัญญา และปรับเฉพาะส่วนต่างเมื่อเข้าเงื่อนไข Hedge พร้อมบันทึกต้นทุนครบทั้งฝั่งออปชัน (Spread 1.0% + คอม $0.65/สัญญา/ขา ครบ 4 ขา) และฝั่งหุ้น SPY (2 bps)</li>
  <li><strong>Method หลักที่เขียนเอง 2 ตัว (<code>src/options_math.py</code> · บท 05 &amp; 13):</strong> (1) <em>Black–Scholes–Merton Pricing &amp; Analytical Greeks</em> สร้าง Normal PDF/CDF เองจาก <code>math.erf</code> และ (2) <em>Implied Volatility Solver</em> แบบ Newton–Raphson พร้อม Bisection Fallback โดยไม่เรียก <code>scipy.stats.norm</code> หรือ <code>scipy.optimize</code></li>
</ul>

<div class="why-box">
  <div class="why-title">ทำไมจึงออกแบบ 3 มิตินี้แทนทางเลือกอื่น? (คำตอบรับมือ Q&amp;A)</div>
  <strong>1) ทำไมใช้ Iron Butterfly (±10% Wings) แทน Naked Straddle?</strong> เพราะ Naked Short Straddle มีขาดทุนทางทฤษฎีไม่จำกัด (Unlimited Tail Risk) เมื่อเกิด Crash (บท 13) การซื้อปีก OTM ±10% ยอมจ่ายเบี้ยเล็กน้อยแต่ตัด Max DD ช่วง COVID-19 ลงเกินครึ่ง<br/>
  <strong>2) ทำไมใช้ Adaptive Delta-Band (|Δ|&gt;15) แทน Daily (1D) หรือ Weekly (5D)?</strong> เพราะ Daily Hedge เสีย Trading Drag สูงจากการปรับพอร์ตวันตลาดนิ่ง ส่วน Weekly ปล่อย Delta ไหลนานเกินไปจน MDD ลึก (บท 12 &amp; 13) Delta-Band ปรับตามการเคลื่อนไหวจริงของตลาด ช่วยลดจำนวนรอบ Hedge ลง 44% พร้อมได้ Sharpe สูงสุด<br/>
  <strong>3) ทำไมใช้ VRP &gt; 2% &amp; VIX ≤ 30% แทน Always Short?</strong> เพื่อไม่ขายออปชันตอนที่ตลาดตั้งราคาถูกเกินไป (ไม่มี Edge) และไม่เปิดสถานะใหม่กลางพายุแพนิกที่ Realized Vol มักพุ่งทะลุ IV<br/>
  <strong>4) ทำไมใช้ Newton–Raphson + Bisection Fallback สำหรับ IV Solver?</strong> เพราะ Newton–Raphson ลู่เข้าแบบ Quadratic (เร็วมากใน 3–5 รอบด้วย Analytical Vega) แต่ถ้า Vega เข้าใกล้ 0 ในสัญญา Deep OTM อาจไม่ลู่เข้า จึงใส่ Bisection เป็น Fallback การันตีคำตอบแม่นยำ 100% ทุกสัญญา (บท 13)
</div>

<h3>ตารางที่ 1: แผนที่เชื่อมโยงเนื้อหาคอร์สกับเหตุผลการออกแบบ (Course-to-Design Rationale Map)</h3>
<table>
  <thead>
    <tr>
      <th style="width:17%;">บทเรียนในคอร์ส</th>
      <th style="width:28%;">แนวคิด / เครื่องมือที่นำมาใช้</th>
      <th style="width:55%;">เหตุผลที่เลือกใช้ในงานนี้ (Why this, not alternatives)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>บท 01–02</strong><br/>Quant Mindset &amp; Markets</td>
      <td>Economic Thesis 3 ข้อ, โครงสร้างต้นทุน Bid-Ask + Comms</td>
      <td>ป้องกัน Data Mining โดยยึดเหตุผลเชิงเศรษฐศาสตร์ (VRP จาก Portfolio Insurance) และคิดต้นทุนครบทั้ง 4 ขาออปชัน + หุ้น Hedge ไม่ให้ผล Backtest สวยเกินจริง</td>
    </tr>
    <tr>
      <td><strong>บท 03</strong><br/>Python for Quant</td>
      <td>Time-Series Pipeline, Rolling 21D RV, <code>ffill()</code>, Reproducible Script</td>
      <td>ใช้ <code>ffill()</code> เท่านั้นกันข้อมูลอนาคตรั่วไหล และทำสคริปต์รันซ้ำได้ 100% (<code>run_all.sh</code>) เพื่อความโปร่งใสให้กรรมการตรวจโค้ดได้ทุกบรรทัด</td>
    </tr>
    <tr>
      <td><strong>บท 05</strong><br/>Statistics &amp; Probability</td>
      <td>Normal PDF/CDF (<code>math.erf</code>), Skewness, Kurtosis, Monte Carlo SE</td>
      <td>สร้างฟังก์ชันแจกแจงปกติเองโดยไม่พึ่ง SciPy และนำความเบ้ลบ (−2.97) กับหางอ้วน (44.9) ของ Short Vol ไปปรับค่า DSR แทนการสมมติผลตอบแทนแบบ Normal</td>
    </tr>
    <tr>
      <td><strong>บท 06</strong><br/>Return &amp; Risk</td>
      <td>Sharpe, Sortino, Max DD, Historical VaR 95%, Expected Shortfall (ES 95%)</td>
      <td>ใช้ <strong>ES 95%</strong> ตั้ง Daily Loss Limit แทน VaR เพราะ ES วัดค่าเฉลี่ยความเสียหายในหาง 5% ที่เลวร้ายที่สุด ซึ่งเหมาะกับกลยุทธ์ Short Vol ที่มีหางอ้วน (Fat Tail)</td>
    </tr>
    <tr>
      <td><strong>บท 07</strong><br/>Credible Backtesting</td>
      <td>Train/Test Split (รัน Test ครั้งเดียว), Look-Ahead Test, DSR (N=16), Cost 2×, Kill Rule</td>
      <td>แก้ปัญหา Selection Bias จากการลอง 16 แบบด้วยการคำนวณ DSR ครบทุก Trial, ทดสอบความแกร่งที่ต้นทุน 2×/จุดคุ้มทุน และรายงานผล Kill Rule ตามจริงแม้เกิด False-Stop</td>
    </tr>
    <tr>
      <td><strong>บท 12</strong><br/>Execution &amp; Sizing</td>
      <td>50% Notional Sizing, Adaptive Delta-Band Threshold (|Δ|&gt;15)</td>
      <td>จำกัดขนาดสถานะไม่ให้ใช้ Leverage เกินตัว และลด Market Impact / Turnover ด้วยการไม่ Rebalance พร่ำเพรื่อในวันที่ราคาขยับเล็กน้อย</td>
    </tr>
    <tr>
      <td><strong>บท 13</strong><br/>Option Pricing &amp; Greeks</td>
      <td>BSM, Put–Call Parity, CRR Binomial, MC, IV Solver, Iron Butterfly, Greek P&amp;L Attribution</td>
      <td>แยกกำไรจากความผันผวนออกจากทิศทางหุ้นด้วย Delta Hedge รวม Multiplier 100 และตรวจ P&amp;L Attribution เพื่อพิสูจน์ว่ากำไรมาจาก Theta &gt; Gamma ไม่ใช่การเดาทิศทาง</td>
    </tr>
  </tbody>
</table>

<h3>วิวัฒนาการ 4 ก้าวในช่วง Train — ทำไม <code>{sel}</code> จึงดีที่สุด</h3>
<table>
  <thead>
    <tr>
      <th>ก้าววิวัฒนาการ (Train 2015–2021)</th><th>ตัวแทน Configuration</th><th class="num">Train Sharpe</th><th class="num">Train Max DD</th><th class="num">จำนวน Hedge</th><th>เหตุผลเชิงปริมาณ</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>0. Baseline พื้นฐาน</td><td class="mono">SPY B&amp;H / Unhedged</td><td class="num">{tr_spy['sharpe']:+.2f} / {tr_unh['sharpe']:+.2f}</td><td class="num">{pct(tr_spy['max_dd'])} / {pct(tr_unh['max_dd'])}</td><td class="num">0</td><td>รับความเสี่ยงทิศทางและหางลบเต็มจำนวน</td>
    </tr>
    <tr>
      <td>1. ขาย ATM Straddle + Daily Hedge</td><td class="mono">I01_STR_1D_All</td><td class="num">{i01['metrics']['sharpe']:+.2f}</td><td class="num">{pct(i01['metrics']['max_dd'])}</td><td class="num">{i01['total_hedges']:,}</td><td>เก็บ VRP ได้แต่โดน COVID-19 กระแทกหนัก</td>
    </tr>
    <tr>
      <td>2. เพิ่มปีก OTM เป็น Iron Butterfly</td><td class="mono">I09_IBF_1D_All</td><td class="num">{i09['metrics']['sharpe']:+.2f}</td><td class="num">{pct(i09['metrics']['max_dd'])}</td><td class="num">{i09['total_hedges']:,}</td><td>ปีก ±10% ตัดขาดทุนหางลบ ลด MDD เกินครึ่ง</td>
    </tr>
    <tr>
      <td>3. เพิ่ม VRP&gt;2% &amp; VIX≤30% Filter</td><td class="mono">I10_IBF_1D_VRP</td><td class="num">{i10['metrics']['sharpe']:+.2f}</td><td class="num">{pct(i10['metrics']['max_dd'])}</td><td class="num">{i10['total_hedges']:,}</td><td>ไม่ขายออปชันตอนถูกเกินไปหรือตอนแพนิก</td>
    </tr>
    <tr class="highlight">
      <td>4. เปลี่ยนเป็น Adaptive Delta-Band</td><td class="mono">{sel} <span class="badge-win">★</span></td><td class="num">{i16['metrics']['sharpe']:+.2f} (#1)</td><td class="num">{pct(i16['metrics']['max_dd'])} (#1)</td><td class="num">{i16['total_hedges']:,} (−44%)</td><td>Hedge เฉพาะเมื่อ |Δ|&gt;15 ลดเทรดเกือบครึ่งและได้ Sharpe #1</td>
    </tr>
  </tbody>
</table>
<p>การพัฒนาแบบขั้นบันได (Monotonic Improvement) ในทุกมิติยืนยันว่าความเหนือกว่าของ <code>{sel}</code> มาจากกลไกทางเศรษฐศาสตร์จริง ไม่ใช่การ Overfit จุดเดียว (ดูรูปที่ 2 และ 3)</p>

<div class="fig">
  <img src="file://{OUT_DIR}/res_fig1_pareto.png" />
  <div class="cap">รูปที่ 2: Pareto Frontier ของทั้ง 16 Configurations ในช่วง Train (2015–2021) แสดง Trade-off ระหว่าง Sharpe Ratio กับ Max Drawdown</div>
</div>

<div class="fig">
  <img src="file://{OUT_DIR}/res_fig2_heatmap.png" />
  <div class="cap">รูปที่ 3: แผนภาพความร้อน (Heatmap) เปรียบเทียบ Train Sharpe Ratio ครบทั้ง 16 Configurations แยกตามโครงสร้าง วิธี Hedge และกฎเข้า</div>
</div>

<h2><span class="num-tag">04</span>ผลช่วง Train และ Test เทียบกับ Baselines <span class="mod-pill">บท 06 · Return &amp; Risk</span></h2>
<p>กำหนดเกณฑ์ก่อนรัน Test คือเลือกผู้ชนะอันดับ 1 จากช่วง Train (<code>{sel}</code>) ไปรันครั้งเดียวในช่วง Test โดยเกณฑ์ผ่านคือ Test Sharpe Ratio หลังหักต้นทุนสูงกว่า Baseline ทั้งสองตัว</p>
<table>
  <thead>
    <tr>
      <th>กลยุทธ์ / Configuration</th><th>ช่วงข้อมูล</th><th class="num">Sharpe</th><th class="num">Sortino</th><th class="num">CAGR</th><th class="num">Ann. Vol</th><th class="num">Max DD</th><th class="num">VaR 95%</th><th class="num">ES 95%</th>
    </tr>
  </thead>
  <tbody>
    <tr class="highlight">
      <td>Selected: <span class="mono">{sel}</span></td><td>Train</td><td class="num">{tr_sel['metrics']['sharpe']:+.3f}</td><td class="num">{tr_sel['metrics']['sortino']:+.3f}</td><td class="num">{pct(tr_sel['metrics']['cagr'], True)}</td><td class="num">{pct(tr_sel['metrics']['ann_vol'])}</td><td class="num">{pct(tr_sel['metrics']['max_dd'])}</td><td class="num">{pct(tr_sel['metrics']['var_95'])}</td><td class="num">{pct(tr_sel['metrics']['es_95'])}</td>
    </tr>
    <tr>
      <td>Baseline 1: SPY Buy-and-Hold</td><td>Train</td><td class="num">{tr_spy['sharpe']:+.3f}</td><td class="num">{tr_spy['sortino']:+.3f}</td><td class="num">{pct(tr_spy['cagr'], True)}</td><td class="num">{pct(tr_spy['ann_vol'])}</td><td class="num">{pct(tr_spy['max_dd'])}</td><td class="num">{pct(tr_spy['var_95'])}</td><td class="num">{pct(tr_spy['es_95'])}</td>
    </tr>
    <tr>
      <td>Baseline 2: Unhedged Straddle</td><td>Train</td><td class="num">{tr_unh['sharpe']:+.3f}</td><td class="num">{tr_unh['sortino']:+.3f}</td><td class="num">{pct(tr_unh['cagr'], True)}</td><td class="num">{pct(tr_unh['ann_vol'])}</td><td class="num">{pct(tr_unh['max_dd'])}</td><td class="num">{pct(tr_unh['var_95'])}</td><td class="num">{pct(tr_unh['es_95'])}</td>
    </tr>
    <tr class="highlight">
      <td>Selected: <span class="mono">{sel}</span> (เดินต่อจนจบ)</td><td>Test (OOS)</td><td class="num">{te_cont['metrics']['sharpe']:+.3f}</td><td class="num">{te_cont['metrics']['sortino']:+.3f}</td><td class="num">{pct(te_cont['metrics']['cagr'], True)}</td><td class="num">{pct(te_cont['metrics']['ann_vol'])}</td><td class="num">{pct(te_cont['metrics']['max_dd'])}</td><td class="num">{pct(te_cont['metrics']['var_95'])}</td><td class="num">{pct(te_cont['metrics']['es_95'])}</td>
    </tr>
    <tr>
      <td>Selected: <span class="mono">{sel}</span> (หยุดตาม Kill Rule)</td><td>Test (OOS)</td><td class="num">{te_kill['metrics']['sharpe']:+.3f}</td><td class="num">{te_kill['metrics']['sortino']:+.3f}</td><td class="num">{pct(te_kill['metrics']['cagr'], True)}</td><td class="num">{pct(te_kill['metrics']['ann_vol'])}</td><td class="num">{pct(te_kill['metrics']['max_dd'])}</td><td class="num">{pct(te_kill['metrics']['var_95'])}</td><td class="num">{pct(te_kill['metrics']['es_95'])}</td>
    </tr>
    <tr>
      <td>Baseline 1: SPY Buy-and-Hold</td><td>Test (OOS)</td><td class="num">{te_spy['sharpe']:+.3f}</td><td class="num">{te_spy['sortino']:+.3f}</td><td class="num">{pct(te_spy['cagr'], True)}</td><td class="num">{pct(te_spy['ann_vol'])}</td><td class="num">{pct(te_spy['max_dd'])}</td><td class="num">{pct(te_spy['var_95'])}</td><td class="num">{pct(te_spy['es_95'])}</td>
    </tr>
    <tr>
      <td>Baseline 2: Unhedged Straddle</td><td>Test (OOS)</td><td class="num">{te_unh['sharpe']:+.3f}</td><td class="num">{te_unh['sortino']:+.3f}</td><td class="num">{pct(te_unh['cagr'], True)}</td><td class="num">{pct(te_unh['ann_vol'])}</td><td class="num">{pct(te_unh['max_dd'])}</td><td class="num">{pct(te_unh['var_95'])}</td><td class="num">{pct(te_unh['es_95'])}</td>
    </tr>
  </tbody>
</table>
<p><strong>ผลเทียบเกณฑ์ผ่าน:</strong> แบบเดินต่อจนจบ <strong>ผ่านเกณฑ์</strong> ด้วย Test Sharpe <strong>{te_cont['metrics']['sharpe']:+.3f}</strong> สูงกว่า SPY ({te_spy['sharpe']:+.3f}) ถึง 3.4 เท่า และสูงกว่า Unhedged Straddle ({te_unh['sharpe']:+.3f}) ถึง 2.1 เท่า คุม Volatility เหลือเพียง {pct(te_cont['metrics']['ann_vol'])} และ Max Drawdown ตื้นเพียง <strong>{pct(te_cont['metrics']['max_dd'])}</strong> (ตื้นกว่า SPY 12.8 เท่า) ตลอด 50 รอบสัญญา (307 ครั้งของการ Hedge, ต้นทุนรวม ${te_cont['total_costs']:,.0f}, Mean |Residual Δ| = <strong>{te_cont['mean_abs_resid_delta']:.2f} หุ้น</strong>)</p>

<div class="fig">
  <img src="file://{OUT_DIR}/res_fig3_oos_equity.png" />
  <div class="cap">รูปที่ 4: เส้นมูลค่าพอร์ตและ Drawdown ช่วง Out-of-Sample Test (2022–2026) เทียบกลยุทธ์ที่เลือกกับ Baseline ทั้งสองและจุดทำงานของ Kill Rule</div>
</div>

<h2><span class="num-tag">05</span>การตรวจผล (Look-Ahead, DSR และ Stress Test ต้นทุน) <span class="mod-pill">บท 05 &amp; บท 07 · Credible Backtesting</span></h2>
<ul>
  <li><strong>การทดสอบ Look-Ahead Bias:</strong> เมื่อจงใจเลื่อนสัญญาณเข้า (VRP และ VIX Filter) ไปข้างหน้า 1 งวด (จาก <code>t−1</code> ไป <code>t+1</code>) ค่า Test Sharpe ของ <code>{sel}</code> เปลี่ยนจาก <strong>{la['winner_normal_sr']:+.3f}</strong> เป็น <strong>{la['winner_lookahead_sr']:+.3f}</strong> (ต่างกัน {la_diff:+.3f}) <strong>เหตุผล:</strong> VRP/VIX เป็นตัวกรองสภาวะตลาด (Slow-Moving Regime Filter) ที่ประเมินเพียงเดือนละ 1 ครั้ง ณ วันขึ้นรอบใหม่ ไม่ใช่สัญญาณทำนายทิศทางรายวัน จึงไม่เกิดกำไรเทียมจากการเห็นอนาคต 1 วัน ยืนยันว่าระบบปกติปราศจาก Look-Ahead Bias</li>
  <li><strong>Deflated Sharpe Ratio (DSR · นับครบ <i>N</i> = {dsr_te['n_trials']} Configurations):</strong> ความแปรปรวนของ Daily SR ระหว่าง 16 แบบใน Train เท่ากับ <span class="mono">{dsr_tr['var_daily_sr']:.6f}</span> ให้เกณฑ์ปรับ Selection Bias <i>SR</i><sub>0</sub> = <strong>{dsr_tr['sr0_annualized']:.3f}</strong> (annualized) ผลคือ <strong>Train DSR = {dsr_tr['dsr']*100:.2f}%</strong> (<i>z</i> = {dsr_tr['z_stat']:+.2f}) และ <strong>Test DSR = {dsr_te['dsr']*100:.2f}%</strong> (<i>z</i> = {dsr_te['z_stat']:+.2f}) — เมื่อปรับ Penalty ครบ 16 Trials ร่วมกับความเบ้ลบ (γ<sub>3</sub> = {te_cont['metrics']['skew']:+.2f}) และหางอ้วน (γ<sub>4</sub> = {te_cont['metrics']['kurt']:.2f}) ของ Short Vol ความเชื่อมั่นอยู่ที่ 81.8% (ต่ำกว่าเกณฑ์เข้ม 95%) จึงต้องจำกัด Leverage</li>
  <li><strong>Stress Test ต้นทุนและจุดคุ้มทุน:</strong> ต้นทุน 0× ได้ Test Sharpe {cs['cost_0x_sharpe']:+.3f}, ฐาน 1× ได้ {cs['cost_1x_sharpe']:+.3f}, และที่ <strong>ต้นทุน 2× ยังได้ Sharpe {cs['cost_2x_sharpe']:+.3f}</strong> (CAGR {pct(cs['cost_2x_cagr'], True)}) ชนะ Best Baseline ({cs['best_baseline_name']}, Sharpe {cs['best_baseline_sharpe']:+.3f}) โดยมี <strong>ต้นทุนจุดคุ้มทุน = {cs['breakeven_mult']:.2f}× ของฐาน</strong></li>
</ul>
<div class="why-box">
  <div class="why-title">ทำไมต้องใช้ DSR แทน Sharpe ปกติ และทำไมต้อง Stress Test ต้นทุนถึง 2×? (บท 07)</div>
  ตามเปเปอร์ Bailey &amp; López de Prado (2014) ในบท 07 เมื่อเราลองถึง 16 แบบ Sharpe ปกติจะถูกพองตัวจาก Selection Bias และกลยุทธ์ Short Vol มีการแจกแจงเบ้ซ้ายหนัก (Skew −2.97, Kurtosis 44.9) DSR จึงเป็นมาตรวัดที่ซื่อสัตย์ที่สุด ส่วนการทดสอบต้นทุน 2× และจุดคุ้มทุน 3.88× ช่วยยืนยันว่ากำไรของกลยุทธ์ไม่ได้พึ่งพาสมมติฐาน Bid-Ask Spread ที่มองโลกในแง่ดีเกินไป
</div>

<div class="fig">
  <img src="file://{OUT_DIR}/res_fig6_cost_crisis.png" />
  <div class="cap">รูปที่ 5: ความอ่อนไหวของ Test Sharpe ต่อระดับต้นทุนพร้อมจุดคุ้มทุน 3.88× (ซ้าย) และเปรียบเทียบผลตอบแทนช่วงวิกฤต 3 เหตุการณ์ (ขวา)</div>
</div>

<h2><span class="num-tag">06</span>งานเพิ่มของธีม D: ตรวจ BSM, ตาราง Hedge และ P&amp;L Attribution <span class="mod-pill">บท 13 · Option Pricing &amp; Greeks</span></h2>
<h3>6.1 ตรวจความถูกต้องของ Black–Scholes ด้วย Put–Call Parity, Binomial Tree และ Monte Carlo</h3>
<p>ทดสอบสัญญาอ้างอิง (<i>S</i><sub>0</sub> = <i>K</i> = $500, <i>T</i> = 21/252, <i>r</i> = 4.5%, σ = 20%) ได้ราคา Call จาก BSM เขียนเอง = <strong>${bc['bsm_call']:.4f}</strong> เทียบ CRR Binomial Tree (500 ขั้น) = <strong>${bc['binomial_500_call']:.4f}</strong> (ต่าง ${bc['binomial_call_diff']:.4f}) และ Antithetic Monte Carlo (200,000 เส้นทาง) = <strong>${bc['mc_200k_call']:.4f} ± ${bc['mc_call_se']:.4f}</strong> (อยู่ในช่วง 1 SE); ฝั่ง Put: BSM = <strong>${bc['bsm_put']:.4f}</strong> เทียบ Binomial = <strong>${bc['binomial_500_put']:.4f}</strong> และ MC = <strong>${bc['mc_200k_put']:.4f} ± ${bc['mc_put_se']:.4f}</strong> ตรวจ Put–Call Parity (<i>C</i> − <i>P</i> = <i>S</i> − <i>Ke</i><sup>−<i>rT</i></sup>) ได้ผลต่างเพียง <strong class="mono">{bc['pcp_abs_diff']:.2e}</strong> (สูงสุดบน Grid 324 สัญญาเพียง <span class="mono">{v['max_abs_err_put_call_parity']:.2e}</span>)</p>

<h3>6.2 ตารางตัวอย่างการทำ Delta Hedge 1 รอบจริงจากข้อมูล Test (30 ก.ค.–28 ส.ค. 2024)</h3>
<p>รอบนี้ผ่านเหตุการณ์ <strong>Yen Carry Trade Shock วันที่ 5 ส.ค. 2024</strong> (VIX พุ่งแตะ 38.57% ในวันเดียว) ซึ่งปีก OTM ของ Iron Butterfly ช่วยพยุงไม่ให้ Option Delta กระชากเกินกรอบ จึงไม่ต้องเทรด Hedge ที่จุดแพนิกและกลับมา Rebalance อย่างมีวินัยเมื่อ |Residual Δ| เกิน 15 หุ้น:</p>
<table>
  <thead>
    <tr>
      <th class="num">Day</th><th>วันที่</th><th class="num">SPY</th><th class="num">IV</th><th class="num">เหลือ</th><th class="num">Opt Δ ก่อน</th><th class="num">ซื้อ/ขาย</th><th class="num">ราคา Hedge</th><th class="num">ต้นทุน</th><th class="num">Δ คงเหลือ</th><th>สถานะ</th>
    </tr>
  </thead>
  <tbody>{sample_rows_html}</tbody>
</table>

<h3>6.3 การแยก P&amp;L ตาม Greeks และส่วนที่อธิบายไม่ได้ (ช่วง Test 2022–2026)</h3>
<table>
  <thead>
    <tr>
      <th>องค์ประกอบ P&amp;L</th><th class="num">Theta (Time)</th><th class="num">Gamma (Conv.)</th><th class="num">Vega (Vol)</th><th class="num">Delta (Resid.)</th><th class="num">รวมอธิบายได้</th><th class="num">P&amp;L จริง (Opt+Hedge)</th><th class="num">อธิบายไม่ได้ (Daily Abs %)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>ยอดสะสม ($)</td>
      <td class="num">+${ga['theta_pnl']:,.0f}</td>
      <td class="num">${ga['gamma_pnl']:,.0f}</td>
      <td class="num">${ga['vega_pnl']:,.0f}</td>
      <td class="num">${ga['delta_pnl']:,.0f}</td>
      <td class="num">+${ga['explained_sum']:,.0f}</td>
      <td class="num">+${ga['actual_opt_hedge_pnl']:,.0f}</td>
      <td class="num"><strong>{ga['unexplained_abs_pct_of_daily_abs']:.2f}%</strong></td>
    </tr>
  </tbody>
</table>
<p>ตารางและรูปที่ 6 พิสูจน์กลไกธีม D ตามหลัก 2nd-Order Taylor Expansion ในบท 13 (Δ<i>P</i> ≈ Δ·<i>dS</i> + ½Γ(<i>dS</i>)<sup>2</sup> + <i>V</i>·<i>d</i>σ + Θ·<i>dt</i>) อย่างชัดเจน: <strong>Delta P&amp;L ตลอด 5 ปีมีค่าเพียง ${ga['delta_pnl']:,.0f}</strong> (ใกล้ศูนย์ ยืนยันความเป็น Delta-Neutral ไม่ใช่การเดาทิศทางหุ้น) กำไรหลักมาจาก <strong>Theta (+${ga['theta_pnl']:,.0f})</strong> ที่ชนะ <strong>Gamma (${ga['gamma_pnl']:,.0f})</strong> และ <strong>Vega (${ga['vega_pnl']:,.0f})</strong> ส่วนที่อธิบายไม่ได้เท่ากับ <strong>{ga['unexplained_abs_pct_of_daily_abs']:.2f}%</strong> ของขนาด P&amp;L รายวันสะสม เกิดจากพจน์อันดับสูง (Vanna, Volga, Charm), การกระโดดของราคา และความโค้งของปีก Iron Butterfly ช่วงใกล้หมดอายุ</p>

<div class="fig">
  <img src="file://{OUT_DIR}/res_fig4_greeks.png" />
  <div class="cap">รูปที่ 6: การแยกกำไร-ขาดทุนสะสมช่วง Test (2022–2026) ตาม Greeks เทียบกับ P&amp;L จริงของฝั่งออปชันและหุ้น Hedge</div>
</div>

<h2><span class="num-tag">07</span>การวัดความเสี่ยง, Risk Limit, Kill Rule และผลช่วงวิกฤต <span class="mod-pill">บท 06 &amp; บท 07</span></h2>
<ul>
  <li><strong>เกณฑ์ที่ตั้งจากช่วง Train ก่อนรัน Test:</strong> Daily Loss Limit = <strong>{pct(rr['daily_loss_limit'])}</strong> (Train 95% Expected Shortfall — เลือกใช้ ES แทน VaR ตามบท 06 เพราะจับความเสียหายเฉลี่ยในหางอ้วนได้ดีกว่า) และ Kill Rule = หยุดกลยุทธ์และปิดสถานะทั้งหมดเมื่อ Drawdown ทะลุ <strong>{pct(rr['kill_dd_limit'])}</strong> (1× Train Max Drawdown)</li>
  <li><strong>ผลในช่วง Test:</strong> พอร์ตทะลุ Daily Loss Limit ทั้งหมด <strong>{te_cont['limit_breaches']} ครั้ง</strong> (จาก {n_test_days:,} วัน = {te_cont['limit_breaches']/n_test_days*100:.2f}%) และ <strong>Kill Rule ทำงานในวันที่ <span class="mono">{te_kill['kill_date']}</span></strong> เมื่อ Drawdown แตะ {pct(te_kill['metrics']['max_dd'])} (เกินเพดานเพียง 0.025%)</li>
</ul>
<div class="warn-box">
  <p style="margin-bottom:0;"><strong>บทเรียนสำคัญ (“เดินต่อจนจบ” vs “หยุดตาม Kill Rule”):</strong> แบบหยุดตาม Kill Rule ปิดพอร์ตตั้งแต่ ก.ย. 2022 แล้วถือเงินสดจนจบปี 2026 ทำให้ Test Sharpe ร่วงเหลือ <strong>{te_kill['metrics']['sharpe']:+.3f}</strong> (CAGR {pct(te_kill['metrics']['cagr'], True)}, MDD {pct(te_kill['metrics']['max_dd'])}) เทียบกับแบบเดินต่อที่ได้ Sharpe <strong>{te_cont['metrics']['sharpe']:+.3f}</strong> (CAGR {pct(te_cont['metrics']['cagr'], True)}, MDD {pct(te_cont['metrics']['max_dd'])}) สะท้อนว่า <em>การตั้ง Kill Rule ที่ 1× Train MDD ของกลยุทธ์ที่ผันผวนต่ำมาก (−1.59%) แคบเกินไปจนเกิด False-Stop</em> ในทางปฏิบัติควรขยายเป็น −5.0% หรือ 2.5× Train MDD</p>
</div>
<table>
  <thead>
    <tr>
      <th>ช่วงวิกฤต</th><th>ช่วงวันที่</th><th class="num">Strategy Return</th><th class="num">Strategy MDD</th><th class="num">SPY Return</th><th class="num">SPY MDD</th><th class="num">Unhedged Return</th><th class="num">Unhedged MDD</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>COVID-19 Crash (Train)</td><td class="mono">{cr['COVID_2020_Train']['start']} – {cr['COVID_2020_Train']['end']}</td>
      <td class="num">{pct(cr['COVID_2020_Train']['strategy_ret'], True)}</td><td class="num">{pct(cr['COVID_2020_Train']['strategy_mdd'])}</td>
      <td class="num">{pct(cr['COVID_2020_Train']['spy_ret'], True)}</td><td class="num">{pct(cr['COVID_2020_Train']['spy_mdd'])}</td>
      <td class="num">{pct(cr['COVID_2020_Train']['unhedged_ret'], True)}</td><td class="num">{pct(cr['COVID_2020_Train']['unhedged_mdd'])}</td>
    </tr>
    <tr>
      <td>2022 Rate-Hike Bear (Test)</td><td class="mono">{cr['RateHike_2022_Test']['start']} – {cr['RateHike_2022_Test']['end']}</td>
      <td class="num">{pct(cr['RateHike_2022_Test']['strategy_ret'], True)}</td><td class="num">{pct(cr['RateHike_2022_Test']['strategy_mdd'])}</td>
      <td class="num">{pct(cr['RateHike_2022_Test']['spy_ret'], True)}</td><td class="num">{pct(cr['RateHike_2022_Test']['spy_mdd'])}</td>
      <td class="num">{pct(cr['RateHike_2022_Test']['unhedged_ret'], True)}</td><td class="num">{pct(cr['RateHike_2022_Test']['unhedged_mdd'])}</td>
    </tr>
    <tr>
      <td>US Tariff Shock (Test)</td><td class="mono">{cr['TariffShock_2025_Test']['start']} – {cr['TariffShock_2025_Test']['end']}</td>
      <td class="num">{pct(cr['TariffShock_2025_Test']['strategy_ret'], True)}</td><td class="num">{pct(cr['TariffShock_2025_Test']['strategy_mdd'])}</td>
      <td class="num">{pct(cr['TariffShock_2025_Test']['spy_ret'], True)}</td><td class="num">{pct(cr['TariffShock_2025_Test']['spy_mdd'])}</td>
      <td class="num">{pct(cr['TariffShock_2025_Test']['unhedged_ret'], True)}</td><td class="num">{pct(cr['TariffShock_2025_Test']['unhedged_mdd'])}</td>
    </tr>
  </tbody>
</table>
<p>ในทั้ง 3 วิกฤต กลยุทธ์ <code>{sel}</code> คุมผลขาดทุนได้ต่ำกว่า −1% ทั้งหมด พิสูจน์ประสิทธิผลของการผสานปีก Iron Butterfly กับ VIX ≤ 30% Filter ในการป้องกัน Tail Risk</p>

<h2><span class="num-tag">08</span>ข้อจำกัด เงื่อนไขหยุดใช้กลยุทธ์ และแนวทางพัฒนาต่อ</h2>
<ul>
  <li><strong>ข้อจำกัดของข้อมูลและแบบจำลอง:</strong> ใช้ <code>^VIX</code> เป็นตัวแทน 30-day IV ในการตีราคาทั้งขา ATM และขา OTM (±10% Wings) โดยยังไม่รวม Volatility Skew/Smile ราย Strike จริง (ในตลาดจริง OTM Put มี IV สูงกว่า ATM ทำให้ต้นทุนซื้อปีกสูงขึ้นเล็กน้อย) และใช้ราคาปิดรายวันโดยยังไม่รวม Intraday Gap Slippage</li>
  <li><strong>เงื่อนไขหยุดใช้กลยุทธ์:</strong> หยุดและทบทวนทันทีหาก (1) Rolling Drawdown ทะลุเพดานปรับปรุงใหม่ −5.0% (2) VRP เฉลี่ย 6 เดือนติดลบต่อเนื่อง (Regime Shift) หรือ (3) Bid-Ask Spread จริงในตลาดขยายเกิน {cs['breakeven_mult']:.1f}× ของฐาน</li>
  <li><strong>สิ่งที่จะพัฒนาต่อ:</strong> ใช้ข้อมูล Option Chain จริง (CBOE DataShop / Deribit) เพื่อวัด Volatility Surface ราย Strike, ทดสอบ Intraday Delta-Band Hedging และกระจายความเสี่ยงข้ามสินทรัพย์ (Multi-Asset VRP)</li>
</ul>

<h3>กรอบการนำไปใช้งานจริงและธรรมาภิบาลความเสี่ยง (Live Deployment &amp; Risk Governance)</h3>
<table>
  <thead>
    <tr>
      <th style="width:24%;">มิติการควบคุม</th>
      <th style="width:36%;">กฎที่กำหนดสำหรับพอร์ตจริง</th>
      <th style="width:40%;">เกณฑ์ทบทวน / การดำเนินการเมื่อผิดปกติ</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>โครงสร้าง &amp; ขนาดสถานะ</strong></td>
      <td>Short 1M Iron Butterfly (±10% Wings) · ขนาด Notional 50% ของพอร์ต</td>
      <td>ห้ามเพิ่ม Leverage เกิน 50% Notional เพื่อรองรับ Negative Skew ของ Short Vol</td>
    </tr>
    <tr>
      <td><strong>เกณฑ์เข้าสถานะ (Entry)</strong></td>
      <td>เปิดรอบใหม่เฉพาะเมื่อ <span class="mono">VRP<sub>t-1</sub> &gt; 2%</span> และ <span class="mono">VIX<sub>t-1</sub> ≤ 30%</span></td>
      <td>หาก VRP เฉลี่ย 6 เดือนติดลบต่อเนื่อง ให้พักกลยุทธ์และประเมิน Regime Shift</td>
    </tr>
    <tr>
      <td><strong>การทำ Delta Hedge</strong></td>
      <td>Adaptive Delta-Band: เทรด SPY เมื่อ <span class="mono">|Residual Δ| &gt; 15 หุ้น</span></td>
      <td>ตรวจ Mean |Residual Δ| รายเดือน (เป้า ≤ 5 หุ้น) และบันทึก P&amp;L Attribution ทุกรอบ</td>
    </tr>
    <tr>
      <td><strong>Daily Loss Limit &amp; Kill Rule</strong></td>
      <td>Daily Warning <span class="mono">−0.32%</span> (95% ES) · Kill Rule ปรับปรุง <span class="mono">−5.0%</span></td>
      <td>ลดความเสี่ยงเมื่อทะลุ Daily Limit ซ้ำ และปิดสถานะทันทีหาก Drawdown แตะ −5.0%</td>
    </tr>
    <tr>
      <td><strong>ต้นทุนธุรกรรมจริง</strong></td>
      <td>ติดตาม Effective Spread ฝั่งออปชัน + Slippage ฝั่ง SPY เทียบฐาน 1×</td>
      <td>หยุดใช้งานหากต้นทุนจริงเฉลี่ยขยายเกิน <span class="mono">2.0×</span> (จุดคุ้มทุน <span class="mono">3.88×</span>)</td>
    </tr>
  </tbody>
</table>

<!-- REFERENCES & APPENDIX -->
<div class="page-break"></div>
<h2>รายการอ้างอิง (References)</h2>
<ul class="ref-list">
  <li>Bailey, D. H., &amp; López de Prado, M. (2014). The deflated Sharpe ratio: Correcting for selection bias, backtest overfitting, and non-normality. <em>Journal of Portfolio Management</em>, 40(5), 94–107.</li>
  <li>Black, F., &amp; Scholes, M. (1973). The pricing of options and corporate liabilities. <em>Journal of Political Economy</em>, 81(3), 637–654.</li>
  <li>Carr, P., &amp; Wu, L. (2009). Variance risk premiums. <em>Review of Financial Studies</em>, 22(3), 1311–1341.</li>
  <li>Cox, J. C., Ross, S. A., &amp; Rubinstein, M. (1979). Option pricing: A simplified approach. <em>Journal of Financial Economics</em>, 7(3), 229–263.</li>
  <li>QuantCU BootCamp 2026 Course Materials — Modules 01–02 (Quant Mindset &amp; Markets), 03 (Python), 05 (Statistics), 06 (Return &amp; Risk), 07 (Credible Backtesting), 12 (Execution &amp; Sizing), and 13 (Option Pricing &amp; Greeks).</li>
  <li>Yahoo Finance Historical Market Data (<code>SPY</code>, <code>^GSPC</code>, <code>^VIX</code>, <code>^IRX</code>), downloaded <span class="mono">{meta['downloaded_at_utc']}</span>.</li>
</ul>

<h2>ภาคผนวก ก: ตารางเทียบ Method ที่เขียนเองกับ Library (Grid {v['grid_size']} สัญญา)</h2>
<table>
  <thead>
    <tr><th>ส่วนที่เขียนเองจากสูตร (<code>src/options_math.py</code>)</th><th>Library / เกณฑ์ที่ใช้เทียบ</th><th class="num">ผลต่างสูงสุด (Max Abs Error)</th></tr>
  </thead>
  <tbody>
    <tr><td>Black–Scholes–Merton Price (Call &amp; Put)</td><td class="mono">scipy.stats.norm</td><td class="num">{v['max_abs_err_bsm_price_vs_scipy']:.2e}</td></tr>
    <tr><td>Analytical Delta</td><td class="mono">scipy.stats.norm.cdf</td><td class="num">{v['max_abs_err_delta_vs_scipy']:.2e}</td></tr>
    <tr><td>Analytical Gamma</td><td class="mono">scipy.stats.norm.pdf</td><td class="num">{v['max_abs_err_gamma_vs_scipy']:.2e}</td></tr>
    <tr><td>Analytical Vega</td><td class="mono">scipy.stats.norm.pdf</td><td class="num">{v['max_abs_err_vega_vs_scipy']:.2e}</td></tr>
    <tr><td>Implied Volatility Solver (Newton–Raphson + Bisection)</td><td class="mono">scipy.optimize.brentq</td><td class="num">{v['max_abs_err_iv_solver_vs_brentq']:.2e}</td></tr>
    <tr><td>Put–Call Parity Verification (<i>C</i> − <i>P</i> vs <i>S</i> − <i>Ke</i><sup>−<i>rT</i></sup>)</td><td>No-Arbitrage Identity</td><td class="num">{v['max_abs_err_put_call_parity']:.2e}</td></tr>
  </tbody>
</table>

<h2>ภาคผนวก ข: รายการทุก 16 Configurations ที่ทดลองในช่วง Train ({res['dates']['train'][0]} ถึง {res['dates']['train'][1]})</h2>
<table>
  <thead>
    <tr>
      <th>Configuration</th><th>โครงสร้าง</th><th>วิธี Hedge</th><th>กฎเข้า</th><th class="num">Sharpe</th><th class="num">CAGR</th><th class="num">Vol</th><th class="num">Max DD</th><th class="num">Hedges</th><th class="num">ต้นทุน</th>
    </tr>
  </thead>
  <tbody>{cfg_rows_html}</tbody>
</table>

</body>
</html>
"""
    html_path = os.path.join(REP_DIR, "QuantCU_2026_Final_Project_Theme_D_Final.html")
    pdf_path = os.path.join(REP_DIR, "QuantCU_2026_Final_Project_Theme_D_Final.pdf")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)
    weasyprint.HTML(html_path).write_pdf(pdf_path)
    print(f"Generated PDF report Final: {pdf_path}")


if __name__ == "__main__":
    main()
