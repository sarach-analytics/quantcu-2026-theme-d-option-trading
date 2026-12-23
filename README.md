# QuantCU BootCamp 2026 — Final Project (Theme D: Option Trading)

**ผู้จัดทำ:** Sarach (Aou) — ทำเดี่ยว (Individual)  
**รายงานฉบับแก้ไข (Revised · Real Market Option Prices 2015–2025 · 10 หน้า):** [`report/QuantCU_2026_Final_Project_Theme_D_Revised_RealOptions.pdf`](report/QuantCU_2026_Final_Project_Theme_D_Revised_RealOptions.pdf)  
**รายงานฉบับเดิม (VIX-Proxy 2015–2026 · 12 หน้า):** [`report/QuantCU_2026_Final_Project_Theme_D_Final.pdf`](report/QuantCU_2026_Final_Project_Theme_D_Final.pdf)  
**สไลด์พรีเซนต์ 10 นาที:** [`report/QuantCU_2026_Theme_D_Presentation_Research.pdf`](report/QuantCU_2026_Theme_D_Presentation_Research.pdf) · [`report/QuantCU_2026_Theme_D_Interactive_Deck.html`](report/QuantCU_2026_Theme_D_Interactive_Deck.html)

---

## Revision Update: การทดสอบบนราคาออปชันจริงของ SPY (2015–2025)

