"""Opt-in synthetic JSON preview API using unchanged V6 and review endpoints."""
import argparse
import json
from pathlib import Path
import threading
import uuid

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from api.offline_v6 import build_app as base_app, unlinked, write_new
from egis_soc.engineering_preview import SyntheticBundle, config, example, STATUS, parse_bundle
from egis_soc.offline_v6 import run_pipeline, sha, FREEZE_SHA256
from egis_soc.operational_runtime import PRIVATE


class RequestRun(BaseModel):
    model_config = ConfigDict(extra='forbid')
    source: str = Field(default='synthetic', max_length=32)


def build_app(archive_root=None):
    cfg = config()
    root = Path(archive_root or PRIVATE / 'development-experiments-v1/engineering-preview-runs-1').absolute()
    app = base_app(cfg, root)
    # Replace the old source-only model route, not frozen code or decision policy.
    app.router.routes = [r for r in app.routes if not
        (getattr(r, 'path', '') == '/api/runtime/runs' and 'POST' in getattr(r, 'methods', set()))]
    busy = threading.Lock()

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({'detail': 'invalid_input_no_values_echoed'}, status_code=422)

    @app.get('/api/preview/example')
    def fixture():
        return example().model_dump()

    @app.post('/api/preview/import')
    async def import_bundle(request: Request):
        try:
            bundle = parse_bundle(await request.body())
        except (ValueError, TypeError):
            raise HTTPException(422, 'invalid_bundle_no_values_echoed') from None
        unlinked(root)
        folder = root / 'inputs'
        unlinked(folder)
        folder.mkdir(parents=True, exist_ok=True)
        ident = uuid.uuid4().hex
        write_new(folder / (ident + '.json'), bundle.model_dump())
        return {'source': ident, 'input_sha256': sha(folder / (ident + '.json')),
                'source_kind': 'USER_DECLARED_SYNTHETIC_NOT_SOURCE_AUTHENTICATION', 'admitted': False}

    @app.post('/api/runtime/runs')
    def run(request: RequestRun):
        if not busy.acquire(blocking=False):
            raise HTTPException(409, 'runtime_busy')
        try:
            bundle = example()
            if request.source != 'synthetic':
                if len(request.source) != 32 or any(c not in '0123456789abcdef' for c in request.source):
                    raise HTTPException(400, 'synthetic_or_imported_bundle_only')
                target = root / 'inputs' / (request.source + '.json')
                unlinked(target)
                bundle = SyntheticBundle.model_validate_json(target.read_bytes())
            report = run_pipeline(bundle.data(), cfg)
            root.mkdir(parents=True, exist_ok=True)
            unlinked(root)
            ident = uuid.uuid4().hex
            folder = root / ident
            folder.mkdir()
            write_new(folder / 'input.json', bundle.model_dump())
            write_new(folder / 'report.json', report)
            manifest = {'run_id': ident, 'report_sha256': sha(folder / 'report.json'),
                'input_sha256': sha(folder / 'input.json'), 'config_sha256': cfg.sha256,
                'candidate_freeze_sha256': FREEZE_SHA256, 'release_status': STATUS,
                'demo_candidate': 'V6 Structured provisional', 'selected_final_model': None}
            write_new(folder / 'manifest.json', manifest)
            return {'run_id': ident, 'manifest': manifest, 'report': report}
        except HTTPException:
            raise
        except (ValueError, RuntimeError, OSError, KeyError):
            raise HTTPException(503, 'runtime_failed_no_mock_fallback') from None
        finally:
            busy.release()

    @app.get('/api/preview/export/{run_id}')
    def export(run_id: str):
        if len(run_id) != 32 or any(c not in '0123456789abcdef' for c in run_id):
            raise HTTPException(404, 'unknown_run')
        folder = root / run_id
        try:
            unlinked(folder)
            for name in ('manifest.json', 'report.json', 'input.json'):
                unlinked(folder / name)
            manifest = json.loads((folder / 'manifest.json').read_bytes())
            if any(sha(folder / name) != manifest[key] for name, key in
                   [('report.json', 'report_sha256'), ('input.json', 'input_sha256')]):
                raise ValueError('archive_drift')
            reviews = []
            for p in sorted(folder.glob('review-*.json')):
                unlinked(p)
                row = json.loads(p.read_bytes())
                if row['report_sha256'] != manifest['report_sha256'] or row['version'] != len(reviews)+1:
                    raise ValueError('review_binding_drift')
                reviews.append(row)
            return {'manifest': manifest, 'input': json.loads((folder / 'input.json').read_bytes()),
                'report': json.loads((folder / 'report.json').read_bytes()), 'assessments': reviews,
                'review_audit_boundary': 'APPEND_ONLY_VIA_API_NOT_TAMPERPROOF_AGAINST_FILESYSTEM_OWNER',
                'operational_acceptance': 'NOT_GRANTED', 'research_gold': False}
        except FileNotFoundError:
            raise HTTPException(404, 'unknown_run') from None
        except (ValueError, KeyError, OSError):
            raise HTTPException(409, 'archive_integrity_failed') from None

    return app


if __name__ == '__main__':
    import uvicorn
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8772)
    parser.add_argument('--archive-root', type=Path)
    args = parser.parse_args()
    uvicorn.run(build_app(args.archive_root), host='127.0.0.1', port=args.port, access_log=False)
