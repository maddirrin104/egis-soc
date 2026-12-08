"""Compatibility import for :mod:`egis_soc.evidence.evidence_identity`."""

from importlib import import_module as _import_module
import sys as _sys

_sys.modules[__name__] = _import_module("egis_soc.evidence.evidence_identity")
