"""Serve the synthetic W8 FastAPI adapter on loopback with optional review."""

from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path

import uvicorn

from api.w8_fastapi import ROOT, build_app
from egis_soc.w8_auth import ReviewIdentity, ReviewSessions


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8769)
    parser.add_argument("--review-dir", type=Path,
                        help="Existing owner-protected directory outside the repository")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    identity = ReviewIdentity.from_environment()
    sessions = ReviewSessions(identity) if identity is not None else None
    configured = os.environ.get("EGIS_REVIEW_DIR")
    review_dir = args.review_dir or (Path(configured) if configured else None)
    if (sessions is None) != (review_dir is None):
        raise ValueError("review_credentials_and_directory_required_together")
    if review_dir is not None:
        if os.name != "nt":
            raise ValueError("windows_owner_review_directory_required")
        checked = subprocess.run(
            ["powershell", "-NoProfile", "-File",
             str(ROOT / "scripts" / "w8_review_dir.ps1"),
             "-Check", "-Path", str(review_dir)],
            capture_output=True, text=True, check=False,
        )
        if checked.returncode != 0:
            raise ValueError("review_directory_acl_check_failed")
    uvicorn.run(build_app(sessions=sessions, review_directory=review_dir),
                host="127.0.0.1", port=args.port, access_log=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
