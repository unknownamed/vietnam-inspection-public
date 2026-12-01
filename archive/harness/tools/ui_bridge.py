"""JSON-lines UI QA bridge. No socket listener, model, GPU or external client.

Only the explicitly created temporary app is exercised through TestClient's ASGI
transport. The parent closes stdin (or sends ``op=close``) to remove all test data.
Standard output is reserved for protocol messages; diagnostics disclose types only.
"""

from __future__ import annotations

import base64
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit


BASE_URL = "http://127.0.0.1:42420"
ROOT = Path(__file__).resolve().parent.parent
MAX_PROTOCOL_LINE = 64 * 1024 * 1024
PROTOCOL_OUT = sys.stdout


def emit(message: dict) -> None:
    PROTOCOL_OUT.write(json.dumps(message, ensure_ascii=False) + "\n")
    PROTOCOL_OUT.flush()


def response_message(request_id, status: int, headers: dict, body: bytes) -> dict:
    return {
        "id": request_id,
        "status": status,
        "headers": headers,
        "body_base64": base64.b64encode(body).decode("ascii"),
    }


def main() -> int:
    sys.path.insert(0, str(ROOT))
    # These imports and all app calls are prevented from writing protocol output.
    with redirect_stdout(sys.stderr):
        from fastapi.testclient import TestClient
        from PIL import Image
        from mnc_harness.api import create_app

    with TemporaryDirectory(prefix="mnc-ui-qa-") as test_root:
        with redirect_stdout(sys.stderr):
            app = create_app(Path(test_root))
            client = TestClient(app, base_url=BASE_URL)
        try:
            with redirect_stdout(sys.stderr):
                client.__enter__()
            emit({"ready": True, "model_execution": False, "gpu_execution": False, "listener": False})
            while True:
                line = sys.stdin.readline(MAX_PROTOCOL_LINE + 1)
                if not line:
                    break
                request_id = None
                try:
                    if len(line) > MAX_PROTOCOL_LINE:
                        raise ValueError("protocol_size")
                    message = json.loads(line)
                    request_id = message.get("id")
                    operation = message.get("op", "request")
                    if operation == "close":
                        emit(response_message(request_id, 200, {}, b""))
                        break
                    if operation == "fixture":
                        target = io.BytesIO()
                        # A uniform synthetic image contains no defect or prediction.
                        Image.new("RGB", (80, 60), (162, 174, 179)).save(target, format="PNG")
                        emit(response_message(request_id, 200, {"content-type": "image/png"}, target.getvalue()))
                        continue
                    if operation != "request":
                        raise ValueError("protocol_operation")
                    path = message.get("path", "")
                    parts = urlsplit(path)
                    if (not isinstance(path, str) or not path.startswith("/api/")
                            or parts.scheme or parts.netloc):
                        raise ValueError("local_api_path_required")
                    method = str(message.get("method", "GET")).upper()
                    if method not in {"GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS", "HEAD"}:
                        raise ValueError("protocol_method")
                    headers = message.get("headers", {})
                    if not isinstance(headers, dict):
                        raise ValueError("protocol_headers")
                    body = base64.b64decode(message.get("body_base64", ""), validate=True)
                    with redirect_stdout(sys.stderr):
                        response = client.request(method, path, headers=headers, content=body)
                    emit(response_message(request_id, response.status_code, dict(response.headers), response.content))
                except Exception as error:
                    # Do not print request bodies, user text, headers, URLs or paths.
                    sys.stderr.write(f"ui_bridge request_failed: {type(error).__name__}\n")
                    sys.stderr.flush()
                    emit({"id": request_id, "error": "bridge_request_failed", "error_type": type(error).__name__})
        finally:
            with redirect_stdout(sys.stderr):
                client.__exit__(None, None, None)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        sys.stderr.write(f"ui_bridge failed: {type(error).__name__}\n")
        raise SystemExit(1) from None
