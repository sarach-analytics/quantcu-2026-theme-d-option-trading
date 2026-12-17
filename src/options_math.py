"""
options_math.py
เขียน Method หลัก 2 ตัวเองจากสูตรคณิตศาสตร์โดยไม่เรียกฟังก์ชันสำเร็จรูป (scipy.stats.norm / scipy.optimize):
  1) Black-Scholes-Merton Pricing & Analytical Greeks (ใช้ math.erf สร้าง Normal CDF/PDF เอง)
  2) Implied Volatility Solver (Newton-Raphson + Bisection fallback เขียนเองทั้งหมด)
พร้อมฟังก์ชันตรวจสอบความถูกต้อง:
  - Put-Call Parity Check
  - เทียบกับ Cox-Ross-Rubinstein (CRR) Binomial Tree และ Antithetic Monte Carlo
  - เทียบผลต่างสูงสุด (Max Absolute Error) กับ SciPy (scipy.stats.norm & scipy.optimize.brentq)
"""
import math
from typing import Dict, Tuple

import numpy as np


# ==============================================================================
# METHOD 1 (FROM SCRATCH): Normal PDF/CDF, Black-Scholes-Merton Price & Greeks
# ==============================================================================

SQRT_2 = math.sqrt(2.0)
SQRT_2PI = math.sqrt(2.0 * math.pi)


def norm_pdf_scratch(x: float) -> float:
    """ฟังก์ชันความหนาแน่น Normal มาตรฐาน φ(x) = (1/√2π) exp(-x²/2) เขียนเอง"""
    return math.exp(-0.5 * x * x) / SQRT_2PI


def norm_cdf_scratch(x: float) -> float:
    """ฟังก์ชันการแจกแจงสะสม Normal มาตรฐาน Φ(x) = 0.5 * (1 + erf(x/√2)) เขียนเอง"""
    return 0.5 * (1.0 + math.erf(x / SQRT_2))


def bsm_price_scratch(S: float, K: float, T: float, r: float, sigma: float, option_type: str = "call") -> float:
    """คำนวณราคา European Option ด้วยสูตร Black-Scholes-Merton (เขียนเองจากสูตร)"""
    if T <= 0.0:
        return max(S - K, 0.0) if option_type == "call" else max(K - S, 0.0)
    if sigma <= 0.0:
        disc_K = K * math.exp(-r * T)
        return max(S - disc_K, 0.0) if option_type == "call" else max(disc_K - S, 0.0)

    sqrt_T = math.sqrt(T)
    d1 = (math.log(S / K) + (r + 0.5 * sigma * sigma) * T) / (sigma * sqrt_T)
    d2 = d1 - sigma * sqrt_T
    disc_K = K * math.exp(-r * T)

    if option_type == "call":
        return S * norm_cdf_scratch(d1) - disc_K * norm_cdf_scratch(d2)
    elif option_type == "put":
        return disc_K * norm_cdf_scratch(-d2) - S * norm_cdf_scratch(-d1)
    else:
        raise ValueError(f"Unsupported option_type: {option_type}")


def bsm_greeks_scratch(S: float, K: float, T: float, r: float, sigma: float, option_type: str = "call") -> Dict[str, float]:
    """
    คำนวณ Analytical Greeks จากสูตร Black-Scholes-Merton (เขียนเอง):
      - delta: dV/dS
      - gamma: d²V/dS²
      - vega:  dV/d(sigma) (ต่อการเปลี่ยน sigma 1.00 = 100%; ถ้าคิดต่อ 1% ให้หาร 100)
      - theta_annual: dV/dT (ต่อปีปฏิทิน, คิดเป็นติดลบสำหรับ Long option)
      - theta_day: theta_annual / 252.0 (ต่อ 1 วันทำการ)
    """
    if T <= 1e-10:
        if option_type == "call":
            delta = 1.0 if S > K else (0.5 if S == K else 0.0)
        else:
            delta = -1.0 if S < K else (-0.5 if S == K else 0.0)
        return {"delta": delta, "gamma": 0.0, "vega": 0.0, "theta_annual": 0.0, "theta_day": 0.0}

    sqrt_T = math.sqrt(T)
    d1 = (math.log(S / K) + (r + 0.5 * sigma * sigma) * T) / (sigma * sqrt_T)
    d2 = d1 - sigma * sqrt_T
    pdf_d1 = norm_pdf_scratch(d1)
    disc_K = K * math.exp(-r * T)

    gamma = pdf_d1 / (S * sigma * sqrt_T)
    vega = S * pdf_d1 * sqrt_T  # per +1.00 change in sigma

    if option_type == "call":
        delta = norm_cdf_scratch(d1)
        theta_annual = -(S * pdf_d1 * sigma) / (2.0 * sqrt_T) - r * disc_K * norm_cdf_scratch(d2)
    elif option_type == "put":
        delta = norm_cdf_scratch(d1) - 1.0
        theta_annual = -(S * pdf_d1 * sigma) / (2.0 * sqrt_T) + r * disc_K * norm_cdf_scratch(-d2)
    else:
        raise ValueError(f"Unsupported option_type: {option_type}")

    return {
        "delta": delta,
        "gamma": gamma,
        "vega": vega,
        "theta_annual": theta_annual,
        "theta_day": theta_annual / 252.0,
    }


