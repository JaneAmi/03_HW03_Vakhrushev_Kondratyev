"""Optional: upload a run folder to S3-compatible Object Storage (e.g. Nebius).

Enabled only when ``ARTIFACT_S3_BUCKET`` is set. Non-fatal by design: any failure
is logged and the pipeline continues with local-only artifacts, so a missing
bucket never breaks a run.

Env:
    ARTIFACT_S3_BUCKET     target bucket (required to enable upload)
    ARTIFACT_S3_PREFIX     key prefix (default: "runs")
    AWS_ENDPOINT_URL       S3 endpoint (Nebius: https://storage.eu-north1.nebius.cloud)
    AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY   credentials
"""
from __future__ import annotations

import os
from pathlib import Path


def upload_run_to_s3(run_dir: Path, run_config: dict) -> str | None:
    """Upload ``run_dir`` recursively to S3. Returns the s3:// URI or None."""
    bucket = os.environ.get("ARTIFACT_S3_BUCKET")
    if not bucket:
        return None

    prefix = os.environ.get("ARTIFACT_S3_PREFIX", "runs").strip("/")
    base_key = f"{prefix}/{run_config['run_id']}" if prefix else run_config["run_id"]
    uri = f"s3://{bucket}/{base_key}/"

    try:
        import boto3

        session = boto3.session.Session()
        client = session.client("s3", endpoint_url=os.environ.get("AWS_ENDPOINT_URL") or None)

        run_dir = Path(run_dir)
        count = 0
        for path in run_dir.rglob("*"):
            if path.is_file():
                key = f"{base_key}/{path.relative_to(run_dir).as_posix()}"
                client.upload_file(str(path), bucket, key)
                count += 1
        print(f"[storage] uploaded {count} files to {uri}")
        return uri
    except Exception as exc:  # noqa: BLE001 -- upload is best-effort
        print(f"[storage] S3 upload skipped ({type(exc).__name__}: {exc}); keeping local artifacts")
        return None
