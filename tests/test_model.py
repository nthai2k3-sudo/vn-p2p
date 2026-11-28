from abm_simulation.model import LendingModel, BORROWING
from abm_simulation.params import Params


def test_conservation_and_no_negative():
    for v in (1, 2, 3):
        m = LendingModel(v, seed=7)
        m.run()
        inv = m.check_invariants()
        assert abs(inv["money_gap"]) < 1e-6
        assert abs(inv["debt_gap"]) < 1e-6
        assert inv["negative_balance"] >= 0
        assert m.cash >= -1e-9 and m.outstanding >= -1e-9


def test_metric_identities():
    for v in (1, 2, 3):
        m = LendingModel(v, seed=3)
        m.run()
        for h in m.history:
            assert 0 <= h["utilization"] <= 1
            assert abs(h["tvl"] - (h["liquidity"] + h["debt"] + h["locked"])) < 1e-6
            assert 0 <= h["npl_cum"] <= 1


def test_same_population_across_versions():
    a, b = LendingModel(1, seed=5), LendingModel(3, seed=5)
    assert [x.base_income for x in a.borrowers] == [x.base_income for x in b.borrowers]
    assert a.cash == b.cash


def test_kinked_rate_shape():
    m = LendingModel(2, seed=1)
    p = m.p
    m.cash, m.outstanding = 20.0, 80.0           # U = 0.8 = Uopt
    assert abs(m.quote_apr(0) - (p.r_base + p.slope1)) < 1e-12
    m.cash, m.outstanding = 0.0, 100.0           # U = 1
    assert abs(m.quote_apr(0) - (p.r_base + p.slope1 + p.slope2)) < 1e-12
    assert abs(m.quote_apr(100) - (p.r_base + p.slope1 + p.slope2 - 0.05)) < 1e-12
    m.cash, m.outstanding = 100.0, 0.0           # U = 0 -> sàn lãi
    assert m.quote_apr(100) == p.apr_floor


def test_flat_rate_v1():
    assert LendingModel(1, seed=1).quote_apr(80) == Params().flat_apr_v1


def test_collateral_formula_and_default_recovery():
    m = LendingModel(2, seed=2)
    b = next(x for x in m.borrowers if x.kind == "honest_borrower")
    b.balance = 100.0
    cash0 = m.cash
    m.originate(b, 10.0, 0.1, coll=4.0, stake=0.0, guarantor=None)
    assert b.status == BORROWING and m.cash == cash0 - 10
    m.default_loan(b)
    assert abs(m.bad_debt - 6.0) < 1e-9          # 10 - 4 ký quỹ thu hồi
    assert abs(m.cash - (cash0 - 10 + 4)) < 1e-9
    assert b.credit_score == 0


def test_v3_stake_absorbs_loss_and_guarantor_pays():
    m = LendingModel(3, seed=2)
    b = next(x for x in m.borrowers if x.kind == "honest_borrower")
    g = m.lenders[0]
    g.balance = 50.0
    m.originate(b, 10.0, 0.1, coll=0.0, stake=3.0, guarantor=g)
    assert g.balance == 47.0 and g.guarantor_stake == 3.0
    m.default_loan(b)
    assert abs(m.bad_debt - 7.0) < 1e-9 and g.guarantor_stake == 0.0 and g.balance == 47.0


def test_shock_hits_income():
    m = LendingModel(2, seed=1)
    m.p.shock_start = 1
    m.step()
    x = next(a for a in m.borrowers if a.shock_exposed)
    assert abs(x.income - x.base_income * (1 - m.p.shock_income_cut)) < 1e-12


def test_v2_and_v3_differ():
    a, b = LendingModel(2, seed=11), LendingModel(3, seed=11)
    a.run(); b.run()
    assert a.history[-1]["tvl"] != b.history[-1]["tvl"]


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