# ==============================================================================
# METHOD 2 (FROM SCRATCH): Implied Volatility Solver (Newton-Raphson + Bisection)
# ==============================================================================

def implied_vol_scratch(
    market_price: float,
    S: float,
    K: float,
    T: float,
    r: float,
    option_type: str = "call",
    tol: float = 1e-12,
    max_iter: int = 120,
) -> float:
    """
    แก้หา Implied Volatility ด้วยวิธี Newton-Raphson (ใช้ Vega เป็นอนุพันธ์)
    และสลับไปใช้ Bisection อัตโนมัติหากก้าวกระโดดออกนอกช่วง [1e-6, 5.0]
    เขียนเองทั้งหมดโดยไม่เรียก scipy.optimize
    """
    low, high = 1e-6, 5.0
    sigma = 0.25  # ค่าเริ่มต้น

    for _ in range(max_iter):
        price = bsm_price_scratch(S, K, T, r, sigma, option_type)
        diff = price - market_price
        if abs(diff) < tol:
            return sigma

        # อัปเดตกรอบ Bisection ควบคู่กันเพื่อรับประกันการลู่เข้า
        if diff > 0:
            high = min(high, sigma)
        else:
            low = max(low, sigma)

        vega = bsm_greeks_scratch(S, K, T, r, sigma, option_type)["vega"]
        if vega > 1e-10:
            next_sigma = sigma - diff / vega
            if low < next_sigma < high:
                sigma = next_sigma
                continue
        # Fallback เป็น Bisection เมื่อ Vega เล็กเกินไปหรือก้าวออกนอกช่วง
        sigma = 0.5 * (low + high)
        if (high - low) < tol:
            return sigma

    return sigma


# ==============================================================================
# NUMERICAL VERIFICATION: Binomial Tree (CRR) & Antithetic Monte Carlo
# ==============================================================================

def crr_binomial_price(S: float, K: float, T: float, r: float, sigma: float, steps: int = 500, option_type: str = "call") -> float:
    """คำนวณราคา European Option ด้วย Cox-Ross-Rubinstein Binomial Tree (N steps)"""
    dt = T / steps
    u = math.exp(sigma * math.sqrt(dt))
    d = 1.0 / u
    disc = math.exp(-r * dt)
    p = (math.exp(r * dt) - d) / (u - d)

    j = np.arange(steps + 1)
    ST = S * (u ** j) * (d ** (steps - j))
    if option_type == "call":
        vals = np.maximum(ST - K, 0.0)
    else:
        vals = np.maximum(K - ST, 0.0)

    for _ in range(steps):
        vals = disc * (p * vals[1:] + (1.0 - p) * vals[:-1])
    return float(vals[0])


def monte_carlo_price(
    S: float, K: float, T: float, r: float, sigma: float, n_paths: int = 200_000, option_type: str = "call", seed: int = 42
) -> Tuple[float, float]:
    """คำนวณราคา European Option ด้วย Antithetic Monte Carlo พร้อม Standard Error"""
    rng = np.random.default_rng(seed)
    half = n_paths // 2
    z = rng.standard_normal(half)
    z_all = np.concatenate([z, -z])
    ST = S * np.exp((r - 0.5 * sigma * sigma) * T + sigma * math.sqrt(T) * z_all)
    payoffs = np.maximum(ST - K, 0.0) if option_type == "call" else np.maximum(K - ST, 0.0)
    disc_payoffs = math.exp(-r * T) * payoffs
    return float(np.mean(disc_payoffs)), float(np.std(disc_payoffs, ddof=1) / math.sqrt(n_paths))


