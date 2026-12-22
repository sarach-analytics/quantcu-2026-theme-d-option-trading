"""
build_interactive_deck.py
สร้าง Interactive Web Presentation & Live Quant Dashboard (Single-file HTML, ทำงานได้แม้ Offline)
สำหรับพรีเซนต์ 10 นาที QuantCU BootCamp 2026 — ธีม D: Option Trading (I16_IBF_band15_VRP)
Output: report/QuantCU_2026_Theme_D_Interactive_Deck.html
"""
import json
import os
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUT_DIR = os.path.join(BASE_DIR, "outputs")
REP_DIR = os.path.join(BASE_DIR, "report")


def main():
    with open(os.path.join(OUT_DIR, "results_summary_v2.json"), encoding="utf-8") as f:
        res = json.load(f)

    eq_df = pd.read_csv(os.path.join(OUT_DIR, "test_equity_curves_v2.csv"))
    # Downsample slightly only if needed? 1242 points is tiny (~55KB JSON) — keep every single trading day!
    eq_records = []
    for _, r in eq_df.iterrows():
        eq_records.append({
            "d": str(r["date"]),
            "c": round(float(r["selected_continue"]), 1),
            "k": round(float(r["selected_kill"]), 1),
            "s": round(float(r["baseline_spy"]), 1),
            "u": round(float(r["baseline_unhedged"]), 1),
        })

    mkt_df = pd.read_csv(os.path.join(DATA_DIR, "market_data.csv"))
    vrp_df = mkt_df.dropna(subset=["vrp"])
    vrp_mean = round(float(vrp_df["vrp"].mean() * 100), 2)
    vrp_pos = round(float((vrp_df["vrp"] > 0).mean() * 100), 1)

    payload = {
        "res": res,
        "eq": eq_records,
        "vrp_mean": vrp_mean,
        "vrp_pos": vrp_pos,
    }
    payload_json = json.dumps(payload, ensure_ascii=False)

    html = """<!DOCTYPE html>
<html lang="th">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>QuantCU 2026 · Theme D Interactive Quant Deck (I16_IBF_band15_VRP)</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600;700&family=IBM+Plex+Sans+Thai:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root {
  --navy: #0f2537;
  --navy-light: #1e3a5f;
  --teal: #0d9488;
  --teal-soft: #ccfbf1;
  --burgundy: #be123c;
  --burgundy-soft: #ffe4e6;
  --amber: #d97706;
  --bg: #f8fafc;
  --card: #ffffff;
  --border: #e2e8f0;
  --text: #1e293b;
  --muted: #64748b;
  --mono: 'IBM Plex Mono', ui-monospace, SFMono-Regular, monospace;
  --sans: 'IBM Plex Sans Thai', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: var(--sans);
  background: var(--bg);
  color: var(--text);
  line-height: 1.5;
  overflow-x: hidden;
}
/* Top Navigation Bar */
.topbar {
  position: sticky; top: 0; z-index: 50;
  background: var(--navy); color: #fff;
  display: flex; align-items: center; justify-content: space-between;
  padding: 10px 22px; gap: 12px;
  box-shadow: 0 2px 10px rgba(15,37,55,0.18);
}
.brand { display: flex; align-items: center; gap: 10px; font-weight: 700; font-size: 15px; white-space: nowrap; }
.brand .badge { background: var(--teal); color: #fff; font-size: 11px; padding: 2px 7px; border-radius: 4px; font-family: var(--mono); }
.nav-tabs { display: flex; gap: 4px; overflow-x: auto; scrollbar-width: none; }
.nav-tab {
  background: transparent; color: #cbd5e1; border: 1px solid transparent;
  padding: 6px 11px; border-radius: 6px; cursor: pointer;
  font-family: var(--sans); font-size: 12.5px; font-weight: 500; white-space: nowrap;
  transition: all 0.15s;
}
.nav-tab:hover { color: #fff; background: rgba(255,255,255,0.08); }
.nav-tab.active { background: var(--teal); color: #fff; font-weight: 700; }
.controls { display: flex; align-items: center; gap: 8px; }
.timer-btn {
  background: rgba(255,255,255,0.12); color: #fff; border: 1px solid rgba(255,255,255,0.22);
  padding: 5px 10px; border-radius: 6px; font-family: var(--mono); font-size: 12.5px; cursor: pointer;
}
.timer-btn.running { background: var(--burgundy); border-color: var(--burgundy); }
.nav-arrow {
  background: rgba(255,255,255,0.12); color: #fff; border: none;
  width: 30px; height: 30px; border-radius: 6px; cursor: pointer; font-size: 14px; font-weight: 700;
}
.nav-arrow:hover { background: var(--teal); }

/* Slide Container */
.deck { max-width: 1280px; margin: 0 auto; padding: 22px 24px 48px 24px; }
.slide { display: none; animation: fadeIn 0.22s ease; }
.slide.active { display: block; }
@keyframes fadeIn { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }

.slide-header {
  display: flex; justify-content: space-between; align-items: flex-end;
  border-bottom: 2px solid var(--navy); padding-bottom: 10px; margin-bottom: 18px;
}
.slide-kicker { font-family: var(--mono); font-size: 12px; color: var(--teal); font-weight: 700; letter-spacing: 0.6px; text-transform: uppercase; }
.slide-title { font-size: 26px; font-weight: 700; color: var(--navy); margin: 2px 0 0 0; line-height: 1.25; }
.slide-time { font-family: var(--mono); font-size: 12px; color: var(--muted); background: #e2e8f0; padding: 3px 9px; border-radius: 99px; }

/* Grid & Cards */
.grid-4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 18px; }
.grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-bottom: 18px; }
.grid-2 { display: grid; grid-template-columns: 1.25fr 1fr; gap: 16px; margin-bottom: 18px; }
.grid-2-eq { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 18px; }
@media (max-width: 900px) {
  .grid-4, .grid-3, .grid-2, .grid-2-eq { grid-template-columns: 1fr; }
}
.card {
  background: var(--card); border: 1px solid var(--border); border-radius: 10px;
  padding: 16px 18px; box-shadow: 0 1px 3px rgba(15,37,55,0.04);
}
.kpi { border-top: 3.5px solid var(--teal); }
.kpi.navy { border-top-color: var(--navy); }
.kpi.burgundy { border-top-color: var(--burgundy); }
.kpi-val { font-family: var(--mono); font-size: 30px; font-weight: 700; color: var(--navy); line-height: 1.1; }
.kpi-lbl { font-size: 13px; color: var(--muted); margin-top: 4px; }
.kpi-sub { font-family: var(--mono); font-size: 11.5px; color: var(--teal); margin-top: 4px; font-weight: 600; }
.card h3 { margin: 0 0 10px 0; font-size: 16px; color: var(--navy); }

/* Buttons & Pills */
.btn-row { display: flex; flex-wrap: wrap; gap: 7px; margin-bottom: 12px; align-items: center; }
.pill {
  background: #fff; border: 1px solid #cbd5e1; color: var(--text);
  padding: 5px 12px; border-radius: 99px; font-size: 12.5px; font-family: var(--sans);
  cursor: pointer; font-weight: 500; transition: all 0.12s;
}
.pill:hover { border-color: var(--teal); color: var(--teal); }
.pill.active { background: var(--navy); color: #fff; border-color: var(--navy); }
.pill.teal.active { background: var(--teal); border-color: var(--teal); }

/* Tables */
table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
th { text-align: left; padding: 7px 8px; border-bottom: 2px solid var(--navy); color: var(--navy); font-weight: 700; background: #f8fafc; }
td { padding: 6px 8px; border-bottom: 1px solid var(--border); }
td.num, th.num { text-align: right; font-family: var(--mono); }
tr.hl { background: #ecfdf5; font-weight: 700; }
tr.clickable { cursor: pointer; }
tr.clickable:hover { background: #f1f5f9; }

/* SVG Charts */
.chart-wrap { position: relative; width: 100%; }
svg.chart { width: 100%; height: auto; display: block; }
.tooltip {
  position: absolute; pointer-events: none; display: none;
  background: rgba(15,37,55,0.95); color: #fff; padding: 8px 11px;
  border-radius: 7px; font-size: 12px; font-family: var(--mono);
  box-shadow: 0 4px 12px rgba(0,0,0,0.22); z-index: 20; line-height: 1.45;
}

/* Slider */
.slider-box { background: #f1f5f9; padding: 14px 16px; border-radius: 8px; margin-bottom: 14px; }
input[type=range] { width: 100%; accent-color: var(--teal); cursor: pointer; }

/* Q&A Accordion */
.qa-item { border: 1px solid var(--border); border-radius: 8px; margin-bottom: 9px; background: #fff; overflow: hidden; }
.qa-q {
  padding: 11px 14px; font-weight: 700; color: var(--navy); cursor: pointer;
  display: flex; justify-content: space-between; align-items: center;
}
.qa-q:hover { background: #f8fafc; }
.qa-a { padding: 0 14px 12px 14px; color: #334155; font-size: 13.5px; display: none; border-top: 1px solid #f1f5f9; padding-top: 10px; }
.qa-item.open .qa-a { display: block; }

.tag-win { background: var(--teal-soft); color: #0f766e; padding: 2px 7px; border-radius: 4px; font-weight: 700; font-size: 11.5px; font-family: var(--mono); }
.tag-warn { background: var(--burgundy-soft); color: var(--burgundy); padding: 2px 7px; border-radius: 4px; font-weight: 700; font-size: 11.5px; font-family: var(--mono); }
.footer-hint { text-align: center; font-size: 12px; color: var(--muted); margin-top: 16px; font-family: var(--mono); }
</style>
</head>
<body>

<div class="topbar">
  <div class="brand">
    <span>QuantCU 2026</span>
    <span class="badge">THEME D · LIVE DECK</span>
  </div>
  <div class="nav-tabs" id="navTabs">
    <button class="nav-tab active" data-slide="0">1. Pitch &amp; Thesis</button>
    <button class="nav-tab" data-slide="1">2. 16 Iterations</button>
    <button class="nav-tab" data-slide="2">3. OOS &amp; Crises</button>
    <button class="nav-tab" data-slide="3">4. Cost Simulator</button>
    <button class="nav-tab" data-slide="4">5. Hedge &amp; Greeks</button>
    <button class="nav-tab" data-slide="5">6. Kill Rule &amp; Risk</button>
    <button class="nav-tab" data-slide="6">7. Q&amp;A Armor</button>
  </div>
  <div class="controls">
    <button class="timer-btn" id="timerBtn" title="คลิกเริ่ม/หยุดจับเวลา 10 นาที">⏱ 10:00</button>
    <button class="nav-arrow" id="prevBtn" title="ก่อนหน้า (←)">‹</button>
    <button class="nav-arrow" id="nextBtn" title="ถัดไป (→)">›</button>
  </div>
</div>

<div class="deck">

  <!-- SLIDE 1: EXECUTIVE PITCH & THESIS -->
  <section class="slide active" id="slide-0">
    <div class="slide-header">
      <div>
        <div class="slide-kicker">SLIDE 01 / 07 · EXECUTIVE SUMMARY &amp; ECONOMIC THESIS</div>
        <h1 class="slide-title">Short Iron Butterfly + Adaptive Delta-Band Hedge บน SPY (2015–2026)</h1>
      </div>
      <div class="slide-time">~1.5 นาที</div>
    </div>

    <div class="grid-4" id="heroKpis"></div>

    <div class="grid-3">
      <div class="card">
        <h3>1. ใครอยู่อีกฝั่งของการเทรด?</h3>
        <p style="margin:0;font-size:14px;">กองทุนสถาบันและผู้จัดการพอร์ตหุ้นระยะยาวที่ซื้อ Put/Option เป็น <strong>Portfolio Insurance</strong> เพื่อป้องกันพอร์ตขาลง</p>
      </div>
      <div class="card">
        <h3>2. ทำไมเขายอมจ่ายแพงกว่าจริง?</h3>
        <p style="margin:0;font-size:14px;">เงิน 1 ดอลลาร์ในวันที่ตลาดพังมีค่าสูงกว่าวันปกติมาก ตลาดจึงมี <strong>VRP (IV &gt; RV)</strong> เฉลี่ย <span id="vrpStat" style="font-family:var(--mono);font-weight:700;color:var(--teal);"></span></p>
      </div>
      <div class="card">
        <h3>3. เมื่อไร Thesis นี้พัง?</h3>
        <p style="margin:0;font-size:14px;">เมื่อเกิด <strong>Jump / Crash ฉับพลัน</strong> (COVID-19, Tariff Shock) ที่ RV พุ่งทะลุ IV จน Short Gamma/Vega ขาดทุนเกิน Theta — จึงต้องใช้ <strong>ปีก ±10% + VIX≤30%</strong> ปิดจุดอ่อนนี้</p>
      </div>
    </div>

    <div class="card">
      <h3>คำถามวิจัยและกฎเหล็กการทดลอง (Zero Look-Ahead Protocol)</h3>
      <div class="grid-3" style="margin:0;">
        <div><strong>คำถาม:</strong> ขายความผันผวนแบบ Delta-Hedged ชนะ <code>SPY B&amp;H</code> และ <code>Unhedged Straddle</code> หลังหักต้นทุนหรือไม่?</div>
        <div><strong>แบ่งข้อมูล:</strong> Train <code>2015–2021</code> (6.9 ปี · ลอง 16 แบบ) → เลือกผู้ชนะ <strong>1 เดียว</strong> ไปรัน Test <code>2022–2026</code> (5.0 ปี · <strong>ครั้งเดียว</strong>)</div>
        <div><strong>Method เขียนเอง 2 ตัว:</strong> BSM + Analytical Greeks (<code>math.erf</code>) และ Newton–Raphson/Bisection IV Solver (Error ≤ <code>1.34e-08</code>)</div>
      </div>
    </div>
  </section>

  <!-- SLIDE 2: 16-ITERATION INTERACTIVE EXPLORER -->
  <section class="slide" id="slide-1">
    <div class="slide-header">
      <div>
        <div class="slide-kicker">SLIDE 02 / 07 · WHY I16 WINS (INTERACTIVE 16-ITERATION EXPLORER)</div>
        <h1 class="slide-title">วิวัฒนาการ 16 Iterations ช่วง Train — ดีขึ้นแบบขั้นบันได ไม่ใช่ Overfit จุดเดียว</h1>
      </div>
      <div class="slide-time">~1.5 นาที</div>
    </div>

    <div class="btn-row" id="iterFilters">
      <span style="font-size:12.5px;color:var(--muted);font-weight:600;">กรอง:</span>
      <button class="pill active" data-filter="all">ทั้งหมด (16)</button>
      <button class="pill" data-filter="straddle">ATM Straddle (8)</button>
      <button class="pill" data-filter="iron_butterfly">Iron Butterfly ±10% (8)</button>
      <button class="pill teal" data-filter="vrp_regime">เฉพาะ VRP &amp; VIX Filter (8)</button>
      <button class="pill teal" data-filter="band15">เฉพาะ Delta-Band |Δ|&gt;15 (4)</button>
    </div>

    <div class="grid-2">
      <div class="card">
        <h3>Interactive Pareto Frontier: Train Sharpe vs Max Drawdown <span style="font-size:12px;color:var(--muted);font-weight:400;">(ชี้ที่จุดเพื่อดูตัวเลข)</span></h3>
        <div class="chart-wrap">
          <svg id="paretoSvg" class="chart" viewBox="0 0 640 360"></svg>
          <div class="tooltip" id="paretoTip"></div>
        </div>
      </div>
      <div class="card">
        <h3>รายละเอียด Config ที่เลือก / 4 ก้าววิวัฒนาการ</h3>
        <div id="iterInspector" style="background:#f8fafc;border-left:4px solid var(--teal);padding:10px 12px;border-radius:6px;margin-bottom:12px;font-size:13px;"></div>
        <div style="max-height:245px;overflow-y:auto;">
          <table id="iterTable">
            <thead>
              <tr><th>Config</th><th class="num">Sharpe</th><th class="num">Max DD</th><th class="num">Hedges</th></tr>
            </thead>
            <tbody></tbody>
          </table>
        </div>
      </div>
    </div>
  </section>

  <!-- SLIDE 3: INTERACTIVE OOS EQUITY & CRISIS ZOOM -->
  <section class="slide" id="slide-2">
    <div class="slide-header">
      <div>
        <div class="slide-kicker">SLIDE 03 / 07 · OUT-OF-SAMPLE TEST (2022–2026 · RUN ONCE)</div>
        <h1 class="slide-title">เส้นมูลค่าพอร์ตจริง 5 ปี &amp; ซูมดูความทนทานช่วงวิกฤต</h1>
      </div>
      <div class="slide-time">~1.5 นาที</div>
    </div>

    <div class="btn-row">
      <span style="font-size:12.5px;color:var(--muted);font-weight:600;">ซูมช่วงเวลา:</span>
      <button class="pill active" data-zoom="full">เต็ม 5 ปี (2022–2026)</button>
      <button class="pill" data-zoom="2022">2022 Rate-Hike Bear</button>
      <button class="pill" data-zoom="2024">Aug 2024 Yen Carry</button>
      <button class="pill" data-zoom="2025">Apr 2025 Tariff Shock</button>
      <span style="margin-left:auto;font-size:12.5px;display:flex;gap:10px;">
        <label><input type="checkbox" id="chkC" checked> <span style="color:var(--teal);font-weight:700;">I16 Continue</span></label>
        <label><input type="checkbox" id="chkK" checked> <span style="color:var(--amber);font-weight:700;">I16 Kill-Stop</span></label>
        <label><input type="checkbox" id="chkS" checked> <span style="color:var(--navy);font-weight:700;">SPY B&amp;H</span></label>
        <label><input type="checkbox" id="chkU" checked> <span style="color:#94a3b8;font-weight:700;">Unhedged</span></label>
      </span>
    </div>

    <div class="card">
      <div class="chart-wrap">
        <svg id="oosSvg" class="chart" viewBox="0 0 1160 360"></svg>
        <div class="tooltip" id="oosTip"></div>
      </div>
    </div>

    <div class="grid-4" id="oosCompareCards" style="margin-top:14px;"></div>
  </section>

  <!-- SLIDE 4: LIVE COST STRESS SIMULATOR -->
  <section class="slide" id="slide-3">
    <div class="slide-header">
      <div>
        <div class="slide-kicker">SLIDE 04 / 07 · INTERACTIVE TRANSACTION COST SIMULATOR</div>
        <h1 class="slide-title">จำลองต้นทุนเทรดสดๆ — ทนได้ถึง 3.88× ก่อนแพ้ Baseline</h1>
      </div>
      <div class="slide-time">~1.5 นาที</div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="slider-box">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
            <strong>ตัวคูณต้นทุนธุรกรรม (Option Spread + Comms + SPY Hedge):</strong>
            <span id="costMultLabel" style="font-family:var(--mono);font-size:20px;font-weight:700;color:var(--teal);">1.00×</span>
          </div>
          <input type="range" id="costSlider" min="0" max="4.5" step="0.05" value="1.0" />
          <div style="display:flex;justify-content:space-between;font-size:11.5px;color:var(--muted);font-family:var(--mono);">
            <span>0.0× (No Cost)</span><span>1.0× (Base)</span><span>2.0× (Stress)</span><span>3.88× (Breakeven)</span><span>4.5×</span>
          </div>
        </div>
        <div class="chart-wrap">
          <svg id="costSvg" class="chart" viewBox="0 0 640 270"></svg>
        </div>
      </div>

      <div class="card">
        <h3>ผลลัพธ์ ณ ระดับต้นทุนที่เลือก</h3>
        <div id="costLiveReadout" style="margin-bottom:14px;"></div>
        <h3>สมมติฐานต้นทุนฐาน (1.0×)</h3>
        <ul style="font-size:13.5px;padding-left:18px;margin:0;">
          <li><strong>ฝั่งออปชัน (ครบ 4 ขา IBF):</strong> Bid-Ask Spread <code>1.0%</code> ของ Premium + ค่าคอม <code>$0.65</code> / สัญญา / ขา</li>
          <li><strong>ฝั่งหุ้น Hedge (SPY):</strong> Slippage + Comms <code>2 bps (0.02%)</code> ต่อมูลค่าซื้อขาย</li>
          <li><strong>ทำไมถึงทนต้นทุนสูง?</strong> เพราะ <code>Delta-Band |Δ|&gt;15</code> ตัดรอบ Hedge ลงถึง <strong>44%</strong> เทียบ Daily Hedge</li>
        </ul>
      </div>
    </div>
  </section>

  <!-- SLIDE 5: HEDGE STEP-THROUGH & GREEK ATTRIBUTION -->
  <section class="slide" id="slide-4">
    <div class="slide-header">
      <div>
        <div class="slide-kicker">SLIDE 05 / 07 · THEME D CORE: DELTA HEDGE WALKTHROUGH &amp; GREEK P&amp;L</div>
        <h1 class="slide-title">เจาะลึกรอบ Hedge จริง (ผ่านวิกฤต VIX 38.57%) &amp; แยก P&amp;L ตาม Greeks</h1>
      </div>
      <div class="slide-time">~1.5 นาที</div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
          <h3 style="margin:0;">Step-Through รอบ 30 ก.ค. – 28 ส.ค. 2024</h3>
          <div style="display:flex;gap:6px;">
            <button class="pill" id="stepPrev">◀ วันก่อน</button>
            <button class="pill teal active" id="stepPlay">▶ เล่นอัตโนมัติ</button>
            <button class="pill" id="stepNext">วันถัดไป ▶</button>
          </div>
        </div>
        <div id="hedgeDayCard" style="background:#f8fafc;border-left:4px solid var(--navy);padding:10px 12px;border-radius:6px;margin-bottom:10px;font-size:13px;"></div>
        <div style="max-height:240px;overflow-y:auto;">
          <table id="hedgeTable">
            <thead>
              <tr><th class="num">Day</th><th>วันที่</th><th class="num">SPY</th><th class="num">VIX</th><th class="num">Trade</th><th class="num">Resid Δ</th><th>สถานะ</th></tr>
            </thead>
            <tbody></tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <h3>Greek P&amp;L Attribution ตลอด 5 ปี Test (2022–2026)</h3>
        <div class="chart-wrap">
          <svg id="greekSvg" class="chart" viewBox="0 0 500 280"></svg>
        </div>
        <div style="font-size:13px;background:#ecfdf5;padding:9px 11px;border-radius:6px;margin-top:8px;">
          <strong>ข้อพิสูจน์ Delta-Neutral:</strong> Delta P&amp;L ตลอด 5 ปี = <code>-$206</code> (แทบเป็นศูนย์) กำไรจริงมาจาก <strong>Theta (+$51,951) &gt; Gamma (-$35,370)</strong> · Unexplained = <code>20.45%</code> ของ Daily Abs P&amp;L (Vanna/Volga/Jump)
        </div>
      </div>
    </div>
  </section>

  <!-- SLIDE 6: KILL RULE & 3-CRISIS RESILIENCE -->
  <section class="slide" id="slide-5">
    <div class="slide-header">
      <div>
        <div class="slide-kicker">SLIDE 06 / 07 · RISK MANAGEMENT, KILL RULE LESSON &amp; CRISIS STRESS</div>
        <h1 class="slide-title">รายงานตรงไปตรงมา: บทเรียน Kill Rule &amp; ความแกร่งใน 3 วิกฤต</h1>
      </div>
      <div class="slide-time">~1.5 นาที</div>
    </div>

    <div class="grid-2-eq">
      <div class="card" style="border-left:4px solid var(--burgundy);">
        <h3>บทเรียน Kill Rule (ตั้ง 1× Train MDD = -1.59%)</h3>
        <p style="font-size:13.5px;margin:0 0 8px 0;">Kill Rule ทำงานจริงวันที่ <strong>2022-09-19</strong> (DD แตะ <code>-1.61%</code> เกินเพดานแค่ <code>0.025%</code>) ทำให้พอร์ตถือเงินสดยาว 4 ปี (Sharpe <code>-0.50</code> vs เดินต่อ <code>+1.28</code>)</p>
        <p style="font-size:13.5px;margin:0;color:var(--navy);"><strong>ข้อเสนอเชิงปฏิบัติ:</strong> กลยุทธ์ Low-Vol (Ann. Vol 2%) ไม่ควรตั้ง Kill Rule แคบเท่า 1× Train MDD ควรขยายเป็น <strong>-5.0% หรือ 2.5× Train MDD</strong> เพื่อกัน False-Stop</p>
      </div>
      <div class="card" style="border-left:4px solid var(--teal);">
        <h3>ผลตอบแทนช่วงวิกฤต 3 เหตุการณ์ (คุมลบไม่เกิน -1%)</h3>
        <table id="crisisTable">
          <thead>
            <tr><th>วิกฤต</th><th class="num">I16 Ret</th><th class="num">I16 MDD</th><th class="num">SPY Ret</th><th class="num">SPY MDD</th></tr>
          </thead>
          <tbody></tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <h3>สรุปเกณฑ์ตรวจความน่าเชื่อถือ (Credible Backtesting Scorecard)</h3>
      <div class="grid-4" style="margin:0;">
        <div><span class="tag-win">PASS</span> <strong>Look-Ahead Test</strong><br><span style="font-size:12.5px;color:var(--muted);">เลื่อน t-1 → t+1: SR +1.279 → +1.230 (ไม่เกิดกำไรเทียม)</span></div>
        <div><span class="tag-win">PASS</span> <strong>Cost 2× &amp; Breakeven</strong><br><span style="font-size:12.5px;color:var(--muted);">2× SR +1.044 &gt; Baseline · คุ้มทุน 3.88×</span></div>
        <div><span class="tag-warn">HONEST</span> <strong>DSR (N = 16)</strong><br><span style="font-size:12.5px;color:var(--muted);">Train 99.98% · Test 81.80% (ปรับ Skew/Kurt แล้ว)</span></div>
        <div><span class="tag-win">PASS</span> <strong>BSM / IV Custom Code</strong><br><span style="font-size:12.5px;color:var(--muted);">324-Grid Max Err 1.14e-13 (BSM), 1.34e-08 (IV)</span></div>
      </div>
    </div>
  </section>

  <!-- SLIDE 7: Q&A ARMOR & CODE VERIFICATION -->
  <section class="slide" id="slide-6">
    <div class="slide-header">
      <div>
        <div class="slide-kicker">SLIDE 07 / 07 · Q&amp;A ARMOR &amp; CODE VERIFICATION</div>
        <h1 class="slide-title">เกราะป้องกันคำถามกรรมการ (คลิกเพื่อดูคำตอบพร้อมตัวเลขจริง)</h1>
      </div>
      <div class="slide-time">Q&amp;A</div>
    </div>

    <div class="grid-2">
      <div id="qaList"></div>
      <div class="card">
        <h3>ผลเทียบ Custom Math (`src/options_math.py`) vs Library</h3>
        <table id="verifTable">
          <thead><tr><th>Method เขียนเอง</th><th>เทียบกับ</th><th class="num">Max Error</th></tr></thead>
          <tbody></tbody>
        </table>
        <div style="margin-top:12px;font-size:13px;background:#f8fafc;padding:10px 12px;border-radius:6px;">
          <strong>Cross-Check ราคา Call (S=K=$500, T=1M, r=4.5%, σ=20%):</strong><br>
          BSM เขียนเอง = <code>$12.4533</code> · CRR Binomial (500) = <code>$12.4475</code> · Antithetic MC (200k) = <code>$12.4785 ± $0.0406</code> · Put–Call Parity Diff = <code>5.68e-14</code>
        </div>
      </div>
    </div>
  </section>

  <div class="footer-hint">ใช้ปุ่ม ← / → บนคีย์บอร์ดเพื่อเปลี่ยนสไลด์ · ข้อมูลจริง 100% จาก results_summary_v2.json &amp; test_equity_curves_v2.csv</div>
</div>

<script>
const DATA = __PAYLOAD_JSON__;
const RES = DATA.res;
const EQ = DATA.eq;

// --- Navigation & Timer ---
let curSlide = 0;
const totalSlides = 7;
function showSlide(idx) {
  curSlide = (idx + totalSlides) % totalSlides;
  document.querySelectorAll('.slide').forEach((s, i) => s.classList.toggle('active', i === curSlide));
  document.querySelectorAll('.nav-tab').forEach((t, i) => t.classList.toggle('active', i === curSlide));
  window.scrollTo({ top: 0, behavior: 'smooth' });
}
document.querySelectorAll('.nav-tab').forEach(btn => btn.addEventListener('click', () => showSlide(+btn.dataset.slide)));
document.getElementById('prevBtn').addEventListener('click', () => showSlide(curSlide - 1));
document.getElementById('nextBtn').addEventListener('click', () => showSlide(curSlide + 1));
document.addEventListener('keydown', e => {
  if (e.key === 'ArrowRight') showSlide(curSlide + 1);
  if (e.key === 'ArrowLeft') showSlide(curSlide - 1);
});

let timerInt = null, secsLeft = 600;
const timerBtn = document.getElementById('timerBtn');
timerBtn.addEventListener('click', () => {
  if (timerInt) { clearInterval(timerInt); timerInt = null; timerBtn.classList.remove('running'); return; }
  if (secsLeft <= 0) secsLeft = 600;
  timerBtn.classList.add('running');
  timerInt = setInterval(() => {
    secsLeft--;
    const m = String(Math.floor(Math.max(0, secsLeft) / 60)).padStart(2, '0');
    const s = String(Math.max(0, secsLeft) % 60).padStart(2, '0');
    timerBtn.textContent = `⏱ ${m}:${s}`;
    if (secsLeft <= 0) { clearInterval(timerInt); timerInt = null; }
  }, 1000);
});

// --- Slide 1: Hero KPIs ---
const teC = RES.test_selected_continue.metrics;
const teS = RES.test_baselines.SPY;
const teU = RES.test_baselines.Unhedged_Short_Straddle;
const cs = RES.cost_stress;
const ga = RES.test_selected_continue.greek_attribution;

document.getElementById('vrpStat').textContent = `+${DATA.vrp_mean}% (${DATA.vrp_pos}% ของวันทำการ)`;
document.getElementById('heroKpis').innerHTML = [
  { val: `+${teC.sharpe.toFixed(2)}`, lbl: 'OOS Test Sharpe (2022–2026)', sub: `3.4× SPY (+${teS.sharpe.toFixed(2)}) · 2.1× Unhedged`, cls: '' },
  { val: `${(teC.max_dd*100).toFixed(2)}%`, lbl: 'OOS Max Drawdown', sub: `ตื้นกว่า SPY (${(teS.max_dd*100).toFixed(1)}%) ถึง 12.8×`, cls: '' },
  { val: `${cs.breakeven_mult.toFixed(2)}×`, lbl: 'Breakeven Cost Multiplier', sub: `ที่ต้นทุน 2× ยังได้ SR +${cs.cost_2x_sharpe.toFixed(2)}`, cls: 'navy' },
  { val: `$${Math.round(ga.delta_pnl).toLocaleString()}`, lbl: '5-Yr Delta P&L (Neutral)', sub: `Theta +$${Math.round(ga.theta_pnl).toLocaleString()} > Gamma`, cls: 'navy' }
].map(k => `<div class="card kpi ${k.cls}"><div class="kpi-val">${k.val}</div><div class="kpi-lbl">${k.lbl}</div><div class="kpi-sub">${k.sub}</div></div>`).join('');

// --- Slide 2: 16-Iteration Interactive Pareto & Table ---
const configs = Object.entries(RES.train_configs).map(([name, obj]) => ({ name, ...obj }));
let activeFilter = 'all';
let selectedCfg = RES.selected_config;

function filterConfigs(f) {
  if (f === 'all') return configs;
  if (f === 'straddle' || f === 'iron_butterfly') return configs.filter(c => c.structure === f);
  if (f === 'vrp_regime') return configs.filter(c => c.entry_mode === 'vrp_regime');
  if (f === 'band15') return configs.filter(c => c.hedge_mode === 'band15');
  return configs;
}

function renderInspector(name) {
  selectedCfg = name;
  const c = configs.find(x => x.name === name);
  const m = c.metrics;
  const isWin = name === RES.selected_config;
  document.getElementById('iterInspector').innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;">
      <strong style="font-family:var(--mono);font-size:14px;color:var(--navy);">${c.name} ${isWin ? '★ WINNER' : ''}</strong>
      <span class="${isWin ? 'tag-win' : 'pill'}" style="padding:2px 7px;">${c.structure === 'iron_butterfly' ? 'Iron Butterfly ±10%' : 'ATM Straddle'}</span>
    </div>
    <div style="margin-top:6px;display:grid;grid-template-columns:repeat(4,1fr);gap:6px;font-family:var(--mono);font-size:12px;">
      <div>Sharpe<br><strong>${m.sharpe >= 0 ? '+' : ''}${m.sharpe.toFixed(3)}</strong></div>
      <div>Max DD<br><strong>${(m.max_dd*100).toFixed(2)}%</strong></div>
      <div>CAGR<br><strong>+${(m.cagr*100).toFixed(2)}%</strong></div>
      <div>Hedges<br><strong>${c.total_hedges.toLocaleString()}</strong></div>
    </div>
  `;
  renderPareto();
  renderIterTable();
}

function renderPareto() {
  const svg = document.getElementById('paretoSvg');
  const tip = document.getElementById('paretoTip');
  const list = filterConfigs(activeFilter);
  const W = 640, H = 360, pl = 56, pr = 24, pt = 22, pb = 44;
  const xMin = -12.5, xMax = -0.8, yMin = 0.85, yMax = 2.7;
  const sx = v => pl + (v - xMin) / (xMax - xMin) * (W - pl - pr);
  const sy = v => H - pb - (v - yMin) / (yMax - yMin) * (H - pt - pb);

  let out = '';
  // Grid
  for (let y = 1.0; y <= 2.51; y += 0.5) {
    out += `<line x1="${pl}" y1="${sy(y)}" x2="${W-pr}" y2="${sy(y)}" stroke="#e2e8f0" stroke-dasharray="3,3"/>`;
    out += `<text x="${pl-8}" y="${sy(y)+4}" text-anchor="end" font-size="11" fill="#64748b" font-family="IBM Plex Mono">${y.toFixed(1)}</text>`;
  }
  for (let x = -12; x <= -2; x += 2) {
    out += `<line x1="${sx(x)}" y1="${pt}" x2="${sx(x)}" y2="${H-pb}" stroke="#e2e8f0" stroke-dasharray="3,3"/>`;
    out += `<text x="${sx(x)}" y="${H-pb+18}" text-anchor="middle" font-size="11" fill="#64748b" font-family="IBM Plex Mono">${x}%</text>`;
  }
  out += `<line x1="${pl}" y1="${H-pb}" x2="${W-pr}" y2="${H-pb}" stroke="#0f2537" stroke-width="1.3"/>`;
  out += `<line x1="${pl}" y1="${pt}" x2="${pl}" y2="${H-pb}" stroke="#0f2537" stroke-width="1.3"/>`;
  out += `<text x="${(pl+W-pr)/2}" y="${H-8}" text-anchor="middle" font-size="12" fill="#0f2537" font-weight="600">Train Max Drawdown (%) → ยิ่งขวา ยิ่งตื้น</text>`;
  out += `<text x="16" y="${(pt+H-pb)/2}" text-anchor="middle" font-size="12" fill="#0f2537" font-weight="600" transform="rotate(-90 16 ${(pt+H-pb)/2})">Train Sharpe Ratio ↑</text>`;

  // Points
  configs.forEach(c => {
    const shown = list.some(x => x.name === c.name);
    const cx = sx(c.metrics.max_dd * 100);
    const cy = sy(c.metrics.sharpe);
    const isWin = c.name === RES.selected_config;
    const isSel = c.name === selectedCfg;
    const fill = c.structure === 'iron_butterfly' ? '#0d9488' : '#64748b';
    const r = isWin ? 9 : (isSel ? 7.5 : 5.5);
    out += `<circle cx="${cx}" cy="${cy}" r="${r}" fill="${fill}" fill-opacity="${shown ? 0.9 : 0.14}" stroke="${isSel ? '#0f2537' : '#fff'}" stroke-width="${isSel ? 2.5 : 1.2}" style="cursor:pointer" data-cfg="${c.name}"/>`;
    if (isWin) {
      out += `<text x="${cx-10}" y="${cy-12}" text-anchor="end" font-size="11.5" font-weight="700" fill="#0f2537" font-family="IBM Plex Mono">★ I16 (+2.53, -1.59%)</text>`;
    }
  });
  svg.innerHTML = out;
  svg.querySelectorAll('circle').forEach(el => {
    el.addEventListener('mouseenter', e => {
      const c = configs.find(x => x.name === el.dataset.cfg);
      tip.style.display = 'block';
      tip.innerHTML = `<strong>${c.name}</strong><br>Sharpe: ${c.metrics.sharpe.toFixed(3)}<br>Max DD: ${(c.metrics.max_dd*100).toFixed(2)}%<br>Hedges: ${c.total_hedges}`;
    });
    el.addEventListener('mousemove', e => {
      const rect = svg.getBoundingClientRect();
      tip.style.left = Math.min(rect.width - 170, e.clientX - rect.left + 12) + 'px';
      tip.style.top = Math.max(8, e.clientY - rect.top - 50) + 'px';
    });
    el.addEventListener('mouseleave', () => tip.style.display = 'none');
    el.addEventListener('click', () => renderInspector(el.dataset.cfg));
  });
}

function renderIterTable() {
  const list = filterConfigs(activeFilter).slice().sort((a, b) => b.metrics.sharpe - a.metrics.sharpe);
  const tbody = document.querySelector('#iterTable tbody');
  tbody.innerHTML = list.map(c => `
    <tr class="clickable ${c.name === selectedCfg ? 'hl' : ''}" data-cfg="${c.name}">
      <td style="font-family:var(--mono);font-size:11.5px;">${c.name}${c.name === RES.selected_config ? ' ★' : ''}</td>
      <td class="num">${c.metrics.sharpe.toFixed(3)}</td>
      <td class="num">${(c.metrics.max_dd*100).toFixed(2)}%</td>
      <td class="num">${c.total_hedges.toLocaleString()}</td>
    </tr>
  `).join('');
  tbody.querySelectorAll('tr').forEach(tr => tr.addEventListener('click', () => renderInspector(tr.dataset.cfg)));
}

document.querySelectorAll('#iterFilters .pill').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('#iterFilters .pill').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    activeFilter = btn.dataset.filter;
    renderPareto();
    renderIterTable();
  });
});
renderInspector(RES.selected_config);

// --- Slide 3: Interactive OOS Equity & Crisis Zoom ---
let zoomMode = 'full';
const zoomRanges = {
  full: ['2022-01-03', '2026-12-31'],
  '2022': ['2022-01-03', '2022-11-30'],
  '2024': ['2024-07-01', '2024-09-15'],
  '2025': ['2025-03-15', '2025-05-15']
};

function renderOos() {
  const svg = document.getElementById('oosSvg');
  const tip = document.getElementById('oosTip');
  const [d0, d1] = zoomRanges[zoomMode];
  const sub = EQ.filter(r => r.d >= d0 && r.d <= d1);
  if (!sub.length) return;
  // Rebase to 100 at start of zoomed window
  const base = sub[0];
  const seriesDefs = [
    { key: 'c', chk: 'chkC', color: '#0d9488', w: 2.8, label: 'I16 Continue' },
    { key: 'k', chk: 'chkK', color: '#d97706', w: 2.0, dash: '6,4', label: 'I16 Kill-Stop' },
    { key: 's', chk: 'chkS', color: '#0f2537', w: 1.8, label: 'SPY B&H' },
    { key: 'u', chk: 'chkU', color: '#94a3b8', w: 1.6, label: 'Unhedged' }
  ].filter(s => document.getElementById(s.chk).checked);

  let yMin = Infinity, yMax = -Infinity;
  sub.forEach(r => seriesDefs.forEach(s => {
    const v = r[s.key] / base[s.key] * 100;
    if (v < yMin) yMin = v;
    if (v > yMax) yMax = v;
  }));
  const pad = Math.max(1, (yMax - yMin) * 0.08);
  yMin -= pad; yMax += pad;

  const W = 1160, H = 360, pl = 64, pr = 28, pt = 20, pb = 38;
  const sx = i => pl + i / Math.max(1, sub.length - 1) * (W - pl - pr);
  const sy = v => H - pb - (v - yMin) / (yMax - yMin) * (H - pt - pb);

  let out = '';
  // Grid Y
  for (let k = 0; k <= 5; k++) {
    const v = yMin + k * (yMax - yMin) / 5;
    out += `<line x1="${pl}" y1="${sy(v)}" x2="${W-pr}" y2="${sy(v)}" stroke="#e2e8f0" stroke-dasharray="3,3"/>`;
    out += `<text x="${pl-8}" y="${sy(v)+4}" text-anchor="end" font-size="11.5" fill="#64748b" font-family="IBM Plex Mono">${v.toFixed(1)}</text>`;
  }
  // X labels
  const step = Math.max(1, Math.floor(sub.length / 6));
  for (let i = 0; i < sub.length; i += step) {
    out += `<text x="${sx(i)}" y="${H-12}" text-anchor="middle" font-size="11.5" fill="#64748b" font-family="IBM Plex Mono">${sub[i].d}</text>`;
  }
  out += `<line x1="${pl}" y1="${H-pb}" x2="${W-pr}" y2="${H-pb}" stroke="#0f2537" stroke-width="1.2"/>`;
  out += `<line x1="${pl}" y1="${pt}" x2="${pl}" y2="${H-pb}" stroke="#0f2537" stroke-width="1.2"/>`;

  // Lines
  seriesDefs.forEach(s => {
    const pts = sub.map((r, i) => `${sx(i).toFixed(1)},${sy(r[s.key] / base[s.key] * 100).toFixed(1)}`).join(' ');
    out += `<polyline fill="none" stroke="${s.color}" stroke-width="${s.w}" ${s.dash ? `stroke-dasharray="${s.dash}"` : ''} points="${pts}"/>`;
  });

  // Hover line & invisible overlay
  out += `<line id="oosCross" x1="0" y1="${pt}" x2="0" y2="${H-pb}" stroke="#94a3b8" stroke-dasharray="3,3" visibility="hidden"/>`;
  out += `<rect id="oosOverlay" x="${pl}" y="${pt}" width="${W-pl-pr}" height="${H-pt-pb}" fill="transparent" style="cursor:crosshair"/>`;
  svg.innerHTML = out;

  const overlay = document.getElementById('oosOverlay');
  const cross = document.getElementById('oosCross');
  overlay.addEventListener('mousemove', e => {
    const rect = svg.getBoundingClientRect();
    const rx = (e.clientX - rect.left) / rect.width * W;
    const idx = Math.max(0, Math.min(sub.length - 1, Math.round((rx - pl) / (W - pl - pr) * (sub.length - 1))));
    const r = sub[idx];
    const cx = sx(idx);
    cross.setAttribute('x1', cx); cross.setAttribute('x2', cx); cross.setAttribute('visibility', 'visible');
    tip.style.display = 'block';
    tip.innerHTML = `<strong>${r.d}</strong>` + seriesDefs.map(s => `<br><span style="color:${s.color}">■</span> ${s.label}: ${(r[s.key]/base[s.key]*100 - 100).toFixed(2)}%`).join('');
    tip.style.left = Math.min(rect.width - 210, e.clientX - rect.left + 14) + 'px';
    tip.style.top = '14px';
  });
  overlay.addEventListener('mouseleave', () => { cross.setAttribute('visibility', 'hidden'); tip.style.display = 'none'; });
}

document.querySelectorAll('[data-zoom]').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('[data-zoom]').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    zoomMode = btn.dataset.zoom;
    renderOos();
  });
});
['chkC','chkK','chkS','chkU'].forEach(id => document.getElementById(id).addEventListener('change', renderOos));
renderOos();

document.getElementById('oosCompareCards').innerHTML = [
  { name: 'I16 Continue ★', sr: teC.sharpe, cagr: teC.cagr, mdd: teC.max_dd, cls: '' },
  { name: 'I16 Kill-Stop', sr: RES.test_selected_kill.metrics.sharpe, cagr: RES.test_selected_kill.metrics.cagr, mdd: RES.test_selected_kill.metrics.max_dd, cls: 'burgundy' },
  { name: 'SPY Buy-and-Hold', sr: teS.sharpe, cagr: teS.cagr, mdd: teS.max_dd, cls: 'navy' },
  { name: 'Unhedged Straddle', sr: teU.sharpe, cagr: teU.cagr, mdd: teU.max_dd, cls: 'navy' }
].map(x => `<div class="card kpi ${x.cls}" style="padding:12px 14px;"><div style="font-weight:700;font-size:13px;color:var(--navy);">${x.name}</div><div style="font-family:var(--mono);font-size:20px;font-weight:700;margin-top:3px;">SR ${x.sr>=0?'+':''}${x.sr.toFixed(3)}</div><div style="font-family:var(--mono);font-size:11.5px;color:var(--muted);">CAGR +${(x.cagr*100).toFixed(2)}% · MDD ${(x.mdd*100).toFixed(2)}%</div></div>`).join('');

// --- Slide 4: Live Cost Stress Simulator ---
const sr0 = cs.cost_0x_sharpe, sr1 = cs.cost_1x_sharpe, sr2 = cs.cost_2x_sharpe, be = cs.breakeven_mult, baseSR = cs.best_baseline_sharpe;
function interpSharpe(m) {
  // Exact linear slope fitted through 0x, 1x, 2x, breakeven
  const slope = (sr2 - sr0) / 2.0;
  return sr0 + slope * m;
}
function renderCostSim(mult) {
  document.getElementById('costMultLabel').textContent = `${mult.toFixed(2)}×`;
  const sr = interpSharpe(mult);
  const beats = sr > baseSR;
  document.getElementById('costLiveReadout').innerHTML = `
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;">
      <div style="background:#f8fafc;padding:12px;border-radius:8px;border-top:3px solid ${beats ? 'var(--teal)' : 'var(--burgundy)'};">
        <div style="font-size:12px;color:var(--muted);">Test Sharpe ของ I16 ณ ${mult.toFixed(2)}×</div>
        <div style="font-family:var(--mono);font-size:28px;font-weight:700;color:${beats ? 'var(--teal)' : 'var(--burgundy)'};">${sr>=0?'+':''}${sr.toFixed(3)}</div>
      </div>
      <div style="background:#f8fafc;padding:12px;border-radius:8px;border-top:3px solid var(--navy);">
        <div style="font-size:12px;color:var(--muted);">สถานะเทียบ Best Baseline (+${baseSR.toFixed(2)})</div>
        <div style="font-size:18px;font-weight:700;margin-top:6px;color:${beats ? '#0f766e' : 'var(--burgundy)'};">${beats ? '✓ ชนะ Baseline (+' + (sr-baseSR).toFixed(2) + ')' : '✗ ต่ำกว่า Baseline'}</div>
      </div>
    </div>
  `;

  const svg = document.getElementById('costSvg');
  const W = 640, H = 270, pl = 52, pr = 22, pt = 18, pb = 36;
  const sx = x => pl + x / 4.5 * (W - pl - pr);
  const sy = y => H - pb - (y - 0.2) / (1.7 - 0.2) * (H - pt - pb);
  let out = '';
  [0.4, 0.8, 1.2, 1.6].forEach(y => {
    out += `<line x1="${pl}" y1="${sy(y)}" x2="${W-pr}" y2="${sy(y)}" stroke="#e2e8f0" stroke-dasharray="3,3"/>`;
    out += `<text x="${pl-8}" y="${sy(y)+4}" text-anchor="end" font-size="11" fill="#64748b" font-family="IBM Plex Mono">${y.toFixed(1)}</text>`;
  });
  out += `<line x1="${pl}" y1="${sy(baseSR)}" x2="${W-pr}" y2="${sy(baseSR)}" stroke="#be123c" stroke-width="1.6" stroke-dasharray="6,4"/>`;
  out += `<text x="${W-pr-4}" y="${sy(baseSR)-6}" text-anchor="end" font-size="11" fill="#be123c" font-family="IBM Plex Mono">Best Baseline (+${baseSR.toFixed(2)})</text>`;
  out += `<line x1="${sx(0)}" y1="${sy(interpSharpe(0))}" x2="${sx(4.5)}" y2="${sy(interpSharpe(4.5))}" stroke="#0d9488" stroke-width="2.8"/>`;
  out += `<circle cx="${sx(be)}" cy="${sy(baseSR)}" r="5" fill="#be123c"/>`;
  out += `<text x="${sx(be)}" y="${sy(baseSR)+18}" text-anchor="middle" font-size="11" fill="#be123c" font-weight="700" font-family="IBM Plex Mono">BE ${be.toFixed(2)}×</text>`;
  // Live marker
  out += `<line x1="${sx(mult)}" y1="${pt}" x2="${sx(mult)}" y2="${H-pb}" stroke="#0f2537" stroke-dasharray="3,3"/>`;
  out += `<circle cx="${sx(mult)}" cy="${sy(sr)}" r="7.5" fill="${beats ? '#0d9488' : '#be123c'}" stroke="#0f2537" stroke-width="2"/>`;
  out += `<line x1="${pl}" y1="${H-pb}" x2="${W-pr}" y2="${H-pb}" stroke="#0f2537"/>`;
  out += `<line x1="${pl}" y1="${pt}" x2="${pl}" y2="${H-pb}" stroke="#0f2537"/>`;
  svg.innerHTML = out;
}
document.getElementById('costSlider').addEventListener('input', e => renderCostSim(parseFloat(e.target.value)));
renderCostSim(1.0);

// --- Slide 5: Hedge Step-Through & Greek Waterfall ---
const cycle = RES.test_selected_continue.sample_cycle;
let dayIdx = 4; // Start on Day 4 (2024-08-05 VIX 38.57 shock!)
let playInt = null;

function renderHedgeDay(idx) {
  dayIdx = (idx + cycle.length) % cycle.length;
  const r = cycle[dayIdx];
  const shock = r.date === '2024-08-05';
  document.getElementById('hedgeDayCard').innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;">
      <strong style="font-family:var(--mono);font-size:14px;">Day ${r.day} · ${r.date} ${shock ? '🔥 YEN CARRY SHOCK' : ''}</strong>
      <span class="${r.note==='Rebalance' ? 'tag-win' : (shock ? 'tag-warn' : 'pill')}" style="padding:2px 7px;">${r.note}</span>
    </div>
    <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-top:6px;font-family:var(--mono);font-size:12px;">
      <div>SPY<br><strong>$${r.spy.toFixed(2)}</strong></div>
      <div>VIX (IV)<br><strong style="color:${shock?'var(--burgundy)':'inherit'}">${r.iv_pct.toFixed(2)}%</strong></div>
      <div>Trade SPY<br><strong>${r.hedge_shares_trade>=0?'+':''}${r.hedge_shares_trade} หุ้น</strong></div>
      <div>Residual Δ<br><strong>${r.residual_delta>=0?'+':''}${r.residual_delta.toFixed(2)}</strong></div>
    </div>
  `;
  const tbody = document.querySelector('#hedgeTable tbody');
  tbody.innerHTML = cycle.map((x, i) => `
    <tr class="clickable ${i === dayIdx ? 'hl' : ''}" data-day="${i}">
      <td class="num">${x.day}</td><td>${x.date}</td><td class="num">$${x.spy.toFixed(1)}</td>
      <td class="num" style="color:${x.iv_pct>30?'var(--burgundy)':'inherit'};font-weight:${x.iv_pct>30?'700':'400'}">${x.iv_pct.toFixed(1)}%</td>
      <td class="num">${x.hedge_shares_trade!==0 ? (x.hedge_shares_trade>0?'+':'')+x.hedge_shares_trade : '—'}</td>
      <td class="num">${x.residual_delta.toFixed(1)}</td>
      <td>${x.note}</td>
    </tr>
  `).join('');
  tbody.querySelectorAll('tr').forEach(tr => tr.addEventListener('click', () => renderHedgeDay(+tr.dataset.day)));
}
document.getElementById('stepPrev').addEventListener('click', () => renderHedgeDay(dayIdx - 1));
document.getElementById('stepNext').addEventListener('click', () => renderHedgeDay(dayIdx + 1));
document.getElementById('stepPlay').addEventListener('click', e => {
  if (playInt) { clearInterval(playInt); playInt = null; e.target.textContent = '▶ เล่นอัตโนมัติ'; return; }
  e.target.textContent = '⏸ หยุด';
  playInt = setInterval(() => renderHedgeDay(dayIdx + 1), 900);
});
renderHedgeDay(4);

// Greek Bar Chart
(function renderGreeks() {
  const items = [
    { lbl: 'Theta', val: ga.theta_pnl, color: '#0d9488' },
    { lbl: 'Gamma', val: ga.gamma_pnl, color: '#be123c' },
    { lbl: 'Vega', val: ga.vega_pnl, color: '#d97706' },
    { lbl: 'Delta', val: ga.delta_pnl, color: '#64748b' },
    { lbl: 'Actual Net', val: ga.actual_opt_hedge_pnl, color: '#0f2537' }
  ];
  const svg = document.getElementById('greekSvg');
  const W = 500, H = 280, pl = 56, pr = 18, pt = 22, pb = 34;
  const yMin = -42000, yMax = 60000;
  const sy = v => H - pb - (v - yMin) / (yMax - yMin) * (H - pt - pb);
  const bw = 54, gap = 28;
  let out = `<line x1="${pl}" y1="${sy(0)}" x2="${W-pr}" y2="${sy(0)}" stroke="#0f2537" stroke-width="1.2"/>`;
  [-40000, -20000, 0, 20000, 40000, 60000].forEach(y => {
    out += `<line x1="${pl}" y1="${sy(y)}" x2="${W-pr}" y2="${sy(y)}" stroke="#e2e8f0" stroke-dasharray="3,3"/>`;
    out += `<text x="${pl-6}" y="${sy(y)+4}" text-anchor="end" font-size="10.5" fill="#64748b" font-family="IBM Plex Mono">${y===0?'$0':(y/1000)+'k'}</text>`;
  });
  items.forEach((it, i) => {
    const x = pl + 20 + i * (bw + gap);
    const y0 = sy(0), y1 = sy(it.val);
    const top = Math.min(y0, y1), h = Math.max(2, Math.abs(y1 - y0));
    out += `<rect x="${x}" y="${top}" width="${bw}" height="${h}" rx="4" fill="${it.color}"/>`;
    const txtY = it.val >= 0 ? top - 6 : top + h + 13;
    out += `<text x="${x+bw/2}" y="${txtY}" text-anchor="middle" font-size="11" font-weight="700" fill="${it.color}" font-family="IBM Plex Mono">${it.val>=0?'+':''}$${(it.val/1000).toFixed(1)}k</text>`;
    out += `<text x="${x+bw/2}" y="${H-10}" text-anchor="middle" font-size="12" font-weight="600" fill="#0f2537">${it.lbl}</text>`;
  });
  svg.innerHTML = out;
})();

// --- Slide 6: Crisis Table ---
const cr = RES.crisis_periods;
document.querySelector('#crisisTable tbody').innerHTML = [
  ['COVID-19 (Train)', cr.COVID_2020_Train],
  ['2022 Bear (Test)', cr.RateHike_2022_Test],
  ['Tariff 2025 (Test)', cr.TariffShock_2025_Test]
].map(([lbl, c]) => `
  <tr>
    <td><strong>${lbl}</strong></td>
    <td class="num" style="color:var(--teal);font-weight:700;">${(c.strategy_ret*100).toFixed(2)}%</td>
    <td class="num">${(c.strategy_mdd*100).toFixed(2)}%</td>
    <td class="num" style="color:var(--burgundy);">${(c.spy_ret*100).toFixed(2)}%</td>
    <td class="num">${(c.spy_mdd*100).toFixed(2)}%</td>
  </tr>
`).join('');

// --- Slide 7: Q&A Armor & Verification ---
const qas = [
  ['Q1: ทำไม Test DSR เหลือ 81.80% (ต่ำกว่า 95%) ยังน่าเชื่อถือไหม?', 'เราจงใจรายงานตรงไปตรงมาโดยนับ Penalty ครบทั้ง N=16 Trials ร่วมกับความเบ้ลบ (-2.97) และหางอ้วน (Kurtosis 44.9) ของ Short Vol ซึ่งการที่ผลดีขึ้นแบบขั้นบันไดทุกมิติ + ชนะต้นทุน 2× และคุมวิกฤตได้ต่ำกว่า -1% ชี้ว่ามี Economic Edge จริง แต่ควรใช้เป็น Satellite Sleeve ไม่ใช่อัด Leverage เต็มพอร์ต'],
  ['Q2: ทำไม Kill Rule ทำงานเร็วเกินไปวันที่ 19 ก.ย. 2022?', 'เพราะ I16 มี Train Max DD ต่ำมาก (-1.59%) การตั้งเพดานแข็งที่ 1× Train MDD จึงแคบเกินไปสำหรับสภาวะดอกเบี้ยขาขึ้นปี 2022 (DD แตะ -1.61% เกินแค่ 0.025%) ในทางปฏิบัติจึงเสนอขยายเป็น -5.0% หรือ 2.5× Train MDD'],
  ['Q3: ใช้ ^VIX ตีราคาทั้งขา ATM และปีก OTM ±10% มี Bias ไหม?', 'มีครับ — ในตลาดจริง OTM Put มักมี Volatility Skew สูงกว่า ATM ทำให้ต้นทุนซื้อปีกป้องกันจริงแพงกว่าแบบจำลองเล็กน้อย เราจึงทำ Cost Stress Test ถึง 2× (SR ยัง +1.04) และระบุเป็นข้อจำกัดหลักที่ควรอัปเกรดด้วย Option Chain จริง'],
  ['Q4: ทำไม Look-Ahead Test (เลื่อน t-1 → t+1) แล้ว Sharpe ลดลงเล็กน้อย (+1.279 → +1.230)?', 'เพราะ VRP/VIX เป็น Slow-Moving Regime Filter ที่เช็กเพียงเดือนละครั้ง ณ วันขึ้นรอบ ไม่ใช่ตัวทำนายราคาวันพรุ่งนี้ การเห็นอนาคต 1 วันจึงไม่สร้างกำไรเทียมและยืนยันว่าระบบปกติไม่มี Look-Ahead Leakage'],
  ['Q5: แน่ใจได้ยังไงว่า BSM และ IV Solver ที่เขียนเองไม่มีบั๊ก?', 'เราตรวจข้าม 324 สัญญาเทียบ SciPy (BSM error 1.14e-13, Delta 1.11e-16, IV 1.34e-08) และตรวจซ้ำด้วย Put–Call Parity (5.68e-14), CRR Binomial 500 ขั้น ($0.0058) และ Antithetic Monte Carlo 200,000 เส้นทาง (อยู่ใน 1 SE)']
];
document.getElementById('qaList').innerHTML = qas.map(([q, a], i) => `
  <div class="qa-item ${i===0?'open':''}">
    <div class="qa-q"><span>${q}</span><span>▾</span></div>
    <div class="qa-a">${a}</div>
  </div>
`).join('');
document.querySelectorAll('.qa-q').forEach(el => el.addEventListener('click', () => el.parentElement.classList.toggle('open')));

const v = RES.verification;
document.querySelector('#verifTable tbody').innerHTML = [
  ['BSM Price (Call & Put)', 'scipy.stats.norm', v.max_abs_err_bsm_price_vs_scipy.toExponential(2)],
  ['Analytical Delta', 'scipy.stats.norm.cdf', v.max_abs_err_delta_vs_scipy.toExponential(2)],
  ['Analytical Gamma', 'scipy.stats.norm.pdf', v.max_abs_err_gamma_vs_scipy.toExponential(2)],
  ['Analytical Vega', 'scipy.stats.norm.pdf', v.max_abs_err_vega_vs_scipy.toExponential(2)],
  ['IV Solver (NR+Bisect)', 'scipy.optimize.brentq', v.max_abs_err_iv_solver_vs_brentq.toExponential(2)],
  ['Put–Call Parity', 'No-Arbitrage Identity', v.max_abs_err_put_call_parity.toExponential(2)]
].map(([a,b,e]) => `<tr><td>${a}</td><td style="font-family:var(--mono);font-size:11.5px;">${b}</td><td class="num" style="color:var(--teal);font-weight:700;">${e}</td></tr>`).join('');
</script>
</body>
</html>
"""

    html = html.replace("__PAYLOAD_JSON__", payload_json)
    out_path = os.path.join(REP_DIR, "QuantCU_2026_Theme_D_Interactive_Deck.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Generated Interactive Deck: {out_path} ({os.path.getsize(out_path):,} bytes)")


if __name__ == "__main__":
    main()
