from decimal import Decimal

from app import business as b


def test_parameters_follow_from_k():
    assert b.K == 4116
    assert b.DISCOUNT_PERCENT == 6
    assert b.DISCOUNT_THRESHOLD == 411600
    assert b.REPORT_DAYS == 4116
    assert (b.FILTER_MIN, b.FILTER_MAX) == (205800, 617400)
    assert b.SEED_COUNT == 41160
    assert b.STUDENT_ID == "09С4116"


def test_no_discount_below_threshold():
    assert b.discount_percent_for(Decimal(400000)) == 0


def test_no_discount_exactly_at_threshold():
    assert b.discount_percent_for(Decimal(411600)) == 0


def test_discount_just_above_threshold():
    assert b.discount_percent_for(Decimal("411600.01")) == 6


def test_calc_totals_with_discount():
    totals = b.calc_totals([(Decimal(150000), 3)])
    assert totals.total == Decimal("450000.00")
    assert totals.discount_amount == Decimal("27000.00")
    assert totals.final_total == Decimal("423000.00")


def test_calc_totals_sums_lines_and_rounds():
    totals = b.calc_totals([(Decimal("10.005"), 1), (Decimal("20"), 2)])
    assert totals.total == Decimal("50.01")
    assert totals.discount_percent == 0
    assert totals.final_total == totals.total
