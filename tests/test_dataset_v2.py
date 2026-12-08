"""Generated fixtures only; never new source admission or human labels."""
import copy
import unittest
import json
from pathlib import Path
from egis_soc.dataset_v2 import windows_xml, validate_training_populations


def xml(provider="Microsoft-Windows-PowerShell", channel="Microsoft-Windows-PowerShell/Operational",
        stamp="2026-01-02T03:04:05.123456789-05:00", fields='<Data Name="ScriptBlockText">Get-Process</Data>'):
    return (f'<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event"><System>'
        f'<Provider Name="{provider}"/><EventID>4104</EventID><EventRecordID>7</EventRecordID>'
        f'<TimeCreated SystemTime="{stamp}"/><Channel>{channel}</Channel><Computer>TEST</Computer>'
        f'</System><EventData>{fields}</EventData></Event>').encode()


class DatasetTests(unittest.TestCase):
    def normalize(self, raw):
        return windows_xml(raw, source_sha256="a"*64, source_path="test.xml", ordinal=1,
            collection="SYNTHETIC_TEST_ONLY", lineage="TEST_ONLY")

    def test_powershell_fields_nanosecond_time_and_unadmitted_scope(self):
        result=self.normalize(xml())
        self.assertEqual(result["timestamp_utc"],"2026-01-02T08:04:05.123456789+00:00")
        self.assertEqual(result["timestamp_fraction_digits"],9)
        self.assertEqual(result["event_data"]["ScriptBlockText"],"Get-Process")
        self.assertIsNone(result["incident_id"])
        self.assertEqual(result["admission"],"SOURCE_PREVIEW_NOT_ADMITTED")

    def test_provider_event_codes_do_not_override_channel(self):
        with self.assertRaises(ValueError):
            self.normalize(xml(channel="Security"))

    def test_unsafe_xml_duplicate_fields_and_missing_timezone_rejected(self):
        for raw in [b'<!DOCTYPE Event [<!ENTITY a "bad">]>'+xml(),
                    xml(fields='<Data Name="X">one</Data><Data Name="X">two</Data>'),
                    xml(stamp="2026-01-02T03:04:05"),
                    xml().decode().encode("utf-16")]:
            with self.subTest(raw=raw[:30]), self.assertRaises((ValueError,UnicodeError)):
                self.normalize(raw)

    def rows(self, split, lineage):
        return [{"pair_id":split+label,"partition":split,"parent_partition":split,
            "label":label,"annotation_source":"HUMAN_REVIEWED","lineage_component":lineage,
            "evidence_ids":[split+label+"EV"],"source_manifest_sha256":"a"*64,
            "premise":"synthetic test","claim":"test","evaluation_gold":False,
            "review_status":"AUTHORIZED_TRAINING_INPUT"} for label in ("supported","contradicted","insufficient")]

    def test_group_split_before_derivatives_and_actual_reference_gate(self):
        train,val=self.rows("train","TRAIN_TEST_ONLY"),self.rows("validation","VAL_TEST_ONLY")
        self.assertFalse(validate_training_populations(train,val)["leakage"])
        changed=copy.deepcopy(val)
        changed[0]["lineage_component"]="TRAIN_TEST_ONLY"
        with self.assertRaisesRegex(ValueError,"lineage_leakage"):
            validate_training_populations(train,changed)
        changed=copy.deepcopy(val);changed[0]["annotation_source"]="RULE_DERIVED"
        with self.assertRaisesRegex(ValueError,"human_development_validation_required"):
            validate_training_populations(train,changed)
        with self.assertRaises(ValueError):
            validate_training_populations(train,[])

    def test_no_acquisition_from_generic_or_tampered_decision(self):
        from scripts.dataset_v2_acquire import authorize
        from egis_soc.dataset_v2 import sha,json_bytes
        plan=(Path(__file__).resolve().parents[1]/'docs/proposals/egis-dataset-v2-source-selection-20261203.json').read_bytes()
        decision=json_bytes({'status':'DRAFT_NOT_APPROVED'})
        with self.assertRaises(PermissionError):
            authorize(plan,decision,sha(decision))
        with self.assertRaises(PermissionError):
            authorize(plan+b' ',decision,sha(decision))

    def test_unreviewed_candidates_cannot_train_or_become_validation(self):
        rows=self.rows('train','TEST')
        rows[0]['review_status']='UNLABELED_NOT_AUTHORIZED_FOR_TRAINING'
        with self.assertRaisesRegex(ValueError,'unapproved_training_input'):
            validate_training_populations(rows,self.rows('validation','OTHER_TEST'))

    def test_manifest_preflight_rejects_proposal_without_model_loading(self):
        import tempfile
        from scripts.train_modernbert_v2 import load_manifest
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'manifest.json'
            path.write_text(json.dumps({'partition':'train','status':'PROPOSED'}))
            with self.assertRaisesRegex(ValueError,'actual_source_protocol_and_role_manifest_required'):
                load_manifest(path,'train')
