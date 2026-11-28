"""ABM cho vay P2P. Đơn vị: triệu VNĐ. 1 bước = 1 tháng.

V1: lãi cố định, không ký quỹ.
V2: lãi kinked theo utilization, giảm theo điểm uy tín, có ký quỹ CR = CRmax*(1-S/100).
V3: như V2 + người bảo lãnh (lender) khóa stake <= 30% gốc, stake thay một phần ký quỹ.
"""
from __future__ import annotations

from dataclasses import replace
from random import Random

from .compat import Agent, Model
from .params import Params

IDLE, BORROWING, DEFAULTED = "IDLE", "BORROWING", "DEFAULTED"
EPS = 1e-9


class LendingAgent(Agent):
    def __init__(self, model, kind: str):
        super().__init__(model)
        self.kind = kind  # lender | honest_borrower | strategic_borrower
        self.base_income = self.income = self.living_cost = self.balance = 0.0
        self.max_apr = 1.0
        self.shock_exposed = False
        self.credit_score = 25.0
        self.status = IDLE
        self.banned_until = 0
        self.shares = 0.0
        self.guarantor_stake = 0.0  # lender: tiền đang khóa để bảo lãnh
        self.clear_loan()

    def clear_loan(self):
        self.principal = self.outstanding = self.rate = 0.0
        self.collateral = self.stake = 0.0
        self.term = self.age = self.paid_inst = self.missed = 0
        self.guarantor = None

    # ---- pha 1: thu nhập / chi phí sống
    def earn(self):
        if self.kind == "lender":
            return
        m = self.model
        cut = m.p.shock_income_cut if (m.in_shock and self.shock_exposed) else 0.0
        self.income = self.base_income * (1 - cut)
        self.balance += self.income
        m.ledger_income += self.income
        paid = min(self.balance, self.living_cost)
        self.balance -= paid
        m.ledger_living += paid
        extra = min(self.balance, max(self.income - self.living_cost, 0.0) * m.p.discretionary_spend)
        self.balance -= extra
        m.ledger_living += extra
        over = max(self.balance - m.p.buffer_cap_months * self.base_income, 0.0)
        self.balance -= over
        m.ledger_living += over

    # ---- pha 2: trả nợ / vỡ nợ
    def service_loan(self):
        if self.status != BORROWING:
            return
        m, p = self.model, self.model.p
        self.age += 1
        if (self.kind == "strategic_borrower" and self.paid_inst >= p.strategic_min_paid
                and self.outstanding > self.collateral + p.strategic_stake_weight * self.stake
                + p.rep_cost_months * self.base_income):
            m.default_loan(self)
            return
        interest = self.outstanding * self.rate / 12
        inst_due = min(self.term, self.age)
        if inst_due >= self.term:
            principal_due = self.outstanding
        else:
            principal_due = min(self.outstanding,
                                self.principal / self.term * (inst_due - self.paid_inst))
        due = principal_due + interest
        if self.balance + EPS >= due:
            self.balance -= due
            self.paid_inst = inst_due
            self.missed = 0
            m.receive_repayment(self, principal_due, interest)
            if self.outstanding <= EPS:
                m.close_loan(self)
        else:
            self.missed += 1
            if self.missed >= p.default_after_missed:
                m.default_loan(self)

    # ---- pha 3: lender rút/gửi
    def lender_actions(self):
        if self.kind != "lender":
            return
        m, p = self.model, self.model.p
        r = m.action_random(self.unique_id, 0)
        withdraw_draw = r.random() if self.shares > EPS or p.paired_inputs else 1.0
        deposit_draw = r.random() if p.paired_inputs else None
        if self.shares > EPS and withdraw_draw < p.withdraw_prob:
            nav = m.nav_per_share()
            req = self.shares * p.withdraw_frac * nav
            pay = min(req, m.cash)
            burn = pay / nav
            self.shares -= burn
            m.total_shares -= burn
            m.cash -= pay
            self.balance += pay
            m.withdraw_unmet += req - pay
        elif self.balance > 0.1 and (r.random() if deposit_draw is None else deposit_draw) < p.deposit_prob:
            amt = self.balance * 0.5
            new_shares = amt / m.nav_per_share()
            self.balance -= amt
            self.shares += new_shares
            m.total_shares += new_shares
            m.cash += amt

    # ---- pha 4: xin vay
    def seek_loan(self):
        if self.kind == "lender":
            return
        m, p = self.model, self.model.p
        if self.status == BORROWING:
            m.borrowing_months += 1
            return
        if self.status == DEFAULTED and not (m.version == 1 and m.month >= self.banned_until):
            m.excluded_months += 1
            return
        r = m.action_random(self.unique_id, 1)
        if r.random() > p.p_borrow:
            return
        m.applications += 1
        amount = self.base_income * r.uniform(p.loan_mult_lo, p.loan_mult_hi)
        apr = m.quote_apr(self.credit_score)
        honest = self.kind == "honest_borrower"
        if honest:
            if apr > self.max_apr:
                m.denied_rate += 1
                return
            if amount / p.term + amount * apr / 12 > p.dti_max * max(self.income - self.living_cost, 0):
                m.denied_affordability += 1
                return
        coll, stake, guarantor = 0.0, 0.0, None
        if m.version >= 2:
            base_coll = amount * p.cr_max * (1 - self.credit_score / 100)
            if m.version == 3 and p.stake_cap > 0:
                want = p.stake_cap * amount
                candidates = m.action_random(self.unique_id, 2) if p.paired_inputs else r
                for g in candidates.sample(m.lenders, min(5, len(m.lenders))):
                    if g.balance >= want:
                        guarantor, stake = g, want
                        break
            coll = max(base_coll - stake, 0.0)
            if self.balance < coll:
                m.denied_collateral += 1
                return
        if m.cash + EPS < amount:
            m.denied_liquidity += 1
            return
        m.originate(self, amount, apr, coll, stake, guarantor)


