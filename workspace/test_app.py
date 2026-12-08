import unittest

from app import add_numbers, normalize_name, paginate


class AppTests(unittest.TestCase):
    def test_add_numbers(self):
        self.assertEqual(add_numbers(2, 3), 5)

    def test_normalize_name(self):
        self.assertEqual(normalize_name("  ada   LOVELACE "), "Ada Lovelace")

    def test_paginate(self):
        self.assertEqual(paginate(list(range(10)), 2, 3), [3, 4, 5])
        self.assertEqual(paginate([1, 2], 3, 2), [])


if __name__ == "__main__":
    unittest.main()
