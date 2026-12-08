# Template only. Copy outside Git, edit and dot-source from a private shell.
$env:EGIS_PILOT_ENABLED = '0'
$env:EGIS_SPLUNK_PILOT_ENABLED = '0'
$env:EGIS_PILOT_OPERATIONAL_ENABLED = '0'
$env:EGIS_PILOT_PRIVATE_ROOT = 'D:\private-egis\pilot-reports'
$env:EGIS_PILOT_QUARANTINE_ROOT = 'D:\private-egis\splunk-quarantine'
$env:EGIS_PILOT_SPLUNK_POLICY = 'D:\private-egis\splunk-policy.json'
$env:EGIS_PILOT_ADMISSION_FILE = 'D:\private-egis\operational-admission.json'
$env:EGIS_PILOT_ADMISSION_SHA256 = 'REPLACE-with-independently-preserved-approval-SHA256'
$env:EGIS_PILOT_GROUPS = 'S12'
$env:EGIS_PILOT_OLLAMA_EXE = 'C:\REPLACE\ollama.exe'
$env:EGIS_PILOT_OLLAMA_SHA256 = '0000000000000000000000000000000000000000000000000000000000000000'
$env:EGIS_PILOT_OLLAMA_ACCOUNT = 'REPLACE\isolated-service-account'
$env:EGIS_REVIEWER_ID = 'REPLACE-analyst'
$env:EGIS_REVIEW_SESSION_SECONDS = '900'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
# Set EGIS_REVIEW_PASSWORD_HASH and, only in a separate Splunk shell,
# EGIS_SPLUNK_READ_TOKEN via private interactive/OS secret injection.
