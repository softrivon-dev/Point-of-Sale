"""Tests that need no database or screen."""

import unittest
from decimal import Decimal

from pos.services.auth_service import validate_password
from pos.services.item_service import parse_amount
from pos.services.order_service import calculate_totals
from pos.services.print_service import CUSTOMER_SLIP, KITCHEN_SLIP, WIDTH, build_slip_lines

CART = [
    {"item_id": 1, "item_name": "Tea", "qty": 1, "unit_price": 120.0, "tax_percent": 5.0},
    {"item_id": 3, "item_name": "Special chicken burger with extra cheese", "qty": 2, "unit_price": 450.0, "tax_percent": 10.0},
]


class TotalsTest(unittest.TestCase):
    def test_totals_are_exact(self):
        totals = calculate_totals(CART)
        self.assertEqual(totals["subtotal"], Decimal("1020.00"))
        self.assertEqual(totals["tax"], Decimal("96.00"))
        self.assertEqual(totals["total"], Decimal("1116.00"))


class AmountTest(unittest.TestCase):
    def test_accepts_numbers(self):
        self.assertEqual(parse_amount("1,250.5", "Cash"), Decimal("1250.50"))

    def test_rejects_bad_values(self):
        for text in ("abc", "", "-50", "nan", "inf", "100000000"):
            with self.subTest(text), self.assertRaises(ValueError):
                parse_amount(text, "Price")


class PasswordTest(unittest.TestCase):
    def test_rejects_short_and_public_passwords(self):
        for password in ("short", "admin123", "x" * 73):
            with self.subTest(password), self.assertRaises(ValueError):
                validate_password(password)


class SlipTest(unittest.TestCase):
    ORDER = {
        "order_number": "ORD-20261225-0001", "order_type": "dine-in", "table_no": "5", "items": CART,
        "subtotal": 1020, "tax": 96, "total": 1116, "paid_amount": 2000, "change_amount": 884, "payment_method": "cash",
    }

    def test_kitchen_slip_has_table_and_no_prices(self):
        text = "\n".join(build_slip_lines({"company_name": "Cafe"}, self.ORDER, KITCHEN_SLIP))
        self.assertIn("TABLE: 5", text)
        self.assertIn("DINE-IN", text)
        self.assertNotIn("450", text)
        self.assertNotIn("1,116", text)

    def test_customer_slip_has_total_and_fits_the_paper(self):
        lines = build_slip_lines({"company_name": "Cafe", "address": "A long address " * 6}, self.ORDER, CUSTOMER_SLIP)
        self.assertIn("1,116.00", "\n".join(lines))
        self.assertLessEqual(max(map(len, lines)), WIDTH)


if __name__ == "__main__":
    unittest.main()
