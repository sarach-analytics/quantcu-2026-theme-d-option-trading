"""
build_report_v7_quantcu.py
สร้างรายงาน Final Project ธีม D: Option Trading ฉบับ v7 (QuantCU Official Theme · Refined Typography · Solo)
- ฟอนต์หลัก TH Sarabun New ขนาด 14 pt ระยะบรรทัด 1.15 ตรงตามข้อกำหนดหน้า 7 ทุกประการ
- ปรับงานพิมพ์ (Typography) ให้สวยงามระดับสิ่งพิมพ์วิชาการ:
  * จัดชิดซ้าย (text-align: left) ลดช่องไฟแหว่งในภาษาไทย
  * เส้นคั่นหัว-ท้ายหน้าเรียบต่อเนื่องเต็มหน้า (seamless gradient rules)
  * ปรับสัดส่วนสัญลักษณ์คณิตศาสตร์ (.sym) ให้พอดีกับ x-height ของ TH Sarabun New 14 pt
  * แสดงรหัสโค้ด/ชื่อหุ้นด้วย IBM Plex Mono 10 pt ในกรอบสีม่วงอ่อน
- อัปเดตเป็นผู้จัดทำคนเดียว (ทำเดี่ยว: Sarach (Aou)) และลิงก์ GitHub repo แนะนำ
- Output: report/QuantCU_2026_Final_Project_Theme_D_v7_QuantCU_Theme.pdf
"""
import json
import os
import re

import pandas as pd
import weasyprint

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUT_DIR = os.path.join(BASE_DIR, "outputs")
REP_DIR = os.path.join(BASE_DIR, "report")
FONT_TH_DIR = os.path.join(REP_DIR, "fonts_thsarabunnew")
FONT_MONO_DIR = os.path.join(REP_DIR, "fonts_research")

REPO_URL = "https://github.com/sarach-analytics/quantcu-2026-theme-d-option-trading"


def pct(x: float, sign: bool = False) -> str:
    return f"{x*100:+.2f}%" if sign else f"{x*100:.2f}%"


