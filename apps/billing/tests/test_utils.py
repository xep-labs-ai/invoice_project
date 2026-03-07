from datetime import date
from decimal import Decimal

from apps.billing.utils import KB_PER_TB, KIB_PER_TB, convert_to_tb, days_in_year


class TestDaysInYear:
    def test_non_leap_year(self):
        assert days_in_year(date(2026, 6, 15)) == 365

    def test_leap_year(self):
        assert days_in_year(date(2024, 6, 15)) == 366

    def test_century_non_leap(self):
        assert days_in_year(date(1900, 1, 1)) == 365

    def test_century_leap(self):
        assert days_in_year(date(2000, 1, 1)) == 366


class TestConvertToTb:
    def test_kb_to_tb(self):
        result = convert_to_tb(1_000_000_000, "KB")
        assert result == Decimal("1")

    def test_kib_to_tb(self):
        result = convert_to_tb(976_562_500, "KIB")
        assert result == Decimal("1")

    def test_kb_10_tb(self):
        result = convert_to_tb(10_000_000_000, "KB")
        assert result == Decimal("10")

    def test_kib_10_tb(self):
        result = convert_to_tb(9_765_625_000, "KIB")
        assert result == Decimal("10")

    def test_fractional_tb(self):
        result = convert_to_tb(500_000_000, "KB")
        assert result == Decimal("0.5")

    def test_constants(self):
        assert KB_PER_TB == Decimal("1000000000")
        assert KIB_PER_TB == Decimal("976562500")
