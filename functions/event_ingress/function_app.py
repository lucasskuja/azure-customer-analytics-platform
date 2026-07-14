import hashlib
import json
import logging
import os
import uuid
from datetime import UTC, datetime

import azure.functions as func
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient, ContentSettings

app = func.FunctionApp(http_auth_level=func.AuthLevel.FUNCTION)


def _blob_service() -> BlobServiceClient:
    account_url = os.environ["RAW_STORAGE_ACCOUNT_URL"]
    return BlobServiceClient(account_url=account_url, credential=DefaultAzureCredential())


@app.route(route="events/{domain}", methods=["POST"])
def ingest_event(req: func.HttpRequest) -> func.HttpResponse:
    domain = req.route_params.get("domain", "unknown").lower()
    if domain not in {"subscription", "engagement"}:
        return func.HttpResponse("Unsupported domain", status_code=400)

    try:
        payload = req.get_json()
    except ValueError:
        return func.HttpResponse("Request body must be valid JSON", status_code=400)

    event_id = str(payload.get("event_id", "")).strip()
    event_type = str(payload.get("event_type", "")).strip()
    occurred_at = str(payload.get("occurred_at", "")).strip()
    if not event_id or not event_type or not occurred_at:
        return func.HttpResponse("event_id, event_type, and occurred_at are required", status_code=422)

    now = datetime.now(UTC)
    correlation_id = req.headers.get("x-correlation-id", str(uuid.uuid4()))
    safe_event_id = hashlib.sha256(event_id.encode("utf-8")).hexdigest()
    blob_name = (
        f"{domain}/event/ingest_date={now:%Y-%m-%d}/"
        f"hour={now:%H}/event_id={safe_event_id}.json"
    )
    envelope = {
        "payload": payload,
        "_meta": {
            "correlation_id": correlation_id,
            "ingested_at_utc": now.isoformat(),
            "source_event_id_hash": safe_event_id,
        },
    }

    _blob_service().get_blob_client(container="raw", blob=blob_name).upload_blob(
        json.dumps(envelope, separators=(",", ":")),
        overwrite=False,
        content_settings=ContentSettings(content_type="application/json"),
    )
    logging.info(
        "Accepted domain=%s event_type=%s correlation_id=%s",
        domain,
        event_type,
        correlation_id,
    )
    return func.HttpResponse(
        json.dumps({"status": "accepted", "correlation_id": correlation_id}),
        status_code=202,
        mimetype="application/json",
    )

