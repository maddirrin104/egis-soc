# W4-05 matched synthetic diagnostic

Authored synthetic train cases only; archived W4-03 V2 scores are replayed,
not inferred again. Results are DESCRIPTIVE_NOT_CONFIRMATORY and NOT_GOLD.

- Cases: 10 (same ordered input and one V2 score call per pair).
- V2 errors: {"CONTRADICTED_AS_INSUFFICIENT": 1, "INSUFFICIENT_AS_SUPPORTED": 2, "SUPPORTED_AS_INSUFFICIENT": 1}; review 3/10.
- V3 errors: {"SUPPORTED_AS_INSUFFICIENT": 5}; review 10/10.
- V2/V3 failure counts: 0/0.
- Undefined metric values are JSON null (NA); the FSR denominator remains proposed.
- D-032 is uncalibrated; no PDS-01, real pilot M2, or confirmatory RQ1 claim.
