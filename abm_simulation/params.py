from dataclasses import dataclass


@dataclass
class Params:
    # Quy mô (đơn vị tiền: triệu VNĐ; 1 bước = 1 tháng = 30 ngày)
    n_agents: int = 500
    n_lenders: int = 100
    n_strategic: int = 40          # còn lại là người vay trung thực
    months: int = 60
    seed: int = 42
    household_budget_groups: tuple[tuple[float, float], ...] = ()
    paired_inputs: bool = False
    # Cú sốc thu nhập
    shock_start: int = 30
    shock_end: int = 35
    shock_income_cut: float = 0.50
    shock_exposed_share: float = 0.70
    # Phân phối giả định (KHÔNG phải số liệu thực tế)
    income_mu: float = 2.2         # ln(triệu/tháng) -> trung vị ~9
    income_sigma: float = 0.40
    living_lo: float = 0.30
    living_hi: float = 0.55
    discretionary_spend: float = 0.35  # % thặng dư chi tiêu ngay, không tích lũy
    buffer_cap_months: float = 1.5     # số dư vượt mức này được chi tiêu hết
    savings_lo: float = 0.5        # số dư ban đầu = thu nhập * U(lo, hi)
    savings_hi: float = 2.0
    max_apr_lo: float = 0.15       # mức lãi tối đa người vay chấp nhận
    max_apr_hi: float = 0.60
    lender_wallet_mu: float = 2.3  # trung vị ~10 triệu
    lender_wallet_sigma: float = 0.5
    lender_deposit_share: float = 0.70
    # Nhu cầu vay
    p_borrow: float = 0.08
    loan_mult_lo: float = 1.0
    loan_mult_hi: float = 2.5
    term: int = 6
    dti_max: float = 0.60          # trả kỳ đầu <= 60% thặng dư thu nhập
    # Lãi suất kinked (APR)
    flat_apr_v1: float = 0.18
    r_base: float = 0.04
    slope1: float = 0.08
    slope2: float = 0.60
    u_opt: float = 0.80
    gamma: float = 0.0005          # giảm lãi theo mỗi điểm uy tín
    apr_floor: float = 0.01
    fixed_apr_v2_v3: float | None = None
    # Ký quỹ / bảo lãnh
    cr_max: float = 0.50
    stake_cap: float = 0.30
    guarantor_fee_share: float = 0.10   # % tiền lãi trả cho người bảo lãnh
    reserve_factor: float = 0.10
    # Vỡ nợ
    default_after_missed: int = 2
    strategic_min_paid: int = 2
    rep_cost_months: float = 0.5   # giá trị uy tín = x * thu nhập tháng
    strategic_stake_weight: float = 1.0
    v1_reentry_months: int = 6
    # Hành vi người cho vay
    withdraw_prob: float = 0.05
    withdraw_frac: float = 0.10
    deposit_prob: float = 0.05
