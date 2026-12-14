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


class RefinedPassageTests(unittest.TestCase):
    def test_numbered_restriction_stays_with_introduction(self):
        from medileaf.refine import join_headings, refined_heading

        lines = [
            "Pregnancy and breastfeeding",
            "Talk to your doctor before taking this medicine if:",
            "1. You are pregnant or may become pregnant",
            "2. You are breastfeeding",
        ]
        groups = join_headings(
            sections([Line(i, s, [], 1) for i, s in enumerate(lines)], refined_heading)
        )
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0][0], lines[0])

    def test_conditional_bullet_keeps_original_reference(self):
        from medileaf.refine import clean

        c = {
            "text": "• if you are in the third trimester of pregnancy.",
            "section_heading": "Do not take",
            "heading_spans": [[5, 16]],
            "source_spans": [[81, 132]],
            "quality_flags": [],
            "chunk_id": "test",
        }
        clean(c, len)
        self.assertTrue(c["text"].startswith("Do not take\n•"))
        self.assertEqual(c["source_spans"], [[81, 132]])
        self.assertEqual(c["heading_spans"], [[5, 16]])

    def test_pregnancy_polarity_and_timing(self):
        from medileaf.refine import compare_pregnancy

        changes = compare_pregnancy(
            "Do not take in the last 3 months of pregnancy.",
            "Do take in the first 3 months of pregnancy.",
        )
        self.assertIn("not", changes["canonical_only"])
        self.assertIn("first 3 months", changes["vision_only"])


class EvidenceTests(unittest.TestCase):
    def test_identical_product_warnings_keep_direct_offsets(self):
        from medileaf.evidence import deduplicate, partition

        warning = "Avoid in pregnancy unless advised."

        def occurrence(lid, product, start):
            end = start + len(warning)
            return {
                "leaflet_id": lid,
                "product_id": product,
                "text": warning,
                "start": start,
                "end": end,
                "pages": [1],
                "quality_flags": [],
                "source_spans": [[start, end]],
                "chunk_id": f"{lid}-{product}-{start}",
            }

        rows = [
            occurrence("a", "A", 0),
            occurrence("b", "B", 0),
            occurrence("a", "A", len(warning)),
            occurrence("a", "C", 0),
        ]
        result = deduplicate(rows)
        self.assertEqual(len(result), 3)
        self.assertTrue(partition(result[:1], 2 * len(warning)))
        self.assertEqual(len(result[0]["occurrences"]), 2)
        self.assertEqual(result[1]["source_spans"], [[0, len(warning)]])
        self.assertEqual(rows[0]["source_spans"], [[0, len(warning)]])

    def test_gap_hidden_by_overlapping_intervals(self):
        from medileaf.evidence import partition

        row = {"chunk_id": "x", "source_spans": [[0, 4], [3, 5], [6, 10]]}
        self.assertFalse(partition([row], 10))