def verify_against_libraries() -> Dict[str, object]:
    """ตรวจสอบ Method ที่เขียนเองเทียบกับ SciPy, Put-Call Parity, Binomial Tree และ Monte Carlo"""
    from scipy.optimize import brentq
    from scipy.stats import norm as sp_norm

    def bsm_scipy(S, K, T, r, sigma, opt="call"):
        d1 = (math.log(S / K) + (r + 0.5 * sigma * sigma) * T) / (sigma * math.sqrt(T))
        d2 = d1 - sigma * math.sqrt(T)
        if opt == "call":
            return S * sp_norm.cdf(d1) - K * math.exp(-r * T) * sp_norm.cdf(d2)
        return K * math.exp(-r * T) * sp_norm.cdf(-d2) - S * sp_norm.cdf(-d1)

    max_err_price = 0.0
    max_err_delta = 0.0
    max_err_gamma = 0.0
    max_err_vega = 0.0
    max_err_iv = 0.0
    max_err_pcp = 0.0

    # ทดสอบบน Grid ครอบคลุมหลายระดับราคา (ITM/ATM/OTM), อายุสัญญา และ Volatility
    test_grid = [
        (S, K, T, r, sig)
        for S in [200.0, 400.0, 550.0]
        for K in [S * 0.9, S, S * 1.1]
        for T in [7 / 252, 21 / 252, 63 / 252]
        for r in [0.005, 0.045]
        for sig in [0.12, 0.25, 0.55]
    ]

    for S, K, T, r, sig in test_grid:
        c_sc = bsm_price_scratch(S, K, T, r, sig, "call")
        p_sc = bsm_price_scratch(S, K, T, r, sig, "put")
        # 1) Put-Call Parity: C - P = S - K * exp(-rT)
        pcp_err = abs((c_sc - p_sc) - (S - K * math.exp(-r * T)))
        max_err_pcp = max(max_err_pcp, pcp_err)

        for opt, pr_sc in [("call", c_sc), ("put", p_sc)]:
            pr_lib = bsm_scipy(S, K, T, r, sig, opt)
            max_err_price = max(max_err_price, abs(pr_sc - pr_lib))

            g_sc = bsm_greeks_scratch(S, K, T, r, sig, opt)
            d1 = (math.log(S / K) + (r + 0.5 * sig * sig) * T) / (sig * math.sqrt(T))
            delta_lib = sp_norm.cdf(d1) if opt == "call" else sp_norm.cdf(d1) - 1.0
            gamma_lib = sp_norm.pdf(d1) / (S * sig * math.sqrt(T))
            vega_lib = S * sp_norm.pdf(d1) * math.sqrt(T)

            max_err_delta = max(max_err_delta, abs(g_sc["delta"] - delta_lib))
            max_err_gamma = max(max_err_gamma, abs(g_sc["gamma"] - gamma_lib))
            max_err_vega = max(max_err_vega, abs(g_sc["vega"] - vega_lib))

            # เทียบ IV solver ที่เขียนเองกับ scipy.optimize.brentq
            iv_sc = implied_vol_scratch(pr_sc, S, K, T, r, opt)
            iv_lib = brentq(lambda s: bsm_scipy(S, K, T, r, s, opt) - pr_sc, 1e-6, 5.0, xtol=1e-12)
            max_err_iv = max(max_err_iv, abs(iv_sc - iv_lib))

    # งานเพิ่มของธีม D: เทียบกับ Binomial Tree (500 steps) และ Monte Carlo (200,000 paths) บนสัญญาจริง
    S0, K0, T0, r0, sig0 = 500.0, 500.0, 21 / 252, 0.045, 0.20
    bsm_c = bsm_price_scratch(S0, K0, T0, r0, sig0, "call")
    bsm_p = bsm_price_scratch(S0, K0, T0, r0, sig0, "put")
    bin_c = crr_binomial_price(S0, K0, T0, r0, sig0, steps=500, option_type="call")
    bin_p = crr_binomial_price(S0, K0, T0, r0, sig0, steps=500, option_type="put")
    mc_c, mc_c_se = monte_carlo_price(S0, K0, T0, r0, sig0, n_paths=200_000, option_type="call")
    mc_p, mc_p_se = monte_carlo_price(S0, K0, T0, r0, sig0, n_paths=200_000, option_type="put")

    return {
        "grid_size": len(test_grid) * 2,
        "max_abs_err_bsm_price_vs_scipy": max_err_price,
        "max_abs_err_delta_vs_scipy": max_err_delta,
        "max_abs_err_gamma_vs_scipy": max_err_gamma,
        "max_abs_err_vega_vs_scipy": max_err_vega,
        "max_abs_err_iv_solver_vs_brentq": max_err_iv,
        "max_abs_err_put_call_parity": max_err_pcp,
        "benchmark_contract": {
            "params": {"S": S0, "K": K0, "T": T0, "r": r0, "sigma": sig0},
            "bsm_call": bsm_c,
            "binomial_500_call": bin_c,
            "binomial_call_diff": abs(bsm_c - bin_c),
            "mc_200k_call": mc_c,
            "mc_call_se": mc_c_se,
            "mc_call_diff": abs(bsm_c - mc_c),
            "bsm_put": bsm_p,
            "binomial_500_put": bin_p,
            "binomial_put_diff": abs(bsm_p - bin_p),
            "mc_200k_put": mc_p,
            "mc_put_se": mc_p_se,
            "mc_put_diff": abs(bsm_p - mc_p),
            "pcp_lhs_C_minus_P": bsm_c - bsm_p,
            "pcp_rhs_S_minus_KexpRT": S0 - K0 * math.exp(-r0 * T0),
            "pcp_abs_diff": abs((bsm_c - bsm_p) - (S0 - K0 * math.exp(-r0 * T0))),
        },
    }
