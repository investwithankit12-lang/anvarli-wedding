"""
api/index.py — Vercel Serverless Handler for OCCASIOS
Uses Supabase (PostgreSQL + Storage) instead of local SQLite.
Handles all /api/* routes including admin CRUD, file uploads, and enquiries.

Environment variables required (set in Vercel Dashboard → Settings → Environment Variables):
  SUPABASE_URL               — e.g. https://xxxx.supabase.co
  SUPABASE_SERVICE_ROLE_KEY  — service role secret key (server-side only, never expose)
  SUPABASE_STORAGE_BUCKET    — storage bucket name, default: "uploads"
"""

from http.server import BaseHTTPRequestHandler
import json
import os
import urllib.parse
import time
import uuid
import base64
import io
import csv
import traceback

# ---------------------------------------------------------------------------
# Lazy imports for heavy dependencies (avoid cold-start crash)
# ---------------------------------------------------------------------------
_bcrypt = None

def get_bcrypt():
    global _bcrypt
    if _bcrypt is None:
        import bcrypt
        _bcrypt = bcrypt
    return _bcrypt

# ---------------------------------------------------------------------------
# Supabase client (lazy-initialised so cold-start only pays once)
# ---------------------------------------------------------------------------
_sb = None

def get_supabase():
    global _sb
    if _sb is None:
        url = os.environ.get("SUPABASE_URL", "")
        key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
        if not url or not key:
            raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set.")
        from supabase import create_client
        _sb = create_client(url, key)
    return _sb

BUCKET = os.environ.get("SUPABASE_STORAGE_BUCKET", "uploads")
MAX_ATTEMPTS = 5
WINDOW_SECS  = 900   # 15 minutes lockout

# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------
def check_rate_limit(ip):
    sb = get_supabase()
    cutoff = time.time() - WINDOW_SECS
    res = sb.table("login_attempts") \
            .select("id, attempt_time") \
            .eq("ip", ip).eq("success", 0) \
            .gt("attempt_time", cutoff) \
            .execute()
    fails = len(res.data)
    if fails >= MAX_ATTEMPTS:
        last = max(r["attempt_time"] for r in res.data)
        remaining = int(WINDOW_SECS - (time.time() - last))
        return False, max(1, remaining)
    return True, 0

def record_attempt(ip, success):
    sb = get_supabase()
    sb.table("login_attempts").insert(
        {"ip": ip, "attempt_time": time.time(), "success": 1 if success else 0}
    ).execute()
    if success:
        sb.table("login_attempts").delete().eq("ip", ip).eq("success", 0).execute()

def verify_login(username, password, ip):
    allowed, wait = check_rate_limit(ip)
    if not allowed:
        mins = wait // 60 + 1
        return None, f"Too many failed login attempts. Locked out for {mins} more minutes."
    sb = get_supabase()
    res = sb.table("admin_users").select("password_hash").eq("username", username).execute()
    if not res.data:
        record_attempt(ip, False)
        return None, "Invalid username or password."
    ph = res.data[0]["password_hash"].encode()
    bcrypt_mod = get_bcrypt()
    if bcrypt_mod.checkpw(password.encode(), ph):
        record_attempt(ip, True)
        token = uuid.uuid4().hex + uuid.uuid4().hex
        now = time.time()
        sb.table("sessions").insert({
            "token": token, "username": username,
            "created_at": now, "expires_at": now + 86400 * 7
        }).execute()
        return token, None
    record_attempt(ip, False)
    return None, "Invalid username or password."

def validate_session(token):
    if not token:
        return None
    sb = get_supabase()
    res = sb.table("sessions").select("username, expires_at").eq("token", token).execute()
    if res.data and res.data[0]["expires_at"] > time.time():
        return res.data[0]["username"]
    return None

def destroy_session(token):
    if not token:
        return
    get_supabase().table("sessions").delete().eq("token", token).execute()

# ---------------------------------------------------------------------------
# File upload helper (Supabase Storage)
# ---------------------------------------------------------------------------
def upload_to_storage(file_bytes: bytes, filename: str, content_type: str) -> str:
    sb = get_supabase()
    unique_name = f"{int(time.time())}_{uuid.uuid4().hex[:8]}_{filename}"
    sb.storage.from_(BUCKET).upload(
        path=unique_name,
        file=file_bytes,
        file_options={"content-type": content_type, "upsert": "true"}
    )
    url = sb.storage.from_(BUCKET).get_public_url(unique_name)
    return url

