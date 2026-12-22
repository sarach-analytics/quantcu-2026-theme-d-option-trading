# QuantCU BootCamp 2026 — Final Project (Theme D: Option Trading)

**ผู้จัดทำ:** Sarach (Aou) — ทำเดี่ยว (Individual)  
**หัวข้อ:** การเก็บเกี่ยว Volatility Risk Premium ด้วย Short Iron Butterfly แบบ Adaptive Delta-Band Hedge บนดัชนี S&P 500 (`SPY`, `^GSPC`, `^VIX`, `^IRX`, ปี 2015–2026)  
**รายงานฉบับสมบูรณ์ (Institutional Research PDF · 12 หน้า):** [`report/QuantCU_2026_Final_Project_Theme_D_Final.pdf`](report/QuantCU_2026_Final_Project_Theme_D_Final.pdf)  
**สไลด์พรีเซนต์ 10 นาที:** [`report/QuantCU_2026_Theme_D_Presentation_Research.pdf`](report/QuantCU_2026_Theme_D_Presentation_Research.pdf) · [`report/QuantCU_2026_Theme_D_Interactive_Deck.html`](report/QuantCU_2026_Theme_D_Interactive_Deck.html)

---

## สรุปผลลัพธ์หลัก (Out-of-Sample Test: 2022–2026)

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
