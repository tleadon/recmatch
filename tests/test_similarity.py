# SPDX-FileCopyrightText: 2026 Tito Leadon
# SPDX-License-Identifier: GPL-3.0-or-later

import unittest

from recmatch.similarity import (date_similarity, jaro, jaro_winkler,
                                 name_similarity, token_similarity)


class JaroWinklerTest(unittest.TestCase):
    """Reference values from Winkler (1990) and the Jaro-Winkler literature."""

    def test_reference_values(self):
        self.assertAlmostEqual(jaro("martha", "marhta"), 0.9444, places=4)
        self.assertAlmostEqual(jaro_winkler("martha", "marhta"), 0.9611, places=4)
        self.assertAlmostEqual(jaro_winkler("dwayne", "duane"), 0.8400, places=4)
        self.assertAlmostEqual(jaro_winkler("dixon", "dicksonx"), 0.8133, places=4)

    def test_edge_cases(self):
        self.assertEqual(jaro_winkler("same", "same"), 1.0)
        self.assertEqual(jaro_winkler("", "abc"), 0.0)
        self.assertEqual(jaro_winkler("abc", "xyz"), 0.0)

    def test_symmetric(self):
        self.assertAlmostEqual(jaro_winkler("crate", "trace"),
                               jaro_winkler("trace", "crate"))


class TokenSimilarityTest(unittest.TestCase):
    def test_initials(self):
        self.assertEqual(token_similarity("j", "john"), 0.9)
        self.assertEqual(token_similarity("john", "j"), 0.9)
        self.assertEqual(token_similarity("k", "john"), 0.0)


class NameSimilarityTest(unittest.TestCase):
    def test_identical(self):
        self.assertEqual(name_similarity(("john", "smith"), ("john", "smith")), 1.0)

    def test_missing_middle_name_costs_little(self):
        score = name_similarity(("john", "smith"), ("john", "michael", "smith"))
        self.assertAlmostEqual(score, 0.95)

    def test_typo_scores_high(self):
        self.assertGreater(name_similarity(("jonathan", "okafor"),
                                           ("jonathon", "okafor")), 0.95)

    def test_single_token_is_not_a_strong_match(self):
        self.assertLess(name_similarity(("john",), ("john", "smith")), 0.6)

    def test_different_people(self):
        self.assertLess(name_similarity(("amara", "kamau"),
                                        ("oskar", "lindqvist")), 0.6)

    def test_empty(self):
        self.assertEqual(name_similarity((), ("john",)), 0.0)


class DateSimilarityTest(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(date_similarity("1985-03-12", "1985-03-12"), 1.0)
        self.assertEqual(date_similarity("1985-03-12", "1985-12-03"), 0.8)
        self.assertEqual(date_similarity("1985-03-12", "1985-03-13"), 0.6)
        self.assertEqual(date_similarity("1985-03-12", "1958-03-12"), 0.6)
        self.assertEqual(date_similarity("1985-03-12", "1990-07-01"), 0.0)

    def test_unknown(self):
        self.assertIsNone(date_similarity(None, "1985-03-12"))
        self.assertIsNone(date_similarity("1985-03-12", ""))


if __name__ == "__main__":
    unittest.main()
