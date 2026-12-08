"""New authored synthetic development cases for source-span citation splitting."""

import unittest

from egis_soc.summarization.atomization import AtomizationFailure, _sentence_spans
from egis_soc.w8_actual import _split_cited_sentence


class CitationSplitTrainTests(unittest.TestCase):
    def split(self, text, ids):
        spans = _sentence_spans(text)
        self.assertEqual(len(spans), 1)
        return _split_cited_sentence(text, *spans[0], ids, "SYN-TRAIN")

    def test_two_exact_source_clauses_keep_their_own_citations(self):
        text = "Record A showed a process start [EV-1] and record B showed a logon [EV-2]."
        claims = self.split(text, ("EV-1", "EV-2"))
        self.assertEqual([claim.citation_ids for claim in claims],
                         [("EV-1",), ("EV-2",)])
        self.assertTrue(all("INLINE_CITATION_CLAUSE_SPLIT_REVIEW" in
                            claim.review_reasons for claim in claims))

    def test_multi_evidence_clause_preserves_all_citations(self):
        text = ("Record A showed a process start [EV-1, EV-2] "
                "and record B showed a logon [EV-3].")
        claims = self.split(text, ("EV-1", "EV-2", "EV-3"))
        self.assertEqual([claim.citation_ids for claim in claims],
                         [("EV-1", "EV-2"), ("EV-3",)])

    def test_foreign_citation_and_ambiguous_temporal_join_fail_closed(self):
        foreign = "Record A showed a process start [EV-FOREIGN] and B logged on [EV-2]."
        with self.assertRaisesRegex(AtomizationFailure, "CITATION_OUTSIDE_FIXED_EVIDENCE"):
            self.split(foreign, ("EV-1", "EV-2"))
        ambiguous = "Record A showed a process start [EV-1] before B logged on [EV-2]."
        with self.assertRaisesRegex(AtomizationFailure, "CITATION_POSITION_UNRESOLVED"):
            self.split(ambiguous, ("EV-1", "EV-2"))


if __name__ == "__main__":
    unittest.main()
