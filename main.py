import math
import calendar
from datetime import date, timedelta


maturity_date = date(2022, 12, 31)
valuation_date = date(2016, 10, 4)
coupon_rate = 0.05
face_value = 250_000.0
discount_curve = [
    (0.25, 0.0120),
    (0.50, 0.0118),
    (1.00, 0.0119),
    (2.00, 0.0175),
    (3.00, 0.0232),
    (4.00, 0.0282),
    (5.00, 0.0333),
]


def price_fixed_coupon_bond(
    maturity_date: date,
    valuation_date: date,
    coupon_rate: float,
    discount_curve: list[tuple[float, float]],
    face_value: float = 1000.0,
) -> dict:

    if not isinstance(maturity_date, date):
        raise TypeError(f"maturity_date must be a date, got {type(maturity_date).__name__}")
    if not isinstance(valuation_date, date):
        raise TypeError(f"valuation_date must be a date, got {type(valuation_date).__name__}")
    if not isinstance(coupon_rate, (int, float)):
        raise TypeError(f"coupon_rate must be numeric, got {type(coupon_rate).__name__}")
    if not isinstance(face_value, (int, float)):
        raise TypeError(f"face_value must be numeric, got {type(face_value).__name__}")
    if not isinstance(discount_curve, list):
        raise TypeError(f"discount_curve must be a list of (term, rate) tuples, got {type(discount_curve).__name__}")

    if maturity_date <= valuation_date:
        raise ValueError(
            f"maturity_date ({maturity_date}) must be after valuation_date ({valuation_date}). "
            "Cannot price an expired or same-day bond."
        )
    if coupon_rate < 0:
        raise ValueError(f"coupon_rate cannot be negative: {coupon_rate}")
    if coupon_rate > 1.0:
        raise ValueError(
            f"coupon_rate={coupon_rate} seems too high. "
            "Expected as decimal (e.g., 0.05 for 5%), not percentage."
        )
    if face_value <= 0:
        raise ValueError(f"face_value must be positive: {face_value}")
    if len(discount_curve) == 0:
        raise ValueError("discount_curve cannot be empty.")

    for i, point in enumerate(discount_curve):
        if not isinstance(point, (tuple, list)) or len(point) != 2:
            raise ValueError(f"discount_curve[{i}] must be a (term, rate) tuple, got {point}")
        term, rate = point
        if not isinstance(term, (int, float)) or not isinstance(rate, (int, float)):
            raise ValueError(f"discount_curve[{i}]: term and rate must be numeric, got ({term}, {rate})")
        if term < 0:
            raise ValueError(f"discount_curve[{i}]: term cannot be negative: {term}")

    discount_curve = sorted(discount_curve, key=lambda x: x[0])

    terms = [p[0] for p in discount_curve]
    if len(terms) != len(set(terms)):
        raise ValueError("discount_curve contains duplicate terms.")

    def interpolate_rate(t: float) -> float:
        if t <= discount_curve[0][0]:
            return discount_curve[0][1]
        if t >= discount_curve[-1][0]:
            return discount_curve[-1][1]
        for j in range(len(discount_curve) - 1):
            t1, r1 = discount_curve[j]
            t2, r2 = discount_curve[j + 1]
            if t1 <= t <= t2:
                weight = (t - t1) / (t2 - t1)
                return r1 + weight * (r2 - r1)
        return discount_curve[-1][1]

    def year_fraction(d1: date, d2: date) -> float:
        return (d2 - d1).days / 365.0

    coupon_dates = []
    current = maturity_date
    while current > valuation_date:
        coupon_dates.append(current)
        prev_year = current.year - 1
        last_day = calendar.monthrange(prev_year, maturity_date.month)[1]
        current = date(prev_year, maturity_date.month, min(maturity_date.day, last_day))

    coupon_dates.sort()

    if len(coupon_dates) == 0:
        raise ValueError(
            "No coupon dates fall between valuation_date and maturity_date. "
            "Check your dates."
        )

    coupon_payment = coupon_rate * face_value
    cash_flows = []
    total_pv = 0.0

    for i, cf_date in enumerate(coupon_dates):
        t = year_fraction(valuation_date, cf_date)
        r = interpolate_rate(t)

        is_maturity = (cf_date == maturity_date)
        amount = coupon_payment + (face_value if is_maturity else 0.0)

        discount_factor = math.exp(-r * t)
        pv = amount * discount_factor

        cash_flows.append({
            "date": cf_date,
            "amount": round(amount, 4),
            "time_years": round(t, 6),
            "rate": round(r, 6),
            "discount_factor": round(discount_factor, 6),
            "present_value": round(pv, 4),
        })

        total_pv += pv

    return {
        "bond_price": round(total_pv, 4),
        "bond_price_exact": total_pv,
        "cash_flows": cash_flows,
        "num_coupons": len(coupon_dates),
        "annual_coupon": round(coupon_payment, 4),
    }


