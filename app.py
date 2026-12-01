"""
Server Web Python untuk EduFuzzy Studio (Multi-Studi Kasus & Custom Builder).

Menggunakan Flask sebagai framework utama, dengan fallback server HTTP bawaan Python
apabila Flask tidak tersedia.
"""

from __future__ import annotations

import json
import mimetypes
import os
from pathlib import Path
from typing import Any

from fuzzy_engine import (
    generate_auto_rules,
    generate_default_sets,
    get_all_case_studies,
    get_case_study,
    load_custom_cases,
    normalize_custom_case,
    run_case_inference,
    save_custom_cases,
)

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"


def handle_evaluate(data: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    inline_case = data.get("case_study")
    if isinstance(inline_case, dict):
        try:
            case_study = normalize_custom_case(inline_case)
        except (TypeError, ValueError) as exc:
            return 400, {"error": str(exc)}
    else:
        case_id = str(data.get("case_id", "beasiswa"))
        case_study = get_case_study(case_id)
        if case_study is None:
            return 404, {"error": f"Studi kasus '{case_id}' tidak ditemukan."}

    values = data.get("values")
    if not isinstance(values, dict):
        # Kompatibilitas mundur jika payload langsung mengirim ipk/penghasilan/prestasi
        values = {
            k: v
            for k, v in data.items()
            if k not in {"case_id", "case_study"}
        }

    try:
        result = run_case_inference(case_study, values)
    except (TypeError, ValueError) as exc:
        return 400, {"error": f"Input numerik tidak valid: {exc}"}

    return 200, result


def handle_create_case(data: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    try:
        new_case = normalize_custom_case(data)
    except (TypeError, ValueError) as exc:
        return 400, {"error": str(exc)}

    existing = [c for c in load_custom_cases() if c["id"] != new_case["id"]]
    existing.append(new_case)
    save_custom_cases(existing)
    return 201, {"case": new_case, "cases": get_all_case_studies()}


def handle_delete_case(case_id: str) -> tuple[int, dict[str, Any]]:
    existing = load_custom_cases()
    filtered = [c for c in existing if c["id"] != case_id]
    if len(filtered) == len(existing):
        return 404, {"error": "Studi kasus kustom tidak ditemukan atau merupakan bawaan sistem."}
    save_custom_cases(filtered)
    return 200, {"deleted": case_id, "cases": get_all_case_studies()}


def handle_preview_rules(data: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    try:
        normalized = normalize_custom_case(
            {
                "name": data.get("name") or "Preview Studi Kasus",
                "inputs": data.get("inputs", []),
                "output": data.get("output", {}),
            }
        )
        # Re-generate fresh auto rules using direction hints
        auto_rules = generate_auto_rules(normalized["inputs"], normalized["output"]["sets"])
        normalized["rules"] = auto_rules
        return 200, {"case": normalized}
    except (TypeError, ValueError) as exc:
        return 400, {"error": str(exc)}


def create_flask_app():
    from flask import Flask, jsonify, render_template, request

    app = Flask(
        __name__,
        template_folder=str(TEMPLATES_DIR),
        static_folder=str(STATIC_DIR),
    )

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/cases")
    def api_get_cases():
        return jsonify({"cases": get_all_case_studies()})

    @app.post("/api/cases")
    def api_create_case():
        data = request.get_json(silent=True) or {}
        status, payload = handle_create_case(data)
        return jsonify(payload), status

    @app.post("/api/cases/preview-rules")
    def api_preview_rules():
        data = request.get_json(silent=True) or {}
        status, payload = handle_preview_rules(data)
        return jsonify(payload), status

    @app.delete("/api/cases/<case_id>")
    def api_delete_case(case_id: str):
        status, payload = handle_delete_case(case_id)
        return jsonify(payload), status

    @app.post("/api/evaluate")
    def api_evaluate():
        data = request.get_json(silent=True) or {}
        status, payload = handle_evaluate(data)
        return jsonify(payload), status

    @app.get("/api/health")
    def api_health():
        return jsonify({"status": "ok", "engine": "python-mamdani-studio"})

    return app


def run_stdlib_fallback(host: str, port: int) -> None:
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class FuzzyHandler(BaseHTTPRequestHandler):
        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_file(self, file_path: Path) -> None:
            if not file_path.is_file():
                self.send_error(404, "File tidak ditemukan")
                return
            ext_mime = {
                ".html": "text/html",
                ".css": "text/css",
                ".js": "application/javascript",
                ".json": "application/json",
            }
            mime_type = ext_mime.get(file_path.suffix.lower())
            if not mime_type:
                mime_type, _ = mimetypes.guess_type(str(file_path))
            data = file_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", f"{mime_type or 'application/octet-stream'}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            return json.loads(raw.decode("utf-8"))

        def do_GET(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0]
            if path == "/":
                self._send_file(TEMPLATES_DIR / "index.html")
            elif path == "/api/cases":
                self._send_json(200, {"cases": get_all_case_studies()})
            elif path == "/api/health":
                self._send_json(200, {"status": "ok", "engine": "python-mamdani-stdlib"})
            elif path.startswith("/static/"):
                rel = path.removeprefix("/static/")
                target = (STATIC_DIR / rel).resolve()
                if STATIC_DIR.resolve() not in target.parents:
                    self.send_error(403, "Forbidden")
                    return
                self._send_file(target)
            else:
                self.send_error(404, "Not Found")

        def do_POST(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0]
            try:
                data = self._read_json()
            except (json.JSONDecodeError, UnicodeDecodeError):
                self._send_json(400, {"error": "Payload JSON tidak valid."})
                return

            if path == "/api/evaluate":
                status, payload = handle_evaluate(data)
                self._send_json(status, payload)
            elif path == "/api/cases":
                status, payload = handle_create_case(data)
                self._send_json(status, payload)
            elif path == "/api/cases/preview-rules":
                status, payload = handle_preview_rules(data)
                self._send_json(status, payload)
            else:
                self.send_error(404, "Not Found")

        def do_DELETE(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0]
            if path.startswith("/api/cases/"):
                case_id = path.removeprefix("/api/cases/")
                status, payload = handle_delete_case(case_id)
                self._send_json(status, payload)
            else:
                self.send_error(404, "Not Found")

    server = ThreadingHTTPServer((host, port), FuzzyHandler)
    print(f"[EduFuzzy] Berjalan di http://{host}:{port} (mode Python stdlib http.server)")
    server.serve_forever()


try:
    app = create_flask_app()
except ImportError:
    app = None


if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))

    if app is not None:
        print(f"[EduFuzzy] Berjalan di http://{host}:{port} (mode Flask)")
        app.run(host=host, port=port, debug=False)
    else:
        print("[Info] Paket 'flask' belum terpasang. Menggunakan server bawaan Python...")
        run_stdlib_fallback(host, port)