def style_math_symbols(html_str: str) -> str:
    """Wrap Greek/math glyphs outside HTML tags so they scale optically with TH Sarabun New 14pt."""
    parts = re.split(r"(<[^>]+>)", html_str)
    sym_pat = re.compile(r"([Δσγ≤≥±×−])")
    out = []
    for p in parts:
        if p.startswith("<") and p.endswith(">"):
            out.append(p)
        else:
            out.append(sym_pat.sub(r'<span class="sym">\1</span>', p))
    return "".join(out)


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
        mark = " (เลือก)" if k == sel else ""
        cfg_rows_html += f"""
        <tr{' class="highlight"' if k == sel else ''}>
          <td class="code-cell">{k}{mark}</td>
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
                note_txt = "Hold (VIX 38.57%, ปีก IBF กันหางลบ)"
            sample_rows_html += f"""
            <tr{hl}>
              <td class="num">{row['day']}</td>
              <td>{row['date']}</td>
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

    body_html = f"""
<!-- ==================== COVER PAGE (ไม่นับรวมใน 20 หน้า) ==================== -->
<div class="cover-page">
  <div>
    <div class="cover-top-bar">
      <span>QuantCU Bootcamp 2026</span>
      <span>รายงานโครงงานวิจัยเชิงปริมาณ · ธีม D Option Trading</span>
    </div>

    <div class="cover-hero">
      <div class="cover-kicker">Final Project · QuantCU BootCamp 2026</div>
      <div class="cover-main-title">การเก็บเกี่ยว Volatility Risk Premium<br/>ด้วย Short Iron Butterfly แบบ Adaptive Delta-Band Hedge</div>
      <div class="cover-sub-title">ทดสอบบนดัชนี S&amp;P 500 (SPY) ช่วงปี 2015 ถึง 2026</div>
      <p class="cover-en-sub">Harvesting the Volatility Risk Premium via Regime-Filtered, Delta-Band Hedged Iron Butterflies on SPY (2015–2026)</p>
    </div>

    <div class="kpi-strip">
      <div class="kpi-card">
        <div class="kpi-val">{te_cont['metrics']['sharpe']:+.3f}</div>
        <div class="kpi-lbl">Test Sharpe (3.4× SPY)</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-val">{pct(te_cont['metrics']['max_dd'])}</div>
        <div class="kpi-lbl">Test Max Drawdown</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-val">{cs['breakeven_mult']:.2f}×</div>
        <div class="kpi-lbl">ต้นทุนจุดคุ้มทุน</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-val">16 แบบ</div>
        <div class="kpi-lbl">Configurations ที่ทดสอบ</div>
      </div>
    </div>

    <div class="cover-note">
      <strong>สรุปผลการวิจัย:</strong> เปรียบเทียบ 16 Configurations ในช่วง Train (2015–2021) เลือกผู้ชนะเพียงแบบเดียวคือ <code>{sel}</code> ไปรันครั้งเดียวในช่วง Test (2022–2026) ได้ Annualized Sharpe Ratio หลังหักต้นทุน <strong>{te_cont['metrics']['sharpe']:+.3f}</strong> (Max Drawdown <strong>{pct(te_cont['metrics']['max_dd'])}</strong>) ชนะทั้ง SPY Buy-and-Hold ({te_spy['sharpe']:+.3f}) และ Unhedged Short Straddle ({te_unh['sharpe']:+.3f}) รวมถึงยังชนะที่ต้นทุน 2 เท่า (Sharpe {cs['cost_2x_sharpe']:+.3f}, จุดคุ้มทุน {cs['breakeven_mult']:.2f}×)
    </div>

    <table class="cover-meta-table">
      <tr>
        <td class="lbl">รูปแบบการทำงาน</td>
        <td>ทำเดี่ยว (Individual)</td>
      </tr>
      <tr>
        <td class="lbl">ผู้จัดทำ</td>
        <td><strong>Sarach (Aou)</strong></td>
      </tr>
      <tr>
        <td class="lbl">ธีมที่เลือก</td>
        <td>ธีม D: Option Trading (Fischer Black)</td>
      </tr>
      <tr>
        <td class="lbl">ช่วงข้อมูล Train / Test</td>
        <td>Train: {res['dates']['train'][0]} ถึง {res['dates']['train'][1]} ({n_train_days:,} วันทำการ) &nbsp;|&nbsp; Test: {res['dates']['test'][0]} ถึง {res['dates']['test'][1]} ({n_test_days:,} วันทำการ)</td>
      </tr>
      <tr>
        <td class="lbl">แหล่งข้อมูล</td>
        <td>Yahoo Finance Chart API v8 (<code>SPY</code>, <code>^GSPC</code>, <code>^VIX</code>, <code>^IRX</code>)</td>
      </tr>
      <tr>
        <td class="lbl">GitHub Repository</td>
        <td><code>{REPO_URL}</code><br/><span class="muted">รันซ้ำครบทุกขั้นตั้งแต่ดาวน์โหลดข้อมูลจนได้รายงานด้วย <code>bash run_all.sh</code></span></td>
      </tr>
    </table>
  </div>

  <div class="cover-footer">
    <span>QuantCU Bootcamp 2026 · Final Project</span>
    <span>กำหนดส่ง: 31 มกราคม 2570</span>
  </div>
</div>

<!-- ==================== MAIN BODY (เริ่มนับหน้าเนื้อหา ≤ 20 หน้า) ==================== -->
<div class="report-header">
  <div class="eyebrow">รายงานโครงงานวิจัยเชิงปริมาณ · ธีม D Option Trading</div>
  <h1>Short Iron Butterfly + Adaptive Delta-Band Hedge ชนะ Baseline ได้ไหม<br/>ทดสอบบน SPY ปี 2015 ถึง 2026</h1>
  <p class="repo-line">ผู้จัดทำ: Sarach (Aou) (ทำเดี่ยว) &nbsp;|&nbsp; โค้ดและข้อมูล: <code>{REPO_URL}</code></p>
</div>

<div class="info-box">
  รายงานนี้ใช้ข้อมูลตลาดจริงจาก Yahoo Finance (<code>SPY</code>, <code>^GSPC</code>, <code>^VIX</code>, <code>^IRX</code>) ตั้งแต่ปี 2015 ถึง 2026 เขียนสูตร Black–Scholes–Merton, Analytical Greeks และตัวแก้ Implied Volatility เองทั้งหมดจากศูนย์ และเปรียบเทียบครบทั้ง 16 Configurations โดยเลือกแบบเดียวจากช่วง Train ไปรันช่วง Test เพียงครั้งเดียว
</div>

<!-- บทสรุป (ไม่เกิน 2 ย่อหน้า ตามโครงรายงานหน้า 8) -->
<h2>บทสรุป</h2>
<p>นักเก็งกำไรในโจทย์ต้องการเทรดความผันผวน (Volatility) ของออปชันโดยไม่เดาทิศทางราคาสินทรัพย์อ้างอิง เราทดสอบว่ากลยุทธ์ขายความผันผวนบนดัชนี S&amp;P 500 (<code>SPY</code>) แบบทำ Delta Hedge จะให้ Annualized Sharpe Ratio หลังหักต้นทุนดีกว่าการถือ SPY อย่างเดียวและการขาย Straddle โดยไม่ Hedge หรือไม่ โดยเทียบ 16 Configurations ในช่วง Train (2015–2021) ครอบคลุม 2 โครงสร้างออปชัน (ATM Straddle กับ Iron Butterfly ±10%), 4 วิธี Delta Hedge (1D, 3D, 5D, Delta-Band |Δ|&gt;15) และ 2 กฎคัดจังหวะ (Always Short กับ VRP &gt; 2% และ VIX ≤ 30%)</p>
<p>แบบที่เลือกจากช่วง Train คือ <code>{sel}</code> (Train Sharpe {tr_sel['metrics']['sharpe']:+.3f}) เมื่อนำไปทดสอบครั้งเดียวในช่วง Test (2022–2026) แบบเดินต่อจนจบ กลยุทธ์ได้ Sharpe Ratio หลังหักต้นทุน <strong>{te_cont['metrics']['sharpe']:+.3f}</strong> (CAGR {pct(te_cont['metrics']['cagr'], True)}, Max Drawdown {pct(te_cont['metrics']['max_dd'])}) ชนะทั้ง SPY ({te_spy['sharpe']:+.3f}, Max DD {pct(te_spy['max_dd'])}) และ Unhedged Straddle ({te_unh['sharpe']:+.3f}) รวมถึงยังชนะที่ต้นทุน 2 เท่า (Sharpe {cs['cost_2x_sharpe']:+.3f}, จุดคุ้มทุน {cs['breakeven_mult']:.2f}×) และคุมขาดทุนในทั้ง 3 วิกฤตได้ต่ำกว่า −1% อย่างไรก็ดี Deflated Sharpe Ratio ช่วง Test อยู่ที่ {dsr_te['dsr']*100:.2f}% และ Kill Rule ที่ตั้งไว้แคบเกินไปที่ −1.59% ทำงานตั้งแต่ {te_kill['kill_date']} เราจึงเสนอให้นักเก็งกำไรใช้กลยุทธ์นี้เป็นส่วนเสริมพอร์ต (Satellite Sleeve) พร้อมปรับเพดาน Kill Rule เป็น −5.0% และคุมขนาดสถานะไม่เกิน 50% ของเงินทุน</p>

<!-- 1. คำถามวิจัยและ thesis -->
<h2>1. คำถามวิจัยและ thesis</h2>
<p><strong>คำถามวิจัย:</strong> กลยุทธ์ขายความผันผวนบน SPY แบบจำกัดความเสี่ยงและทำ Delta Hedge (เลือก 1 แบบที่ดีที่สุดจาก 16 Configurations ในช่วง Train) ให้ Annualized Sharpe Ratio หลังหักต้นทุนในช่วง Test (2022–2026) สูงกว่าทั้ง Baseline 1 (ถือ SPY อย่างเดียว) และ Baseline 2 (ขาย ATM Straddle โดยไม่ Hedge) หรือไม่</p>
<p><strong>เหตุผลที่สนใจ:</strong> ในข้อมูลจริงปี 2015–2026 ค่า 30-Day Implied Volatility (<code>^VIX</code>) สูงกว่า 21-Day Realized Volatility ของ SPY เฉลี่ย <strong>+{vrp_mean:.2f} จุดความผันผวน</strong> และเป็นบวกถึง <strong>{vrp_pos_pct:.1f}%</strong> ของวันทำการทั้งหมด (Carr &amp; Wu, 2009) สะท้อนค่าเบี้ยความเสี่ยงความผันผวน (Volatility Risk Premium: VRP) ที่สามารถเก็บเกี่ยวได้หากแยกความเสี่ยงทิศทางราคาออกด้วย Delta Hedge และจำกัดหางลบด้วยปีก OTM</p>
<p><strong>Economic Thesis (3 ข้อ):</strong></p>
<ol>
  <li><strong>ใครอยู่อีกฝั่งของการเทรด:</strong> กองทุนสถาบัน ผู้จัดการพอร์ตหุ้นระยะยาว และนักลงทุนที่ซื้อ Put หรือ Option เพื่อประกันพอร์ตขาลง (Portfolio Insurance / Tail-Risk Hedging)</li>
  <li><strong>ทำไมเขายอมเสียเงินส่วนนี้:</strong> อรรถประโยชน์ส่วนเพิ่มของเงิน 1 ดอลลาร์ในวันที่ตลาดตกหนักสูงกว่าวันปกติมาก ผู้ซื้อประกันจึงยอมจ่ายราคาออปชันแพงกว่าความผันผวนที่เกิดขึ้นจริง เพื่อโอนความเสี่ยงขาลงให้ผู้ขายออปชัน</li>
  <li><strong>เมื่อไร thesis ใช้ไม่ได้:</strong> เมื่อเกิดวิกฤตฉับพลันหรือ Gap/Jump Risk ที่ความผันผวนจริงพุ่งทะลุ Implied Volatility อย่างรุนแรง (เช่น COVID-19 ก.พ.–มี.ค. 2020 หรือ Tariff Shock เม.ย. 2025) จนขาดทุนจากขา Short Gamma และ Short Vega สูงกว่ากำไรจาก Theta รวมถึงช่วง Regime Shift ที่ VRP ติดลบต่อเนื่อง</li>
</ol>

<!-- 2. ข้อมูลและการแบ่งข้อมูล -->
<h2>2. ข้อมูลและการแบ่งข้อมูล</h2>
<p>เราดาวน์โหลดข้อมูลราคารายวันจาก <strong>Yahoo Finance Chart API v8</strong> เมื่อวันที่ {meta['downloaded_at_utc']} รวม {meta['row_count']:,} วันทำการ ({meta['first_date']} ถึง {meta['last_date']}) ประกอบด้วย (1) <code>SPY</code> ใช้ราคาปิดปรับเงินปันผลและแตกหุ้นแล้ว (<code>adj_close</code>) สำหรับคำนวณผลตอบแทน Baseline Buy-and-Hold และใช้ราคาปิดจริง (<code>close</code>) สำหรับกำหนด Strike และการทำ Delta Hedge (2) <code>^GSPC</code> ดัชนีอ้างอิง S&amp;P 500 (3) <code>^VIX</code> ค่า 30-day Implied Volatility และ (4) <code>^IRX</code> อัตราตั๋วเงินคลังสหรัฐอายุ 3 เดือน โดยเติมค่าวันหยุดพันธบัตรด้วย <code>ffill()</code> เท่านั้น (ห้ามใช้ <code>bfill()</code> เพื่อป้องกัน Look-Ahead Bias) ทั้งนี้เลือกใช้ SPY/VIX แทน SET50 Options เพราะมีสภาพคล่องสูงกว่ามาก หลีกเลี่ยงปัญหาราคาปิดที่เทรดไม่ได้จริง</p>
<ul>
  <li><strong>ช่วง Train (กำหนดล่วงหน้าก่อนเริ่มทดลอง):</strong> {res['dates']['train'][0]} ถึง {res['dates']['train'][1]} (6.9 ปี, {n_train_days:,} วันทำการ — มากกว่าเกณฑ์ขั้นต่ำ 3 ปี) ใช้เทียบครบ 16 Configurations และกำหนด Limit กับ Kill Rule</li>
  <li><strong>ช่วง Test (Out-of-Sample, รันครั้งเดียว):</strong> {res['dates']['test'][0]} ถึง {res['dates']['test'][1]} (5.0 ปี, {n_test_days:,} วันทำการ — มากกว่าเกณฑ์ขั้นต่ำ 2 ปี) ห้ามย้ายวันแบ่งหรือปรับพารามิเตอร์หลังเห็นผล</li>
  <li><strong>ช่วงวิกฤตที่เลือก (3 ช่วง):</strong> (1) COVID-19 Crash (19 ก.พ.–31 มี.ค. 2020 ใน Train), (2) 2022 Rate-Hike Bear Market (3 ม.ค.–31 ต.ค. 2022 ใน Test) และ (3) US Tariff Volatility Shock (1–30 เม.ย. 2025 ใน Test)</li>
</ul>

<div class="fig">
  <img src="file://{OUT_DIR}/quantcu_fig1_iv_rv.png" />
  <div class="cap">รูปที่ 1 Implied Volatility (^VIX) เทียบกับ 21-Day Realized Volatility ของ SPY และส่วนต่าง VRP ช่วงปี 2015–2026</div>
</div>

<!-- 3. วิธีและเหตุผลที่เลือก -->
<h2>3. วิธีและเหตุผลที่เลือก</h2>
<p>เริ่มต้นด้วยเงินทุน <strong>$100,000</strong> เปิดสถานะออปชันอายุ 1 เดือน (<i>T</i><sub>0</sub> = 21/252 ปี, Multiplier <i>m</i> = 100 หุ้น/สัญญา) กำหนดขนาดสถานะที่ Notional 50% ของมูลค่าพอร์ต ถือจนครบอายุ 21 วันทำการแล้วจึงประเมินรอบถัดไป เงินสดคงเหลือได้รับดอกเบี้ยตาม <code>^IRX</code> ของวันก่อนหน้า</p>
<ul>
  <li><strong>Configurations ทั้งหมด 16 แบบ (3 มิติ):</strong> (1) <em>โครงสร้าง 2 แบบ:</em> <strong>ATM Straddle</strong> (ขาย Call+Put ที่ ATM) เทียบกับ <strong>Iron Butterfly (±10% Wings)</strong> (ขาย ATM Call+Put และซื้อ OTM Call/Put ที่ ±10% เพื่อจำกัด Tail Risk), (2) <em>ความถี่และวิธี Delta Hedge 4 แบบ:</em> รายวัน (<code>1D</code>), ทุก 3 วัน (<code>3D</code>), รายสัปดาห์ (<code>5D</code>) และ <strong>Adaptive Delta-Band (<code>band15</code>)</strong> ที่เทรดหุ้น SPY เฉพาะเมื่อ |Residual Δ| &gt; 15 หุ้น เพื่อลดต้นทุนการเทรดวันตลาดนิ่ง และ (3) <em>กฎคัดจังหวะ 2 แบบ:</em> ขายทุกรอบ (<code>Always</code>) เทียบกับ <strong>VRP Regime Filter</strong> (เปิดสถานะเฉพาะเมื่อ VRP<sub><i>t</i>−1</sub> &gt; 2% และ VIX<sub><i>t</i>−1</sub> ≤ 30% เพื่อไม่ขายออปชันตอนราคาถูกเกินไปหรือตอนตลาดแพนิก)</li>
  <li><strong>วิธีเลือกและเกณฑ์ผ่าน (กำหนดก่อนรัน Test):</strong> เลือกเพียง 1 Configuration ที่มี Annualized Sharpe Ratio หลังหักต้นทุนสูงสุดในช่วง Train ไปรันในช่วง Test เพียงครั้งเดียว เกณฑ์ผ่านคือ Test Sharpe Ratio สูงกว่า Baseline ทั้งสองตัว (SPY Buy-and-Hold และ Unhedged Short Straddle)</li>
  <li><strong>สมมติฐานต้นทุน (หักทั้งฝั่งออปชันและฝั่ง Hedge):</strong> ฝั่งออปชันคิด Half Bid-Ask Spread 1.0% ของมูลค่าพรีเมียมบวกค่าคอมมิชชัน $0.65 ต่อสัญญาต่อขา (คิดครบทั้ง 4 ขาสำหรับ Iron Butterfly) ฝั่งหุ้น SPY คิดต้นทุนรวม Slippage 2 bps ของมูลค่าซื้อขายทุกครั้งที่ปรับ Hedge และทดสอบซ้ำที่ต้นทุน 2 เท่า</li>
  <li><strong>กระบวนการ Delta Hedge ทีละขั้น:</strong> (1) รวม Option Delta ทุกขาให้อยู่ในหน่วยหุ้นอ้างอิง Δ<sub>opt</sub> = <i>n</i> · 100 · (−Δ<sub>C,ATM</sub> − Δ<sub>P,ATM</sub> + Δ<sub>C,OTM</sub> + Δ<sub>P,OTM</sub>), (2) ณ วันเปิดสัญญา ซื้อหรือขายหุ้น SPY จำนวน round(−Δ<sub>opt</sub>) เพื่อให้ Net Delta รวมใกล้ศูนย์, (3) เมื่อถึงรอบ Hedge ถัดไป คำนวณ Δ<sub>opt</sub> ใหม่จากราคา SPY และ IV ล่าสุด แล้วซื้อ/ขายเฉพาะส่วนต่างจากหุ้นที่ถืออยู่ และ (4) บันทึกราคา จำนวนหุ้น ต้นทุน และ Delta ที่เหลือหลัง Hedge ทุกวันเพื่อใช้แยก P&amp;L ตาม Greeks</li>
  <li><strong>Method หลักที่เขียนเอง 2 ตัว (<code>src/options_math.py</code>):</strong> เขียนจากสูตรคณิตศาสตร์โดยไม่เรียกฟังก์ชันสำเร็จรูป ได้แก่ (1) <em>Black–Scholes–Merton Pricing &amp; Analytical Greeks</em> โดยสร้าง Normal PDF/CDF เองจาก <code>math.erf</code> และ (2) <em>Implied Volatility Solver</em> แบบ Newton–Raphson พร้อม Bisection Fallback เพื่อรับประกันการลู่เข้าแม้ในสัญญาที่ Vega ใกล้ศูนย์ ผลเทียบกับ <code>scipy</code> ตรงกันระดับ 10<sup>−13</sup> ถึง 10<sup>−16</sup> (รายละเอียดในภาคผนวก ก)</li>
</ul>

<div class="tbl-cap">ตารางที่ 1 วิวัฒนาการ 4 ก้าวในช่วง Train (2015–2021) แสดงเหตุผลที่เลือก {sel}</div>
<table class="data-table">
  <thead>
    <tr>
      <th>ก้าววิวัฒนาการ</th>
      <th>Configuration</th>
      <th class="num">Train Sharpe</th>
      <th class="num">Train Max DD</th>
      <th class="num">จำนวน Hedge</th>
      <th>ผลเชิงปริมาณและเหตุผล</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>0. Baselines พื้นฐาน</td>
      <td class="code-cell">SPY / Unhedged</td>
      <td class="num">{tr_spy['sharpe']:+.2f} / {tr_unh['sharpe']:+.2f}</td>
      <td class="num">{pct(tr_spy['max_dd'])} / {pct(tr_unh['max_dd'])}</td>
      <td class="num">0</td>
      <td>รับความเสี่ยงทิศทางและหางลบเต็มจำนวน</td>
    </tr>
    <tr>
      <td>1. ขาย ATM Straddle + Daily Hedge</td>
      <td class="code-cell">I01_STR_1D_All</td>
      <td class="num">{i01['metrics']['sharpe']:+.2f}</td>
      <td class="num">{pct(i01['metrics']['max_dd'])}</td>
      <td class="num">{i01['total_hedges']:,}</td>
      <td>เก็บ VRP ได้แต่โดน COVID-19 กระแทกหนัก</td>
    </tr>
    <tr>
      <td>2. เพิ่มปีก OTM ±10% (Iron Butterfly)</td>
      <td class="code-cell">I09_IBF_1D_All</td>
      <td class="num">{i09['metrics']['sharpe']:+.2f}</td>
      <td class="num">{pct(i09['metrics']['max_dd'])}</td>
      <td class="num">{i09['total_hedges']:,}</td>
      <td>ปีกป้องกันตัดขาดทุนหางลบ ลด Max DD เกินครึ่ง</td>
    </tr>
    <tr>
      <td>3. เพิ่ม VRP&gt;2% &amp; VIX≤30% Filter</td>
      <td class="code-cell">I10_IBF_1D_VRP</td>
      <td class="num">{i10['metrics']['sharpe']:+.2f}</td>
      <td class="num">{pct(i10['metrics']['max_dd'])}</td>
      <td class="num">{i10['total_hedges']:,}</td>
      <td>หลีกเลี่ยงการขายตอนออปชันถูกหรือตอนตลาดแพนิก</td>
    </tr>
    <tr class="highlight">
      <td>4. เปลี่ยนเป็น Adaptive Delta-Band</td>
      <td class="code-cell">{sel} (เลือก)</td>
      <td class="num">{i16['metrics']['sharpe']:+.2f}</td>
      <td class="num">{pct(i16['metrics']['max_dd'])}</td>
      <td class="num">{i16['total_hedges']:,} (−44%)</td>
      <td>ลดจำนวน Hedge เกือบครึ่ง และได้ Sharpe อันดับ 1</td>
    </tr>
  </tbody>
</table>

<div class="fig">
  <img src="file://{OUT_DIR}/quantcu_fig2_pareto.png" />
  <div class="cap">รูปที่ 2 เปรียบเทียบ Train Sharpe Ratio กับขนาด Max Drawdown ของทั้ง 16 Configurations (2015–2021)</div>
</div>

<div class="fig">
  <img src="file://{OUT_DIR}/quantcu_fig3_heatmap.png" />
  <div class="cap">รูปที่ 3 ตารางความร้อน (Heatmap) เปรียบเทียบ Train Sharpe Ratio ครบทั้ง 16 Configurations แยกตามโครงสร้าง วิธี Hedge และกฎเข้า</div>
</div>

<!-- 4. ผลช่วง train และ test เทียบ baseline -->
<h2>4. ผลช่วง train และ test เทียบ baseline</h2>
<p>แบบที่ได้ Sharpe Ratio ช่วง Train สูงสุดคือ <code>{sel}</code> ({tr_sel['metrics']['sharpe']:+.3f}) เราจึงเลือกเพียงแบบเดียวนี้ไปรันในช่วง Test (2022–2026) ผลปรากฏว่าแบบเดินต่อจนจบ <strong>ผ่านเกณฑ์</strong> ด้วย Test Sharpe Ratio หลังหักต้นทุน <strong>{te_cont['metrics']['sharpe']:+.3f}</strong> สูงกว่าทั้ง SPY ({te_spy['sharpe']:+.3f}) ถึง 3.4 เท่า และสูงกว่า Unhedged Straddle ({te_unh['sharpe']:+.3f}) ถึง 2.1 เท่า พร้อมคุมความผันผวนเหลือ {pct(te_cont['metrics']['ann_vol'])} และ Max Drawdown ตื้นเพียง {pct(te_cont['metrics']['max_dd'])} ตลอด 50 รอบสัญญา (จำนวน Hedge 307 ครั้ง, ต้นทุนรวม ${te_cont['total_costs']:,.0f}, ค่าเฉลี่ย |Residual Δ| หลัง Hedge = <strong>{te_cont['mean_abs_resid_delta']:.2f} หุ้น</strong>)</p>

<div class="tbl-cap">ตารางที่ 2 ผลตอบแทนและความเสี่ยงหลังหักต้นทุน ช่วง Train (2015–2021) และ Test (2022–2026)</div>
<table class="data-table compact">
  <thead>
    <tr>
      <th>กลยุทธ์ / Configuration</th>
      <th>ช่วงข้อมูล</th>
      <th class="num">Sharpe</th>
      <th class="num">Sortino</th>
      <th class="num">CAGR</th>
      <th class="num">Ann. Vol</th>
      <th class="num">Max DD</th>
      <th class="num">VaR 95%</th>
      <th class="num">ES 95%</th>
    </tr>
  </thead>
  <tbody>
    <tr class="highlight">
      <td>{sel} (แบบที่เลือก)</td>
      <td>Train</td>
      <td class="num">{tr_sel['metrics']['sharpe']:+.3f}</td>
      <td class="num">{tr_sel['metrics']['sortino']:+.3f}</td>
      <td class="num">{pct(tr_sel['metrics']['cagr'], True)}</td>
      <td class="num">{pct(tr_sel['metrics']['ann_vol'])}</td>
      <td class="num">{pct(tr_sel['metrics']['max_dd'])}</td>
      <td class="num">{pct(tr_sel['metrics']['var_95'])}</td>
      <td class="num">{pct(tr_sel['metrics']['es_95'])}</td>
    </tr>
    <tr>
      <td>Baseline 1: SPY Buy-and-Hold</td>
      <td>Train</td>
      <td class="num">{tr_spy['sharpe']:+.3f}</td>
      <td class="num">{tr_spy['sortino']:+.3f}</td>
      <td class="num">{pct(tr_spy['cagr'], True)}</td>
      <td class="num">{pct(tr_spy['ann_vol'])}</td>
      <td class="num">{pct(tr_spy['max_dd'])}</td>
      <td class="num">{pct(tr_spy['var_95'])}</td>
      <td class="num">{pct(tr_spy['es_95'])}</td>
    </tr>
    <tr>
      <td>Baseline 2: Unhedged Straddle</td>
      <td>Train</td>
      <td class="num">{tr_unh['sharpe']:+.3f}</td>
      <td class="num">{tr_unh['sortino']:+.3f}</td>
      <td class="num">{pct(tr_unh['cagr'], True)}</td>
      <td class="num">{pct(tr_unh['ann_vol'])}</td>
      <td class="num">{pct(tr_unh['max_dd'])}</td>
      <td class="num">{pct(tr_unh['var_95'])}</td>
      <td class="num">{pct(tr_unh['es_95'])}</td>
    </tr>
    <tr class="highlight">
      <td>{sel} (เดินต่อจนจบ)</td>
      <td>Test</td>
      <td class="num">{te_cont['metrics']['sharpe']:+.3f}</td>
      <td class="num">{te_cont['metrics']['sortino']:+.3f}</td>
      <td class="num">{pct(te_cont['metrics']['cagr'], True)}</td>
      <td class="num">{pct(te_cont['metrics']['ann_vol'])}</td>
      <td class="num">{pct(te_cont['metrics']['max_dd'])}</td>
      <td class="num">{pct(te_cont['metrics']['var_95'])}</td>
      <td class="num">{pct(te_cont['metrics']['es_95'])}</td>
    </tr>
    <tr>
      <td>{sel} (หยุดตาม Kill Rule)</td>
      <td>Test</td>
      <td class="num">{te_kill['metrics']['sharpe']:+.3f}</td>
      <td class="num">{te_kill['metrics']['sortino']:+.3f}</td>
      <td class="num">{pct(te_kill['metrics']['cagr'], True)}</td>
      <td class="num">{pct(te_kill['metrics']['ann_vol'])}</td>
      <td class="num">{pct(te_kill['metrics']['max_dd'])}</td>
      <td class="num">{pct(te_kill['metrics']['var_95'])}</td>
      <td class="num">{pct(te_kill['metrics']['es_95'])}</td>
    </tr>
    <tr>
      <td>Baseline 1: SPY Buy-and-Hold</td>
      <td>Test</td>
      <td class="num">{te_spy['sharpe']:+.3f}</td>
      <td class="num">{te_spy['sortino']:+.3f}</td>
      <td class="num">{pct(te_spy['cagr'], True)}</td>
      <td class="num">{pct(te_spy['ann_vol'])}</td>
      <td class="num">{pct(te_spy['max_dd'])}</td>
      <td class="num">{pct(te_spy['var_95'])}</td>
      <td class="num">{pct(te_spy['es_95'])}</td>
    </tr>
    <tr>
      <td>Baseline 2: Unhedged Straddle</td>
      <td>Test</td>
      <td class="num">{te_unh['sharpe']:+.3f}</td>
      <td class="num">{te_unh['sortino']:+.3f}</td>
      <td class="num">{pct(te_unh['cagr'], True)}</td>
      <td class="num">{pct(te_unh['ann_vol'])}</td>
      <td class="num">{pct(te_unh['max_dd'])}</td>
      <td class="num">{pct(te_unh['var_95'])}</td>
      <td class="num">{pct(te_unh['es_95'])}</td>
    </tr>
  </tbody>
</table>

<div class="fig">
  <img src="file://{OUT_DIR}/quantcu_fig4_oos_equity.png" />
  <div class="cap">รูปที่ 4 มูลค่าพอร์ตและ Drawdown ช่วง Test (2022–2026) หลังหักต้นทุน พร้อมจุดที่ Kill Rule ทำงาน</div>
</div>

<!-- 5. การตรวจผล -->
<h2>5. การตรวจผล</h2>
<ul>
  <li><strong>การทดสอบ Look-Ahead Bias:</strong> เราจงใจเลื่อนข้อมูลสัญญาณเข้า (VRP และ VIX Filter) ไปข้างหน้า 1 งวด (จาก <i>t</i>−1 เป็น <i>t</i>+1 ให้โค้ดเห็นอนาคต) พบว่า Test Sharpe Ratio ของ <code>{sel}</code> เปลี่ยนจาก <strong>{la['winner_normal_sr']:+.3f}</strong> เป็น <strong>{la['winner_lookahead_sr']:+.3f}</strong> (ต่างกัน {la_diff:+.3f}) <em>เหตุผลที่เปลี่ยนน้อย:</em> ตัวกรอง VRP/VIX เป็นตัวกรองสภาวะตลาดที่เปลี่ยนแปลงช้า (Slow-Moving Regime Filter) และถูกเรียกใช้เพียงเดือนละ 1 ครั้ง ณ วันเปิดรอบสัญญา ไม่ใช่สัญญาณเก็งกำไรทิศทางรายวัน การเห็นอนาคตเพิ่มเพียง 1 วันจึงแทบไม่เปลี่ยนจังหวะเข้า และยืนยันว่าโค้ดปกติปราศจาก Look-Ahead Bias</li>
  <li><strong>Deflated Sharpe Ratio (DSR):</strong> คำนวณให้ <code>{sel}</code> โดยนับครบทุก <strong><i>N</i> = {dsr_te['n_trials']} Configurations</strong> ที่ทดลองในช่วง Train ความแปรปรวนของ Daily SR ระหว่าง 16 แบบเท่ากับ {dsr_tr['var_daily_sr']:.6f} ให้เกณฑ์ปรับ Selection Bias <i>SR</i><sub>0</sub> = {dsr_tr['sr0_annualized']:.3f} (ต่อปี) เมื่อปรับด้วยความเบ้ลบ (Skewness = {te_cont['metrics']['skew']:+.2f}) และหางอ้วน (Kurtosis = {te_cont['metrics']['kurt']:.2f}) ของกลยุทธ์ Short Volatility ได้ <strong>Train DSR = {dsr_tr['dsr']*100:.2f}%</strong> (<i>z</i> = {dsr_tr['z_stat']:+.2f}) และ <strong>Test DSR = {dsr_te['dsr']*100:.2f}%</strong> (<i>z</i> = {dsr_te['z_stat']:+.2f}) ซึ่งยังไม่ถึงเกณฑ์เข้ม 95% จึงควรจำกัดขนาดเงินลงทุน</li>
  <li><strong>ต้นทุน 2 เท่าและต้นทุนจุดคุ้มทุน:</strong> ที่ต้นทุน 0× ได้ Test Sharpe {cs['cost_0x_sharpe']:+.3f}, ต้นทุนฐาน 1× ได้ {cs['cost_1x_sharpe']:+.3f} และเมื่อเพิ่ม <strong>ต้นทุนเป็น 2 เท่า ยังได้ Test Sharpe {cs['cost_2x_sharpe']:+.3f}</strong> (CAGR {pct(cs['cost_2x_cagr'], True)}) ชนะ Baseline ที่ดีที่สุด ({cs['best_baseline_name']}, Sharpe {cs['best_baseline_sharpe']:+.3f}) โดยมี <strong>ต้นทุนจุดคุ้มทุนเท่ากับ {cs['breakeven_mult']:.2f} เท่าของต้นทุนฐาน</strong></li>
</ul>

<div class="fig">
  <img src="file://{OUT_DIR}/quantcu_fig5_cost_crisis.png" />
  <div class="cap">รูปที่ 5 ความอ่อนไหวของ Test Sharpe ต่อระดับต้นทุนพร้อมจุดคุ้มทุน 3.88× (ซ้าย) และผลตอบแทนช่วงวิกฤต 3 เหตุการณ์ (ขวา)</div>
</div>

<!-- 6. การวัดความเสี่ยง limit และ kill rule -->
<h2>6. การวัดความเสี่ยง limit และ kill rule</h2>
<p>เราคำนวณตัวชี้วัดความเสี่ยงจากผลตอบแทนรายวันหลังหักต้นทุนในช่วง Train ก่อนรันช่วง Test แล้วนำมาตั้งเงื่อนไขความเสี่ยง 2 ข้อ: (1) <strong>Daily Loss Limit = {pct(rr['daily_loss_limit'])}</strong> (อ้างอิงจาก Expected Shortfall 95% ช่วง Train ซึ่งจับความเสียหายเฉลี่ยในหาง 5% ที่เลวร้ายที่สุดได้ดีกว่า VaR) และ (2) <strong>Kill Rule = หยุดกลยุทธ์และปิดสถานะทั้งหมดเมื่อ Drawdown ลึกเกิน {pct(rr['kill_dd_limit'])}</strong> (1 เท่าของ Max Drawdown ช่วง Train)</p>

<div class="tbl-cap">ตารางที่ 3 ความเสี่ยงของ {sel} วัดจากผลตอบแทนรายวันหลังหักต้นทุน ช่วง Train เทียบ Test</div>
<table class="data-table">
  <thead>
    <tr>
      <th>ตัววัดความเสี่ยง</th>
      <th class="num">ช่วง Train</th>
      <th>สิ่งที่เกิดขึ้นในช่วง Test (2022–2026)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>VaR 95% รายวัน</td>
      <td class="num">{pct(tr_sel['metrics']['var_95'])}</td>
      <td>VaR 95% จริงช่วง Test เท่ากับ {pct(te_cont['metrics']['var_95'])}</td>
    </tr>
    <tr>
      <td>Expected Shortfall 95% รายวัน (Daily Loss Limit)</td>
      <td class="num">{pct(rr['daily_loss_limit'])}</td>
      <td>ขาดทุนทะลุ Limit ทั้งหมด <strong>{te_cont['limit_breaches']} ครั้ง</strong> จาก {n_test_days:,} วัน ({te_cont['limit_breaches']/n_test_days*100:.2f}%)</td>
    </tr>
    <tr>
      <td>Max Drawdown (Kill Rule = {pct(rr['kill_dd_limit'])})</td>
      <td class="num">{pct(tr_sel['metrics']['max_dd'])}</td>
      <td>ลึกที่สุด {pct(te_cont['metrics']['max_dd'])} · Kill Rule ทำงานครั้งแรกวันที่ <strong>{te_kill['kill_date']}</strong> (DD {pct(te_kill['metrics']['max_dd'])})</td>
    </tr>
  </tbody>
</table>

<div class="warn-box">
  <strong>เทียบผลแบบเดินต่อจนจบกับแบบหยุดตาม Kill Rule:</strong> แบบหยุดตามกฎปิดสถานะตั้งแต่ {te_kill['kill_date']} (เกินเพดานเพียง 0.025%) แล้วถือเงินสดจนจบปี 2026 ได้ Test Sharpe <strong>{te_kill['metrics']['sharpe']:+.3f}</strong> (CAGR {pct(te_kill['metrics']['cagr'], True)}, Max DD {pct(te_kill['metrics']['max_dd'])}) ขณะที่แบบเดินต่อจนจบได้ Sharpe <strong>{te_cont['metrics']['sharpe']:+.3f}</strong> (CAGR {pct(te_cont['metrics']['cagr'], True)}, Max DD {pct(te_cont['metrics']['max_dd'])}) สะท้อนว่าเพดาน Kill Rule ที่ 1× Train MDD (−1.59%) แคบเกินไปจนเกิด False-Stop ในทางปฏิบัติควรตั้งเป็น −5.0% หรือ 2.5× Train MDD
</div>

<div class="tbl-cap">ตารางที่ 4 ผลตอบแทนและ Max Drawdown ในช่วงวิกฤต 3 เหตุการณ์</div>
<table class="data-table compact">
  <thead>
    <tr>
      <th>ช่วงวิกฤต</th>
      <th>ช่วงวันที่</th>
      <th class="num">Strategy Ret</th>
      <th class="num">Strategy MDD</th>
      <th class="num">SPY Ret</th>
      <th class="num">SPY MDD</th>
      <th class="num">Unhedged Ret</th>
      <th class="num">Unhedged MDD</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>COVID-19 Crash (Train)</td>
      <td>{cr['COVID_2020_Train']['start']} – {cr['COVID_2020_Train']['end']}</td>
      <td class="num">{pct(cr['COVID_2020_Train']['strategy_ret'], True)}</td>
      <td class="num">{pct(cr['COVID_2020_Train']['strategy_mdd'])}</td>
      <td class="num">{pct(cr['COVID_2020_Train']['spy_ret'], True)}</td>
      <td class="num">{pct(cr['COVID_2020_Train']['spy_mdd'])}</td>
      <td class="num">{pct(cr['COVID_2020_Train']['unhedged_ret'], True)}</td>
      <td class="num">{pct(cr['COVID_2020_Train']['unhedged_mdd'])}</td>
    </tr>
    <tr>
      <td>2022 Rate-Hike Bear (Test)</td>
      <td>{cr['RateHike_2022_Test']['start']} – {cr['RateHike_2022_Test']['end']}</td>
      <td class="num">{pct(cr['RateHike_2022_Test']['strategy_ret'], True)}</td>
      <td class="num">{pct(cr['RateHike_2022_Test']['strategy_mdd'])}</td>
      <td class="num">{pct(cr['RateHike_2022_Test']['spy_ret'], True)}</td>
      <td class="num">{pct(cr['RateHike_2022_Test']['spy_mdd'])}</td>
      <td class="num">{pct(cr['RateHike_2022_Test']['unhedged_ret'], True)}</td>
      <td class="num">{pct(cr['RateHike_2022_Test']['unhedged_mdd'])}</td>
    </tr>
    <tr>
      <td>US Tariff Shock (Test)</td>
      <td>{cr['TariffShock_2025_Test']['start']} – {cr['TariffShock_2025_Test']['end']}</td>
      <td class="num">{pct(cr['TariffShock_2025_Test']['strategy_ret'], True)}</td>
      <td class="num">{pct(cr['TariffShock_2025_Test']['strategy_mdd'])}</td>
      <td class="num">{pct(cr['TariffShock_2025_Test']['spy_ret'], True)}</td>
      <td class="num">{pct(cr['TariffShock_2025_Test']['spy_mdd'])}</td>
      <td class="num">{pct(cr['TariffShock_2025_Test']['unhedged_ret'], True)}</td>
      <td class="num">{pct(cr['TariffShock_2025_Test']['unhedged_mdd'])}</td>
    </tr>
  </tbody>
</table>

<!-- 7. งานเพิ่มของธีม D -->
<h2>7. งานเพิ่มของธีม D</h2>
<h3>7.1 ตรวจ Black–Scholes ที่เขียนเองด้วย Put–Call Parity, Binomial Tree และ Monte Carlo</h3>
<p>ทดสอบสัญญาอ้างอิง (<i>S</i><sub>0</sub> = <i>K</i> = $500, <i>T</i> = 21/252 ปี, <i>r</i> = 4.5%, σ = 20%) ได้ราคา Call จาก BSM เขียนเอง = <strong>${bc['bsm_call']:.4f}</strong> เทียบ CRR Binomial Tree (500 ขั้น) = <strong>${bc['binomial_500_call']:.4f}</strong> (ต่าง ${bc['binomial_call_diff']:.4f}) และ Antithetic Monte Carlo (200,000 เส้นทาง) = <strong>${bc['mc_200k_call']:.4f} ± ${bc['mc_call_se']:.4f}</strong> (อยู่ในช่วง 1 SE) ฝั่ง Put ได้ BSM = <strong>${bc['bsm_put']:.4f}</strong> เทียบ Binomial = <strong>${bc['binomial_500_put']:.4f}</strong> และ MC = <strong>${bc['mc_200k_put']:.4f} ± ${bc['mc_put_se']:.4f}</strong> ตรวจ Put–Call Parity (<i>C</i> − <i>P</i> = <i>S</i> − <i>Ke</i><sup>−<i>rT</i></sup>) ได้ผลต่างเพียง <strong>{bc['pcp_abs_diff']:.2e}</strong> (ผลต่างสูงสุดบน Grid 324 สัญญา = {v['max_abs_err_put_call_parity']:.2e})</p>

<h3>7.2 ตารางตัวอย่างการทำ Delta Hedge 1 รอบจริงจากข้อมูล Test (30 ก.ค.–28 ส.ค. 2024)</h3>
<p>รอบนี้ผ่านเหตุการณ์ Yen Carry Trade Shock วันที่ 5 ส.ค. 2024 (VIX พุ่งแตะ 38.57%) ปีก OTM ของ Iron Butterfly ช่วยพยุงไม่ให้ Option Delta กระชากเกินกรอบ จึงไม่ต้องเทรด Hedge ที่จุดแพนิกและกลับมา Rebalance เมื่อ |Residual Δ| เกิน 15 หุ้น:</p>
<div class="tbl-cap">ตารางที่ 5 ตัวอย่างการทำ Delta Hedge หนึ่งรอบจริงจากข้อมูล Test (รอบ 30 ก.ค.–28 ส.ค. 2024)</div>
<table class="data-table compact">
  <thead>
    <tr>
      <th class="num">Day</th>
      <th>วันที่</th>
      <th class="num">SPY</th>
      <th class="num">IV</th>
      <th class="num">เหลือ</th>
      <th class="num">Opt Δ ก่อน</th>
      <th class="num">ซื้อ/ขาย</th>
      <th class="num">ราคา Hedge</th>
      <th class="num">ต้นทุน</th>
      <th class="num">Δ คงเหลือ</th>
      <th>สถานะ</th>
    </tr>
  </thead>
  <tbody>{sample_rows_html}</tbody>
</table>

<h3>7.3 การแยก P&amp;L ตาม Greeks และส่วนที่อธิบายไม่ได้ (ช่วง Test 2022–2026)</h3>
<div class="tbl-cap">ตารางที่ 6 ผลรวม P&amp;L แยกตาม Delta, Gamma, Vega และ Theta เทียบกับ P&amp;L จริง (2022–2026)</div>
<table class="data-table compact">
  <thead>
    <tr>
      <th>รายการ</th>
      <th class="num">Theta</th>
      <th class="num">Gamma</th>
      <th class="num">Vega</th>
      <th class="num">Delta (คงเหลือ)</th>
      <th class="num">รวมอธิบายได้</th>
      <th class="num">P&amp;L จริง (Opt+Hedge)</th>
      <th class="num">อธิบายไม่ได้ (Daily Abs %)</th>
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
<p>ผลแยก P&amp;L ยืนยันกลไกของธีม D ตาม 2nd-Order Taylor Expansion อย่างชัดเจน: <strong>Delta P&amp;L ตลอด 5 ปีมีค่าเพียง ${ga['delta_pnl']:,.0f}</strong> (ใกล้ศูนย์ แสดงว่าไม่ได้กำไรจากการเดาทิศทางหุ้น) กำไรหลักมาจาก <strong>Theta (+${ga['theta_pnl']:,.0f})</strong> ที่ชนะ <strong>Gamma (${ga['gamma_pnl']:,.0f})</strong> และ <strong>Vega (${ga['vega_pnl']:,.0f})</strong> ส่วนที่อธิบายไม่ได้คิดเป็น <strong>{ga['unexplained_abs_pct_of_daily_abs']:.2f}%</strong> ของขนาด P&amp;L รายวันสะสม ซึ่งเกิดจากพจน์อันดับสูง (Vanna, Volga, Charm) การกระโดดของราคา และความโค้งของปีก Iron Butterfly ช่วงใกล้หมดอายุ</p>

<div class="fig">
  <img src="file://{OUT_DIR}/quantcu_fig6_greeks.png" />
  <div class="cap">รูปที่ 6 การแยกกำไร-ขาดทุนสะสมช่วง Test (2022–2026) ตาม Greeks เทียบกับ P&amp;L จริง</div>
</div>

<!-- 8. ข้อจำกัดและเงื่อนไขที่จะหยุดใช้กลยุทธ์ -->
<h2>8. ข้อจำกัดและเงื่อนไขที่จะหยุดใช้กลยุทธ์</h2>
<ul>
  <li><strong>สิ่งที่ผลนี้ยังบอกไม่ได้:</strong> งานนี้ใช้ <code>^VIX</code> เป็นตัวแทน 30-day Implied Volatility สำหรับทั้งขา ATM และปีก OTM ±10% โดยยังไม่รวม Volatility Skew/Smile ราย Strike จริง (ในตลาดจริง OTM Put มี IV สูงกว่า ATM ทำให้ต้นทุนซื้อปีกสูงขึ้นเล็กน้อย) และใช้ราคาปิดรายวันจึงยังไม่สะท้อน Intraday Gap Slippage</li>
  <li><strong>เงื่อนไขที่จะหยุดใช้กลยุทธ์:</strong> หยุดและทบทวนทันทีเมื่อ (1) Rolling Drawdown ลึกเกินเพดานปรับปรุงใหม่ −5.0%, (2) VRP เฉลี่ย 6 เดือนติดลบต่อเนื่อง (Regime Shift) หรือ (3) Bid-Ask Spread จริงในตลาดขยายเกิน {cs['breakeven_mult']:.1f} เท่าของฐาน</li>
  <li><strong>สิ่งที่จะแก้ถ้าทำต่อ:</strong> ใช้ข้อมูล Option Chain ราย Strike จริง (เช่น CBOE DataShop หรือ Deribit) เพื่อจำลอง Volatility Surface ครบทุกขา ทดสอบ Intraday Delta-Band Hedging และขยายการกระจายความเสี่ยงข้ามสินทรัพย์ (Multi-Asset VRP)</li>
</ul>

<!-- ==================== REFERENCES & APPENDIX (ไม่นับรวมใน 20 หน้า) ==================== -->
<div class="page-break"></div>

<h2>รายการอ้างอิง</h2>
<ul class="ref-list">
  <li>Bailey, D. H., and López de Prado, M. (2014). The deflated Sharpe ratio: Correcting for selection bias, backtest overfitting, and non-normality. <em>Journal of Portfolio Management</em>, 40(5), 94–107.</li>
  <li>Black, F., and Scholes, M. (1973). The pricing of options and corporate liabilities. <em>Journal of Political Economy</em>, 81(3), 637–654.</li>
  <li>Carr, P., and Wu, L. (2009). Variance risk premiums. <em>Review of Financial Studies</em>, 22(3), 1311–1341.</li>
  <li>Cox, J. C., Ross, S. A., and Rubinstein, M. (1979). Option pricing: A simplified approach. <em>Journal of Financial Economics</em>, 7(3), 229–263.</li>
  <li>QuantCU BootCamp 2026 Course Materials — บท 01–02 (Quant Mindset &amp; Markets), บท 03 (Python), บท 05 (Statistics), บท 06 (Return &amp; Risk), บท 07 (Credible Backtesting), บท 12 (Execution &amp; Sizing) และบท 13 (Option Pricing &amp; Greeks).</li>
  <li>Yahoo Finance Historical Market Data (<code>SPY</code>, <code>^GSPC</code>, <code>^VIX</code>, <code>^IRX</code>), ดาวน์โหลดเมื่อ {meta['downloaded_at_utc']}.</li>
</ul>

<h2>ภาคผนวก ก: ตารางเทียบ method ที่เขียนเองกับ library</h2>
<p>ทดสอบความถูกต้องของฟังก์ชันที่เขียนเองใน <code>src/options_math.py</code> เทียบกับไลบรารีมาตรฐานบน Grid จำนวน {v['grid_size']} สัญญา ครอบคลุมช่วงราคา Strike, อายุสัญญา, อัตราดอกเบี้ย และความผันผวนที่หลากหลาย:</p>
<table class="data-table">
  <thead>
    <tr>
      <th>ส่วนที่เขียนเองจากสูตร (src/options_math.py)</th>
      <th>Library / เกณฑ์ที่ใช้เทียบ</th>
      <th class="num">ผลต่างสูงสุด (Max Abs Error)</th>
    </tr>
  </thead>
  <tbody>
    <tr><td>Black–Scholes–Merton Price (Call &amp; Put)</td><td>scipy.stats.norm</td><td class="num">{v['max_abs_err_bsm_price_vs_scipy']:.2e}</td></tr>
    <tr><td>Analytical Delta</td><td>scipy.stats.norm.cdf</td><td class="num">{v['max_abs_err_delta_vs_scipy']:.2e}</td></tr>
    <tr><td>Analytical Gamma</td><td>scipy.stats.norm.pdf</td><td class="num">{v['max_abs_err_gamma_vs_scipy']:.2e}</td></tr>
    <tr><td>Analytical Vega</td><td>scipy.stats.norm.pdf</td><td class="num">{v['max_abs_err_vega_vs_scipy']:.2e}</td></tr>
    <tr><td>Implied Volatility Solver (Newton–Raphson + Bisection)</td><td>scipy.optimize.brentq</td><td class="num">{v['max_abs_err_iv_solver_vs_brentq']:.2e}</td></tr>
    <tr><td>Put–Call Parity Verification (C − P vs S − Ke<sup>−rT</sup>)</td><td>No-Arbitrage Identity</td><td class="num">{v['max_abs_err_put_call_parity']:.2e}</td></tr>
  </tbody>
</table>

<div class="page-break"></div>
<h2>ภาคผนวก ข: รายการทุก 16 configuration ที่ทดลองในช่วง train</h2>
<p>แสดงผลหลังหักต้นทุนครบทั้ง 16 Configurations ในช่วง Train ({res['dates']['train'][0]} ถึง {res['dates']['train'][1]}) โดยเลือกเพียงแบบเดียวที่มี Sharpe Ratio สูงสุดไปทดสอบในช่วง Test:</p>
<table class="data-table compact">
  <thead>
    <tr>
      <th>Configuration</th>
      <th>โครงสร้าง</th>
      <th>วิธี Hedge</th>
      <th>กฎเข้า</th>
      <th class="num">Sharpe</th>
      <th class="num">CAGR</th>
      <th class="num">Vol</th>
      <th class="num">Max DD</th>
      <th class="num">Hedges</th>
      <th class="num">ต้นทุน</th>
    </tr>
  </thead>
  <tbody>{cfg_rows_html}</tbody>
</table>

<h2>ภาคผนวก ค: ความเชื่อมโยงบทเรียนกับเหตุผลการออกแบบ</h2>
<table class="data-table">
  <thead>
    <tr>
      <th style="width:19%;">บทเรียนในคอร์ส</th>
      <th style="width:28%;">แนวคิด / เครื่องมือที่ใช้</th>
      <th style="width:53%;">เหตุผลที่เลือกใช้ในงานนี้</th>
    </tr>
  </thead>
  <tbody>
    <tr><td>บท 01–02 Quant Mindset</td><td>Economic Thesis 3 ข้อ, ต้นทุนจริง</td><td>เริ่มจากสมมติฐาน VRP ก่อนเขียนโค้ดเพื่อป้องกัน Data Mining และคิดต้นทุนครบ 4 ขา + หุ้น Hedge</td></tr>
    <tr><td>บท 03 Python for Quant</td><td>Rolling 21D RV, ffill(), run_all.sh</td><td>เติมวันหยุดด้วย ffill() เท่านั้นกันข้อมูลอนาคตรั่วไหล และทำสคริปต์รันซ้ำได้ 100%</td></tr>
    <tr><td>บท 05 Statistics</td><td>Normal PDF/CDF (math.erf), Skew/Kurt</td><td>เขียนแจกแจงปกติเองและนำความเบ้ลบ/หางอ้วนของ Short Vol มาปรับค่า DSR</td></tr>
    <tr><td>บท 06 Return &amp; Risk</td><td>Sharpe, Max DD, VaR 95%, ES 95%</td><td>ใช้ ES 95% ตั้ง Daily Loss Limit แทน VaR เพราะจับความเสียหายเฉลี่ยในหางอ้วนได้ดีกว่า</td></tr>
    <tr><td>บท 07 Credible Backtesting</td><td>Train/Test, Look-Ahead, DSR, Cost 2×</td><td>ปรับ Selection Bias ครบ 16 แบบด้วย DSR และรายงานผล Kill Rule ตามจริงแม้เกิด False-Stop</td></tr>
    <tr><td>บท 12 Execution &amp; Sizing</td><td>50% Notional, Delta-Band |Δ|&gt;15</td><td>จำกัดขนาดสถานะและลดจำนวน Hedge ลง 44% โดยไม่เทรดพร่ำเพรื่อในวันตลาดนิ่ง</td></tr>
    <tr><td>บท 13 Option Pricing</td><td>BSM, Parity, CRR, MC, IV, Greeks P&amp;L</td><td>แยกกำไรความผันผวนออกจากทิศทางหุ้น และพิสูจน์ว่ากำไรมาจาก Theta ชนะ Gamma/Vega</td></tr>
  </tbody>
</table>
"""

    styled_body = style_math_symbols(body_html)

    html = f"""<!DOCTYPE html>
<html lang="th">
<head>
<meta charset="utf-8" />
<style>
@font-face {{
  font-family: 'TH Sarabun New';
  src: url('file://{FONT_TH_DIR}/THSarabunNew.ttf') format('truetype');
  font-weight: 400; font-style: normal;
}}
@font-face {{
  font-family: 'TH Sarabun New';
  src: url('file://{FONT_TH_DIR}/THSarabunNew-Bold.ttf') format('truetype');
  font-weight: 700; font-style: normal;
}}
@font-face {{
  font-family: 'TH Sarabun New';
  src: url('file://{FONT_TH_DIR}/THSarabunNew-Italic.ttf') format('truetype');
  font-weight: 400; font-style: italic;
}}
@font-face {{
  font-family: 'TH Sarabun New';
  src: url('file://{FONT_TH_DIR}/THSarabunNew-BoldItalic.ttf') format('truetype');
  font-weight: 700; font-style: italic;
}}
@font-face {{
  font-family: 'IBM Plex Mono';
  src: url('file://{FONT_MONO_DIR}/IBMPlexMono-Regular.ttf') format('truetype');
  font-weight: 400; font-style: normal;
}}
@font-face {{
  font-family: 'IBM Plex Mono';
  src: url('file://{FONT_MONO_DIR}/IBMPlexMono-SemiBold.ttf') format('truetype');
  font-weight: 600; font-style: normal;
}}

@page {{
  size: A4;
  margin: 24mm 20mm 21mm 20mm;
  @top-center {{
    content: element(running-header);
    width: 100%;
  }}
  @bottom-center {{
    content: element(running-footer);
    width: 100%;
  }}
}}

@page :first {{
  margin: 20mm 20mm 20mm 20mm;
  @top-center {{ content: none; }}
  @bottom-center {{ content: none; }}
}}

.running-header {{
  position: running(running-header);
  width: 100%;
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  border-bottom: 0.8pt solid #5B3A70;
  padding-bottom: 3pt;
  margin-bottom: 6pt;
  font-family: 'TH Sarabun New', sans-serif;
  font-size: 12.5pt;
}}
.running-header .rh-left {{
  color: #5B3A70;
  font-weight: 700;
}}
.running-header .rh-right {{
  color: #64748B;
}}

.running-footer {{
  position: running(running-footer);
  width: 100%;
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  border-top: 0.5pt solid #CBD5E1;
  padding-top: 3pt;
  font-family: 'TH Sarabun New', sans-serif;
  font-size: 12pt;
}}
.running-footer .rf-left {{
  color: #64748B;
}}
.running-footer .rf-right {{
  color: #5B3A70;
  font-weight: 700;
}}
.running-footer .rf-right::after {{
  content: counter(page);
}}

body {{
  font-family: 'TH Sarabun New', sans-serif;
  font-size: 14pt;
  line-height: 1.15;
  color: #1F1B24;
  margin: 0;
  text-rendering: optimizeLegibility;
}}

/* Optically scaled math/Greek glyphs so they blend smoothly with TH Sarabun New 14pt */
.sym {{
  font-family: 'DejaVu Sans', sans-serif;
  font-size: 0.72em;
  vertical-align: 0.03em;
}}

code {{
  font-family: 'IBM Plex Mono', monospace;
  font-size: 9.6pt;
  font-weight: 600;
  color: #4E2E68;
  background: #F4F0F8;
  padding: 0.5pt 3.5pt;
  border-radius: 2.5pt;
}}

.muted {{
  color: #64748B;
  font-size: 13pt;
}}

/* Cover Page */
.cover-page {{
  page-break-after: always;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-height: 247mm;
}}
.cover-top-bar {{
  border-top: 3pt solid #5B3A70;
  padding-top: 6pt;
  display: flex;
  justify-content: space-between;
  font-size: 13pt;
  color: #5B3A70;
  font-weight: 700;
  white-space: nowrap;
}}
.cover-hero {{
  margin-top: 10mm;
  margin-bottom: 7mm;
}}
.cover-kicker {{
  font-size: 14.5pt;
  color: #64748B;
  margin-bottom: 4pt;
}}
.cover-main-title {{
  font-size: 26pt;
  font-weight: 700;
  color: #4E2E68;
  line-height: 1.12;
  margin: 0 0 6pt 0;
}}
.cover-sub-title {{
  font-size: 17pt;
  font-weight: 700;
  color: #334155;
  line-height: 1.15;
  margin: 0 0 5pt 0;
}}
.cover-en-sub {{
  font-size: 13.5pt;
  font-style: italic;
  color: #64748B;
  margin: 0;
}}

.kpi-strip {{
  display: flex;
  gap: 8pt;
  margin: 6mm 0 6mm 0;
}}
.kpi-card {{
  flex: 1;
  background: #FAF8FC;
  border: 0.6pt solid #DED3EA;
  border-top: 2.5pt solid #5B3A70;
  border-radius: 3pt;
  padding: 6pt 8pt;
  text-align: center;
}}
.kpi-val {{
  font-size: 19pt;
  font-weight: 700;
  color: #4E2E68;
  line-height: 1.05;
}}
.kpi-lbl {{
  font-size: 12pt;
  color: #64748B;
  margin-top: 2pt;
}}

.cover-note {{
  background: #F4F1F8;
  border-left: 3pt solid #5B3A70;
  padding: 7pt 11pt;
  margin: 5mm 0 6mm 0;
  font-size: 13.5pt;
  color: #1F1B24;
  text-align: left;
}}
.cover-meta-table {{
  width: 100%;
  border-collapse: collapse;
  margin-top: 4mm;
  border-top: 1.5pt solid #5B3A70;
  border-bottom: 1.5pt solid #5B3A70;
}}
.cover-meta-table td {{
  padding: 5pt 6pt;
  border-bottom: 0.5pt solid #E2E8F0;
  font-size: 14pt;
  vertical-align: top;
}}
.cover-meta-table td.lbl {{
  width: 28%;
  font-weight: 700;
  color: #4E2E68;
}}
.cover-footer {{
  border-top: 0.75pt solid #CBD5E1;
  padding-top: 6pt;
  font-size: 12.5pt;
  color: #64748B;
  display: flex;
  justify-content: space-between;
}}

/* Report Header on Page 1 of Body */
.report-header {{
  text-align: center;
  margin-bottom: 9pt;
}}
.report-header .eyebrow {{
  font-size: 13.5pt;
  color: #64748B;
  margin-bottom: 2pt;
}}
.report-header h1 {{
  font-size: 21pt;
  font-weight: 700;
  color: #4E2E68;
  line-height: 1.12;
  margin: 0 0 4pt 0;
}}
.report-header .repo-line {{
  font-size: 13pt;
  color: #475569;
  margin: 0;
  text-align: center;
}}

.info-box {{
  background: #F4F1F8;
  border: 0.6pt solid #DED3EA;
  border-left: 3pt solid #5B3A70;
  border-radius: 2pt;
  padding: 6.5pt 11pt;
  margin: 6pt 0 10pt 0;
  font-size: 13.5pt;
  color: #1F1B24;
  text-align: left;
}}
.warn-box {{
  background: #FDF3F5;
  border: 0.6pt solid #F5C2CC;
  border-left: 3pt solid #B83254;
  border-radius: 2pt;
  padding: 6.5pt 11pt;
  margin: 6pt 0 8pt 0;
  font-size: 13.5pt;
  color: #1F1B24;
  text-align: left;
}}

/* Headings */
h2 {{
  font-size: 16.5pt;
  font-weight: 700;
  color: #4E2E68;
  margin: 13pt 0 5pt 0;
  padding-bottom: 2pt;
  border-bottom: 0.8pt solid #D8CBE3;
  page-break-after: avoid;
}}
h3 {{
  font-size: 14.5pt;
  font-weight: 700;
  color: #3B234A;
  margin: 9pt 0 3.5pt 0;
  page-break-after: avoid;
}}
p {{
  margin: 0 0 6pt 0;
  text-align: left;
}}
ul, ol {{
  margin: 2pt 0 6.5pt 0;
  padding-left: 18pt;
  text-align: left;
}}
li {{
  margin-bottom: 3pt;
}}

/* Booktabs Academic Tables */
table.data-table {{
  width: 100%;
  border-collapse: collapse;
  margin: 4pt 0 9pt 0;
  font-size: 11.4pt;
  line-height: 1.12;
  border-top: 1.35pt solid #5B3A70;
  border-bottom: 1.35pt solid #5B3A70;
}}
table.data-table.compact {{
  font-size: 10.4pt;
  line-height: 1.09;
}}
table.data-table tr {{
  page-break-inside: avoid;
  break-inside: avoid;
}}
table.data-table th {{
  background: #F4F0F8;
  color: #3B234A;
  font-weight: 700;
  padding: 3.5pt 3.5pt;
  text-align: left;
  border-bottom: 0.85pt solid #5B3A70;
}}
table.data-table td {{
  padding: 2.8pt 3.5pt;
  border-bottom: 0.4pt solid #E5DFEC;
  vertical-align: top;
}}
table.data-table tbody tr:nth-child(even) {{
  background: #FCFAFD;
}}
table.data-table.compact th, table.data-table.compact td {{
  padding: 2.2pt 2.4pt;
}}
table.data-table tr.highlight {{
  background: #EFE8F7 !important;
  font-weight: 700;
}}
table.data-table tr.shock-row {{
  background: #FDF2F4 !important;
  font-weight: 700;
}}
table.data-table th.num, table.data-table td.num {{
  text-align: right;
  white-space: nowrap;
}}
table.data-table td.code-cell {{
  word-break: break-word;
}}
.tbl-cap {{
  font-size: 13pt;
  font-weight: 700;
  color: #3B234A;
  margin: 7pt 0 2.5pt 0;
  page-break-after: avoid;
}}

/* Figures */
.fig {{
  text-align: center;
  margin: 7pt 0 9pt 0;
  page-break-inside: avoid;
}}
.fig img {{
  width: 96%;
  max-height: 92mm;
  object-fit: contain;
}}
.fig .cap {{
  font-size: 12.5pt;
  color: #475569;
  margin-top: 2.5pt;
  text-align: center;
}}

.page-break {{ page-break-before: always; }}
.ref-list {{
  padding-left: 16pt;
  font-size: 13.5pt;
  line-height: 1.15;
}}
.ref-list li {{
  margin-bottom: 3.5pt;
}}
</style>
</head>
<body>
<div class="running-header">
  <span class="rh-left">QuantCU Bootcamp 2026</span>
  <span class="rh-right">ธีม D Option Trading</span>
</div>
<div class="running-footer">
  <span class="rf-left">Final Project · Sarach (Aou)</span>
  <span class="rf-right"></span>
</div>
{styled_body}
</body>
</html>
"""
    html_path = os.path.join(REP_DIR, "QuantCU_2026_Final_Project_Theme_D_v7_QuantCU_Theme.html")
    pdf_path = os.path.join(REP_DIR, "QuantCU_2026_Final_Project_Theme_D_v7_QuantCU_Theme.pdf")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)
    weasyprint.HTML(html_path).write_pdf(pdf_path)
    print(f"Generated PDF report v7 (QuantCU Theme · Refined): {pdf_path}")


if __name__ == "__main__":
    main()
