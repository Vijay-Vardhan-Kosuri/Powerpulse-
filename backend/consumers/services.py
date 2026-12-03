"""Reusable Tariff Slab Calculation & Billing Services."""
from .models import TariffConfiguration


DEFAULT_SLABS_BY_CATEGORY = {
    "RESIDENTIAL": [
        {"min_kwh": 0, "max_kwh": 100, "rate_per_kwh": 3.40},
        {"min_kwh": 100, "max_kwh": 250, "rate_per_kwh": 5.20},
        {"min_kwh": 250, "max_kwh": 500, "rate_per_kwh": 7.10},
        {"min_kwh": 500, "max_kwh": None, "rate_per_kwh": 8.60},
    ],
    "COMMERCIAL": [
        {"min_kwh": 0, "max_kwh": 200, "rate_per_kwh": 6.80},
        {"min_kwh": 200, "max_kwh": 500, "rate_per_kwh": 8.20},
        {"min_kwh": 500, "max_kwh": None, "rate_per_kwh": 9.75},
    ],
    "INDUSTRIAL": [
        {"min_kwh": 0, "max_kwh": 1000, "rate_per_kwh": 7.20},
        {"min_kwh": 1000, "max_kwh": None, "rate_per_kwh": 8.80},
    ],
    "AGRICULTURAL": [
        {"min_kwh": 0, "max_kwh": 300, "rate_per_kwh": 1.50},
        {"min_kwh": 300, "max_kwh": None, "rate_per_kwh": 2.75},
    ],
    "INSTITUTIONAL": [
        {"min_kwh": 0, "max_kwh": 300, "rate_per_kwh": 5.90},
        {"min_kwh": 300, "max_kwh": None, "rate_per_kwh": 7.40},
    ],
}


def get_active_tariff(organization_id: int | None, category: str) -> TariffConfiguration | None:
    qs = TariffConfiguration.objects.filter(consumer_category=category, is_active=True)
    if organization_id:
        org_tariff = qs.filter(organization_id=organization_id).first()
        if org_tariff:
            return org_tariff
    return qs.filter(organization__isnull=True).first() or qs.first()


def calculate_slab_bill(units_kwh: float, tariff: TariffConfiguration | None = None, category: str = "RESIDENTIAL") -> dict:
    """Compute itemized slab-based electricity charges, fixed charges, duties, subsidies, and taxes."""
    units = max(0.0, float(units_kwh))

    if tariff and tariff.slabs:
        slabs = tariff.slabs
        fixed_charge = float(tariff.fixed_charge)
        tax_percent = float(tariff.tax_percent)
        subsidy_units_limit = float(tariff.subsidy_units_limit)
        subsidy_rate = float(tariff.subsidy_rate_per_kwh)
        duty_per_kwh = float(tariff.additional_duty_per_kwh)
        tariff_name = tariff.name
    else:
        slabs = DEFAULT_SLABS_BY_CATEGORY.get(category, DEFAULT_SLABS_BY_CATEGORY["RESIDENTIAL"])
        fixed_charge = 75.0 if category == "RESIDENTIAL" else 220.0
        tax_percent = 5.0
        subsidy_units_limit = 50.0 if category == "RESIDENTIAL" else 0.0
        subsidy_rate = 1.50 if category == "RESIDENTIAL" else 0.0
        duty_per_kwh = 0.15
        tariff_name = f"Standard {category.title()} Slab Tariff"

    remaining = units
    energy_charges = 0.0
    breakdown = []

    for slab in sorted(slabs, key=lambda s: float(s.get("min_kwh", 0))):
        low = float(slab.get("min_kwh", 0))
        high = slab.get("max_kwh")
        rate = float(slab.get("rate_per_kwh", 0))
        if units <= low:
            continue
        if high is None:
            slab_units = max(0.0, units - low)
        else:
            slab_units = max(0.0, min(units, float(high)) - low)
        if slab_units > 0:
            charge = round(slab_units * rate, 2)
            energy_charges += charge
            breakdown.append(
                {
                    "range": f"{int(low)} - {int(high) if high is not None else 'Above'} kWh",
                    "units_kwh": round(slab_units, 2),
                    "rate_per_kwh": rate,
                    "amount": charge,
                }
            )
            remaining -= slab_units

    additional_charges = round(units * duty_per_kwh, 2)
    subsidized_units = min(units, subsidy_units_limit) if subsidy_units_limit > 0 else 0.0
    subsidy_amount = round(min(energy_charges, subsidized_units * subsidy_rate), 2)
    taxable_base = max(0.0, energy_charges + fixed_charge + additional_charges - subsidy_amount)
    tax_amount = round(taxable_base * (tax_percent / 100.0), 2)
    total_amount = round(taxable_base + tax_amount, 2)

    return {
        "tariff_name": tariff_name,
        "total_units_kwh": round(units, 2),
        "energy_charges": round(energy_charges, 2),
        "fixed_charges": round(fixed_charge, 2),
        "additional_charges": additional_charges,
        "subsidy_amount": subsidy_amount,
        "tax_percent": tax_percent,
        "tax_amount": tax_amount,
        "total_amount": total_amount,
        "slab_breakdown": breakdown,
    }


def validate_tariff_slabs(slabs: list[dict]) -> bool:
    """Verify slab tiers are ordered, non-negative, and contiguous."""
    if not slabs:
        raise ValueError("Tariff must define at least one kWh slab.")
    ordered = sorted(slabs, key=lambda s: float(s.get("min_kwh", 0)))
    prev_max = 0.0
    for idx, s in enumerate(ordered):
        low = float(s.get("min_kwh", 0))
        high = s.get("max_kwh")
        rate = float(s.get("rate_per_kwh", -1))
        if low < 0 or rate < 0:
            raise ValueError("Slab bounds and rates must be non-negative.")
        if idx > 0 and low != prev_max:
            raise ValueError(f"Slab gap or overlap detected at {low} kWh (expected {prev_max}).")
        if high is not None:
            if float(high) <= low:
                raise ValueError("Slab max_kwh must exceed min_kwh.")
            prev_max = float(high)
    return True
