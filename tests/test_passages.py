import unittest

from medileaf.passages import (
    Line,
    compare,
    heading,
    lines,
    normalized,
    pack,
    product,
    sections,
    spans_for,
    split_long,
)


class PassageTests(unittest.TestCase):
    def test_marker_after_text(self):
        flags = set()
        p = {
            "start": 0,
            "page": 1,
            "text": "Do not use\n\uf0d8\nif pregnant.",
            "regions": [
                {"start": 0, "end": 10, "bbox": [20, 5, 80, 15]},
                {"start": 11, "end": 12, "bbox": [5, 6, 12, 16]},
                {"start": 13, "end": 25, "bbox": [20, 16, 80, 26]},
            ],
        }
        items = lines(p, flags)
        self.assertIn("repositioned_bullet", flags)
        self.assertEqual(
            list(pack(None, items, len, p["text"])), [(0, "• Do not use if pregnant.")]
        )

    def test_columns(self):
        self.assertEqual(spans_for([8, 9, 0, 1, 5]), [[8, 10], [0, 2], [5, 6]])

    def test_clinical_evidence(self):
        flags = set()
        compare(
            "Use 5 mg at 2 years",
            "Do not use 0.5 mg at 12 years if pregnant",
            "",
            flags,
        )
        self.assertTrue(
            {"check_age", "check_negation", "check_dose", "check_pregnancy"} <= flags
        )
        self.assertEqual(normalized("Dose .......... 0.5 mg"), "Dose … 0.5 mg")

    def test_qualifications(self):
        s = "Use only as directed. However, avoid if pregnant. " + "word " * 50
        units = split_long(10, s, " " * 10 + s, len)
        self.assertIn("However", units[0][1])
        self.assertTrue(heading("Embarazo y lactancia"))
        self.assertFalse(heading("Do not take a double dose."))

    def test_sections(self):
        items = [
            Line(i, s, [], 1)
            for i, s in enumerate(
                ["Storage", "Keep dry.", "Lactation", "Consult a doctor."]
            )
        ]
        self.assertEqual(
            [title for title, _ in sections(items)], ["Storage", "Lactation"]
        )

    def test_multicomponent(self):
        p = product(
            {
                "registered_strength_and_form": "2.5 mg / 500 mcg per mL Syrup (Oral Drops)"
            }
        )
        self.assertEqual(p["strength"], "2.5 mg / 500 mcg per mL")
        self.assertEqual(p["formulation"], "Syrup (Oral Drops)")