def sensitivity_analysis(
    maturity_date: date,
    valuation_date: date,
    coupon_rate: float,
    discount_curve: list[tuple[float, float]],
    face_value: float,
) -> dict:

    base_price = price_fixed_coupon_bond(
        maturity_date, valuation_date, coupon_rate, discount_curve, face_value
    )["bond_price_exact"]

    sensitivities = {}

    price_mat = price_fixed_coupon_bond(
        maturity_date + timedelta(days=1), valuation_date, coupon_rate,
        discount_curve, face_value
    )["bond_price_exact"]
    sensitivities["maturity_date (+1 day)"] = price_mat - base_price

    price_val = price_fixed_coupon_bond(
        maturity_date, valuation_date + timedelta(days=1), coupon_rate,
        discount_curve, face_value
    )["bond_price_exact"]
    sensitivities["valuation_date (+1 day)"] = price_val - base_price

    price_cpn = price_fixed_coupon_bond(
        maturity_date, valuation_date, coupon_rate + 0.0001,
        discount_curve, face_value
    )["bond_price_exact"]
    sensitivities["coupon_rate (+1 bp)"] = price_cpn - base_price

    shifted_curve = [(t, r + 0.0001) for t, r in discount_curve]
    price_curve = price_fixed_coupon_bond(
        maturity_date, valuation_date, coupon_rate,
        shifted_curve, face_value
    )["bond_price_exact"]
    sensitivities["discount_curve (+1 bp parallel)"] = price_curve - base_price

    price_fv = price_fixed_coupon_bond(
        maturity_date, valuation_date, coupon_rate,
        discount_curve, face_value + 1.0
    )["bond_price_exact"]
    sensitivities["face_value (+1 USD)"] = price_fv - base_price

    return {"base_price": base_price, "sensitivities": sensitivities}


if __name__ == "__main__":

    result = price_fixed_coupon_bond(
        maturity_date=maturity_date,
        valuation_date=valuation_date,
        coupon_rate=coupon_rate,
        discount_curve=discount_curve,
        face_value=face_value,
    )

    print(f"\nAnnual coupon payment: USD {result['annual_coupon']:,.2f}")
    print(f"Number of coupons:     {result['num_coupons']}")

    print(f"\nCash Flow Schedule:")
    print(f"  {'Date':<14} {'Amount':>12} {'T (yrs)':>9} {'Rate':>8} "
          f"{'DF':>10} {'PV':>12}")
    print(f"  {'-'*12}   {'-'*12} {'-'*9} {'-'*8} {'-'*10} {'-'*12}")
    for cf in result["cash_flows"]:
        print(f"  {cf['date']}   {cf['amount']:>12,.2f} {cf['time_years']:>9.6f} "
              f"{cf['rate']:>8.4%} {cf['discount_factor']:>10.6f} "
              f"{cf['present_value']:>12,.2f}")

    print(f"\n  *** BOND PRICE: USD {result['bond_price']:,.4f} ***")

    sa = sensitivity_analysis(
        maturity_date=maturity_date,
        valuation_date=valuation_date,
        coupon_rate=coupon_rate,
        discount_curve=discount_curve,
        face_value=face_value,
    )

    print(f"\nSensitivity Analysis:")
    print(f"  {'Parameter':<38} {'Delta (USD)':>14} {'Delta (%)':>10}")
    print(f"  {'-'*36}   {'-'*14} {'-'*10}")
    for param, delta in sa["sensitivities"].items():
        pct = (delta / sa["base_price"]) * 100
        print(f"  {param:<38} {delta:>+14.4f} {pct:>+10.4f}%")