เพิ่มเติมตาม Feedback รอบแรกโดยใช้ชุดข้อมูล **Historical SPY End-of-Day Option Chains (4:00 PM ET, 2015-01-02 ถึง 2025-12-12, 2,754 วันทำการ)** ต้นทาง `options-dataset-hist` (Philipp D. Dubach / [`lambdaclass/options_portfolio_backtester` Release `data-v1`](https://github.com/lambdaclass/options_portfolio_backtester/releases/tag/data-v1)):

| กลยุทธ์ (OOS 2022–2025 ช่วงเดียวกัน) | Test Sharpe | CAGR | Ann. Vol | Max DD | ต้นทุนรวม |
|---|---:|---:|---:|---:|---:|
| **`I06_STR_5D_VRP` (ผู้ชนะใหม่ — ราคาตลาดจริง)** | **+0.384** | **+4.87%** | **1.98%** | **-1.58%** | **$855** |
| `I16_IBF_band15_VRP` (เดิม — รันบนราคาตลาดจริง) | -0.140 | +3.88% | 1.48% | -2.49% | $1,215 |
| `I16_IBF_band15_VRP` (VIX-Proxy เดิม ช่วงเดียวกัน) | +1.203 | +6.40% | 1.84% | -1.91% | $1,870 |
| Baseline 1: SPY Buy-and-Hold | +0.443 | +10.95% | 18.09% | -24.50% | $0 |
| Baseline 2: Unhedged Short ATM Straddle (ราคาตลาดจริง) | -0.386 | +1.67% | 5.71% | -6.13% | — |

- **IV จาก Solver เทียบ VIX และ RV:** 30-Day ATM IV จริงเฉลี่ย **15.44%** (Corr กับ VIX = 0.9855) ต่ำกว่า VIX (18.34%) อยู่ 2.90 vol pts ทำให้ VRP จริงเฉลี่ยลดจาก +3.39% เหลือ **+0.49%** และ Put Wing −10% จริงมี IV สูงถึง ~1.74× ของ ATM (ไม่ใช่ 1.15×)
- **ต้นทุน 2 ฝั่งจริง (OOS 1×):** Option Bid-Ask Spread จริง `$180` + Commission `$43` + Stock Delta-Hedge `$632` = `$855` (Breakeven vs SR=0 = **4.79×**, `0 / 1,412` fallback quote days)
- **Greeks P&L Attribution (OOS):** Theta `+$36,940`, Gamma `-$27,602`, Vega `-$8,251`, Delta `+$2,047`, Actual `+$4,055` (Unexplained Daily Abs **22.36%**)

### ไฟล์ที่เพิ่มในรอบแก้ไข
- `src/prepare_real_options_data.py` — คัดกรองสัญญาจริง SPY (2015–2025), คำนวณ 30D ATM IV รายวันด้วย `implied_vol_scratch()` และสร้างตัวอย่าง Newton–Raphson Trace 4 ขาจริง (`outputs/iv_solver_real_contract_demo.json`)
- `src/run_real_options_backtest.py` — รัน 16 Iterations บนสัญญาจริงพร้อมต้นทุน Bid-Ask สองฝั่งจริง, ตัวอย่าง Hedge 1 รอบจริง, Greeks P&L Attribution และเทียบ VIX-Proxy เดิม (`outputs/results_summary_real_options.json`)
- `src/generate_charts_real_options.py` — สร้างกราฟฉบับแก้ไข 6 รูป (`outputs/real_fig1..6.png`)
- `src/build_report_revised.py` — สร้างรายงาน PDF ฉบับแก้ไข (`report/QuantCU_2026_Final_Project_Theme_D_Revised_RealOptions.pdf`)
- `run_all_revised.sh` — สคริปต์ดาวน์โหลดข้อมูลต้นฉบับและรันซ้ำครบทุกขั้น

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
bash run_all_revised.sh
```

---

## สรุปผลลัพธ์ฉบับเดิม (VIX-Proxy · Out-of-Sample Test: 2022–2026)

| กลยุทธ์ / Baseline | Test Sharpe | CAGR | Ann. Vol | Max DD |
|---|---:|---:|---:|---:|
| **`I16_IBF_band15_VRP` (แบบที่เลือกจาก Train · เดินต่อจนจบ)** | **+1.279** | **+6.71%** | **2.00%** | **-1.91%** |
| `I16_IBF_band15_VRP` (หยุดตาม Kill Rule วันที่ 2022-09-19) | -0.498 | +3.74% | 0.60% | -1.61% |
| Baseline 1: SPY Buy-and-Hold | +0.373 | +9.39% | 17.58% | -24.50% |
| Baseline 2: Unhedged Short ATM Straddle | +0.610 | +7.36% | 5.38% | -4.36% |

- **Cost Stress Test:** ที่ต้นทุน **2×** ยังได้ Test Sharpe **+1.044** และมีต้นทุนจุดคุ้มทุน (Breakeven Cost) อยู่ที่ **3.88×** ของต้นทุนฐาน
- **Deflated Sharpe Ratio (N = 16 Configurations):** Train DSR = 99.98%, Test DSR = 81.80%
- **Self-Implemented Methods vs SciPy (Grid 324 สัญญา):** BSM Price (`1.14e-13`), Delta (`1.11e-16`), Gamma (`1.39e-17`), Vega (`1.42e-14`), IV Solver (`1.34e-08`), Put–Call Parity (`9.95e-14`)

---

## โครงสร้างโปรเจกต์

- `src/download_data.py` — ดาวน์โหลดข้อมูลราคารายวันจาก Yahoo Finance (`SPY`, `^GSPC`, `^VIX`, `^IRX`) พร้อมบันทึก metadata
- `src/options_math.py` — เขียนจากสูตรเอง 2 Method หลักโดยไม่เรียก `scipy`: (1) Black–Scholes–Merton Pricing & Analytical Greeks และ (2) Implied Volatility Solver (Newton–Raphson + Bisection Fallback) พร้อมชุดตรวจ Put–Call Parity, CRR Binomial Tree (500 ขั้น) และ Antithetic Monte Carlo (200,000 เส้นทาง)
- `src/backtest_engine.py` — ฟังก์ชันหลักสำหรับการวัดผลตอบแทน/ความเสี่ยง, DSR และพารามิเตอร์ต้นทุน
- `src/run_iterations_v2.py` — รันครบ 16 Configurations ในช่วง Train (2 โครงสร้าง × 4 วิธี Delta Hedge × 2 กฎเข้า) เลือกผู้ชนะอันดับ 1 ไปรันครั้งเดียวในช่วง Test พร้อมทดสอบ Look-Ahead, DSR, ต้นทุน 2×/จุดคุ้มทุน, Risk Limit/Kill Rule, 3 ช่วงวิกฤต และแยก P&L ตาม Greeks
- `src/generate_charts_research.py` — สร้างกราฟชุดวิจัย 6 รูปลง `outputs/res_fig1..6.png`
- `src/build_report_final.py` — สร้างรายงาน PDF แนว Institutional Quant Research (`IBM Plex Sans Thai` + `IBM Plex Mono`) ลง `report/QuantCU_2026_Final_Project_Theme_D_Final.pdf`
- `src/build_interactive_deck.py` — สร้าง Interactive Web Presentation Dashboard ลง `report/QuantCU_2026_Theme_D_Interactive_Deck.html`

---

## วิธีรันซ้ำครบทุกขั้น (ตั้งแต่ดาวน์โหลดข้อมูลจนได้รายงาน PDF)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
bash run_all.sh
```
