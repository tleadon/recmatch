# SPDX-FileCopyrightText: 2026 Tito Leadon
# SPDX-License-Identifier: GPL-3.0-or-later

import unittest

from recmatch.blocking import BlockIndex, phonetic_keys, soundex
from recmatch.matcher import match_records, score_pair
from recmatch.records import make_record


def rec(record_id, name, date=""):
    return make_record(record_id, name, date, pivot_year=2026)


class SoundexTest(unittest.TestCase):
    """Reference codes from the US National Archives Soundex rules."""

    def test_reference_codes(self):
        cases = {"robert": "R163", "rupert": "R163", "ashcraft": "A261",
                 "tymczak": "T522", "pfister": "P236", "lee": "L000",
                 "honeyman": "H555"}
        for name, code in cases.items():
            with self.subTest(name=name):
                self.assertEqual(soundex(name), code)

    def test_no_letters(self):
        self.assertEqual(soundex("123"), "")

    def test_initials_not_used_as_keys(self):
        self.assertEqual(phonetic_keys(rec("1", "J. Smith")), {"S530"})


class BlockIndexTest(unittest.TestCase):
    def setUp(self):
        self.right = [
            rec("r0", "Jon Smyth", "1985-03-12"),
            rec("r1", "John Smith", "1990-01-01"),
            rec("r2", "John Smith", ""),
            rec("r3", "Aiko Sato", "1985-03-12"),
        ]
        self.index = BlockIndex(self.right)

    def test_same_sound_and_year_or_undated(self):
        found = self.index.candidates(rec("l", "John Smith", "12/03/1985"))
        self.assertEqual(found, {0, 2})

    def test_undated_query_ignores_year(self):
        found = self.index.candidates(rec("l", "John Smith"))
        self.assertEqual(found, {0, 1, 2})


class MatchRecordsTest(unittest.TestCase):
    def setUp(self):
        self.left = [
            rec("L1", "Søren Eriksen", "1970-05-17"),
            rec("L2", "Priya Anne Chowdhury", "2001-11-02"),
            rec("L3", "Wei Nakamura", "1955-08-30"),
        ]
        self.right = [
            rec("R1", "CHOWDHURY, Priya", "02/11/2001"),
            rec("R2", "Soren Eriksen", "17 May 1970"),
            rec("R3", "Wei Nakamura", "1960-01-01"),   # same name, other person
        ]

    def test_finds_true_pairs_only(self):
        for blocking in (True, False):
            with self.subTest(blocking=blocking):
                result = match_records(self.left, self.right, blocking=blocking)
                pairs = [(m.left.id, m.right.id) for m in result.matches]
                self.assertEqual(pairs, [("L1", "R2"), ("L2", "R1")])
                self.assertEqual([u.record.id for u in result.unmatched_left],
                                 ["L3"])
                self.assertEqual([u.record.id for u in result.unmatched_right],
                                 ["R3"])

    def test_unmatched_reports_best_candidate(self):
        result = match_records(self.left, self.right, blocking=False)
        unmatched = result.unmatched_left[0]
        self.assertEqual(unmatched.best_candidate.id, "R3")
        self.assertAlmostEqual(unmatched.best_score, 0.6)

    def test_each_record_used_once(self):
        left = [rec("A", "Mei Chen", "1990-01-01"),
                rec("B", "Mei Chen", "1990-01-01")]
        right = [rec("X", "Mei Chen", "1990-01-01")]
        result = match_records(left, right)
        self.assertEqual(len(result.matches), 1)
        self.assertEqual(result.matches[0].left.id, "A")   # stable tie-break
        self.assertEqual(len(result.unmatched_left), 1)

    def test_threshold(self):
        strict = match_records(self.left, self.right, threshold=1.0)
        self.assertEqual(len(strict.matches), 1)            # only the exact pair
        with self.assertRaises(ValueError):
            match_records(self.left, self.right, threshold=1.5)

    def test_missing_date_scores_on_name_alone(self):
        score, name, date = score_pair(rec("a", "Wei Nakamura"),
                                       rec("b", "Wei Nakamura", "1955-08-30"))
        self.assertIsNone(date)
        self.assertEqual(name, 1.0)
        self.assertAlmostEqual(score, 0.9)

    def test_empty_inputs(self):
        result = match_records([], self.right)
        self.assertEqual(result.matches, [])
        self.assertEqual(len(result.unmatched_right), 3)


if __name__ == "__main__":
    unittest.main()