class LendingModel(Model):
    def __init__(self, version: int = 2, params: Params | None = None, seed: int | None = None):
        p = params or Params()
        if seed is not None:
            p = replace(p, seed=seed)
        super().__init__(seed=p.seed)
        self.p, self.version = p, version
        self.month = 0
        self.in_shock = False
        # kho
        self.cash = self.outstanding = self.reserve = 0.0
        self.total_shares = 0.0
        self.disbursed_cum = self.defaulted_principal_cum = self.bad_debt = 0.0
        self.defaults_cum = self.loans_cum = self.defaults_strategic = 0
        self.guarantor_loss = self.guarantor_fees = 0.0
        self.funded_borrowers: set[int] = set()
        self.applications = self.borrowing_months = self.excluded_months = 0
        self.guaranteed_loans = self.collateral_pass_with_stake = 0
        self.withdraw_unmet = 0.0
        self.denied_rate = self.denied_affordability = 0
        self.denied_collateral = self.denied_liquidity = 0
        self.ledger_income = self.ledger_living = 0.0
        self.history: list[dict] = []
        self.lenders: list[LendingAgent] = []
        self.borrowers: list[LendingAgent] = []
        r = self.random
        budgets = []
        if p.household_budget_groups:
            count = p.n_agents - p.n_lenders
            budgets = [p.household_budget_groups[i % len(p.household_budget_groups)] for i in range(count)]
            Random(p.seed).shuffle(budgets)
        for i in range(p.n_agents):  # thứ tự rút số ngẫu nhiên giống hệt nhau ở mọi phiên bản
            if i < p.n_lenders:
                kind = "lender"
            elif i < p.n_lenders + p.n_strategic:
                kind = "strategic_borrower"
            else:
                kind = "honest_borrower"
            a = LendingAgent(self, kind)
            if kind == "lender":
                wallet = r.lognormvariate(p.lender_wallet_mu, p.lender_wallet_sigma)
                dep = wallet * p.lender_deposit_share
                a.balance, a.shares = wallet - dep, dep
                self.total_shares += dep
                self.cash += dep
                self.lenders.append(a)
            else:
                income = r.lognormvariate(p.income_mu, p.income_sigma)
                living_cost = income * r.uniform(p.living_lo, p.living_hi)
                # Preserve the original draws so other initial attributes match
                # across budget profiles at the same seed.
                if budgets:
                    income, living_cost = budgets[len(self.borrowers)]
                a.base_income = a.income = income
                a.living_cost = living_cost
                a.balance = a.base_income * r.uniform(p.savings_lo, p.savings_hi)
                a.max_apr = r.uniform(p.max_apr_lo, p.max_apr_hi)
                a.shock_exposed = r.random() < p.shock_exposed_share
                self.borrowers.append(a)
        self.initial_money = self.money_total()
        self.record()

    # ---------- kế toán
    def action_random(self, agent_id, stream):
        if self.p.paired_inputs:
            return Random(f"{self.p.seed}:{self.month}:{agent_id}:{stream}")
        return self.random

    def money_total(self) -> float:
        return (sum(a.balance + a.collateral + a.guarantor_stake for a in self.agents)
                + self.cash + self.reserve)

    def nav_per_share(self) -> float:
        return (self.cash + self.outstanding) / self.total_shares if self.total_shares > EPS else 1.0

    def utilization(self) -> float:
        tot = self.cash + self.outstanding
        return self.outstanding / tot if tot > EPS else 0.0

    def quote_apr(self, score: float) -> float:
        p = self.p
        if self.version == 1:
            return p.flat_apr_v1
        if p.fixed_apr_v2_v3 is not None:
            return p.fixed_apr_v2_v3
        u = self.utilization()
        if u <= p.u_opt:
            apr = p.r_base + (u / p.u_opt) * p.slope1
        else:
            apr = p.r_base + p.slope1 + ((u - p.u_opt) / (1 - p.u_opt)) * p.slope2
        return max(p.apr_floor, apr - p.gamma * score)

    # ---------- nghiệp vụ pool
    def originate(self, b, amount, apr, coll, stake, guarantor):
        self.cash -= amount
        self.outstanding += amount
        self.disbursed_cum += amount
        self.loans_cum += 1
        self.funded_borrowers.add(b.unique_id)
        if guarantor is not None:
            self.guaranteed_loans += 1
            base_collateral = amount * self.p.cr_max * (1 - b.credit_score / 100)
            self.collateral_pass_with_stake += b.balance < base_collateral
        b.principal = b.outstanding = amount
        b.rate, b.term, b.age, b.paid_inst, b.missed = apr, self.p.term, 0, 0, 0
        b.collateral, b.stake, b.guarantor = coll, stake, guarantor
        b.balance -= coll  # ký quỹ bị khóa
        if guarantor is not None:
            guarantor.balance -= stake
            guarantor.guarantor_stake += stake
        b.status = BORROWING
        # Giả định: tiền vay được chi tiêu ngay (rời khỏi hệ thống); người vay trả nợ từ thu nhập.
        self.ledger_spent = getattr(self, "ledger_spent", 0.0) + amount

    def receive_repayment(self, b, principal, interest):
        p = self.p
        res = interest * p.reserve_factor
        fee = interest * p.guarantor_fee_share if b.guarantor is not None else 0.0
        if fee:
            b.guarantor.balance += fee
            self.guarantor_fees += fee
        self.reserve += res
        self.cash += principal + interest - res - fee
        self.outstanding -= principal
        b.outstanding -= principal

    def close_loan(self, b):
        b.balance += b.collateral
        if b.guarantor is not None:
            b.guarantor.guarantor_stake -= b.stake
            b.guarantor.balance += b.stake
        b.credit_score = min(100.0, b.credit_score + 10)
        b.status = IDLE
        b.clear_loan()

    def default_loan(self, b):
        out = b.outstanding
        c_used = min(b.collateral, out)
        s_used = min(b.stake, out - c_used)
        b.balance += b.collateral - c_used
        if b.guarantor is not None:
            b.guarantor.guarantor_stake -= b.stake
            b.guarantor.balance += b.stake - s_used
        self.cash += c_used + s_used
        self.outstanding -= out
        self.bad_debt += out - c_used - s_used
        self.defaulted_principal_cum += b.principal
        self.defaults_cum += 1
        self.defaults_strategic += b.kind == "strategic_borrower"
        self.guarantor_loss += s_used
        b.credit_score = 0.0
        b.status = DEFAULTED
        b.banned_until = self.month + self.p.v1_reentry_months
        b.clear_loan()

    # ---------- vòng lặp
    def step(self):
        self.month += 1
        self.in_shock = self.p.shock_start <= self.month <= self.p.shock_end
        self._nav0 = self.nav_per_share()
        self._loans0 = self.loans_cum
        self.agents.shuffle_do("earn")
        self.agents.shuffle_do("service_loan")
        self.agents.shuffle_do("lender_actions")
        self.agents.shuffle_do("seek_loan")
        self.record()

    def run(self):
        while self.month < self.p.months:
            self.step()
        return self.history

    # ---------- chỉ số
    def metrics(self) -> dict:
        active = [a for a in self.borrowers if a.status == BORROWING]
        debt = self.outstanding
        wavg = sum(a.rate * a.outstanding for a in active) / debt if debt > EPS else 0.0
        overdue = sum(a.outstanding for a in active if a.missed > 0)
        locked = sum(a.collateral for a in self.borrowers) + sum(a.guarantor_stake for a in self.lenders)
        u = self.utilization()
        nav = self.nav_per_share()
        prev = getattr(self, "_nav0", 1.0)
        return {
            "version": self.version, "month": self.month, "shock": self.in_shock,
            "tvl": self.cash + debt + locked, "liquidity": self.cash, "debt": debt,
            "locked": locked, "utilization": u,
            "npl_cum": self.defaulted_principal_cum / self.disbursed_cum if self.disbursed_cum else 0.0,
            "npl_current": overdue / debt if debt > EPS else 0.0,
            "quote_apr": self.quote_apr(25.0), "avg_borrow_apr": wavg,
            "supply_apr_formula": wavg * u * (1 - self.p.reserve_factor),
            "supply_apr_realized": (nav / prev - 1) * 12 if self.month else 0.0,
            "nav_per_share": nav, "active_loans": len(active),
            "new_loans": self.loans_cum - getattr(self, "_loans0", 0),
            "defaults_cum": self.defaults_cum, "defaults_strategic": self.defaults_strategic,
            "guarantor_loss": self.guarantor_loss, "bad_debt": self.bad_debt,
            "withdraw_unmet": self.withdraw_unmet, "reserve": self.reserve,
            "denied_liquidity": self.denied_liquidity, "denied_rate": self.denied_rate,
            "denied_collateral": self.denied_collateral,
            "denied_affordability": self.denied_affordability,
        }

    def record(self):
        self.history.append(self.metrics())

    def check_invariants(self) -> dict:
        """Phải ≈ 0: bảo toàn tiền và khớp dư nợ."""
        spent = getattr(self, "ledger_spent", 0.0)
        expect = self.initial_money + self.ledger_income - self.ledger_living - spent
        return {
            "money_gap": self.money_total() - expect,
            "debt_gap": self.outstanding - sum(a.outstanding for a in self.borrowers),
            "negative_balance": min([a.balance for a in self.agents] + [0.0]),
        }
