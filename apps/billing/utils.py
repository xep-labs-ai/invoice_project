import calendar
from datetime import date
from decimal import Decimal

KB_PER_TB = Decimal("1000000000")
KIB_PER_TB = Decimal("976562500")


def days_in_year(day: date) -> int:
    return 366 if calendar.isleap(day.year) else 365


def convert_to_tb(quota_raw: int, quota_unit: str) -> Decimal:
    raw = Decimal(str(quota_raw))
    if quota_unit == "KB":
        return raw / KB_PER_TB
    elif quota_unit == "KIB":
        return raw / KIB_PER_TB
    else:
        raise ValueError(f"Unknown quota_unit: {quota_unit}")
