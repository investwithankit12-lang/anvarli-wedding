"""
api/index.py — Self-contained Vercel Serverless CMS Backend for OCCASIOS
Zero external database setup required:
  - Uses built-in SQLite (/tmp/occasios_cms.db on Vercel) auto-seeded from api/cms_seed.json
  - Stateless HMAC-SHA256 signed session tokens (works across all serverless instances)
  - Stores uploaded media in SQLite and serves them via /api/media/<name>
"""

from http.server import BaseHTTPRequestHandler
import json
import os
import sqlite3
import hashlib
import hmac
import urllib.parse
import time
import uuid
import base64
import io
import csv
import traceback

# ---------------------------------------------------------------------------
# Lazy imports for heavy dependencies
# ---------------------------------------------------------------------------
_bcrypt = None

def get_bcrypt():
    global _bcrypt
    if _bcrypt is None:
        import bcrypt
        _bcrypt = bcrypt
    return _bcrypt

# ---------------------------------------------------------------------------
# Zero-config SQLite CMS Store (auto-initialised & auto-seeded)
# ---------------------------------------------------------------------------
DB_PATH = os.environ.get(
    "CMS_DB_PATH",
    "/tmp/occasios_cms.db" if os.environ.get("VERCEL") else os.path.join(os.path.dirname(__file__), "..", "occasios_cms.db"),
)
SEED_PATH = os.path.join(os.path.dirname(__file__), "cms_seed.json")

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS admin_users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS services (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  category TEXT NOT NULL,
  title TEXT NOT NULL,
  description TEXT NOT NULL,
  image TEXT NOT NULL DEFAULT '',
  needs_image INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'published',
  display_order INTEGER NOT NULL DEFAULT 0,
  created_at TEXT DEFAULT (datetime('now')),
  updated_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS gallery_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  type TEXT NOT NULL,
  url TEXT NOT NULL,
  title TEXT NOT NULL,
  category TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'published',
  is_featured INTEGER NOT NULL DEFAULT 0,
  display_order INTEGER NOT NULL DEFAULT 0,
  storage_path TEXT DEFAULT '',
  created_at TEXT DEFAULT (datetime('now')),
  updated_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS gallery_categories (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT UNIQUE NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'published',
  display_order INTEGER NOT NULL DEFAULT 0,
  created_at TEXT DEFAULT (datetime('now')),
  updated_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS locations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  subtitle TEXT DEFAULT '',
  description TEXT DEFAULT '',
  is_active INTEGER NOT NULL DEFAULT 1,
  display_order INTEGER NOT NULL DEFAULT 0,
  created_at TEXT DEFAULT (datetime('now')),
  updated_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS site_content (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  section TEXT NOT NULL,
  content_key TEXT NOT NULL,
  content_value TEXT NOT NULL DEFAULT '',
  draft_value TEXT,
  status TEXT NOT NULL DEFAULT 'published',
  published_at TEXT DEFAULT (datetime('now')),
  updated_at TEXT DEFAULT (datetime('now')),
  UNIQUE (section, content_key)
);
CREATE TABLE IF NOT EXISTS testimonials (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  client_name TEXT NOT NULL,
  event_type TEXT NOT NULL DEFAULT '',
  review_text TEXT NOT NULL,
  rating INTEGER NOT NULL DEFAULT 5,
  status TEXT NOT NULL DEFAULT 'published',
  display_order INTEGER NOT NULL DEFAULT 0,
  created_at TEXT DEFAULT (datetime('now')),
  updated_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS projects (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  event_type TEXT NOT NULL DEFAULT '',
  location TEXT NOT NULL DEFAULT '',
  description TEXT NOT NULL DEFAULT '',
  image TEXT NOT NULL DEFAULT '',
  event_date TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'draft',
  display_order INTEGER NOT NULL DEFAULT 0,
  created_at TEXT DEFAULT (datetime('now')),
  updated_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS enquiries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  phone TEXT NOT NULL,
  address TEXT NOT NULL,
  event_type TEXT,
  preferred_date TEXT,
  message TEXT,
  status TEXT NOT NULL DEFAULT 'New',
  created_at TEXT DEFAULT (datetime('now')),
  updated_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS login_attempts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ip TEXT NOT NULL,
  attempt_time REAL NOT NULL,
  success INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS publish_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  entity TEXT NOT NULL,
  action TEXT NOT NULL,
  detail TEXT NOT NULL DEFAULT '',
  actor TEXT NOT NULL DEFAULT '',
  created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS media_files (
  name TEXT PRIMARY KEY,
  content_type TEXT NOT NULL,
  data BLOB NOT NULL,
  created_at TEXT DEFAULT (datetime('now'))
);
"""

class _QueryResult:
    def __init__(self, data):
        self.data = data

class _TableQuery:
    def __init__(self, store, table):
        self._store = store
        self._table = table
        self._op = "select"
        self._cols = "*"
        self._payload = None
        self._filters = []
        self._orders = []
        self._limit = None

    def select(self, cols="*"):
        self._op = "select"
        self._cols = cols
        return self

    def insert(self, row):
        self._op = "insert"
        self._payload = dict(row)
        return self

    def update(self, row):
        self._op = "update"
        self._payload = dict(row)
        return self

    def upsert(self, row, on_conflict=None):
        self._op = "upsert"
        self._payload = dict(row)
        self._conflict = on_conflict
        return self

    def delete(self):
        self._op = "delete"
        return self

    def eq(self, k, v):
        self._filters.append((k, "=", v))
        return self

    def gt(self, k, v):
        self._filters.append((k, ">", v))
        return self

    def order(self, k, desc=False):
        self._orders.append((k, "DESC" if desc else "ASC"))
        return self

    def limit(self, n):
        self._limit = int(n)
        return self

    def _where_sql(self):
        if not self._filters:
            return "", []
        clauses = [f"{k} {op} ?" for k, op, _ in self._filters]
        params = [v for _, _, v in self._filters]
        return " WHERE " + " AND ".join(clauses), params

    def execute(self):
        conn = self._store._conn()
        cur = conn.cursor()
        if self._op == "select":
            where_sql, params = self._where_sql()
            order_sql = (" ORDER BY " + ", ".join(f"{k} {d}" for k, d in self._orders)) if self._orders else ""
            lim_sql = f" LIMIT {self._limit}" if self._limit is not None else ""
            rows = cur.execute(f"SELECT {self._cols} FROM {self._table}{where_sql}{order_sql}{lim_sql}", params).fetchall()
            return _QueryResult([dict(r) for r in rows])

        if self._op == "insert":
            cols = list(self._payload.keys())
            placeholders = ", ".join(["?"] * len(cols))
            cur.execute(
                f"INSERT INTO {self._table} ({', '.join(cols)}) VALUES ({placeholders})",
                [self._payload[c] for c in cols],
            )
            conn.commit()
            rid = cur.lastrowid
            row = cur.execute(f"SELECT * FROM {self._table} WHERE rowid = ?", (rid,)).fetchone()
            return _QueryResult([dict(row)] if row else [])

        if self._op == "upsert":
            cols = list(self._payload.keys())
            placeholders = ", ".join(["?"] * len(cols))
            conflict = self._conflict or "id"
            upd = ", ".join(f"{c}=excluded.{c}" for c in cols if c != conflict)
            cur.execute(
                f"INSERT INTO {self._table} ({', '.join(cols)}) VALUES ({placeholders}) "
                f"ON CONFLICT({conflict}) DO UPDATE SET {upd}",
                [self._payload[c] for c in cols],
            )
            conn.commit()
            return _QueryResult([self._payload])

        if self._op == "update":
            where_sql, params = self._where_sql()
            sets = ", ".join(f"{k} = ?" for k in self._payload.keys())
            cur.execute(f"UPDATE {self._table} SET {sets}{where_sql}", list(self._payload.values()) + params)
            conn.commit()
            return _QueryResult([])

        if self._op == "delete":
            where_sql, params = self._where_sql()
            cur.execute(f"DELETE FROM {self._table}{where_sql}", params)
            conn.commit()
            return _QueryResult([])

        return _QueryResult([])

class _StorageBucket:
    def __init__(self, store):
        self._store = store

    def upload(self, path, file, file_options=None):
        ct = (file_options or {}).get("content-type", "application/octet-stream")
        conn = self._store._conn()
        conn.execute(
            "INSERT OR REPLACE INTO media_files (name, content_type, data) VALUES (?, ?, ?)",
            (path, ct, sqlite3.Binary(file)),
        )
        conn.commit()

    def get_public_url(self, path):
        return f"/api/media/{urllib.parse.quote(path)}"

    def remove(self, paths):
        conn = self._store._conn()
        for p in paths:
            conn.execute("DELETE FROM media_files WHERE name = ?", (p,))
        conn.commit()

class _StorageProxy:
    def __init__(self, store):
        self._store = store

    def from_(self, bucket):
        return _StorageBucket(self._store)

class LocalStore:
    def __init__(self, db_path):
        self.db_path = db_path
        self._connection = None
        self.storage = _StorageProxy(self)
        self._init_and_seed()

    def _conn(self):
        if self._connection is None:
            parent = os.path.dirname(os.path.abspath(self.db_path))
            if parent and not os.path.exists(parent):
                os.makedirs(parent, exist_ok=True)
            self._connection = sqlite3.connect(self.db_path, check_same_thread=False)
            self._connection.row_factory = sqlite3.Row
        return self._connection

    def _init_and_seed(self):
        conn = self._conn()
        conn.executescript(_SCHEMA_SQL)
        conn.commit()
        if os.path.isfile(SEED_PATH):
            with open(SEED_PATH, "r", encoding="utf-8") as f:
                seed = json.load(f)
            for table in ("services", "locations", "site_content", "testimonials", "gallery_categories", "gallery_items"):
                cnt = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                if cnt == 0 and seed.get(table):
                    for row in seed[table]:
                        cols = list(row.keys())
                        qs = ", ".join(["?"] * len(cols))
                        conn.execute(
                            f"INSERT OR IGNORE INTO {table} ({', '.join(cols)}) VALUES ({qs})",
                            [row[c] for c in cols],
                        )
            conn.commit()

    def table(self, name):
        return _TableQuery(self, name)

_sb = None

def get_supabase():
    global _sb
    if _sb is None:
        _sb = LocalStore(DB_PATH)
    return _sb

BUCKET = "uploads"
MAX_ATTEMPTS = 5
WINDOW_SECS  = 900   # 15 minutes lockout

# ---------------------------------------------------------------------------
# Stateless HMAC-SHA256 Auth helpers (works across all serverless instances)
# ---------------------------------------------------------------------------
ADMIN_USERNAME = "12345"
ADMIN_PASSWORD_HASH = "$2b$12$N4xxVKi2m6cKuavmZFlrEePxsyNWO/MVfSmMhWcrSqGM0Fq.8NR/K"
_SESSION_SECRET = os.environ.get(
    "SESSION_SECRET",
    hashlib.sha256((ADMIN_USERNAME + ":" + ADMIN_PASSWORD_HASH).encode()).hexdigest(),
)

def _sign_token(username: str, expires_at: int) -> str:
    payload = base64.urlsafe_b64encode(f"{username}|{expires_at}".encode()).decode().rstrip("=")
    sig = hmac.new(_SESSION_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"

def _verify_token(token: str):
    if not token or "." not in token:
        return None
    try:
        payload, sig = token.split(".", 1)
        expected = hmac.new(_SESSION_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        pad = "=" * (-len(payload) % 4)
        decoded = base64.urlsafe_b64decode(payload + pad).decode()
        username, exp_str = decoded.split("|", 1)
        if int(exp_str) > int(time.time()):
            return username
    except Exception:
        return None
    return None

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
    bcrypt_mod = get_bcrypt()
    if username == ADMIN_USERNAME and bcrypt_mod.checkpw(password.encode(), ADMIN_PASSWORD_HASH.encode()):
        record_attempt(ip, True)
        token = _sign_token(username, int(time.time()) + 86400 * 7)
        return token, None
    record_attempt(ip, False)
    return None, "Invalid username or password."

def validate_session(token):
    return _verify_token(token)

def destroy_session(token):
    return None

# ---------------------------------------------------------------------------
# File upload helper (built-in SQLite media store)
# ---------------------------------------------------------------------------
def upload_to_storage(file_bytes: bytes, filename: str, content_type: str) -> str:
    sb = get_supabase()
    clean_name = "".join(c if c.isalnum() or c in "._-" else "-" for c in filename)
    unique_name = f"{int(time.time())}_{uuid.uuid4().hex[:8]}_{clean_name}"
    sb.storage.from_(BUCKET).upload(
        path=unique_name,
        file=file_bytes,
        file_options={"content-type": content_type}
    )
    return sb.storage.from_(BUCKET).get_public_url(unique_name)

# ---------------------------------------------------------------------------
# Content management helpers
# ---------------------------------------------------------------------------
def get_site_content(section=None):
    """Fetch PUBLISHED site content (never exposes draft_value)."""
    sb = get_supabase()
    try:
        q = sb.table("site_content").select("section, content_key, content_value, updated_at")
        if section:
            q = q.eq("section", section)
        q = q.eq("status", "published")
        return q.execute().data
    except Exception:
        return []

# ---------------------------------------------------------------------------
# CMS: validation + generic admin CRUD helpers
# ---------------------------------------------------------------------------
import re as _re

def _now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

URL_KEYS = {"social.instagram", "social.facebook", "announcement.link", "banner.image"}
REQUIRED_KEYS = {"hero.headline", "hero.subhead", "seo.title", "seo.description",
                 "contact.phone_number", "contact.phone_display", "contact.email"}
MAX_LEN = {"seo.title": 120, "seo.description": 320, "seo.keywords": 600, "hero.headline": 220}

def validate_content_item(key, value):
    """Return an error string or None."""
    v = (value or "").strip()
    if key in REQUIRED_KEYS and not v:
        return f"'{key}' cannot be empty."
    if len(v) > MAX_LEN.get(key, 2000):
        return f"'{key}' is too long (max {MAX_LEN.get(key, 2000)} characters)."
    if _re.search(r"<\s*/?\s*(script|iframe|object|embed)", v, _re.I):
        return f"'{key}' contains disallowed markup."
    if key in URL_KEYS and v and not _re.match(r"^(https?://|/|data:image/)", v, _re.I):
        return f"'{key}' must be a full http(s) URL, site path, or image data URL."
    if key == "contact.phone_number" and not _re.match(r"^\d{8,15}$", v):
        return "Phone number must be digits only with country code, e.g. 916297194589."
    if key == "contact.email" and not _re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", v):
        return "Enter a valid email address."
    if key == "announcement.enabled" and v not in ("true", "false"):
        return "announcement.enabled must be true or false."
    return None

# table -> (allowed writable fields, required fields, field types)
CRUD = {
    "projects": {
        "fields": ["title", "event_type", "location", "description", "image", "event_date", "status", "display_order"],
        "required": ["title"],
    },
    "gallery-categories": {
        "table": "gallery_categories",
        "fields": ["name", "description", "status", "display_order"],
        "required": ["name"],
    },
}
VALID_STATUS = ("published", "draft")

def clean_row(spec, body, partial=False):
    out, fields = {}, spec["fields"]
    for f in fields:
        if f in body:
            val = body[f]
            if f == "display_order":
                try:
                    val = int(val)
                except Exception:
                    raise ValueError("display_order must be a number.")
            else:
                val = str(val if val is not None else "").strip()
            if f == "status" and val not in VALID_STATUS:
                raise ValueError("status must be 'published' or 'draft'.")
            out[f] = val
    if not partial:
        for f in spec["required"]:
            if not out.get(f):
                raise ValueError(f"'{f}' is required.")
    return out

def log_publish(sb, entity, action, detail="", actor=""):
    try:
        sb.table("publish_log").insert(
            {"entity": entity, "action": action, "detail": detail[:500], "actor": actor}).execute()
    except Exception:
        pass

SAFE_UPLOAD_EXT = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
    ".gif": "image/gif", ".mp4": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime",
}

def get_testimonials(published_only=True):
    """Fetch testimonials."""
    sb = get_supabase()
    try:
        q = sb.table("testimonials").select("*")
        if published_only:
            q = q.eq("status", "published")
        return q.order("display_order").order("id").execute().data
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

    def send_json(self, data, status=200, cookie=None, public_cache=False):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        # Same-origin only: no wildcard CORS (admin API uses cookie auth).
        self.send_header("X-Content-Type-Options", "nosniff")
        if public_cache and status == 200:
            # No stale edge cache: admin changes appear immediately on occasios.in
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        else:
            self.send_header("Cache-Control", "no-store")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def err(self, msg, status=400):
        self.send_json({"error": msg, "success": False}, status)

    # ---- OPTIONS (CORS pre-flight) -----------------------------------------
    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    # ---- CMS admin routes (content, projects, categories, uploads, stats) ---
    def _cms(self, method, path, qs=None):
        """Handle CMS admin routes. Returns True when the request was handled."""
        if not path.startswith("/api/admin/"):
            return False
        route = path[len("/api/admin/"):].strip("/").split("/")
        head = route[0]
        sb = get_supabase()
        known = (
            (method == "GET" and path in ("/api/admin/stats", "/api/admin/content")) or
            (method == "POST" and path in ("/api/admin/content/save", "/api/admin/sign-upload")) or
            (method == "PUT" and path in ("/api/admin/gallery/reorder", "/api/admin/services/reorder")) or
            head in CRUD
        )
        if not known:
            return False
        user = self.require_auth()
        if not user:
            self.err("Unauthorized", 401)
            return True

        # ---- Dashboard stats ----
        if method == "GET" and path == "/api/admin/stats":
            def rows(t, cols="id,status"):
                try:
                    return sb.table(t).select(cols).execute().data
                except Exception:
                    return []
            gal, prj, svc = rows("gallery_items"), rows("projects"), rows("services")
            tst, loc, enq = rows("testimonials"), rows("locations", "id"), rows("enquiries", "id")
            cnt = lambda r, s: len([x for x in r if x.get("status", "published") == s])
            cont = rows("site_content", "id,status,draft_value")
            content_drafts = len([c for c in cont if c.get("draft_value") is not None or c.get("status") != "published"])
            recent = []
            for t, label, titlef in (("gallery_items", "Gallery", "title"), ("projects", "Project", "title"),
                                     ("services", "Service", "title"), ("testimonials", "Testimonial", "client_name"),
                                     ("site_content", "Site content", "content_key")):
                try:
                    for r in sb.table(t).select(f"id,{titlef},status,updated_at").order("updated_at", desc=True).limit(5).execute().data:
                        recent.append({"type": label, "title": r.get(titlef), "status": r.get("status"), "updated_at": r.get("updated_at")})
                except Exception:
                    pass
            recent.sort(key=lambda r: r.get("updated_at") or "", reverse=True)
            last_pub = None
            try:
                lp = sb.table("publish_log").select("created_at,entity,action").eq("action", "publish").order("id", desc=True).limit(1).execute().data
                last_pub = lp[0] if lp else None
            except Exception:
                pass
            self.send_json({"success": True, "stats": {
                "services": len(svc), "gallery": len(gal), "gallery_published": cnt(gal, "published"),
                "gallery_draft": cnt(gal, "draft"), "projects_total": len(prj), "projects_published": cnt(prj, "published"),
                "testimonials": len(tst), "testimonials_published": cnt(tst, "published"),
                "locations": len(loc), "enquiries": len(enq),
                "drafts": cnt(gal, "draft") + cnt(prj, "draft") + cnt(svc, "draft") + cnt(tst, "draft") + content_drafts,
                "recent": recent[:8], "last_published": last_pub}})
            return True

        # ---- Site content: list (incl. drafts) ----
        if method == "GET" and path == "/api/admin/content":
            data = sb.table("site_content").select("*").order("section").order("content_key").execute().data
            self.send_json({"success": True, "content": data})
            return True

        # ---- Site content: save draft / publish / unpublish ----
        if method == "POST" and path == "/api/admin/content/save":
            body = self.read_json()
            if not body or not isinstance(body.get("items"), list) or not body["items"]:
                self.err("No content items supplied.")
                return True
            action = body.get("action", "draft")
            if action not in ("draft", "publish", "unpublish"):
                self.err("action must be draft, publish or unpublish.")
                return True
            errors = []
            for it in body["items"]:
                key = str(it.get("key", "")).strip()
                if "." not in key:
                    errors.append(f"Invalid key '{key}'.")
                    continue
                if action != "unpublish":
                    e = validate_content_item(key, str(it.get("value", "")))
                    if e:
                        errors.append(e)
            if errors:
                self.send_json({"success": False, "error": "Validation failed.", "errors": errors}, 422)
                return True
            now = _now_iso()
            for it in body["items"]:
                key = str(it["key"]).strip()
                sec, ck = key.split(".", 1)
                val = str(it.get("value", "")).strip()
                ex = sb.table("site_content").select("id").eq("section", sec).eq("content_key", ck).execute().data
                if action == "draft":
                    upd = {"draft_value": val, "updated_at": now}
                elif action == "publish":
                    upd = {"content_value": val, "draft_value": None, "status": "published",
                           "published_at": now, "updated_at": now}
                else:
                    upd = {"status": "draft", "updated_at": now}
                if ex:
                    sb.table("site_content").update(upd).eq("id", ex[0]["id"]).execute()
                else:
                    base = {"section": sec, "content_key": ck, "content_value": "" if action == "draft" else val,
                            "status": "draft" if action in ("draft", "unpublish") else "published"}
                    base.update(upd)
                    sb.table("site_content").insert(base).execute()
            log_publish(sb, "site_content", action, ", ".join(str(i["key"]) for i in body["items"]), user)
            self.send_json({"success": True, "action": action, "count": len(body["items"]), "updated_at": now,
                            "message": {"draft": "Draft saved.", "publish": "Published! Live immediately on occasios.in.",
                                        "unpublish": "Unpublished - site falls back to default text."}[action]})
            return True

        # ---- Signed direct-to-storage upload URL (bypasses 4.5MB function limit) ----
        if method == "POST" and path == "/api/admin/sign-upload":
            body = self.read_json() or {}
            fn = os.path.basename(str(body.get("filename", "")))
            ext = os.path.splitext(fn)[1].lower()
            if ext not in SAFE_UPLOAD_EXT:
                self.err("Unsupported file type. Allowed: JPG, PNG, WEBP, GIF, MP4, WEBM, MOV.")
                return True
            stem = _re.sub(r"[^A-Za-z0-9_-]+", "-", os.path.splitext(fn)[0])[:40] or "file"
            kind = "videos" if SAFE_UPLOAD_EXT[ext].startswith("video") else "images"
            spath = f"{kind}/{int(time.time())}_{uuid.uuid4().hex[:8]}_{stem}{ext}"
            res = sb.storage.from_(BUCKET).create_signed_upload_url(spath)
            signed = res.get("signed_url") or res.get("signedUrl") or res.get("signedURL")
            self.send_json({"success": True, "path": spath, "signed_url": signed, "token": res.get("token"),
                            "public_url": sb.storage.from_(BUCKET).get_public_url(spath),
                            "content_type": SAFE_UPLOAD_EXT[ext]})
            return True

        # ---- Reorder (gallery / services): body {"ids":[3,1,2]} ----
        if method == "PUT" and path in ("/api/admin/gallery/reorder", "/api/admin/services/reorder"):
            body = self.read_json() or {}
            ids = body.get("ids")
            if not isinstance(ids, list) or not all(isinstance(i, int) for i in ids):
                self.err("ids must be a list of integers.")
                return True
            table = "gallery_items" if "gallery" in path else "services"
            for pos, i in enumerate(ids):
                sb.table(table).update({"display_order": pos}).eq("id", i).execute()
            log_publish(sb, table, "reorder", f"{len(ids)} items", user)
            self.send_json({"success": True, "message": "Order saved."})
            return True

        # ---- Generic CRUD: projects, gallery-categories ----
        spec = CRUD[head]
        table = spec.get("table", head)
        rid = None
        if len(route) > 1:
            try:
                rid = int(route[1])
            except ValueError:
                self.err("Invalid id.")
                return True
        try:
            if method == "GET":
                data = sb.table(table).select("*").order("display_order").order("id").execute().data
                self.send_json({"success": True, "items": data})
            elif method == "POST":
                row = clean_row(spec, self.read_json() or {})
                res = sb.table(table).insert(row).execute()
                log_publish(sb, table, "create", row.get("title") or row.get("name", ""), user)
                self.send_json({"success": True, "id": res.data[0]["id"] if res.data else None})
            elif method == "PUT" and rid:
                row = clean_row(spec, self.read_json() or {}, partial=True)
                row["updated_at"] = _now_iso()
                sb.table(table).update(row).eq("id", rid).execute()
                if row.get("status") == "published":
                    log_publish(sb, table, "publish", f"id {rid}", user)
                self.send_json({"success": True, "message": "Saved.", "updated_at": row["updated_at"]})
            elif method == "DELETE" and rid:
                sb.table(table).delete().eq("id", rid).execute()
                log_publish(sb, table, "delete", f"id {rid}", user)
                self.send_json({"success": True, "message": "Deleted."})
            else:
                self.err("Not found", 404)
        except ValueError as ve:
            self.err(str(ve), 422)
        return True

    # ---- GET ---------------------------------------------------------------
    def do_GET(self):
        try:
            self._handle_get()
        except Exception as e:
            traceback.print_exc()
            self.err("Internal server error. Please try again.", 500)

    def _handle_get(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        if self._cms("GET", path, qs):
            return
        sb = get_supabase()

        # Public: serve uploaded CMS media stored in SQLite
        if path.startswith("/api/media/"):
            name = urllib.parse.unquote(path[len("/api/media/"):]).strip("/")
            rows = sb.table("media_files").select("content_type, data").eq("name", name).execute().data
            if not rows:
                return self.err("Media not found", 404)
            blob = bytes(rows[0]["data"])
            self.send_response(200)
            self.send_header("Content-Type", rows[0]["content_type"])
            self.send_header("Content-Length", str(len(blob)))
            self.send_header("Cache-Control", "public, max-age=31536000, immutable")
            self.end_headers()
            self.wfile.write(blob)
            return

        # Public: services list (published only)
        if path == "/api/services":
            try:
                rows = sb.table("services").select("*").eq("status", "published") \
                         .order("display_order").order("id").execute().data
            except Exception:
                rows = sb.table("services").select("*").order("id").execute().data
            self.send_json({"success": True, "services": rows}, public_cache=True)
            return

        # Public: gallery list (published items only; featured first within order)
        if path == "/api/gallery":
            try:
                rows = sb.table("gallery_items").select("*").eq("status", "published") \
                         .order("display_order").order("id").execute().data
            except Exception:
                rows = None
            if not rows:
                try:
                    seed_path = os.path.join(os.path.dirname(__file__), "cms_seed.json")
                    with open(seed_path, "r", encoding="utf-8") as f:
                        seed_data = json.load(f)
                        rows = seed_data.get("gallery", [])
                except Exception:
                    rows = []
            self.send_json({"success": True, "gallery": rows}, public_cache=True)
            return

        # Public: gallery categories
        if path == "/api/gallery-categories":
            rows = sb.table("gallery_categories").select("*").eq("status", "published") \
                     .order("display_order").order("id").execute().data
            self.send_json({"success": True, "categories": rows}, public_cache=True)
            return

        # Public: locations list
        if path == "/api/locations":
            try:
                rows = sb.table("locations").select("*").eq("is_active", 1).order("display_order").execute().data
                self.send_json({"success": True, "locations": rows}, public_cache=True)
            except Exception:
                self.send_json({"success": True, "locations": []})
            return

        # Public: testimonials
        if path == "/api/testimonials":
            rows = get_testimonials(published_only=True)
            self.send_json({"success": True, "testimonials": rows}, public_cache=True)
            return

        # Public: projects / portfolio
        if path == "/api/projects":
            rows = sb.table("projects").select("*").eq("status", "published") \
                     .order("display_order").order("id").execute().data
            self.send_json({"success": True, "projects": rows}, public_cache=True)
            return

        # Public: site content (published values only, as a flat map "section.key" -> value)
        if path == "/api/content":
            section = qs.get("section", [None])[0]
            rows = get_site_content(section=section)
            cmap = {f'{r["section"]}.{r["content_key"]}': r["content_value"] for r in rows}
            self.send_json({"success": True, "content": rows, "map": cmap}, public_cache=True)
            return

        # Admin: check session
        if path == "/api/admin/me":
            username = self.require_auth()
            if not username:
                return self.err("Unauthorized", 401)
            self.send_json({"success": True, "username": username})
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
            self.err("Internal server error. Please try again.", 500)

    def _handle_post(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if self._cms("POST", path):
            return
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
            cookie = f"session_token={token}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=604800"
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
                "needs_image": 1 if body.get("needs_image") else 0,
                "status":      "draft" if body.get("status") == "draft" else "published",
                "display_order": int(body.get("display_order", 999) or 999),
            }).execute()
            log_publish(sb, "services", "publish" if body.get("status") != "draft" else "create",
                        str(body.get("title", "")), self.require_auth() or "")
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
            if not insert_data["url"].startswith(("http://", "https://", "/", "assets/", "data:image/")):
                return self.err("A valid media URL is required.", 422)
            if not insert_data["title"]:
                return self.err("Title is required.", 422)
            if body.get("storage_path"):
                insert_data["storage_path"] = str(body["storage_path"]).strip()
            if body.get("status") not in (None, *VALID_STATUS):
                return self.err("Invalid status.", 422)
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
            if insert_data.get("status", "published") == "published":
                log_publish(sb, "gallery_items", "publish", insert_data["title"], self.require_auth() or "")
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
            if mime.startswith("image/") and len(file_bytes) <= 2 * 1024 * 1024:
                b64 = base64.b64encode(file_bytes).decode("ascii")
                pub_url = f"data:{mime};base64,{b64}"
                return self.send_json({"success": True, "url": pub_url, "path": "", "filename": fn})
            pub_url = upload_to_storage(file_bytes, fn, mime)
            spath = urllib.parse.unquote(pub_url.replace("/api/media/", "", 1))
            return self.send_json({"success": True, "url": pub_url, "path": spath, "filename": fn})

        # Admin: add testimonial
        if path == "/api/admin/testimonials":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            body = self.read_json()
            if not body:
                return self.err("Invalid body.")
            if not str(body.get("client_name", "")).strip() or not str(body.get("review_text", "")).strip():
                return self.err("Client name and review text are required.", 422)
            if str(body.get("status", "published")) not in VALID_STATUS:
                return self.err("Invalid status.", 422)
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

        self.err("Not found", 404)

    # ---- PUT ---------------------------------------------------------------
    def do_PUT(self):
        try:
            self._handle_put()
        except Exception as e:
            traceback.print_exc()
            self.err("Internal server error. Please try again.", 500)

    def _handle_put(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if self._cms("PUT", path):
            return
        user = self.require_auth()
        if not user:
            return self.err("Unauthorized", 401)
        sb = get_supabase()

        # Update service
        if path.startswith("/api/admin/services/"):
            svc_id = int(path.strip("/").split("/")[3])
            body = self.read_json()
            if not body:
                return self.err("Invalid body.")
            update = {"updated_at": _now_iso()}
            for f in ("category", "title", "description"):
                if f in body:
                    update[f] = str(body[f]).strip()
                    if not update[f]:
                        return self.err(f"'{f}' cannot be empty.", 422)
            if "status" in body:
                if body["status"] not in VALID_STATUS:
                    return self.err("Invalid status.", 422)
                update["status"] = body["status"]
                if body["status"] == "published":
                    log_publish(sb, "services", "publish", f"id {svc_id}", user)
            if "display_order" in body:
                update["display_order"] = int(body["display_order"])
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
            update_data = {"updated_at": _now_iso()}
            if "type" in body:
                if body["type"] not in ("photo", "video"):
                    return self.err("type must be 'photo' or 'video'.")
                update_data["type"] = body["type"]
            for f in ("url", "title", "category"):
                if f in body:
                    update_data[f] = str(body[f]).strip()
            if "url" in update_data and not update_data["url"]:
                return self.err("Media URL cannot be empty.", 422)
            if "title" in update_data and not update_data["title"]:
                return self.err("Title cannot be empty.", 422)
            if "status" in body and body["status"] not in VALID_STATUS:
                return self.err("Invalid status.", 422)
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
            if update_data.get("status") == "published":
                log_publish(sb, "gallery_items", "publish", f"id {item_id}", user)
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
                update = {"updated_at": _now_iso()}
                if "status" in body and body["status"] not in VALID_STATUS:
                    return self.err("Invalid status.", 422)
                for field in ["client_name", "event_type", "review_text", "status"]:
                    if field in body:
                        update[field] = str(body[field]).strip()
                if "rating" in body:
                    update["rating"] = int(body["rating"])
                if "display_order" in body:
                    update["display_order"] = int(body["display_order"])
                sb.table("testimonials").update(update).eq("id", tid).execute()
                log_publish(sb, "testimonials", "publish" if update.get("status") == "published" else "update", f"id {tid}", user)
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
            self.err("Internal server error. Please try again.", 500)

    def _handle_delete(self):
        path = urllib.parse.urlparse(self.path).path
        if self._cms("DELETE", path):
            return
        user = self.require_auth()
        if not user:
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
                item = sb.table("gallery_items").select("*").eq("id", item_id).execute()
                if item.data and item.data[0].get("storage_path"):
                    sb.storage.from_(BUCKET).remove([item.data[0]["storage_path"]])
                elif item.data and item.data[0].get("url", "").startswith("http"):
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
            log_publish(sb, "gallery_items", "delete", f"id {item_id}", user)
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
