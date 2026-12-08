import hashlib
import unittest

from phase5_zeek_qualification import DIRECTIVES, qualify


HEADER = "".join(
    f"#{name}\t{value}\n" for name, value in DIRECTIVES.items()
) + "#open\t2019-02-03-12-00-00\n"
CLOSE = "#close\t2019-02-03-12-00-04\n"
RECORD = (
    "1510000000.000000001\tConnectionID\t192.0.2.1\t12345\t1.1.1.1\t53\tudp"
    "\t-\t0.1\t10\t20\tSF\t-\t-\t0\tDd\t1\t32\t1\t64\t-\tBenign\t-"
)


def audit(body):
    data = body.encode("ascii")
    return qualify(data, hashlib.sha256(data).hexdigest())


class Phase5ZeekQualificationTest(unittest.TestCase):
    def test_preserves_order_duplicates_and_precision_without_exporting_values(self):
        earlier = RECORD.replace("1510000000.000000001", "1510000000")
        receipt = audit(HEADER + f"{RECORD}\n{RECORD}\n{earlier}\n" + CLOSE)
        self.assertEqual(receipt["parsed_occurrences"], 3)
        self.assertEqual(receipt["duplicate_row_occurrences"], 1)
        self.assertEqual(receipt["repeated_uid_occurrences"], 2)
        self.assertEqual(receipt["row_order_timestamp_regressions"], 1)
        self.assertEqual(receipt["encoded_epoch_range_utc_not_clock_attestation"], [
            "2017-11-06T20:26:40.000000000Z", "2017-11-06T20:26:40.000000001Z",
        ])
        self.assertEqual(receipt["normalized_events"], 0)
        self.assertEqual(receipt["admission"], "HOLD")
        for value in ("ConnectionID", "192.0.2.1", "1.1.1.1"):
            self.assertNotIn(value, repr(receipt))

    def test_rejects_changed_pin_and_bad_records_without_echoing_values(self):
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            qualify((HEADER + RECORD + "\n" + CLOSE).encode(), "0" * 64)
        for record in (RECORD.replace("192.0.2.1", "private-text"),
                       RECORD.replace("12345", "65536"), RECORD.split("\t", 1)[1]):
            with self.subTest():
                with self.assertRaisesRegex(ValueError, "^invalid Zeek header or record at line 9$"):
                    audit(HEADER + record + "\n" + CLOSE)

    def test_rejects_missing_footer_and_trailing_records(self):
        with self.assertRaisesRegex(ValueError, "closing marker"):
            audit(HEADER + RECORD + "\n")
        with self.assertRaisesRegex(ValueError, "after closing marker"):
            audit(HEADER + RECORD + "\n" + CLOSE + RECORD + "\n")


if __name__ == "__main__":
    unittest.main()
