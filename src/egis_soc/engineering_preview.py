"""Additive normalized SYNTHETIC JSON entry; never admits real incident sources."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr, model_validator

from egis_soc.development_data import DevelopmentData, _freeze
from egis_soc.offline_v6 import ROOT, V6Config
from egis_soc.operational_runtime import smoke_data
from egis_soc.pds01.evidence_nli_compact_v1 import plain

CONFIG = ROOT / 'configs/engineering-preview-structured-20261205.json'
STATUS = 'ENGINEERING PREVIEW — NOT OPERATIONALLY ACCEPTED'
PROVIDERS = {'Security': 'Microsoft-Windows-Security-Auditing',
             'Microsoft-Windows-Sysmon/Operational': 'Microsoft-Windows-Sysmon'}
ID = r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$'


class Event(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    evidence_id: str = Field(pattern=ID)
    incident_id: str = Field(pattern=ID)
    tenant_id: str = Field(pattern=ID)
    host: str = Field(min_length=1, max_length=128)
    provider: str = Field(min_length=1, max_length=128)
    channel: str = Field(min_length=1, max_length=128)
    event_id: StrictInt = Field(ge=1, le=65535)
    timestamp_utc: str = Field(max_length=64)
    event_data: dict[str, StrictStr | StrictInt] = Field(max_length=48)
    raw_message: str = Field(min_length=1, max_length=4096)
    raw_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')

    @model_validator(mode='after')
    def source_contract(self):
        stamp = datetime.fromisoformat(self.timestamp_utc.replace('Z', '+00:00'))
        if stamp.utcoffset() is None or stamp.utcoffset().total_seconds() != 0:
            raise ValueError('explicit_UTC_required')
        if PROVIDERS.get(self.channel) != self.provider:
            raise ValueError('provider_channel_mismatch')
        if hashlib.sha256(self.raw_message.encode('utf-8')).hexdigest() != self.raw_sha256:
            raise ValueError('raw_digest_mismatch')
        for key, value in self.event_data.items():
            if (not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}', key)
                    or any(s in key.lower() for s in ('gold', 'human_', 'prediction', 'label', 'criticality', 'reference'))
                    or key.lower() in {'expected', 'rationale', 'support_status', 'annotation_source'}
                    or len(str(value)) > 2000):
                raise ValueError('invalid_or_label_bearing_field')
        return self


class SyntheticBundle(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    schema_version: str = 'engineering-synthetic-bundle-1'
    source_kind: str
    already_triaged: bool
    incident_id: str = Field(pattern=ID)
    tenant_id: str = Field(pattern=ID)
    events: list[Event] = Field(min_length=1, max_length=3)

    @model_validator(mode='after')
    def boundary(self):
        if (self.schema_version != 'engineering-synthetic-bundle-1'
                or self.source_kind != 'synthetic' or self.already_triaged is not True):
            raise ValueError('only_declared_synthetic_triaged_bundles_allowed')
        if len({e.evidence_id for e in self.events}) != len(self.events):
            raise ValueError('duplicate_evidence')
        if any((e.incident_id, e.tenant_id) != (self.incident_id, self.tenant_id) for e in self.events):
            raise ValueError('foreign_incident_or_tenant')
        return self

    def data(self):
        events = []
        for row in self.events:
            event = row.model_dump()
            event['source_ref'] = 'synthetic://engineering-json/' + row.evidence_id
            events.append(_freeze(event))
        return DevelopmentData(self.incident_id, self.tenant_id, 'train', 'SYNTHETIC',
                               'synthetic', None, tuple(events))


def example():
    data = smoke_data()
    event = plain(data.events[0])
    event.pop('source_ref')
    event['raw_message'] = 'authored operational smoke record 1'
    return SyntheticBundle(source_kind='synthetic', already_triaged=True,
        incident_id=data.incident_id, tenant_id=data.tenant_id, events=[event])


def load_bundle(path):
    return parse_bundle(Path(path).read_bytes())


def parse_bundle(raw):
    if len(raw) > 32768:
        raise ValueError('bundle_size_limit')
    # Reject duplicate JSON keys and NaN rather than accepting parser precedence.
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('duplicate_JSON_key')
            result[key] = value
        return result
    value = json.loads(raw, object_pairs_hook=pairs,
                       parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite_JSON')))
    return SyntheticBundle.model_validate(value)


def config():
    return V6Config.load(CONFIG)
