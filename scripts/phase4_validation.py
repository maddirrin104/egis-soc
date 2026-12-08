"""Create-only Phase4 receipt based on actual checks, exits and saved logs."""
import argparse
import ast
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import re
import subprocess
import sys

from phase4_candidate_lock import PRIVATE, ROOT, read, sha, verify, write_new
from v4_phase2_review import validate as validate_review

CONTEXT = {f'docs/context/{name}.md' for name in
           ('INDEX', 'CURRENT_STATE', 'TASK_BOARD', 'HANDOFF', 'DECISION_LOG')}
LOG = ROOT / 'scratch/phase4-20261203'


def decoded(path):
    data = path.read_bytes()
    return data.decode('utf-16' if data.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig')


def test_log(name):
    path = LOG / (name + '.log')
    exit_path = LOG / (name + '.exit.txt')
    result = decoded(path)
    match = re.search(r'Ran (\d+) tests in ([\d.]+)s', result)
    if int(decoded(exit_path).strip()) != 0 or not match or not re.search(r'\bOK\s*$', result):
        raise ValueError('tests_not_passed:' + name)
    return dict(tests=int(match[1]), seconds=float(match[2]), native_exit=0,
                log_sha256=sha(path), exit_file_sha256=sha(exit_path), path=str(path))


def run(output):
    lock_path = ROOT / 'experiments/phase4_v5_candidate_lock_20261203.json'
    verify(read(lock_path))
    baseline = read(ROOT / 'experiments/phase4_workspace_baseline_20261203.json')
    for info in baseline['files']:
        if info['path'] not in CONTEXT and sha(ROOT / info['path']) != info['sha256']:
            raise ValueError('unexpected_baseline_mutation:' + info['path'])
        if sha(Path(baseline['source']) / info['path']) != info['sha256']:
            raise ValueError('original_checkout_changed_since_snapshot:' + info['path'])
    release = read(ROOT / 'configs/engineering-release-2026-12-02.json')
    for name, expected in release['file_sha256'].items():
        if sha(ROOT / name) != expected:
            raise ValueError('release_pin_drift:' + name)
    original = PRIVATE / 'v4-owner-source-review-20261203-02.json'
    if sha(original) != '70cfef316d23098a5abe778855ad8f55485277aacad3baa52e4cde5383c99196':
        raise ValueError('blind10_original_drift')
    completed = PRIVATE / 'phase3-blind10-completed-01.json'
    review = validate_review(read(original), read(completed))
    script_pin = sha(ROOT / 'scripts/v4_ait_reserved_acquisition.ps1')
    if script_pin != '98cdfd1cbf4238c9a820d2ee5f585b4ac866b2443277f93b19b95a900a79945f':
        raise ValueError('acquisition_script_drift')
    checks = {}
    for name, command in (
        ('context', [sys.executable, '-B', 'scripts/context_status.py', '--check']),
        ('diff', ['git', 'diff', '--check'])):
        proc = subprocess.run(command, cwd=ROOT, capture_output=True)
        if proc.returncode:
            raise ValueError('final_check_failed:' + name)
        checks[name] = dict(native_exit=proc.returncode,
            output_sha256=hashlib.sha256(proc.stdout + proc.stderr).hexdigest())
    changed_files = set(CONTEXT)
    for pattern in ('scripts/phase4_*.py', 'tests/test_phase4_*.py', 'docs/phase4-*.md',
                    'docs/proposals/*phase4*.md', 'experiments/phase4_*.json'):
        changed_files.update(p.relative_to(ROOT).as_posix() for p in ROOT.glob(pattern)
                             if p.resolve() != output.resolve())
    for name in changed_files:
        if name.endswith('.py'):
            ast.parse((ROOT / name).read_text(encoding='utf-8'), filename=name)
    receipt = dict(scope='PHASE4_TECHNICAL_READINESS_NOT_RESEARCH_VALIDATION_OR_APPROVAL',
        observed_utc=datetime.now(timezone.utc).isoformat(),
        python=dict(executable=sys.executable, version=sys.version),
        candidate_lock_sha256=sha(lock_path), frozen_candidate_verified=True,
        baseline_snapshot_files=len(baseline['files']), original_checkout_baseline_preserved=True,
        allowed_context_updates=sorted(CONTEXT), release_pins=len(release['file_sha256']),
        tests={'focused': test_log('focused-final'), 'regression': test_log('regression')},
        checks=checks, python_ast='PASS', editor_diagnostics='TOOL_DID_NOT_RETURN_NOT_CLAIMED',
        blind10=dict(**review, original_packet_sha256=sha(original), completed_copy_sha256=sha(completed)),
        phase4_actual_model_calls=0, new_human_judgments_authored_by_agent=0,
        fresh_final_validation='NOT_RUN_NO_ELIGIBLE_APPROVED_FRESH_HUMAN_REFERENCES',
        calibration='NOT_FIT_NO_APPROVED_CALIBRATION_POPULATION', automatic_admission=False,
        AIT=dict(acquisition_script_sha256=script_pin, approval_supplied=False,
                 acquired_by_session=False, payload_inspected=False, admitted=False,
                 qualified_independent_B=False, custody_receipt=None),
        independent_A_test='NOT_SUPPLIED', real_AB_evaluation='NOT_RUN',
        OOD_metrics=None, calibration_metrics=None, protocol_amendment_approved=False,
        files_sha256={name: sha(ROOT / name) for name in sorted(changed_files)},
        git=dict(head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                 branch=subprocess.check_output(['git', 'branch', '--show-current'], cwd=ROOT, text=True).strip(),
                 status_sha256=hashlib.sha256(subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT)).hexdigest()))
    write_new(output, receipt)
    print(dict(regression=receipt['tests']['regression'], release_pins=receipt['release_pins'],
               blind10_reviewed=review['reviewed_n'], candidate_verified=True,
               original_checkout_preserved=True, real_OOD='NOT_RUN'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    run(parser.parse_args().output)
