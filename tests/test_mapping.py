"""Tests for the options form's CODE=Name text. Standard library only."""

import importlib.util
from pathlib import Path
import unittest

PATH = Path(__file__).parent.parent / "custom_components" / "onkyo_serial" / "mapping.py"
spec = importlib.util.spec_from_file_location("mapping", PATH)
mapping = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mapping)


class MappingTests(unittest.TestCase):
    def test_round_trip_keeps_order(self):
        codes = {"10": "DVD", "00": "VCR/DVR", "0C": "All Ch Stereo"}
        self.assertEqual(mapping.parse_map(mapping.format_map(codes)), codes)
        self.assertEqual(list(mapping.parse_map(mapping.format_map(codes))), list(codes))

    def test_tidies_input(self):
        self.assertEqual(
            mapping.parse_map(" 0c = All Ch Stereo \n\n10=DVD\n"),
            {"0C": "All Ch Stereo", "10": "DVD"},
        )

    def test_name_may_contain_equals(self):
        self.assertEqual(mapping.parse_map("10=A=B"), {"10": "A=B"})

    def test_rejects_bad_lines(self):
        for text in ("", "  \n", "10", "10=", "=DVD", "1=DVD", "100=DVD", "ZZ=DVD",
                     "10=DVD\n10=Other", "10=DVD\n11=DVD"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                mapping.parse_map(text)


if __name__ == "__main__":
    unittest.main()
