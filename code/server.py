from __future__ import annotations

import io
import http.server
import json
import socketserver
import subprocess
import sys
from email.parser import BytesParser
from email.policy import default as email_policy
from http import HTTPStatus
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from custom_artwork import MAX_UPLOAD_BYTES, save_custom_artwork
from display_controller import (
    cancel_override,
    create_schedule,
    delete_schedule,
    list_schedules,
    remove_artwork_references,
    resolve_display,
    set_temporary_override,
)
from gallery_library import build_library, delete_artwork, update_artwork_metadata
from gallery_thumbnails import thumbnail_path
from greeting_card import render_card_front
from presentation_manager import apply_presentation
from display_settings import load_display_settings, save_display_settings
from reliability import create_backup, create_diagnostics, health_report
from import_birdnet import import_zip
from compose import compose
from art_style_rotation import get_style
from artwork_store import publish_artwork
from generation_settings import load_settings, save_settings
from production_pipeline import status as generation_status, send_artwork_to_frame
from bird_sessions import current_session, day_session
from manual_sightings import add_sighting, delete_sighting
from almanac import almanac
from visitor_leaderboard import leaderboard, species_history
from bird_catalog import catalogue, record_birds
from bird_images import (
    BIRD_OVERRIDE_MAX_BYTES,
    mirror_tile_path,
    restore_tile_override,
    save_tile_override,
)
from mirror_birds import mirror_birds
from mirror_panel import build_mirror_panel
from display import build_display_page
PORT = 8000

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_FOLDER = PROJECT_ROOT / "output"


class ReusableTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(OUTPUT_FOLDER), **kwargs)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        route = parsed.path
        if route == "/api/ping":
            self.send_json({"ok": True})
            return
        if route == "/api/display":
            self.send_json(resolve_display())
            return
        if route == "/api/schedules":
            self.send_json({"schedules": list_schedules()})
            return
        if route == "/api/library/card-front.jpg":
            artwork_id = (parse_qs(parsed.query).get("id") or [""])[0].strip()
            if not artwork_id:
                self.send_error(HTTPStatus.BAD_REQUEST, "Artwork ID is required")
                return
            try:
                body = render_card_front(artwork_id)
            except ValueError as error:
                self.send_error(HTTPStatus.NOT_FOUND, str(error))
                return
            except OSError:
                self.send_error(HTTPStatus.UNPROCESSABLE_ENTITY, "Unable to read the archived image")
                return
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + quote(artwork_id, safe="") + "-card.jpg")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if route == "/api/library/thumbnail":
            artwork_id = (parse_qs(parsed.query).get("id") or [""])[0].strip()
            if not artwork_id:
                self.send_error(HTTPStatus.BAD_REQUEST, "Artwork ID is required")
                return
            try:
                body = thumbnail_path(artwork_id).read_bytes()
            except ValueError as error:
                self.send_error(HTTPStatus.NOT_FOUND, str(error))
                return
            except OSError as error:
                self.send_error(HTTPStatus.BAD_GATEWAY, str(error))
                return
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "public, max-age=604800")
            self.end_headers()
            self.wfile.write(body)
            return
        if route == "/api/library":
            self.send_json(build_library())
            return
        if route == "/api/display/settings":
            self.send_json(load_display_settings())
            return
        if route == "/api/generation":
            self.send_json(generation_status())
            return
        if route == "/api/birds/current":
            try:
                session = current_session()
                record_birds(session.get("birds", []))
                self.send_json(session)
            except (ValueError, OSError) as error:
                self.send_json({"error": str(error)}, HTTPStatus.BAD_GATEWAY)
            return
        if route == "/api/birds/day":
            value = (parse_qs(parsed.query).get("date") or [""])[0]
            if not value:
                self.send_json({"error": "A date is required."}, HTTPStatus.BAD_REQUEST)
                return
            try:
                session = day_session(value)
                record_birds(session.get("birds", []))
                self.send_json(session)
            except ValueError as error:
                self.send_json({"error": str(error)}, HTTPStatus.BAD_REQUEST)
            except OSError as error:
                self.send_json({"error": str(error)}, HTTPStatus.BAD_GATEWAY)
            return
        if route == "/api/birds/almanac":
            self.send_json(almanac())
            return
        if route == "/api/birds/leaderboard":
            period = (parse_qs(parsed.query).get("period") or ["30"])[0]
            try:
                self.send_json(leaderboard(period))
            except ValueError as error:
                self.send_json({"error": str(error)}, HTTPStatus.BAD_REQUEST)
            return
        if route == "/api/birds/catalog":
            try:
                self.send_json(catalogue())
            except (ValueError, OSError) as error:
                self.send_json({"error": str(error)}, HTTPStatus.BAD_GATEWAY)
            return
        if route == "/api/birds/profile":
            query = parse_qs(parsed.query)
            name = (query.get("name") or [""])[0].strip()
            scientific = (query.get("scientific") or [""])[0].strip()
            if not name or len(name) > 90 or len(scientific) > 120:
                self.send_json({"error": "A valid bird name is required."}, HTTPStatus.BAD_REQUEST)
                return
            try:
                birds = catalogue()["birds"]
                bird = next((item for item in birds if
                             ((scientific and item["scientific_name"].casefold() == scientific.casefold())
                              or (not scientific and item["name"].casefold() == name.casefold()))), None)
                if bird is None:
                    self.send_json({"error": "Bird not found in the field guide."}, HTTPStatus.NOT_FOUND)
                    return
                self.send_json({"bird": bird, "history": species_history(bird["name"], bird["scientific_name"])})
            except (ValueError, OSError) as error:
                self.send_json({"error": str(error)}, HTTPStatus.BAD_GATEWAY)
            return
        if route == "/api/mirror/birds":
            raw_limit = (parse_qs(parsed.query).get("limit") or ["16"])[0]
            try:
                payload = mirror_birds(limit=int(raw_limit))
            except (ValueError, OSError) as error:
                self.send_json({"error": str(error)}, HTTPStatus.BAD_GATEWAY)
                return
            host = self.headers.get("Host", "birdcanvas.local:8000")
            for bird in payload.get("birds", []):
                image_url = str(bird.get("image_url", ""))
                if image_url.startswith("/"):
                    bird["image_url"] = f"http://{host}{image_url}"
            self.send_json(payload)
            return
        if route == "/api/mirror/bird-image":
            query = parse_qs(parsed.query)
            name = (query.get("name") or [""])[0].strip()
            scientific = (query.get("scientific") or [""])[0].strip()
            if not name:
                self.send_error(HTTPStatus.BAD_REQUEST, "Bird name is required")
                return
            try:
                path = mirror_tile_path(name, scientific)
                body = path.read_bytes()
            except (ValueError, OSError) as error:
                self.send_error(HTTPStatus.BAD_GATEWAY, str(error))
                return
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "public, max-age=86400")
            self.end_headers()
            self.wfile.write(body)
            return
        if route == "/api/mirror/panel.jpg":
            query = parse_qs(parsed.query)
            try:
                path = build_mirror_panel(
                    limit=int((query.get("limit") or ["16"])[0]),
                    width=int((query.get("width") or ["1200"])[0]),
                    height=int((query.get("height") or ["900"])[0]),
                    columns=int((query.get("columns") or ["4"])[0]),
                )
                body = path.read_bytes()
            except (ValueError, OSError) as error:
                self.send_error(HTTPStatus.BAD_GATEWAY, str(error))
                return
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(body)
            return
        if route == "/api/health":
            self.send_json(health_report(resolve_display()))
            return
        if route.startswith("/downloads/"):
            filename = route.removeprefix("/downloads/")
            path = PROJECT_ROOT / "backups" / filename
            if not path.exists() or not path.is_file():
                self.send_error(404)
                return
            body = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", f'attachment; filename="{path.name}"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def do_POST(self) -> None:
        route = urlparse(self.path).path
        try:
            if route == "/api/backup":
                path = create_backup()
                self.send_json({"ok": True, "download_url": f"/downloads/{path.name}"})
                return
            if route == "/api/diagnostics":
                path = create_diagnostics(resolve_display())
                self.send_json({"ok": True, "download_url": f"/downloads/{path.name}"})
                return
            if route == "/api/display/settings":
                payload = self.read_json_body()
                self.send_json({"ok": True, "settings": save_display_settings(payload)})
                return
            if route == "/api/generation/settings":
                self.send_json({"ok": True, "settings": save_settings(self.read_json_body())})
                return
            if route == "/api/generation/now":
                subprocess.Popen([sys.executable, str(PROJECT_ROOT / "code/production_job.py"), "--now"],
                                 cwd=PROJECT_ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.send_json({"ok": True, "message": "Generation requested. Check system status for completion."})
                return
            if route == "/api/generation/style-test":
                payload = self.read_json_body()
                chosen = get_style(str(payload.get("style", "Geometric abstraction")))
                subprocess.Popen(
                    [sys.executable, str(PROJECT_ROOT / "code/production_job.py"),
                     "--style-test", chosen["name"]],
                    cwd=PROJECT_ROOT,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                self.send_json({
                    "ok": True,
                    "style": chosen["name"],
                    "message": "Style test requested. Existing bird observations will be reused; the daily schedule is unchanged.",
                })
                return
            if route == "/api/override":
                payload = self.read_json_body()
                self.send_json(set_temporary_override(str(payload.get("artwork_id", "")), int(payload.get("duration_minutes", 0))))
                return
            if route == "/api/override/cancel":
                self.send_json(cancel_override())
                return
            if route == "/api/birds/sightings":
                payload = self.read_json_body()
                result = add_sighting(str(payload.get("name", "")), str(payload.get("scientific_name", "")))
                self.send_json({"ok": True, **result}, HTTPStatus.CREATED if not result["duplicate"] else HTTPStatus.OK)
                return
            if route == "/api/birds/sightings/delete":
                payload = self.read_json_body()
                delete_sighting(str(payload.get("id", "")))
                self.send_json({"ok": True})
                return
            if route == "/api/birds/illustration":
                self.handle_bird_illustration_upload()
                return
            if route == "/api/birds/illustration/regenerate":
                from field_guide_generation import queue_regeneration
                payload = self.read_json_body()
                queue_regeneration(str(payload.get("name", "")).strip(),
                                   str(payload.get("scientific", "")).strip())
                self.send_json({"ok": True, "message": "Queued for the next field-guide generation check."})
                return
            if route == "/api/birds/illustration/restore":
                payload = self.read_json_body()
                name = str(payload.get("name", "")).strip()
                scientific = str(payload.get("scientific", "")).strip()
                if not name:
                    raise ValueError("Bird name is required.")
                restored = restore_tile_override(name, scientific)
                self.send_json({"ok": True, "restored": restored})
                return
            if route == "/api/upload":
                self.handle_upload()
                return
            if route == "/api/birdnet/upload":
                self.handle_birdnet_upload()
                return
            if route == "/api/birdnet/generate":
                self.handle_birdnet_generate()
                return    
            if route == "/api/schedules":
                payload = self.read_json_body()
                schedule = create_schedule(str(payload.get("artwork_id", "")), str(payload.get("starts_at", "")), str(payload.get("ends_at", "")))
                self.send_json({"ok": True, "schedule": schedule}, HTTPStatus.CREATED)
                return
            if route == "/api/schedules/delete":
                payload = self.read_json_body()
                delete_schedule(str(payload.get("schedule_id", "")))
                self.send_json({"ok": True})
                return
            if route in {"/api/artwork/update", "/api/custom/update"}:
                payload = self.read_json_body()
                manifest = update_artwork_metadata(
                    str(payload.get("artwork_id", "")),
                    title=payload.get("title") if "title" in payload else None,
                    favourite=payload.get("favourite") if "favourite" in payload else None,
                    hidden=payload.get("hidden") if "hidden" in payload else None,
                    notes=payload.get("notes") if "notes" in payload else None,
                )
                self.send_json({"ok": True, "artwork": manifest})
                return
            if route == "/api/artwork/presentation":
                payload = self.read_json_body()
                result = apply_presentation(
                    str(payload.get("artwork_id", "")),
                    str(payload.get("mode", "auto")),
                )
                self.send_json({"ok": True, **result})
                return
            if route == "/api/artwork/send-to-frame":
                payload = self.read_json_body()
                result = send_artwork_to_frame(str(payload.get("artwork_id", "")))
                self.send_json({"ok": True, **result})
                return
            if route in {"/api/artwork/delete", "/api/custom/delete"}:
                payload = self.read_json_body()
                artwork_id = str(payload.get("artwork_id", "")).strip()
                if not artwork_id:
                    raise ValueError("Artwork ID is required.")

                active_display = resolve_display()
                active_artwork = active_display.get("artwork")
                active_id = (
                    str(active_artwork.get("id", "")).strip()
                    if isinstance(active_artwork, dict)
                    else ""
                )
                if active_id == artwork_id:
                    raise ValueError(
                        "This artwork is currently being displayed. "
                        "Display another artwork before deleting it."
                    )

                remove_artwork_references(artwork_id)
                deleted = delete_artwork(artwork_id)
                self.send_json({
                    "ok": True,
                    "deleted": {
                        "id": deleted["id"],
                        "title": deleted["title"],
                    },
                    "library": deleted["library"],
                })
                return
        except (ValueError, TypeError, OSError, RuntimeError) as error:
            self.send_json({"error": str(error)}, HTTPStatus.BAD_REQUEST)
            return

        self.send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

    def handle_bird_illustration_upload(self) -> None:
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            raise ValueError("No replacement image was received.")
        if content_length > BIRD_OVERRIDE_MAX_BYTES + 1024 * 1024:
            self.send_json(
                {"error": "Replacement image must be 10 MB or smaller."},
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
            )
            return

        content_type = self.headers.get("Content-Type", "")
        if not content_type.startswith("multipart/form-data"):
            raise ValueError("Upload must use multipart form data.")

        form = self.read_multipart(content_length, content_type)
        image_field = form.get("image")
        if image_field is None:
            raise ValueError("Choose an image to upload.")

        name = self.form_text(form, "name", "").strip()
        scientific = self.form_text(form, "scientific", "").strip()
        if not name:
            raise ValueError("Bird name is required.")

        info = save_tile_override(
            name,
            scientific,
            image_field.get_payload(decode=True),
            filename=image_field.get_filename() or "",
        )
        self.send_json(
            {
                "ok": True,
                "bird": {
                    "name": name,
                    "scientific_name": scientific,
                    "overridden": True,
                    "artist": info.get("artist", ""),
                },
            },
            HTTPStatus.CREATED,
        )

    def handle_upload(self) -> None:
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            raise ValueError("No upload was received.")
        if content_length > MAX_UPLOAD_BYTES + 1024 * 1024:
            self.send_json({"error": "The upload is larger than the 20 MB limit."}, HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            return
        content_type = self.headers.get("Content-Type", "")
        if not content_type.startswith("multipart/form-data"):
            raise ValueError("Upload must use multipart form data.")

        form = self.read_multipart(content_length, content_type)
        image_field = form.get("image")
        if image_field is None:
            raise ValueError("Choose an image to upload.")

        manifest = save_custom_artwork(
            file_stream=io.BytesIO(image_field.get_payload(decode=True)),
            filename=image_field.get_filename() or "upload",
            content_type=image_field.get_content_type(),
            title=self.form_text(form, "title", "Custom artwork"),
        )
        display = None
        if self.form_text(form, "show_now", "false").lower() == "true":
            display = set_temporary_override(manifest["id"], int(self.form_text(form, "duration_minutes", "0")))
        self.send_json({"ok": True, "artwork": manifest, "display": display}, HTTPStatus.CREATED)
    def handle_birdnet_upload(self) -> None:
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            raise ValueError("No upload was received.")
        if content_length > 20 * 1024 * 1024:
            raise ValueError("BirdNET ZIP must be smaller than 20 MB.")

        content_type = self.headers.get("Content-Type", "")
        if not content_type.startswith("multipart/form-data"):
            raise ValueError("Upload must use multipart form data.")

        form = self.read_multipart(content_length, content_type)
        zip_field = form.get("zip_file")
        if zip_field is None:
            raise ValueError("Choose a BirdNET ZIP file.")

        uploads = PROJECT_ROOT / "data/uploads"
        uploads.mkdir(parents=True, exist_ok=True)

        zip_path = uploads / Path(zip_field.get_filename() or "birdnet.zip").name

        with zip_path.open("wb") as output:
            output.write(zip_field.get_payload(decode=True))

        result = import_zip(
            zip_path=zip_path,
            output_path=PROJECT_ROOT / "data/today.json",
            threshold=0.5,
        )

        self.send_json(
            {
                "ok": True,
                "result": result,
                "generated": False,
                "message": "BirdNET detections imported successfully.",
            },
            HTTPStatus.CREATED,
        )
    def handle_birdnet_generate(self) -> None:
        result = compose()
        if not result:
            raise ValueError("No birds available for artwork.")
        publish_artwork(Path(result['output']), datetime.now().date().isoformat(),
                        result['birds'], result['brief'], edition='manual',
                        generation=result.get('generation'))
        build_display_page()

        self.send_json(
            {
                "ok": True,
                "message": "Today's BirdCanvas artwork has been generated.",
            }
        )    

    def read_multipart(self, content_length: int, content_type: str) -> dict:
        if content_length <= 0 or content_length > MAX_UPLOAD_BYTES + 1024 * 1024:
            raise ValueError("Invalid upload size")
        raw = self.rfile.read(content_length)
        message = BytesParser(policy=email_policy).parsebytes(
            b"MIME-Version: 1.0\r\nContent-Type: " + content_type.encode('ascii') + b"\r\n\r\n" + raw)
        if not message.is_multipart():
            raise ValueError("Invalid multipart upload")
        return {part.get_param('name', header='content-disposition'): part
                for part in message.iter_parts() if part.get_param('name', header='content-disposition')}

    @staticmethod
    def form_text(form: dict, name: str, fallback: str) -> str:
        field = form.get(name)
        return field.get_content() if field else fallback

    def read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        try:
            value = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError as error:
            raise ValueError("Invalid JSON request.") from error
        if not isinstance(value, dict):
            raise ValueError("Request must be a JSON object.")
        return value

    def send_json(self, value: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def start_server() -> None:
    try:
        with ReusableTCPServer(("", PORT), Handler) as httpd:
            print("\nGalleryOS is running.")
            print(f"Display: http://localhost:{PORT}")
            print(f"Phone control: http://localhost:{PORT}/control/")
            print(f"Library: http://localhost:{PORT}/gallery/\n")
            print("Press Ctrl+C to stop.")
            httpd.serve_forever()
    except OSError as error:
        if error.errno == 98:
            print(f"\nGalleryOS server already appears to be running on port {PORT}.\n")
        else:
            raise


if __name__ == "__main__":
    start_server()