# ---------------------------------------------------------------------------
# Content management helpers
# ---------------------------------------------------------------------------
def get_site_content(section=None):
    """Fetch site content from the site_content table."""
    sb = get_supabase()
    try:
        q = sb.table("site_content").select("*")
        if section:
            q = q.eq("section", section)
        q = q.eq("status", "published")
        return q.execute().data
    except Exception:
        return []

def get_testimonials(published_only=True):
    """Fetch testimonials."""
    sb = get_supabase()
    try:
        q = sb.table("testimonials").select("*")
        if published_only:
            q = q.eq("status", "published")
        return q.order("display_order").execute().data
    except Exception:
        return []

# ---------------------------------------------------------------------------
# Vercel handler class
# ---------------------------------------------------------------------------
class handler(BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        pass  # silence access log in serverless

    # ---- Utilities ---------------------------------------------------------
    def get_ip(self):
        fwd = self.headers.get("X-Forwarded-For")
        return fwd.split(",")[0].strip() if fwd else "127.0.0.1"

    def get_token(self):
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            return auth[7:].strip()
        cookie = self.headers.get("Cookie", "")
        for part in cookie.split(";"):
            part = part.strip()
            if part.startswith("session_token="):
                return part.split("=", 1)[1].strip()
        return None

    def require_auth(self):
        return validate_session(self.get_token())

    def read_json(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n <= 0:
                return {}
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return None

    def send_json(self, data, status=200, cookie=None):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def err(self, msg, status=400):
        self.send_json({"error": msg, "success": False}, status)

    # ---- OPTIONS (CORS pre-flight) -----------------------------------------
    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()

    # ---- GET ---------------------------------------------------------------
    def do_GET(self):
        try:
            self._handle_get()
        except Exception as e:
            traceback.print_exc()
            self.err(f"Internal server error: {str(e)}", 500)

    def _handle_get(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        sb = get_supabase()

        # Public: services list
        if path == "/api/services":
            rows = sb.table("services").select("*").order("id").execute().data
            self.send_json({"success": True, "services": rows})
            return

        # Public: gallery list (only published items)
        if path == "/api/gallery":
            try:
                rows = sb.table("gallery_items").select("*").order("display_order", desc=False).order("id").execute().data
            except Exception:
                rows = sb.table("gallery_items").select("*").order("id").execute().data
            # Filter to only published items (if status column exists)
            published = []
            for r in rows:
                status = r.get("status", "published")
                if status == "published":
                    published.append(r)
            self.send_json({"success": True, "gallery": published if published else rows})
            return

        # Public: locations list
        if path == "/api/locations":
            try:
                rows = sb.table("locations").select("*").eq("is_active", 1).order("display_order").execute().data
                self.send_json({"success": True, "locations": rows})
            except Exception:
                self.send_json({"success": True, "locations": []})
            return

        # Public: testimonials
        if path == "/api/testimonials":
            rows = get_testimonials(published_only=True)
            self.send_json({"success": True, "testimonials": rows})
            return

        # Public: site content
        if path == "/api/content":
            section = qs.get("section", [None])[0]
            rows = get_site_content(section=section)
            self.send_json({"success": True, "content": rows})
            return

        # Admin: check session
        if path == "/api/admin/me":
            username = self.require_auth()
            if not username:
                return self.err("Unauthorized", 401)
            self.send_json({"success": True, "username": username})
            return

        # Admin: dashboard stats
        if path == "/api/admin/stats":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            try:
                svc_count = len(sb.table("services").select("id").execute().data)
                gal_count = len(sb.table("gallery_items").select("id").execute().data)
                enq_count = len(sb.table("enquiries").select("id").execute().data)
                loc_count = len(sb.table("locations").select("id").execute().data)
                self.send_json({
                    "success": True,
                    "stats": {
                        "services": svc_count,
                        "gallery": gal_count,
                        "enquiries": enq_count,
                        "locations": loc_count,
                    }
                })
            except Exception:
                self.send_json({"success": True, "stats": {}})
            return

        # Admin: list services
        if path == "/api/admin/services":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            rows = sb.table("services").select("*").order("id").execute().data
            self.send_json({"success": True, "services": rows})
            return

        # Admin: list gallery (all items including drafts)
        if path == "/api/admin/gallery":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            try:
                rows = sb.table("gallery_items").select("*").order("display_order", desc=False).order("id").execute().data
            except Exception:
                rows = sb.table("gallery_items").select("*").order("id").execute().data
            self.send_json({"success": True, "gallery": rows})
            return

        # Admin: list locations
        if path == "/api/admin/locations":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            try:
                rows = sb.table("locations").select("*").order("display_order").execute().data
                self.send_json({"success": True, "locations": rows})
            except Exception:
                self.send_json({"success": True, "locations": []})
            return

        # Admin: enquiries (with optional search/status filter)
        if path == "/api/admin/enquiries":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            q = sb.table("enquiries").select("*")
            status_f = qs.get("status", [None])[0]
            search_f = qs.get("search", [None])[0]
            if status_f and status_f != "All":
                q = q.eq("status", status_f)
            rows = q.order("id", desc=True).execute().data
            if search_f:
                s = search_f.lower()
                rows = [r for r in rows if s in (r.get("name","") + r.get("phone","") +
                        r.get("address","") + r.get("message","") + r.get("event_type","")).lower()]
            self.send_json({"success": True, "enquiries": rows})
            return

        # Admin: export enquiries as CSV
        if path == "/api/admin/enquiries/export":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            rows = sb.table("enquiries").select("*").order("id", desc=True).execute().data
            out = io.StringIO()
            w = csv.writer(out)
            w.writerow(["ID","Name","Phone","Address","Event Type","Preferred Date","Message","Status","Submitted At"])
            for r in rows:
                w.writerow([r.get("id"), r.get("name"), r.get("phone"), r.get("address"),
                             r.get("event_type",""), r.get("preferred_date",""),
                             r.get("message",""), r.get("status"), r.get("created_at")])
            csv_bytes = out.getvalue().encode("utf-8-sig")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", "attachment; filename=occasios_enquiries.csv")
            self.send_header("Content-Length", str(len(csv_bytes)))
            self.end_headers()
            self.wfile.write(csv_bytes)
            return

        # Admin: list testimonials
        if path == "/api/admin/testimonials":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            rows = get_testimonials(published_only=False)
            self.send_json({"success": True, "testimonials": rows})
            return

        # Admin: list site content
        if path == "/api/admin/content":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            rows = sb.table("site_content").select("*").order("section").execute().data
            self.send_json({"success": True, "content": rows})
            return

        # Health check endpoint
        if path == "/api/health":
            self.send_json({"success": True, "status": "ok", "timestamp": time.time()})
            return

        self.err("Not found", 404)

    # ---- POST --------------------------------------------------------------
    def do_POST(self):
        try:
            self._handle_post()
        except Exception as e:
            traceback.print_exc()
            self.err(f"Internal server error: {str(e)}", 500)

    def _handle_post(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        sb = get_supabase()

        # Admin login
        if path == "/api/admin/login":
            body = self.read_json()
            if not body:
                return self.err("Invalid request body.")
            username = str(body.get("username", "")).strip()
            password = str(body.get("password", "")).strip()
            if not username or not password:
                return self.err("Username and password are required.", 400)
            token, error = verify_login(username, password, self.get_ip())
            if error:
                status = 429 if "Locked" in error else 401
                return self.send_json({"success": False, "error": error}, status)
            cookie = f"session_token={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age=604800"
            return self.send_json({"success": True, "token": token}, cookie=cookie)

        # Admin logout
        if path == "/api/admin/logout":
            destroy_session(self.get_token())
            cookie = "session_token=; Path=/; HttpOnly; Max-Age=0"
            return self.send_json({"success": True}, cookie=cookie)

        # Public enquiry submission
        if path == "/api/enquiries":
            body = self.read_json()
            if not body:
                return self.err("Invalid request body.")
            name  = str(body.get("name", "")).strip()
            phone = str(body.get("phone", "")).strip()
            addr  = str(body.get("address", "")).strip()
            if not name or not phone or not addr:
                return self.err("Name, phone, and address are required.", 400)
            row = sb.table("enquiries").insert({
                "name": name, "phone": phone, "address": addr,
                "event_type": str(body.get("eventType", "")),
                "preferred_date": str(body.get("preferredDate", "") or ""),
                "message": str(body.get("message", "")),
                "status": "New"
            }).execute()
            new_id = row.data[0]["id"] if row.data else None
            return self.send_json({"success": True, "id": new_id}, 201)

        # Admin: add service
        if path == "/api/admin/services":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            body = self.read_json()
            if not body:
                return self.err("Invalid body.")
            row = sb.table("services").insert({
                "category":    str(body.get("category", "")).strip(),
                "title":       str(body.get("title", "")).strip(),
                "description": str(body.get("description", "")).strip(),
                "image":       str(body.get("image", "")).strip(),
                "needs_image": 1 if body.get("needs_image") else 0
            }).execute()
            new_id = row.data[0]["id"] if row.data else None
            return self.send_json({"success": True, "id": new_id, "message": "Service added."})

        # Admin: upload service image
        if path.startswith("/api/admin/services/") and path.endswith("/image"):
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            parts = path.strip("/").split("/")
            svc_id = int(parts[3])
            body = self.read_json()
            if not body or "image_data" not in body:
                return self.err("Missing image_data.", 400)
            raw = body["image_data"]
            if "," in raw:
                raw = raw.split(",", 1)[1]
            file_bytes = base64.b64decode(raw)
            fn = str(body.get("filename", "service.jpg"))
            ext = os.path.splitext(fn)[1].lower()
            if ext not in [".jpg", ".jpeg", ".png", ".webp"]:
                return self.err("Invalid format. Use JPG, PNG, or WEBP.", 400)
            if len(file_bytes) > 25 * 1024 * 1024:
                return self.err("File exceeds 25 MB limit.", 400)
            mime = {"jpg": "image/jpeg", "jpeg": "image/jpeg",
                    "png": "image/png", "webp": "image/webp"}.get(ext.lstrip("."), "image/jpeg")
            pub_url = upload_to_storage(file_bytes, f"service_{svc_id}{ext}", mime)
            sb.table("services").update({"image": pub_url, "needs_image": 0}).eq("id", svc_id).execute()
            return self.send_json({"success": True, "url": pub_url})

        # Admin: add gallery item
        if path == "/api/admin/gallery":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            body = self.read_json()
            if not body:
                return self.err("Invalid body.")
            g_type = str(body.get("type", "photo"))
            if g_type not in ("photo", "video"):
                return self.err("type must be 'photo' or 'video'.")
            insert_data = {
                "type":     g_type,
                "url":      str(body.get("url", "")).strip(),
                "title":    str(body.get("title", "")).strip(),
                "category": str(body.get("category", "")).strip(),
            }
            # Optional fields
            if "description" in body:
                insert_data["description"] = str(body["description"]).strip()
            if "status" in body:
                insert_data["status"] = str(body["status"]).strip()
            if "is_featured" in body:
                insert_data["is_featured"] = 1 if body["is_featured"] else 0
            if "display_order" in body:
                insert_data["display_order"] = int(body["display_order"])
            row = sb.table("gallery_items").insert(insert_data).execute()
            new_id = row.data[0]["id"] if row.data else None
            return self.send_json({"success": True, "id": new_id, "message": "Gallery item added."})

        # Admin: upload gallery file
        if path == "/api/admin/gallery/upload":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            body = self.read_json()
            if not body or "file_data" not in body:
                return self.err("Missing file_data.", 400)
            raw = body["file_data"]
            if "," in raw:
                raw = raw.split(",", 1)[1]
            fn = str(body.get("filename", "gallery.jpg"))
            ext = os.path.splitext(fn)[1].lower()
            if ext not in [".jpg", ".jpeg", ".png", ".webp", ".mp4", ".webm", ".mov"]:
                return self.err("Invalid format. Allowed: JPG, PNG, WEBP, MP4, WEBM, MOV.", 400)
            file_bytes = base64.b64decode(raw)
            if len(file_bytes) > 50 * 1024 * 1024:
                return self.err("File exceeds 50 MB limit.", 400)
            mime = {"jpg": "image/jpeg", "jpeg": "image/jpeg",
                    "png": "image/png", "webp": "image/webp",
                    "mp4": "video/mp4", "webm": "video/webm", "mov": "video/quicktime"}.get(ext.lstrip("."), "image/jpeg")
            pub_url = upload_to_storage(file_bytes, f"gallery{ext}", mime)
            return self.send_json({"success": True, "url": pub_url})

        # Admin: add location
        if path == "/api/admin/locations":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            body = self.read_json()
            if not body or not body.get("name"):
                return self.err("Location name is required.", 400)
            res = sb.table("locations").insert({
                "name": str(body["name"]).strip(),
                "subtitle": str(body.get("subtitle", "")).strip(),
                "description": str(body.get("description", "")).strip(),
                "is_active": 1 if body.get("is_active", 1) else 0,
                "display_order": int(body.get("display_order", 0))
            }).execute()
            new_id = res.data[0]["id"] if res.data else None
            return self.send_json({"success": True, "id": new_id, "message": "Location added."})

        # Admin: general device media upload (photos & videos)
        if path == "/api/admin/upload":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            body = self.read_json()
            if not body or "file_data" not in body:
                return self.err("Missing file_data.", 400)
            raw = body["file_data"]
            if "," in raw:
                raw = raw.split(",", 1)[1]
            fn = str(body.get("filename", "upload.jpg"))
            ext = os.path.splitext(fn)[1].lower()
            allowed = [".jpg", ".jpeg", ".png", ".webp", ".svg", ".gif", ".mp4", ".webm", ".mov"]
            if ext not in allowed:
                return self.err("Invalid format.", 400)
            file_bytes = base64.b64decode(raw)
            mime = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
                    "webp": "image/webp", "svg": "image/svg+xml", "mp4": "video/mp4",
                    "webm": "video/webm", "mov": "video/quicktime"}.get(ext.lstrip("."), "application/octet-stream")
            pub_url = upload_to_storage(file_bytes, fn, mime)
            return self.send_json({"success": True, "url": pub_url, "filename": fn})

        # Admin: add testimonial
        if path == "/api/admin/testimonials":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            body = self.read_json()
            if not body:
                return self.err("Invalid body.")
            try:
                row = sb.table("testimonials").insert({
                    "client_name": str(body.get("client_name", "")).strip(),
                    "event_type": str(body.get("event_type", "")).strip(),
                    "review_text": str(body.get("review_text", "")).strip(),
                    "rating": int(body.get("rating", 5)),
                    "status": str(body.get("status", "published")),
                    "display_order": int(body.get("display_order", 0))
                }).execute()
                new_id = row.data[0]["id"] if row.data else None
                return self.send_json({"success": True, "id": new_id, "message": "Testimonial added."})
            except Exception as e:
                return self.err(f"Failed: {str(e)}", 500)

        # Admin: add/update site content
        if path == "/api/admin/content":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            body = self.read_json()
            if not body:
                return self.err("Invalid body.")
            try:
                section = str(body.get("section", "")).strip()
                content_key = str(body.get("content_key", "")).strip()
                content_value = str(body.get("content_value", "")).strip()
                status = str(body.get("status", "published")).strip()

                # Upsert: check if section+key combo exists
                existing = sb.table("site_content").select("id") \
                    .eq("section", section).eq("content_key", content_key).execute()
                if existing.data:
                    sb.table("site_content").update({
                        "content_value": content_value,
                        "status": status,
                        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                    }).eq("id", existing.data[0]["id"]).execute()
                    return self.send_json({"success": True, "message": "Content updated."})
                else:
                    row = sb.table("site_content").insert({
                        "section": section,
                        "content_key": content_key,
                        "content_value": content_value,
                        "status": status
                    }).execute()
                    return self.send_json({"success": True, "message": "Content added."})
            except Exception as e:
                return self.err(f"Failed: {str(e)}", 500)

        self.err("Not found", 404)

    # ---- PUT ---------------------------------------------------------------
    def do_PUT(self):
        try:
            self._handle_put()
        except Exception as e:
            traceback.print_exc()
            self.err(f"Internal server error: {str(e)}", 500)

    def _handle_put(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if not self.require_auth():
            return self.err("Unauthorized", 401)
        sb = get_supabase()

        # Update service
        if path.startswith("/api/admin/services/"):
            svc_id = int(path.strip("/").split("/")[3])
            body = self.read_json()
            if not body:
                return self.err("Invalid body.")
            update = {
                "category":    str(body.get("category", "")).strip(),
                "title":       str(body.get("title", "")).strip(),
                "description": str(body.get("description", "")).strip(),
            }
            if "image" in body:
                update["image"] = str(body["image"]).strip()
            if "needs_image" in body:
                update["needs_image"] = 1 if body["needs_image"] else 0
            sb.table("services").update(update).eq("id", svc_id).execute()
            return self.send_json({"success": True, "message": "Service updated."})

        # Update gallery item
        if path.startswith("/api/admin/gallery/"):
            item_id = int(path.strip("/").split("/")[3])
            body = self.read_json()
            if not body:
                return self.err("Invalid body.")
            g_type = str(body.get("type", "photo"))
            if g_type not in ("photo", "video"):
                return self.err("type must be 'photo' or 'video'.")
            update_data = {
                "type":     g_type,
                "url":      str(body.get("url", "")).strip(),
                "title":    str(body.get("title", "")).strip(),
                "category": str(body.get("category", "")).strip()
            }
            # Optional fields
            if "description" in body:
                update_data["description"] = str(body["description"]).strip()
            if "status" in body:
                update_data["status"] = str(body["status"]).strip()
            if "is_featured" in body:
                update_data["is_featured"] = 1 if body["is_featured"] else 0
            if "display_order" in body:
                update_data["display_order"] = int(body["display_order"])
            sb.table("gallery_items").update(update_data).eq("id", item_id).execute()
            return self.send_json({"success": True, "message": "Gallery item updated."})

        # Update enquiry status
        if path.startswith("/api/admin/enquiries/"):
            enq_id = int(path.strip("/").split("/")[3])
            body = self.read_json()
            if not body:
                return self.err("Invalid body.")
            sb.table("enquiries").update({"status": str(body.get("status", "New"))}).eq("id", enq_id).execute()
            return self.send_json({"success": True, "message": "Enquiry updated."})

        # Update location
        if path.startswith("/api/admin/locations/"):
            loc_id = int(path.strip("/").split("/")[3])
            body = self.read_json()
            if not body or not body.get("name"):
                return self.err("Location name is required.", 400)
            sb.table("locations").update({
                "name": str(body["name"]).strip(),
                "subtitle": str(body.get("subtitle", "")).strip(),
                "description": str(body.get("description", "")).strip(),
                "is_active": 1 if body.get("is_active", 1) else 0,
                "display_order": int(body.get("display_order", 0))
            }).eq("id", loc_id).execute()
            return self.send_json({"success": True, "message": "Location updated."})

        # Update testimonial
        if path.startswith("/api/admin/testimonials/"):
            tid = int(path.strip("/").split("/")[3])
            body = self.read_json()
            if not body:
                return self.err("Invalid body.")
            try:
                update = {}
                for field in ["client_name", "event_type", "review_text", "status"]:
                    if field in body:
                        update[field] = str(body[field]).strip()
                if "rating" in body:
                    update["rating"] = int(body["rating"])
                if "display_order" in body:
                    update["display_order"] = int(body["display_order"])
                sb.table("testimonials").update(update).eq("id", tid).execute()
                return self.send_json({"success": True, "message": "Testimonial updated."})
            except Exception as e:
                return self.err(f"Failed: {str(e)}", 500)

        self.err("Not found", 404)

    # ---- DELETE ------------------------------------------------------------
    def do_DELETE(self):
        try:
            self._handle_delete()
        except Exception as e:
            traceback.print_exc()
            self.err(f"Internal server error: {str(e)}", 500)

    def _handle_delete(self):
        path = urllib.parse.urlparse(self.path).path
        if not self.require_auth():
            return self.err("Unauthorized", 401)
        sb = get_supabase()

        if path.startswith("/api/admin/services/"):
            svc_id = int(path.strip("/").split("/")[3])
            sb.table("services").delete().eq("id", svc_id).execute()
            return self.send_json({"success": True, "message": "Service deleted."})

        if path.startswith("/api/admin/gallery/"):
            item_id = int(path.strip("/").split("/")[3])
            # Also try to delete the file from storage
            try:
                item = sb.table("gallery_items").select("url").eq("id", item_id).execute()
                if item.data and item.data[0].get("url", "").startswith("http"):
                    url = item.data[0]["url"]
                    # Extract file path from Supabase URL
                    if "/storage/v1/object/public/" in url:
                        file_path = url.split(f"/storage/v1/object/public/{BUCKET}/")[-1]
                        if file_path:
                            try:
                                sb.storage.from_(BUCKET).remove([file_path])
                            except Exception:
                                pass
            except Exception:
                pass
            sb.table("gallery_items").delete().eq("id", item_id).execute()
            return self.send_json({"success": True, "message": "Gallery item deleted."})

        if path.startswith("/api/admin/enquiries/"):
            enq_id = int(path.strip("/").split("/")[3])
            sb.table("enquiries").delete().eq("id", enq_id).execute()
            return self.send_json({"success": True, "message": "Enquiry deleted."})

        if path.startswith("/api/admin/locations/"):
            loc_id = int(path.strip("/").split("/")[3])
            sb.table("locations").delete().eq("id", loc_id).execute()
            return self.send_json({"success": True, "message": "Location deleted."})

        if path.startswith("/api/admin/testimonials/"):
            tid = int(path.strip("/").split("/")[3])
            sb.table("testimonials").delete().eq("id", tid).execute()
            return self.send_json({"success": True, "message": "Testimonial deleted."})

        self.err("Not found", 404)
