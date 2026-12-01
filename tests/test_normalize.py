# SPDX-FileCopyrightText: 2026 Tito Leadon
# SPDX-License-Identifier: GPL-3.0-or-later

import unittest

from recmatch.normalize import (name_tokens, normalize_date, normalize_name,
                                strip_accents)


class StripAccentsTest(unittest.TestCase):
    def test_combining_accents_removed(self):
        self.assertEqual(strip_accents("Zoë Núñez Dvořák"), "Zoe Nunez Dvorak")

    def test_letters_nfkd_cannot_split(self):
        self.assertEqual(strip_accents("Søren Łukasz Æsa"), "Soren Lukasz AEsa")


class NameTokensTest(unittest.TestCase):
    def test_punctuation_case_and_order(self):
        self.assertEqual(name_tokens("  O'Brien, María-José "),
                         ("jose", "maria", "obrien"))

    def test_token_order_does_not_matter(self):
        self.assertEqual(name_tokens("Smith, John"), name_tokens("JOHN SMITH"))

    def test_titles_and_suffixes_dropped(self):
        self.assertEqual(name_tokens("Dr. John Smith Jr."), ("john", "smith"))

    def test_casefold_expands_sharp_s(self):
        self.assertEqual(name_tokens("Straße"), ("strasse",))

    def test_empty_and_punctuation_only(self):
        self.assertEqual(name_tokens(""), ())
        self.assertEqual(name_tokens(" -,. "), ())

    def test_normalize_name_joins_tokens(self):
        self.assertEqual(normalize_name("van der Berg, Anouk"),
                         "anouk berg der van")


class NormalizeDateTest(unittest.TestCase):
    PIVOT = 2026

    def check(self, raw, expected, order="dmy"):
        with self.subTest(raw=raw, order=order):
            self.assertEqual(normalize_date(raw, order, self.PIVOT), expected)

    def test_common_formats(self):
        for raw in ("1985-03-12", "1985/3/12", "19850312", "12/03/1985",
                    "12.03.85", "12-03-1985", "12 March 1985",
                    "March 12th, 1985", "12-Mar-85", "1985 Mar 12",
                    "  12 MAR 1985  ", "Mar 12 1985"):
            self.check(raw, "1985-03-12")

    def test_ambiguous_dates_follow_order(self):
        self.check("03/04/1985", "1985-04-03", "dmy")
        self.check("03/04/1985", "1985-03-04", "mdy")

    def test_unambiguous_dates_ignore_order(self):
        self.check("25/12/1990", "1990-12-25", "mdy")
        self.check("12/25/1990", "1990-12-25", "dmy")

    def test_two_digit_year_pivot(self):
        self.check("01/01/26", "2026-01-01")
        self.check("01/01/27", "1927-01-01")
        self.check("01/01/30", "1930-01-01")

    def test_invalid_dates_return_none(self):
        for raw in ("", "   ", "not a date", "31/02/1990", "1985-13-01",
                    "12 Foo 1985", "12/13/14/15", "12/03/198", "Mar Apr 1985"):
            self.check(raw, None)

    def test_unknown_order_rejected(self):
        with self.assertRaises(ValueError):
            normalize_date("01/02/2000", "ymd")


if __name__ == "__main__":
    unittest.main()
