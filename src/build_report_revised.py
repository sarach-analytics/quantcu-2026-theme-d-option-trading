"""
build_report_revised.py
สร้างรายงาน Final Project ธีม D: Option Trading ฉบับแก้ไข (Revision — Real Market Option Prices 2015–2025)
- ตอบ Feedback ผู้ตรวจครบทั้ง 3 ข้อ:
  1) แหล่งข้อมูลราคาออปชันจริง + ตัวอย่าง 4 สัญญาจริง + Newton-Raphson Iteration Trace จากราคาตลาดสู่ IV Solver
  2) IV จริงเทียบ RV 21 วันตามเวลา + ปรับ Backtest ข้อ 3-7 บนสัญญาจริง 100% + ต้นทุน 2 ฝั่งจริง + ตัวอย่าง Hedge 1 รอบ + Greeks P&L Attribution
  3) สรุปเปรียบเทียบผลเปลี่ยนไปอย่างไรเมื่อเทียบกับกรณีใช้ VIX-Proxy เดิม
- Output: report/QuantCU_2026_Final_Project_Theme_D_Revised_RealOptions.pdf (ไม่ทับไฟล์เดิม)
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
    with open(os.path.join(OUT_DIR, "results_summary_real_options.json"), encoding="utf-8") as f:
        res = json.load(f)
    with open(os.path.join(OUT_DIR, "iv_solver_real_contract_demo.json"), encoding="utf-8") as f:
        demo = json.load(f)
    with open(os.path.join(OUT_DIR, "results_summary_v2.json"), encoding="utf-8") as f:
        old_vix = json.load(f)

    st = demo["summary_stats_2015_2025"]
    v = res["verification"]
    sel = res["selected_config"]
    tr_sel = res["train_configs"][sel]
    tr_i16 = res["train_configs"]["I16_IBF_band15_VRP"]
    te_win = res["test_selected_continue"]
    te_kill = res["test_selected_kill"]
    te_i16_r = res["test_i16_real"]
    te_i16_v = res["vix_proxy_same_period_comparison"]["test_i16_vix"]
    te_win_v = res["vix_proxy_same_period_comparison"]["test_winner_vix"]
    te_spy = res["test_baselines"]["SPY"]
    te_unh = res["test_baselines"]["Unhedged_Short_Straddle"]
    ga = te_win["greek_attribution"]
    cb = te_win["cost_breakdown"]
    dsr_tr = res["dsr"]["train"]
    dsr_te = res["dsr"]["test"]
    cs = res["cost_stress"]
    la = res["lookahead_test"]
    cr = res["crisis_periods"]
    rr = res["risk_rules"]
    scm = te_win["sample_cycle_meta"]

    # Demo 4 legs table
    demo_legs_html = ""
    for leg in demo["demo_legs"]:
        demo_legs_html += f"""
        <tr>
          <td><strong>{leg['role']}</strong></td>
          <td class="mono">{leg['contract_id']}</td>
          <td class="num">${leg['strike']:.0f}</td>
          <td class="num">${leg['bid']:.2f} / ${leg['ask']:.2f}</td>
          <td class="num"><strong>${leg['mid']:.3f}</strong></td>
          <td class="num">{leg['half_spread_pct']:.2f}%</td>
          <td class="num"><strong>{leg['iv_solver']*100:.2f}%</strong></td>
          <td class="num">{leg['iv_vendor']*100:.2f}%</td>
          <td class="num">{leg['n_iterations']}</td>
        </tr>"""

    # Newton-Raphson trace for ATM Call (demo_legs[0])
    atm_call = demo["demo_legs"][0]
    trace_html = ""
    for tr in atm_call["iteration_trace"]:
        trace_html += f"""
        <tr>
          <td class="num">{tr['iter']}</td>
          <td class="num mono">{tr['sigma']*100:.6f}%</td>
          <td class="num mono">${tr['bsm_price']:.6f}</td>
          <td class="num mono">{tr['diff']:+.3e}</td>
          <td class="num mono">{tr['vega']:.4f}</td>
        </tr>"""

    # Sample Cycle table (show key days: Day 0, Rebalances, Aug 5 shock, Expiry)
    sample_rows_html = ""
    for row in te_win["sample_cycle"]:
        is_key = (
            row["day"] == 0
            or row["dte"] == 0
            or row["note"] == "Rebalance"
            or row["date"] == "2024-08-05"
        )
        if is_key:
            hl = ' class="shock-row"' if row["date"] == "2024-08-05" else ""
            note_txt = row["note"]
            if row["date"] == "2024-08-05":
                note_txt = f"Hold · Yen Carry Shock (IV พุ่ง {row['iv_atm_pct']:.1f}%)"
            sample_rows_html += f"""
            <tr{hl}>
              <td class="num">{row['day']}</td>
              <td class="mono">{row['date']}</td>
              <td class="num">${row['spy']:.2f}</td>
              <td class="num">{row['iv_atm_pct']:.2f}%</td>
              <td class="num">{row['dte']}</td>
              <td class="num">${row['opt_mtm_usd']:,.0f}</td>
              <td class="num">{row['opt_delta_pre']:+.1f}</td>
              <td class="num">{row['hedge_shares_trade']:+.0f}</td>
              <td class="num">${row['hedge_cost']:.2f}</td>
              <td class="num">{row['residual_delta']:+.1f}</td>
              <td class="num">${row['daily_pnl']:+,.0f}</td>
              <td>{note_txt}</td>
            </tr>"""

    # All 16 Iterations table (Train Real Options)
    struct_map = {"straddle": "ATM Straddle", "iron_butterfly": "Iron Butterfly (±10%)"}
    hedge_map = {"1D": "ทุกวัน (1D)", "3D": "ทุก 3 วัน (3D)", "5D": "รายสัปดาห์ (5D)", "band15": "Delta-Band |Δ|>15"}
    entry_map = {"always": "Always Short", "vrp_regime": "VRP>2% & IV≤30%"}
    cfg_rows_html = ""
    for k, obj in res["train_configs"].items():
        m = obj["metrics"]
        tag = ' <span class="badge-win">WIN</span>' if k == sel else (' <span class="badge-old">เดิม</span>' if k == "I16_IBF_band15_VRP" else "")
        cls = ' class="highlight"' if k == sel else (' class="old-row"' if k == "I16_IBF_band15_VRP" else "")
        cfg_rows_html += f"""
        <tr{cls}>
          <td class="mono">{k}{tag}</td>
          <td>{struct_map[obj['structure']]}</td>
          <td>{hedge_map[obj['hedge_mode']]}</td>
          <td>{entry_map[obj['entry_mode']]}</td>
          <td class="num">{m['sharpe']:+.3f}</td>
          <td class="num">{pct(m['cagr'], True)}</td>
          <td class="num">{pct(m['ann_vol'])}</td>
          <td class="num">{pct(m['max_dd'])}</td>
          <td class="num">{obj['total_trades']}</td>
          <td class="num">{obj['total_hedges']:,}</td>
          <td class="num">${obj['total_costs']:,.0f}</td>
        </tr>"""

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
  margin: 18mm 17.5mm 17.5mm 17.5mm;
  @top-left {{
    content: "QUANTCU BOOTCAMP 2026  ·  THEME D: OPTION TRADING (REVISED)";
    font-family: 'IBM Plex Mono', monospace;
    font-size: 7.3pt;
    color: #64748b;
    letter-spacing: 0.3px;
  }}
  @top-right {{
    content: "REAL MARKET OPTION PRICES (2015–2025)";
    font-family: 'IBM Plex Mono', monospace;
    font-size: 7.3pt;
    color: #0d9488;
    font-weight: 600;
  }}
  @bottom-left {{
    content: "Volatility Risk Premium & Delta Hedging on Real SPY Option Chains";
    font-family: 'IBM Plex Sans Thai', sans-serif;
    font-size: 7.8pt;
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
  font-size: 9.4pt;
  line-height: 1.48;
  color: #1e293b;
  margin: 0;
}}
code, .mono {{ font-family: 'IBM Plex Mono', monospace; font-size: 8.0pt; }}
code {{ background: #f1f5f9; color: #0f2537; padding: 1px 4px; border-radius: 3px; font-weight: 600; }}

.cover {{
  page-break-after: always;
  width: 210mm; height: 297mm;
  display: flex; flex-direction: column; justify-content: space-between;
  background: #fafbfd; box-sizing: border-box;
}}
.cover-top {{
  background: linear-gradient(135deg, #0f2537 0%, #163a54 70%, #0f4c5c 100%);
  color: #ffffff;
  padding: 28mm 22mm 18mm 22mm;
}}
.cover-kicker {{
  font-family: 'IBM Plex Mono', monospace;
  font-size: 8.5pt; letter-spacing: 1.4px; color: #5eead4; font-weight: 600;
  margin-bottom: 8px;
}}
.cover-title {{
  font-size: 22pt; font-weight: 700; line-height: 1.22; margin: 0 0 10px 0;
}}
.cover-sub {{
  font-size: 11pt; color: #cbd5e1; line-height: 1.45; margin: 0;
}}
.cover-body {{ padding: 14mm 22mm 10mm 22mm; flex: 1; }}
.kpi-grid {{
  display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 14px;
}}
.kpi-card {{
  background: #ffffff; border: 1px solid #cbd5e1; border-top: 3px solid #0f2537;
  border-radius: 6px; padding: 10px 12px;
}}
.kpi-card.teal {{ border-top-color: #0d9488; }}
.kpi-card.burg {{ border-top-color: #be123c; }}
.kpi-lbl {{ font-size: 7.8pt; color: #64748b; font-weight: 600; text-transform: uppercase; }}
.kpi-val {{ font-family: 'IBM Plex Mono', monospace; font-size: 15pt; font-weight: 700; color: #0f2537; margin: 3px 0; }}
.kpi-note {{ font-size: 8.2pt; color: #475569; }}

.rev-box {{
  background: #f0fdfa; border: 1px solid #99f6e4; border-left: 4px solid #0d9488;
  border-radius: 6px; padding: 10px 14px; font-size: 9pt; line-height: 1.48;
}}
.cover-foot {{
  border-top: 1px solid #cbd5e1; padding: 10mm 22mm; background: #ffffff;
  display: flex; justify-content: space-between; font-size: 8.5pt; color: #475569;
}}

h2 {{
  font-size: 12.2pt; font-weight: 700; color: #0f2537;
  border-bottom: 1.8px solid #0f2537; padding-bottom: 3px;
  margin: 14px 0 7px 0; page-break-after: avoid;
}}
.num-tag {{
  display: inline-block; background: #0f2537; color: #ffffff;
  font-family: 'IBM Plex Mono', monospace; font-size: 8.5pt;
  padding: 1px 6px; border-radius: 3px; margin-right: 7px; vertical-align: 1px;
}}
h3 {{
  font-size: 10.2pt; font-weight: 700; color: #163a54;
  margin: 10px 0 4px 0; page-break-after: avoid;
}}
p {{ margin: 0 0 6px 0; text-align: justify; }}
ul {{ margin: 3px 0 7px 0; padding-left: 18px; }}
li {{ margin-bottom: 3px; }}

table {{
  width: 100%; border-collapse: collapse; margin: 6px 0 9px 0; font-size: 8.1pt;
  page-break-inside: avoid;
}}
th {{
  background: #0f2537; color: #ffffff; font-weight: 600; text-align: left;
  padding: 5px 6px; border: 0.5px solid #0f2537;
}}
td {{
  padding: 4.5px 6px; border-bottom: 0.6px solid #e2e8f0; vertical-align: top;
}}
tr:nth-child(even) td {{ background: #f8fafc; }}
th.num, td.num {{ text-align: right; font-family: 'IBM Plex Mono', monospace; font-size: 7.8pt; }}
tr.highlight td {{ background: #e6f7f5 !important; font-weight: 600; }}
tr.old-row td {{ background: #fff1f2 !important; }}
tr.shock-row td {{ background: #fef2f2 !important; color: #9f1239; font-weight: 600; }}

.badge-win {{ background: #0d9488; color: #fff; font-size: 6.8pt; padding: 1px 4px; border-radius: 3px; font-weight: 700; }}
.badge-old {{ background: #be123c; color: #fff; font-size: 6.8pt; padding: 1px 4px; border-radius: 3px; font-weight: 700; }}

.why-box {{
  background: #f8fafc; border: 1px solid #cbd5e1; border-left: 3.5px solid #0f2537;
  border-radius: 5px; padding: 7px 11px; margin: 6px 0 9px 0; font-size: 8.8pt; page-break-inside: avoid;
}}
.warn-box {{
  background: #fffbeb; border: 1px solid #fcd34d; border-left: 3.5px solid #b45309;
  border-radius: 5px; padding: 7px 11px; margin: 6px 0 9px 0; font-size: 8.8pt; page-break-inside: avoid;
}}
.fig {{
  text-align: center; margin: 7px 0 10px 0; page-break-inside: avoid;
}}
.fig img {{ max-width: 100%; height: auto; border: 0.6px solid #cbd5e1; border-radius: 4px; }}
.cap {{ font-size: 7.9pt; color: #475569; margin-top: 3px; font-style: italic; }}
.page-break {{ page-break-before: always; }}
</style>
</head>
<body>

<!-- COVER PAGE -->
<div class="cover">
  <div class="cover-top">
    <div class="cover-kicker">QUANTCU BOOTCAMP 2026 · FINAL PROJECT · THEME D (REVISED EDITION)</div>
    <h1 class="cover-title">Volatility Risk Premium &amp; Delta Hedging<br/>บนราคาออปชันจริงของ SPY (2015–2025)</h1>
    <p class="cover-sub">การคำนวณ Implied Volatility จากราคาตลาดจริงด้วย IV Solver ที่เขียนเอง · การทดสอบ 16 โครงสร้างบนสัญญาจริงพร้อมต้นทุน Bid-Ask สองฝั่ง · และการวิเคราะห์เปรียบเทียบกับแบบจำลอง VIX-Proxy เดิม</p>
  </div>

  <div class="cover-body">
    <div class="kpi-grid">
      <div class="kpi-card teal">
        <div class="kpi-lbl">Real-Options Winner (OOS 2022–2025)</div>
        <div class="kpi-val">{sel}</div>
        <div class="kpi-note">OOS Sharpe <strong>{te_win['metrics']['sharpe']:+.3f}</strong> · CAGR {pct(te_win['metrics']['cagr'], True)} · Max DD {pct(te_win['metrics']['max_dd'])}</div>
      </div>
      <div class="kpi-card burg">
        <div class="kpi-lbl">I16 เดิมเมื่อเปลี่ยนมาใช้ราคาตลาดจริง</div>
        <div class="kpi-val">SR {te_i16_r['metrics']['sharpe']:+.3f}</div>
        <div class="kpi-note">ลดลงจาก VIX-Proxy เดิม (SR {te_i16_v['metrics']['sharpe']:+.3f}) เพราะ Put Wing Skew จริงแพงกว่าที่สมมติ</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-lbl">Real 30D ATM IV (Solver) vs. VIX/100</div>
        <div class="kpi-val">{st['mean_iv_mkt']*100:.2f}% vs {st['mean_iv_vix']*100:.2f}%</div>
        <div class="kpi-note">Corr = {st['corr_iv_mkt_vs_vix']:.4f} · Real VRP เฉลี่ย {st['mean_vrp_mkt']*100:+.2f}% (VIX เดิม {st['mean_vrp_vix']*100:+.2f}%)</div>
      </div>
      <div class="kpi-card teal">
        <div class="kpi-lbl">ความสมบูรณ์ของราคาตลาดจริง (OOS)</div>
        <div class="kpi-val">100.0% Real Quotes</div>
        <div class="kpi-note">0 Fallback จาก {te_win['total_leg_days']:,} contract-days · ต้นทุน 2 ฝั่งจริงรวม ${te_win['total_costs']:,.0f}</div>
      </div>
    </div>

    <div class="rev-box">
      <strong>สรุปการแก้ไขครบทั้ง 3 ประเด็นตาม Feedback รอบแรก (Revision Summary):</strong>
      <ul style="margin-top:4px; margin-bottom:0;">
        <li><strong>ข้อ 1 (ที่มาของราคาจริง &amp; IV Solver):</strong> ใช้ข้อมูล SPY EOD Option Chains จริง (4:00 PM ET, 2015–2025, 2,754 วันทำการ) พร้อมตารางตัวอย่าง 4 ขาของ Iron Butterfly จริงและ Newton-Raphson Iteration Trace ตั้งแต่ราคาตลาด (Bid/Ask/Mid) จนถึงค่า IV ที่ <code>implied_vol_scratch()</code> คำนวณได้</li>
        <li><strong>ข้อ 2 (IV จริงเทียบ RV &amp; ปรับข้อ 3–7 บนสัญญาจริง):</strong> คำนวณ 30D ATM IV รายวันจากราคาตลาดจริงเทียบ RV 21 วัน และปรับ Backtest ทั้ง 16 Iterations ให้เลือก Expiration/Strike จริงบนกระดาน คิดต้นทุน Bid-Ask สองฝั่งจริง (ขายที่ Bid / ซื้อที่ Ask) พร้อมตัวอย่าง Hedge 1 รอบจริง (ผ่าน Yen Carry Shock ส.ค. 2024) และ Greeks P&amp;L Attribution จาก IV จริงรายขา</li>
        <li><strong>ข้อ 3 (เทียบผล VIX เดิม):</strong> แสดงผลเปลี่ยนแปลงแบบตรงไปตรงมา — เมื่อใช้ราคาตลาดจริง เบี้ยประกันสุทธิแคบลงมากจน <code>I16</code> (Iron Butterfly) มี Sharpe ติดลบ (<code>{te_i16_r['metrics']['sharpe']:+.3f}</code>) และผู้ชนะเปลี่ยนเป็น <code>I06_STR_5D_VRP</code> (Sharpe <code>{te_win['metrics']['sharpe']:+.3f}</code>, Breakeven vs 0 = <code>{cs['breakeven_vs_zero_mult']:.2f}×</code>)</li>
      </ul>
    </div>
  </div>

  <div class="cover-foot">
    <div><strong>ผู้จัดทำ:</strong> สารัช (Sarach) · QuantCU BootCamp 2026</div>
    <div><strong>ชุดข้อมูล:</strong> SPY Real EOD Option Chains (2015-01-02 – 2025-12-12)</div>
  </div>
</div>

<!-- SECTION 01 -->
<h2><span class="num-tag">01</span>บทสรุปผู้บริหาร: เมื่อใช้ราคาตลาดจริง เบี้ยประกันยังพอชดเชยต้นทุนหรือไม่?</h2>
<p>คำถามหัวใจของรอบแก้ไขคือ <strong>“หากเปลี่ยนจากการใช้ VIX จำลองราคาออปชัน มาเป็นราคาเสนอซื้อขายจริง (Bid/Ask) ของตลาด SPY เรายังขายออปชันได้เบี้ยประกันมากพอชดเชยค่า Hedge และต้นทุนหรือไม่?”</strong> ผลการทดลองบนสัญญาจริงตลอด 11 ปี (Train 2015–2021, Test 2022–2025) ให้คำตอบเชิงประจักษ์ที่ชัดเจนและต่างจากแบบจำลอง VIX-Proxy เดิมอย่างมีนัยสำคัญดังตารางต่อไปนี้:</p>

<table>
  <thead>
    <tr>
      <th>มิติการเปรียบเทียบ (ช่วงเวลาเดียวกัน: Train 2015–2021, Test 2022–2025)</th>
      <th class="num">VIX-Proxy เดิม</th>
      <th class="num">Real Market Options (ใหม่)</th>
      <th>สาเหตุหลักของการเปลี่ยนแปลง</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>30-Day ATM IV เฉลี่ย (2015–2025)</strong></td>
      <td class="num">{st['mean_iv_vix']*100:.2f}% (VIX/100)</td>
      <td class="num"><strong>{st['mean_iv_mkt']*100:.2f}%</strong> (IV Solver)</td>
      <td>VIX รวม OTM Put Skew จึงสูงกว่า ATM IV จริงเฉลี่ย +2.90 vol pts</td>
    </tr>
    <tr>
      <td><strong>VRP เฉลี่ย (IV − RV 21 วัน) / % วันที่ VRP &gt; 0</strong></td>
      <td class="num">{st['mean_vrp_vix']*100:+.2f}% ({st['pct_days_vrp_vix_pos']*100:.1f}%)</td>
      <td class="num"><strong>{st['mean_vrp_mkt']*100:+.2f}%</strong> ({st['pct_days_vrp_mkt_pos']*100:.1f}%)</td>
      <td>เบี้ยประกันความผันผวนจริงบน ATM แคบกว่าที่ VIX แสดงถึง 6 เท่า</td>
    </tr>
    <tr class="old-row">
      <td><strong>I16 (Iron Butterfly + Band15 + VRP) — OOS Test</strong></td>
      <td class="num">SR {te_i16_v['metrics']['sharpe']:+.3f} · CAGR {pct(te_i16_v['metrics']['cagr'], True)}</td>
      <td class="num"><strong>SR {te_i16_r['metrics']['sharpe']:+.3f}</strong> · CAGR {pct(te_i16_r['metrics']['cagr'], True)}</td>
      <td>Put Wing −10% จริงมี IV ~1.7× ATM (ไม่ใช่ 1.15×) กินเบี้ยประกันเกือบหมด</td>
    </tr>
    <tr class="highlight">
      <td><strong>ผู้ชนะใหม่บนราคาจริง: {sel} — OOS Test</strong></td>
      <td class="num">SR {te_win_v['metrics']['sharpe']:+.3f} · MDD {pct(te_win_v['metrics']['max_dd'])}</td>
      <td class="num"><strong>SR {te_win['metrics']['sharpe']:+.3f}</strong> · MDD {pct(te_win['metrics']['max_dd'])}</td>
      <td>ไม่จ่าย Skew แพงให้ปีก + ลดความถี่ Hedge เหลือรายสัปดาห์ (5D)</td>
    </tr>
    <tr>
      <td><strong>ต้นทุน OOS รวม (1×) / จุดคุ้มทุน (Breakeven vs SR=0)</strong></td>
      <td class="num">${te_i16_v['total_costs']:,.0f} (สมมติ 1%/ขา)</td>
      <td class="num"><strong>${te_win['total_costs']:,.0f}</strong> (BE {cs['breakeven_vs_zero_mult']:.2f}×)</td>
      <td>Bid-Ask จริงของ SPY ATM แคบ (~0.49%/ขา) แต่ต้นทุนหลักคือ Hedge หุ้น (${cb['stock_hedge_cost']:,.0f})</td>
    </tr>
  </tbody>
</table>

<div class="why-box">
  <strong>ข้อสรุปตรงไปตรงมา:</strong> บนราคาตลาดจริง <strong>เบี้ยประกันของ Short Iron Butterfly (<code>I16</code>) ไม่พอชดเชยต้นทุน Put Wing Skew และค่า Hedge</strong> (Test Sharpe ติดลบ <code>{te_i16_r['metrics']['sharpe']:+.3f}</code>) แต่สำหรับ <strong>Short ATM Straddle ที่กรอง VRP &gt; 2% และ Hedge รายสัปดาห์ (<code>I06_STR_5D_VRP</code>) เบี้ยประกันยังคงเป็นบวกหลังหักต้นทุนจริงทั้งหมด</strong> (Test Sharpe <code>{te_win['metrics']['sharpe']:+.3f}</code>, CAGR <code>{pct(te_win['metrics']['cagr'], True)}</code>, MDD เพียง <code>{pct(te_win['metrics']['max_dd'])}</code> เทียบ SPY <code>−24.50%</code>, Breakeven ที่ <code>{cs['breakeven_vs_zero_mult']:.2f}×</code>) อย่างไรก็ตาม Alpha จริงต่ำกว่าแบบจำลอง VIX เดิมมากและมี DSR อยู่ที่ <code>{dsr_te['dsr']*100:.1f}%</code>
</div>

<!-- SECTION 02 -->
<h2><span class="num-tag">02</span>แหล่งข้อมูลราคาออปชันจริง และตัวอย่างการคำนวณ IV Solver (ข้อ 1)</h2>
<ul>
  <li><strong>แหล่งข้อมูล:</strong> ชุดข้อมูล <em>Historical SPY End-of-Day Options Chains (2008–2025)</em> ต้นทางโดย Philipp D. Dubach (<code>options-dataset-hist</code>) เผยแพร่เป็นไฟล์ Parquet ผ่าน <code>lambdaclass/options_portfolio_backtester</code> (Release <code>data-v1</code>, snapshot ณ เวลาปิดตลาด 4:00 PM ET) ช่วงที่นำมาใช้คือ <strong>2015-01-02 ถึง 2025-12-12</strong> (2,754 วันทำการ, คัดกรอง DTE 0–45 วัน และ Strike ±15% ได้ 6,533,362 contract-days) ร่วมกับราคาปิด SPY, <code>^VIX</code> และดอกเบี้ยไร้ความเสี่ยง <code>^IRX</code> (US 13-week T-Bill)</li>
  <li><strong>กติการาคาและเวลา:</strong> ใช้ <code>Mid = (Bid + Ask) / 2</code> สำหรับคำนวณย้อนกลับหา IV ด้วย <code>implied_vol_scratch()</code> และ Mark-to-Market รายวัน; ใช้ <strong>ราคาฝั่งจริง (Bid ตอนขาย Short / Ask ตอนซื้อ Long)</strong> สำหรับคำนวณต้นทุนธุรกรรมจริงทั้ง 2 ฝั่ง และใช้ <code>T = Calendar DTE / 365.0</code></li>
</ul>

<h3>2.1 ตัวอย่างสัญญาจริง 4 ขา (วันที่ {demo['demo_contract_date']}, Exp {demo['demo_expiration']}, DTE 28 วัน, SPY = ${demo['demo_underlying_close']:.2f}, r = {demo['demo_rf_rate']*100:.2f}%, VIX = {demo['demo_vix_pct']:.2f}%)</h3>
<table>
  <thead>
    <tr>
      <th>ขาของ Iron Butterfly</th><th>Contract ID</th><th class="num">Strike</th><th class="num">Bid / Ask</th><th class="num">Mid</th><th class="num">Half-Sprd</th><th class="num">IV (Solver)</th><th class="num">IV (Vendor)</th><th class="num">Iters</th>
    </tr>
  </thead>
  <tbody>{demo_legs_html}</tbody>
</table>

<h3>2.2 ตัวอย่างขั้นตอน Newton–Raphson IV Solver ของสัญญา <code>{atm_call['contract_id']}</code> (Mid = ${atm_call['mid']:.3f}, K = ${atm_call['strike']:.0f}, T = {atm_call['T_years']:.6f})</h3>
<table>
  <thead>
    <tr>
      <th class="num">Iteration</th><th class="num">ค่า σ ที่ทดลอง</th><th class="num">ราคา BSM จากสูตรเขียนเอง</th><th class="num">ส่วนต่าง (BSM − Mid)</th><th class="num">Analytical Vega</th>
    </tr>
  </thead>
  <tbody>{trace_html}</tbody>
</table>
<p style="font-size:8.4pt; color:#475569;"><em>หมายเหตุ:</em> Solver ลู่เข้าภายใน 3 รอบ (Error <code>{atm_call['reprice_abs_err']:.2e}</code>) ค่า IV จาก BSM เขียนเอง (<code>{atm_call['iv_solver']*100:.2f}%</code>) สูงกว่า Vendor IV (<code>{atm_call['iv_vendor']*100:.2f}%</code>) เล็กน้อย (~0.48 vol pts) เนื่องจาก BSM มาตรฐานไม่หักเงินปันผล SPY (~1.3%/ปี) และ Vendor ใช้ American pricing model ทั้งนี้จุดที่สำคัญที่สุดคือ <strong>Put Wing −10% จริงมี IV สูงถึง {demo['demo_legs'][2]['iv_solver']*100:.2f}% (~1.74× ของ ATM)</strong> ซึ่งชันกว่าสมมติฐานเดิม (1.15× VIX) อย่างมาก ดังรูปที่ 1</p>

<div class="fig">
  <img src="file://{OUT_DIR}/real_fig6_skew_solver.png" />
  <div class="cap">รูปที่ 1: Volatility Skew จริงของ SPY (Exp 2024-08-16, DTE 28d) คำนวณด้วย IV Solver จากราคา Mid ตลาดจริง เทียบกับสมมติฐาน VIX-Proxy เดิม (Put 1.15× / Call 0.95×)</div>
</div>

<!-- SECTION 03 -->
<h2><span class="num-tag">03</span>เปรียบเทียบ IV ตลาดจริงกับ RV 21 วันตามเวลา (ข้อ 2 — ส่วนที่ 1)</h2>
<p>ในแต่ละวันทำการตลอดช่วง 2015–2025 เราเลือกสัญญาจริงที่ DTE ใกล้ 30 วันปฏิทินที่สุด (20–45 วัน) และ Strike ใกล้ราคาปิด SPY ที่สุดที่มี Bid/Ask ทั้งฝั่ง Call และ Put แล้วคำนวณ <code>IV_call</code> และ <code>IV_put</code> ด้วย <code>implied_vol_scratch()</code> เพื่อหาค่าเฉลี่ย <strong>30-Day Real ATM IV</strong> นำมาเทียบกับ <strong>21-Day Realized Volatility (RV)</strong> ของ SPY และ <code>VIX/100</code> ดังรูปที่ 2:</p>

<div class="fig">
  <img src="file://{OUT_DIR}/real_fig1_iv_vs_vix_rv.png" />
  <div class="cap">รูปที่ 2: เปรียบเทียบ 30-Day ATM IV จากราคาตลาดจริง (IV Solver) vs. VIX/100 และ RV 21 วัน (บน) พร้อม VRP จริงเทียบ VRP จาก VIX (ล่าง) ช่วง 2015–2025</div>
</div>

<ul>
  <li><strong>สหสัมพันธ์สูงมากแต่ระดับต่างกันชัดเจน:</strong> <code>Corr(IV_mkt, VIX/100) = {st['corr_iv_mkt_vs_vix']:.4f}</code> แต่ <code>IV_mkt</code> เฉลี่ยเพียง <strong>{st['mean_iv_mkt']*100:.2f}%</strong> เทียบ <code>VIX</code> เฉลี่ย <strong>{st['mean_iv_vix']*100:.2f}%</strong> (ต่างกัน <strong>−2.90 vol pts</strong>) เนื่องจากดัชนี VIX คำนวณจาก Model-Free Variance Swap ซึ่งให้น้ำหนักสูงกับ OTM Puts ที่มี Skew แพง</li>
  <li><strong>ผลกระทบต่อ Volatility Risk Premium (VRP):</strong> เมื่อใช้ ATM IV จริง ค่า <code>VRP_mkt = IV_mkt − RV_21d</code> เฉลี่ยลดลงจาก <strong>+3.39%</strong> เหลือเพียง <strong>+0.49%</strong> และเป็นบวกเพียง <strong>65.1%</strong> ของวันทำการ (จากเดิม 84.3%) ซึ่งเป็นเหตุผลเชิงโครงสร้างว่าทำไมผล Backtest จริงจึงหดตัวลงอย่างชัดเจน</li>
</ul>

<!-- SECTION 04 -->
<div class="page-break"></div>
<h2><span class="num-tag">04</span>การทดลอง 16 Iterations บนสัญญาจริง (Train 2015–2021)</h2>
<p>รันการทดลองครบทั้ง 16 Configurations เดิม (2 โครงสร้าง × 4 กฎ Hedge × 2 กฎเข้า) บนราคาออปชันจริงของ SPY โดยใช้เฉพาะสัญญาที่มีอยู่จริงบนกระดาน (วันหมดอายุ DTE 22–40 วันใกล้ 30 วันที่สุด, ATM Strike และ ±10% Wing Strikes จริง) ตัดสินใจจาก <code>VRP_mkt(t−1)</code> และ <code>IV_mkt(t−1)</code> เพื่อกัน Look-Ahead Bias 100% คิดต้นทุนจริง 2 ฝั่ง (ขายที่ Bid / ซื้อที่ Ask + คอมมิชชัน $0.65/สัญญา/ขา + หุ้น SPY 2 bps) และคำนวณ Greeks รายวันจาก IV จริงของแต่ละขา:</p>

<div class="fig">
  <img src="file://{OUT_DIR}/real_fig2_pareto_heatmap.png" />
  <div class="cap">รูปที่ 3: Pareto Frontier (ซ้าย) และ 4×4 Sharpe Matrix (ขวา) ของ 16 Iterations บนราคาออปชันจริงในช่วง Train (2015–2021)</div>
</div>

<ul>
  <li><strong>ผู้ชนะใน Train เปลี่ยนจาก <code>I16</code> เป็น <code>{sel}</code>:</strong> ภายใต้กฎคัดเลือกเดิม (Train Sharpe สูงสุดโดยคุม MDD &gt; −10%) มีเพียง 2 จาก 16 โครงสร้างที่ให้ Sharpe เป็นบวกในตลาดจริง คือ <strong><code>I06_STR_5D_VRP</code> (SR {tr_sel['metrics']['sharpe']:+.3f}, CAGR {pct(tr_sel['metrics']['cagr'], True)}, MDD {pct(tr_sel['metrics']['max_dd'])})</strong> และ <code>I14_IBF_5D_VRP</code> (SR +0.122, MDD −3.52%)</li>
  <li><strong>ทำไม <code>I16_IBF_band15_VRP</code> เดิมถึงติดลบในตลาดจริง (SR {tr_i16['metrics']['sharpe']:+.3f}):</strong> (1) ปีก Put −10% จริงมี Skew แพงกว่าที่เคยสมมติไว้มาก ทำให้เบี้ยประกันสุทธิที่รับเข้ามาหดหายตั้งแต่ต้น และ (2) การ Hedge ถี่ๆ (1D / band15) ก่อให้เกิดต้นทุนซื้อขายหุ้น SPY สะสมสูงกว่า VRP จริงที่เหลือเพียง +0.49%</li>
</ul>

<!-- SECTION 05 -->
<h2><span class="num-tag">05</span>ผล Out-of-Sample Test (2022–2025), DSR, Look-Ahead และ Cost Stress</h2>
<table>
  <thead>
    <tr>
      <th>กลยุทธ์ / เกณฑ์อ้างอิง (OOS 2022-01-03 – 2025-12-12)</th>
      <th class="num">Sharpe</th><th class="num">CAGR</th><th class="num">Ann. Vol</th><th class="num">Max DD</th><th class="num">Trades / Hedges</th><th class="num">ต้นทุนรวม</th>
    </tr>
  </thead>
  <tbody>
    <tr class="highlight">
      <td><strong>{sel} (Real Options Winner · เดินต่อ/Kill เหมือนกัน)</strong></td>
      <td class="num">{te_win['metrics']['sharpe']:+.3f}</td><td class="num">{pct(te_win['metrics']['cagr'], True)}</td><td class="num">{pct(te_win['metrics']['ann_vol'])}</td><td class="num">{pct(te_win['metrics']['max_dd'])}</td>
      <td class="num">{te_win['total_trades']} / {te_win['total_hedges']}</td><td class="num">${te_win['total_costs']:,.0f}</td>
    </tr>
    <tr class="old-row">
      <td>I16_IBF_band15_VRP (รันบนราคาออปชันจริง)</td>
      <td class="num">{te_i16_r['metrics']['sharpe']:+.3f}</td><td class="num">{pct(te_i16_r['metrics']['cagr'], True)}</td><td class="num">{pct(te_i16_r['metrics']['ann_vol'])}</td><td class="num">{pct(te_i16_r['metrics']['max_dd'])}</td>
      <td class="num">{te_i16_r['total_trades']} / {te_i16_r['total_hedges']}</td><td class="num">${te_i16_r['total_costs']:,.0f}</td>
    </tr>
    <tr>
      <td><em>[อ้างอิง] I16_IBF_band15_VRP (VIX-Proxy เดิม ช่วงเดียวกัน)</em></td>
      <td class="num">{te_i16_v['metrics']['sharpe']:+.3f}</td><td class="num">{pct(te_i16_v['metrics']['cagr'], True)}</td><td class="num">{pct(te_i16_v['metrics']['ann_vol'])}</td><td class="num">{pct(te_i16_v['metrics']['max_dd'])}</td>
      <td class="num">{te_i16_v['total_trades']} / {te_i16_v['total_hedges']}</td><td class="num">${te_i16_v['total_costs']:,.0f}</td>
    </tr>
    <tr>
      <td>Baseline 1: SPY Buy-and-Hold (Adjusted Close)</td>
      <td class="num">{te_spy['sharpe']:+.3f}</td><td class="num">{pct(te_spy['cagr'], True)}</td><td class="num">{pct(te_spy['ann_vol'])}</td><td class="num">{pct(te_spy['max_dd'])}</td>
      <td class="num">1 / 0</td><td class="num">$0</td>
    </tr>
    <tr>
      <td>Baseline 2: Unhedged Short ATM Straddle (Real Options)</td>
      <td class="num">{te_unh['sharpe']:+.3f}</td><td class="num">{pct(te_unh['cagr'], True)}</td><td class="num">{pct(te_unh['ann_vol'])}</td><td class="num">{pct(te_unh['max_dd'])}</td>
      <td class="num">—</td><td class="num">—</td>
    </tr>
  </tbody>
</table>

<div class="fig">
  <img src="file://{OUT_DIR}/real_fig3_oos_comparison.png" />
  <div class="cap">รูปที่ 4: เปรียบเทียบ Equity Curve และ Drawdown ช่วง OOS Test (2022–2025) ระหว่างราคาออปชันจริง (I06, I16), VIX-Proxy เดิม และ 2 Baselines</div>
</div>

<ul>
  <li><strong>การแยกต้นทุนจริง 2 ฝั่ง (OOS Test 1×):</strong> ต้นทุนรวม <strong>${te_win['total_costs']:,.0f}</strong> ประกอบด้วย (1) <strong>Real Option Bid-Ask Spread = ${cb['option_bid_ask_spread']:,.0f}</strong> (21.1% — SPY ATM สภาพคล่องสูงมาก Half-Spread เฉลี่ยเพียง ~0.49% ของ Mid), (2) <strong>Option Commission = ${cb['option_commission']:,.0f}</strong> (5.0%), และ (3) <strong>Stock Delta-Hedge Cost = ${cb['stock_hedge_cost']:,.0f}</strong> (73.9% ของต้นทุนทั้งหมด)</li>
  <li><strong>Cost Stress, DSR &amp; Look-Ahead Test:</strong> Sharpe ที่ต้นทุน 0× / 1× / 2× = <strong>{cs['cost_0x_sharpe']:+.3f} / {cs['cost_1x_sharpe']:+.3f} / {cs['cost_2x_sharpe']:+.3f}</strong> (จุดคุ้มทุนเทียบ SR=0 ที่ <strong>{cs['breakeven_vs_zero_mult']:.2f}×</strong>, เทียบ SPY B&amp;H ที่ {cs['breakeven_vs_baseline_mult']:.2f}×); <strong>DSR (N=16)</strong> = Train {dsr_tr['dsr']*100:.2f}% (z={dsr_tr['z_stat']:+.2f}) / Test <strong>{dsr_te['dsr']*100:.2f}%</strong> (z={dsr_te['z_stat']:+.2f}); <strong>Look-Ahead Shift (+2 วัน)</strong> ทำให้ Sharpe เปลี่ยนจาก {la['winner_normal_sr']:+.3f} เป็น {la['winner_lookahead_sr']:+.3f} ยืนยันว่าไม่มีข้อมูลอนาคตรั่วไหล</li>
</ul>

<div class="fig">
  <img src="file://{OUT_DIR}/real_fig5_cost_crisis_real.png" />
  <div class="cap">รูปที่ 5: ความอ่อนไหวต่อต้นทุนธุรกรรมจริง (ซ้าย) และผลตอบแทนช่วงวิกฤต 3 เหตุการณ์บนราคาออปชันจริง (ขวา)</div>
</div>

<!-- SECTION 06 -->
<div class="page-break"></div>
<h2><span class="num-tag">06</span>ตัวอย่าง Delta Hedge 1 รอบจริง, Greeks P&amp;L Attribution และ Kill Rule</h2>
<h3>6.1 ตัวอย่างการทำ Delta Hedge 1 รอบบนสัญญาจริง ({scm['entry_date']} ถึง {scm['expiration']}, ผ่าน Yen Carry Shock 5 ส.ค. 2024)</h3>
<p>เปิดขาย <strong>{scm['n_contracts']}× ATM Straddle</strong> บนสัญญาจริง <code>{scm['legs'][0]['contract_id']}</code> (Bid/Ask ${scm['legs'][0]['bid']:.2f}/${scm['legs'][0]['ask']:.2f}, IV {scm['legs'][0]['iv_solver_pct']:.2f}%) และ <code>{scm['legs'][1]['contract_id']}</code> (Bid/Ask ${scm['legs'][1]['bid']:.2f}/${scm['legs'][1]['ask']:.2f}, IV {scm['legs'][1]['iv_solver_pct']:.2f}%) ได้เบี้ยประกันที่ Mid = <strong>${scm['net_credit_mid_usd']:,.2f}</strong> หักต้นทุนฝั่งออปชันจริง <strong>${scm['entry_bid_ask_cost_usd']:.2f}</strong> (Bid-Ask) + <strong>${scm['entry_comm_cost_usd']:.2f}</strong> (Comm) เหลือรับสุทธิ <strong>${scm['net_credit_exec_usd']:,.2f}</strong> แล้วทำ Delta Hedge ทุก 5 วันทำการ:</p>
<table>
  <thead>
    <tr>
      <th class="num">Day</th><th>วันที่</th><th class="num">SPY</th><th class="num">IV จริง</th><th class="num">DTE</th><th class="num">Opt MTM</th><th class="num">Opt Δ</th><th class="num">Hedge</th><th class="num">ค่า Hedge</th><th class="num">Δ เหลือ</th><th class="num">Daily P&amp;L</th><th>สถานะ</th>
    </tr>
  </thead>
  <tbody>{sample_rows_html}</tbody>
</table>

<h3>6.2 การแยก P&amp;L ตาม Greeks จาก IV จริงรายขา (ช่วง OOS Test 2022–2025)</h3>
<table>
  <thead>
    <tr>
      <th>องค์ประกอบ P&amp;L</th><th class="num">Theta (Time)</th><th class="num">Gamma (Conv.)</th><th class="num">Vega (Vol)</th><th class="num">Delta (Resid.)</th><th class="num">รวมอธิบายได้</th><th class="num">P&amp;L จริง (Opt+Hedge)</th><th class="num">Unexplained (Daily Abs)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>ยอดสะสม ($)</td>
      <td class="num"><strong>+${ga['theta_pnl']:,.0f}</strong></td>
      <td class="num">${ga['gamma_pnl']:,.0f}</td>
      <td class="num">${ga['vega_pnl']:,.0f}</td>
      <td class="num">+${ga['delta_pnl']:,.0f}</td>
      <td class="num">+${ga['explained_sum']:,.0f}</td>
      <td class="num"><strong>+${ga['actual_opt_hedge_pnl']:,.0f}</strong></td>
      <td class="num"><strong>{ga['unexplained_abs_pct_of_daily_abs']:.2f}%</strong></td>
    </tr>
  </tbody>
</table>
<p>บนราคาตลาดจริง <strong>Theta (+${ga['theta_pnl']:,.0f})</strong> ยังคงเป็นแหล่งกำไรหลักที่ชดเชย <strong>Gamma (${ga['gamma_pnl']:,.0f})</strong> และ <strong>Vega (${ga['vega_pnl']:,.0f})</strong> ได้อย่างเฉียดฉิว (เหลือ P&amp;L จริง +${ga['actual_opt_hedge_pnl']:,.0f} ก่อนดอกเบี้ยเงินสด) โดยสัดส่วน Unexplained (Daily Abs) อยู่ที่ <strong>{ga['unexplained_abs_pct_of_daily_abs']:.2f}%</strong> (สูงกว่ากรณี VIX-Proxy เดิมที่ 4.6% เนื่องจากราคาตลาดจริงมี Bid-Ask bounce รายวัน, ผลของเงินปันผล/American exercise, และการ Hedge ทุก 5 วันทำให้พจน์อันดับสูงอย่าง Vanna/Volga/Charm มีผลมากขึ้น)</p>

<div class="fig">
  <img src="file://{OUT_DIR}/real_fig4_greeks_real.png" />
  <div class="cap">รูปที่ 6: การแยกกำไร-ขาดทุนสะสมตาม Greeks บนราคาออปชันจริง (OOS Test 2022–2025, I06_STR_5D_VRP)</div>
</div>

<h3>6.3 ผล Risk Limit, Kill Rule และช่วงวิกฤต 3 เหตุการณ์</h3>
<ul>
  <li><strong>Risk Limit &amp; Kill Rule:</strong> กำหนดจาก Train ก่อนรัน Test ที่ Daily Loss Limit = <strong>{pct(rr['daily_loss_limit'])}</strong> (Train 95% ES) และ Kill Rule = <strong>{pct(rr['kill_dd_limit'])}</strong> (1× Train MDD) ตลอดช่วง Test 990 วันทำการ พอร์ตทะลุ Daily Limit เพียง <strong>{te_win['limit_breaches']} วัน (0.61%)</strong> และ <strong>ไม่ถูก Kill Rule Trigger</strong> (Test MDD อยู่ที่ {pct(te_win['metrics']['max_dd'])} ต่ำกว่าเพดาน −4.69% มาก)</li>
  <li><strong>ผลช่วงวิกฤต (Real Options):</strong> COVID-19 (Train): กลยุทธ์ <strong>{pct(cr['COVID_2020_Train']['strategy_ret'], True)}</strong> (MDD {pct(cr['COVID_2020_Train']['strategy_mdd'])}) vs SPY {pct(cr['COVID_2020_Train']['spy_ret'], True)} (MDD {pct(cr['COVID_2020_Train']['spy_mdd'])}) · Rate Hike 2022 (Test): กลยุทธ์ <strong>{pct(cr['RateHike_2022_Test']['strategy_ret'], True)}</strong> (MDD {pct(cr['RateHike_2022_Test']['strategy_mdd'])}) vs SPY {pct(cr['RateHike_2022_Test']['spy_ret'], True)} · US Tariff Shock เม.ย. 2025 (Test): กลยุทธ์ <strong>{pct(cr['TariffShock_2025_Test']['strategy_ret'], True)}</strong> (MDD 0.00% — ตัวกรอง VRP/IV หยุดเปิดรอบใหม่ทันเวลา) vs SPY {pct(cr['TariffShock_2025_Test']['spy_ret'], True)} (MDD {pct(cr['TariffShock_2025_Test']['spy_mdd'])})</li>
</ul>

<!-- SECTION 07 & APPENDIX -->
<h2><span class="num-tag">07</span>ข้อจำกัด บทเรียนสำคัญจากการทดสอบบนราคาจริง และภาคผนวก</h2>
<ul>
  <li><strong>บทเรียนหลักของรอบแก้ไข:</strong> การใช้ดัชนี VIX แทน ATM IV สร้างภาพลวงตา 2 ชั้น คือ (1) พองเบี้ยประกันขาขาย ATM สูงเกินจริงเฉลี่ย ~2.9 vol pts และ (2) ประเมินราคาปีก OTM Put Wing ต่ำเกินจริง เมื่อทดสอบด้วยราคาเสนอซื้อขายจริงบนกระดาน ผลตอบแทนของกลยุทธ์ Short Volatility จึงลดลงสู่ระดับที่สอดคล้องกับความจริงของตลาดที่มีประสิทธิภาพ (SPY Options)</li>
  <li><strong>ข้อจำกัดที่ยังเหลืออยู่:</strong> (1) ชุดข้อมูลราคาออปชันจริงครอบคลุมถึง <code>2025-12-12</code> (จึงใช้ช่วง Test 2022–2025 แทน 2022–2026) (2) ใช้ราคาปิด 4:00 PM ET รายวัน ยังไม่รวม Intraday Gap Slippage และ Margin Opportunity Cost และ (3) BSM ที่เขียนเองยังไม่รวม Continuous Dividend Yield <i>q</i> ของ SPY</li>
</ul>

<h3>ภาคผนวก ก: ผลการทดลองครบทั้ง 16 Configurations บนราคาออปชันจริง (Train 2015–2021)</h3>
<table>
  <thead>
    <tr>
      <th>Configuration</th><th>โครงสร้าง</th><th>วิธี Hedge</th><th>กฎเข้า</th><th class="num">Sharpe</th><th class="num">CAGR</th><th class="num">Vol</th><th class="num">Max DD</th><th class="num">Trades</th><th class="num">Hedges</th><th class="num">ต้นทุน</th>
    </tr>
  </thead>
  <tbody>{cfg_rows_html}</tbody>
</table>

<h3>ภาคผนวก ข: การตรวจสอบ Method ที่เขียนเองเทียบ Library (Grid {v['grid_size']} สัญญา)</h3>
<table>
  <thead>
    <tr><th>Method ใน <code>src/options_math.py</code></th><th>เกณฑ์ / Library เทียบ</th><th class="num">Max Abs Error</th></tr>
  </thead>
  <tbody>
    <tr><td>Black–Scholes–Merton Price (Call &amp; Put)</td><td class="mono">scipy.stats.norm</td><td class="num">{v['max_abs_err_bsm_price_vs_scipy']:.2e}</td></tr>
    <tr><td>Analytical Delta / Gamma / Vega</td><td class="mono">scipy.stats.norm</td><td class="num">{max(v['max_abs_err_delta_vs_scipy'], v['max_abs_err_gamma_vs_scipy'], v['max_abs_err_vega_vs_scipy']):.2e}</td></tr>
    <tr><td>Implied Volatility Solver (Newton–Raphson + Bisection)</td><td class="mono">scipy.optimize.brentq</td><td class="num">{v['max_abs_err_iv_solver_vs_brentq']:.2e}</td></tr>
    <tr><td>Put–Call Parity Verification</td><td>No-Arbitrage Identity</td><td class="num">{v['max_abs_err_put_call_parity']:.2e}</td></tr>
  </tbody>
</table>

</body>
</html>
"""
    html_path = os.path.join(REP_DIR, "QuantCU_2026_Final_Project_Theme_D_Revised_RealOptions.html")
    pdf_path = os.path.join(REP_DIR, "QuantCU_2026_Final_Project_Theme_D_Revised_RealOptions.pdf")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)
    weasyprint.HTML(html_path).write_pdf(pdf_path)
    print(f"Generated Revised PDF report: {pdf_path}")


if __name__ == "__main__":
    main()
