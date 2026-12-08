"""Decode-once observation parser for engineering review, NOT a model candidate.

No frozen parser or runtime is replaced. Values retain original token spans;
JSON strings decode once, backticks/bare tokens remain literal. Only complete
single-field observation frames are accepted. No semantic support is inferred.
"""
import json
import re

from egis_soc.pds01.natural_claim_adapter_v1 import FIELDS, Proposition

VERSION = 'development-observation-json-contract-1'
_JSON = r'"(?:[^"\\\x00-\x1f]|\\(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))*"'
_TOKEN = rf'(?:{_JSON}|`[^`\r\n]+`|[^\s,;"`]+)'
_FRAME = re.compile(
    rf'(?:Event|event) (?P<event_id>\d+) on host (?P<host>{_TOKEN}) '
    rf'(?:recorded|records|reports) (?P<field>\w+) (?:as|=|equal to) '
    rf'(?P<value>{_TOKEN})(?: at (?P<timestamp_utc>[^\s"`]+))?'
)


def decode_token(token):
    """Decode a complete lexically validated token, never recursively unescape."""
    if not isinstance(token, str) or re.fullmatch(_TOKEN, token) is None:
        raise ValueError('complete_observation_token_required')
    if token.startswith('"'):
        value = json.loads(token)
        if not value or any(0xD800 <= ord(c) <= 0xDFFF for c in value):
            raise ValueError('nonempty_unicode_scalar_value_required')
        return value
    return token[1:-1] if token.startswith('`') else token


def parse_observed_claim(text, offset=0):
    """Parse only the whole frame; unsupported qualifiers return None, not S/C/I."""
    if not isinstance(text, str) or type(offset) is not int or offset < 0:
        raise ValueError('claim_text_and_nonnegative_offset_required')
    body = text[:-1] if text.endswith('.') else text
    match = _FRAME.fullmatch(body)
    if match is None or match['field'] not in FIELDS:
        return None
    constraints, spans = [], []
    try:
        for key in ('host', 'event_id', 'timestamp_utc', 'value'):
            if match[key] is None:
                continue
            name = match['field'] if key == 'value' else key
            constraints.append((name, decode_token(match[key])))
            start, end = match.span(key)
            spans.append((name, offset + start, offset + end))
    except ValueError:
        return None
    if len({k for k, _ in constraints}) != len(constraints):
        return None
    start, end = match.span('field')
    spans.append(('predicate', offset + start, offset + end))
    return Proposition(text, offset, offset + len(text), 'observed_field',
                       tuple(constraints), tuple(spans))
