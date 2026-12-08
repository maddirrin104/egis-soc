"""Validate/run an explicitly synthetic offline JSON bundle; no real admission."""
import argparse
import json
from pathlib import Path

from egis_soc.engineering_preview import load_bundle, example, config
from egis_soc.offline_v6 import run_pipeline
from offline_v6_release import seal
from operational_readiness import private_folder, write_new, MemoryProbe


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['validate', 'run', 'example'])
    parser.add_argument('--input', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.action == 'example':
        print(example().model_dump_json(indent=2))
    else:
        if args.input is None:
            parser.error('--input required')
        bundle = load_bundle(args.input)
        if args.action == 'validate':
            print(json.dumps({'status': 'VALID_SYNTHETIC_NOT_ADMITTED', 'events': len(bundle.events)}))
        else:
            if args.output is None:
                parser.error('--output required')
            folder = private_folder(args.output)
            write_new(folder / 'input.json', bundle.model_dump())
            try:
                with MemoryProbe() as memory:
                    report = run_pipeline(bundle.data(), config())
                write_new(folder / 'report.json', report)
                write_new(folder / 'resource.json', memory.record)
            except Exception as error:
                write_new(folder / 'failure.json', {'error_type': type(error).__name__, 'mock_fallback': False})
                seal(folder)
                raise
            seal(folder)
            print(json.dumps({'status': 'COMPLETED_ENGINEERING_NOT_ACCEPTANCE',
                'execution': report['execution'], 'seconds': report['total_seconds']}))
