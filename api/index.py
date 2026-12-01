"""
api/index.py — Vercel Serverless CMS & Lead Management Backend for OCCASIOS
Supports:
  1. Persistent Supabase PostgreSQL + Storage via REST API (when SUPABASE_URL & SUPABASE_SERVICE_ROLE_KEY are set)
  2. Automatic SQLite fallback (/tmp/occasios_cms.db on Vercel, local file in dev) auto-seeded from api/cms_seed.json
  3. Stateless HMAC-SHA256 signed session tokens with secure secret handling
  4. Hardened enquiry & lead management API with validation, rate-limiting, deduplication & optional email/webhook alerts
"""

from http.server import BaseHTTPRequestHandler
import json
import os
import sqlite3
import hashlib
import hmac
import urllib.parse
import urllib.request
import urllib.error
import time
import uuid
import base64
import io
import csv
import secrets
import traceback
import re as _re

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
# Configuration
# ---------------------------------------------------------------------------
DB_PATH = os.environ.get(
    "CMS_DB_PATH",
    "/tmp/occasios_cms.db" if os.environ.get("VERCEL") else os.path.join(os.path.dirname(__file__), "..", "occasios_cms.db"),
)
SEED_PATH = os.path.join(os.path.dirname(__file__), "cms_seed.json")

SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
BUCKET = os.environ.get("SUPABASE_STORAGE_BUCKET", "uploads").strip() or "uploads"

MAX_ATTEMPTS = 5
WINDOW_SECS = 900  # 15 minutes lockout
ENQUIRY_RATE_LIMIT = 6
ENQUIRY_WINDOW_SECS = 900

LEAD_STATUSES = (
    "New",
    "Contacted",
    "Qualified",
    "Quotation Sent",
    "Follow-up",
    "Won",
    "Lost",
)
VALID_STATUS = ("published", "draft")

SAFE_UPLOAD_EXT = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
}

# ---------------------------------------------------------------------------
# SQLite Schema + Auto-Migration
# ---------------------------------------------------------------------------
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
  slug TEXT NOT NULL DEFAULT '',
  price_range TEXT NOT NULL DEFAULT '',
  inclusions TEXT NOT NULL DEFAULT '',
  seo_title TEXT NOT NULL DEFAULT '',
  seo_description TEXT NOT NULL DEFAULT '',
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
  is_client_project INTEGER NOT NULL DEFAULT 1,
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
  slug TEXT NOT NULL DEFAULT '',
  subtitle TEXT DEFAULT '',
  description TEXT DEFAULT '',
  seo_title TEXT NOT NULL DEFAULT '',
  seo_description TEXT NOT NULL DEFAULT '',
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
CREATE TABLE IF NOT EXISTS faqs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  category TEXT NOT NULL DEFAULT 'general',
  question TEXT NOT NULL,
  answer TEXT NOT NULL,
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
  email TEXT NOT NULL DEFAULT '',
  address TEXT NOT NULL,
  event_type TEXT DEFAULT '',
  preferred_date TEXT DEFAULT '',
  guest_count TEXT DEFAULT '',
  budget TEXT DEFAULT '',
  message TEXT DEFAULT '',
  source_page TEXT DEFAULT '/',
  status TEXT NOT NULL DEFAULT 'New',
  assigned_to TEXT DEFAULT '',
  follow_up_date TEXT DEFAULT '',
  notes TEXT DEFAULT '',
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

_MIGRATE_COLS = [
    ("services", "slug", "TEXT NOT NULL DEFAULT ''"),
    ("services", "price_range", "TEXT NOT NULL DEFAULT ''"),
    ("services", "inclusions", "TEXT NOT NULL DEFAULT ''"),
    ("services", "seo_title", "TEXT NOT NULL DEFAULT ''"),
    ("services", "seo_description", "TEXT NOT NULL DEFAULT ''"),
    ("gallery_items", "is_client_project", "INTEGER NOT NULL DEFAULT 1"),
    ("locations", "slug", "TEXT NOT NULL DEFAULT ''"),
    ("locations", "seo_title", "TEXT NOT NULL DEFAULT ''"),
    ("locations", "seo_description", "TEXT NOT NULL DEFAULT ''"),
    ("enquiries", "email", "TEXT NOT NULL DEFAULT ''"),
    ("enquiries", "guest_count", "TEXT DEFAULT ''"),
    ("enquiries", "budget", "TEXT DEFAULT ''"),
    ("enquiries", "source_page", "TEXT DEFAULT '/'"),
    ("enquiries", "assigned_to", "TEXT DEFAULT ''"),
    ("enquiries", "follow_up_date", "TEXT DEFAULT ''"),
    ("enquiries", "notes", "TEXT DEFAULT ''"),
]

# ---------------------------------------------------------------------------
# Query / Storage Abstractions (Shared by LocalStore & SupabaseRestStore)
# ---------------------------------------------------------------------------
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
        self._conflict = None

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
    is_persistent = False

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
        for tbl, col, ddl in _MIGRATE_COLS:
            try:
                conn.execute(f"ALTER TABLE {tbl} ADD COLUMN {col} {ddl}")
            except sqlite3.OperationalError:
                pass
        conn.commit()
        if os.path.isfile(SEED_PATH):
            with open(SEED_PATH, "r", encoding="utf-8") as f:
                seed = json.load(f)
            for table in ("services", "locations", "site_content", "testimonials", "gallery_categories", "gallery_items", "faqs"):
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

# ---------------------------------------------------------------------------
# Zero-Dependency Supabase PostgREST + Storage Client
# ---------------------------------------------------------------------------
class _SupabaseQuery:
    def __init__(self, store, table):
        self._store = store
        self._table = table
        self._op = "select"
        self._cols = "*"
        self._payload = None
        self._filters = []
        self._orders = []
        self._limit = None
        self._conflict = None

    def select(self, cols="*"):
        self._op = "select"
        self._cols = cols.replace(" ", "")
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
        self._filters.append((k, "eq", v))
        return self

    def gt(self, k, v):
        self._filters.append((k, "gt", v))
        return self

    def order(self, k, desc=False):
        self._orders.append((k, "desc" if desc else "asc"))
        return self

    def limit(self, n):
        self._limit = int(n)
        return self

    def execute(self):
        params = []
        if self._op == "select":
            params.append(("select", self._cols))
        for k, op, v in self._filters:
            params.append((k, f"{op}.{v}"))
        if self._orders and self._op == "select":
            params.append(("order", ",".join(f"{k}.{d}" for k, d in self._orders)))
        if self._limit is not None and self._op == "select":
            params.append(("limit", str(self._limit)))
        if self._op == "upsert" and self._conflict:
            params.append(("on_conflict", self._conflict))

        qs = urllib.parse.urlencode(params)
        url = f"{self._store.url}/rest/v1/{self._table}" + (f"?{qs}" if qs else "")
        method = {"select": "GET", "insert": "POST", "upsert": "POST", "update": "PATCH", "delete": "DELETE"}[self._op]
        prefer = ["return=representation"]
        if self._op == "upsert":
            prefer.append("resolution=merge-duplicates")

        body = None
        if self._op in ("insert", "upsert", "update"):
            body = json.dumps(self._payload).encode("utf-8")

        headers = {
            "apikey": self._store.key,
            "Authorization": f"Bearer {self._store.key}",
            "Content-Type": "application/json",
            "Prefer": ",".join(prefer),
        }
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8")
            data = json.loads(raw) if raw.strip() else []
            return _QueryResult(data if isinstance(data, list) else [data])

class _SupabaseStorageBucket:
    def __init__(self, store, bucket):
        self._store = store
        self._bucket = bucket

    def upload(self, path, file, file_options=None):
        ct = (file_options or {}).get("content-type", "application/octet-stream")
        url = f"{self._store.url}/storage/v1/object/{self._bucket}/{urllib.parse.quote(path)}"
        req = urllib.request.Request(
            url,
            data=file,
            headers={
                "apikey": self._store.key,
                "Authorization": f"Bearer {self._store.key}",
                "Content-Type": ct,
                "x-upsert": "true",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            resp.read()

    def get_public_url(self, path):
        return f"{self._store.url}/storage/v1/object/public/{self._bucket}/{urllib.parse.quote(path)}"

    def remove(self, paths):
        url = f"{self._store.url}/storage/v1/object/{self._bucket}"
        req = urllib.request.Request(
            url,
            data=json.dumps({"prefixes": paths}).encode("utf-8"),
            headers={
                "apikey": self._store.key,
                "Authorization": f"Bearer {self._store.key}",
                "Content-Type": "application/json",
            },
            method="DELETE",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            resp.read()

    def create_signed_upload_url(self, path):
        url = f"{self._store.url}/storage/v1/object/upload/sign/{self._bucket}/{urllib.parse.quote(path)}"
        req = urllib.request.Request(
            url,
            data=b"{}",
            headers={
                "apikey": self._store.key,
                "Authorization": f"Bearer {self._store.key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        signed = data.get("url") or ""
        if signed.startswith("/"):
            signed = f"{self._store.url}/storage/v1{signed}"
        return {"signed_url": signed, "token": data.get("token")}

class _SupabaseStorageProxy:
    def __init__(self, store):
        self._store = store

    def from_(self, bucket):
        return _SupabaseStorageBucket(self._store, bucket)

class SupabaseRestStore:
    is_persistent = True

    def __init__(self, url, key):
        self.url = url
        self.key = key
        self.storage = _SupabaseStorageProxy(self)

    def table(self, name):
        return _SupabaseQuery(self, name)

_sb = None

def get_supabase():
    global _sb
    if _sb is None:
        if SUPABASE_URL and SUPABASE_KEY:
            _sb = SupabaseRestStore(SUPABASE_URL, SUPABASE_KEY)
        else:
            _sb = LocalStore(DB_PATH)
    return _sb

# ---------------------------------------------------------------------------
# Stateless HMAC-SHA256 Auth helpers (no secret derived from public code)
# ---------------------------------------------------------------------------
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "12345").strip() or "12345"
_DEFAULT_HASH = "$2b$12$N4xxVKi2m6cKuavmZFlrEePxsyNWO/MVfSmMhWcrSqGM0Fq.8NR/K"
ADMIN_PASSWORD_HASH = os.environ.get("ADMIN_PASSWORD_HASH", _DEFAULT_HASH).strip()

def _load_session_secret():
    env_sec = os.environ.get("SESSION_SECRET", "").strip()
    if env_sec:
        return env_sec
    if SUPABASE_KEY:
        return hashlib.sha256(("occasios-sess:" + SUPABASE_KEY).encode()).hexdigest()
    sec_path = "/tmp/.occasios_session_secret" if os.environ.get("VERCEL") else os.path.join(os.path.dirname(__file__), "..", ".session_secret")
    try:
        if os.path.isfile(sec_path):
            val = open(sec_path, "r", encoding="utf-8").read().strip()
            if len(val) >= 32:
                return val
        val = secrets.token_hex(32)
        with open(sec_path, "w", encoding="utf-8") as f:
            f.write(val)
        return val
    except Exception:
        return secrets.token_hex(32)

_SESSION_SECRET = _load_session_secret()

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
    try:
        res = sb.table("login_attempts") \
                .select("id,attempt_time") \
                .eq("ip", ip).eq("success", 0) \
                .gt("attempt_time", cutoff) \
                .execute()
        fails = len(res.data)
        if fails >= MAX_ATTEMPTS:
            last = max(r["attempt_time"] for r in res.data)
            remaining = int(WINDOW_SECS - (time.time() - last))
            return False, max(1, remaining)
    except Exception:
        pass
    return True, 0

def record_attempt(ip, success):
    sb = get_supabase()
    try:
        sb.table("login_attempts").insert(
            {"ip": ip, "attempt_time": time.time(), "success": 1 if success else 0}
        ).execute()
        if success:
            sb.table("login_attempts").delete().eq("ip", ip).eq("success", 0).execute()
    except Exception:
        pass

def verify_login(username, password, ip):
    allowed, wait = check_rate_limit(ip)
    if not allowed:
        mins = wait // 60 + 1
        return None, f"Too many failed login attempts. Locked out for {mins} more minutes."
    bcrypt_mod = get_bcrypt()
    env_plain = os.environ.get("ADMIN_PASSWORD", "").strip()
    valid_pw = False
    if env_plain:
        valid_pw = hmac.compare_digest(password, env_plain)
    else:
        valid_pw = bcrypt_mod.checkpw(password.encode(), ADMIN_PASSWORD_HASH.encode())
    if hmac.compare_digest(username, ADMIN_USERNAME) and valid_pw:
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
# Enquiry rate limit + notifications (non-blocking)
# ---------------------------------------------------------------------------
def check_enquiry_rate_limit(ip):
    sb = get_supabase()
    cutoff = time.time() - ENQUIRY_WINDOW_SECS
    key = f"enq:{ip}"
    try:
        rows = sb.table("login_attempts").select("id,attempt_time").eq("ip", key).gt("attempt_time", cutoff).execute().data
        if len(rows) >= ENQUIRY_RATE_LIMIT:
            return False
        sb.table("login_attempts").insert({"ip": key, "attempt_time": time.time(), "success": 1}).execute()
    except Exception:
        pass
    return True

def notify_team_async(lead):
    """Send optional notification via Resend or Webhook if env vars are configured."""
    resend_key = os.environ.get("RESEND_API_KEY", "").strip()
    notify_to = os.environ.get("NOTIFY_EMAIL", "").strip()
    if resend_key and notify_to:
        try:
            subject = f"New OCCASIOS Enquiry: {lead.get('event_type') or 'Event'} — {lead.get('name')}"
            lines = [
                f"Name: {lead.get('name')}",
                f"Phone: {lead.get('phone')}",
                f"Email: {lead.get('email') or 'Not provided'}",
                f"Event Type: {lead.get('event_type')}",
                f"Event Date: {lead.get('preferred_date') or 'Flexible'}",
                f"Location: {lead.get('address')}",
                f"Guests: {lead.get('guest_count') or 'Not specified'}",
                f"Budget: {lead.get('budget') or 'Not specified'}",
                f"Source Page: {lead.get('source_page') or '/'}",
                f"Requirements: {lead.get('message') or '—'}",
            ]
            payload = json.dumps({
                "from": os.environ.get("RESEND_FROM", "OCCASIOS Leads <onboarding@resend.dev>"),
                "to": [notify_to],
                "subject": subject,
                "text": "\n".join(lines),
            }).encode("utf-8")
            req = urllib.request.Request(
                "https://api.resend.com/emails",
                data=payload,
                headers={"Authorization": f"Bearer {resend_key}", "Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=3).read()
        except Exception:
            pass

    webhook_url = os.environ.get("WEBHOOK_NOTIFY_URL", "").strip()
    if webhook_url:
        try:
            req = urllib.request.Request(
                webhook_url,
                data=json.dumps({"event": "new_enquiry", "lead": lead}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=3).read()
        except Exception:
            pass

# ---------------------------------------------------------------------------
# File upload helper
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
    sb = get_supabase()
    try:
        q = sb.table("site_content").select("section,content_key,content_value,updated_at")
        if section:
            q = q.eq("section", section)
        q = q.eq("status", "published")
        return q.execute().data
    except Exception:
        return []

def _now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

URL_KEYS = {"social.instagram", "social.facebook", "announcement.link", "banner.image"}
REQUIRED_KEYS = {"hero.headline", "hero.subhead", "seo.title", "seo.description",
                 "contact.phone_number", "contact.phone_display", "contact.email"}
MAX_LEN = {"seo.title": 120, "seo.description": 320, "seo.keywords": 600, "hero.headline": 220}

def validate_content_item(key, value):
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
    "faqs": {
        "table": "faqs",
        "fields": ["category", "question", "answer", "status", "display_order"],
        "required": ["question", "answer"],
    },
}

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

def get_testimonials(published_only=True):
    sb = get_supabase()
    try:
        q = sb.table("testimonials").select("*")
        if published_only:
            q = q.eq("status", "published")
        return q.order("display_order").order("id").execute().data
    except Exception:
        return []

def get_faqs(published_only=True, category=None):
    sb = get_supabase()
    try:
        q = sb.table("faqs").select("*")
        if published_only:
            q = q.eq("status", "published")
        if category:
            q = q.eq("category", category)
        return q.order("display_order").order("id").execute().data
    except Exception:
        return []

def _lead_stats(rows):
    total = len(rows)
    counts = {s: 0 for s in LEAD_STATUSES}
    for r in rows:
        st = r.get("status", "New")
        if st == "Confirmed":
            st = "Won"
        elif st == "Archived":
            st = "Lost"
        if st in counts:
            counts[st] += 1
    won = counts["Won"]
    conv = round((won / total) * 100, 1) if total else 0.0
    return {
        "total": total,
        "new": counts["New"],
        "contacted": counts["Contacted"],
        "qualified": counts["Qualified"],
        "quotation_sent": counts["Quotation Sent"],
        "follow_up": counts["Follow-up"],
        "won": won,
        "lost": counts["Lost"],
        "conversion_rate": conv,
    }

# ---------------------------------------------------------------------------
# Vercel handler class
# ---------------------------------------------------------------------------
class handler(BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        pass

    def get_ip(self):
        fwd = self.headers.get("X-Forwarded-For")
        return fwd.split(",")[0].strip() if fwd else "127.0.0.1"

    def is_https(self):
        return bool(os.environ.get("VERCEL")) or self.headers.get("X-Forwarded-Proto", "") == "https"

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
            if n <= 0 or n > 60 * 1024 * 1024:
                return None if n > 60 * 1024 * 1024 else {}
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return None

    def send_json(self, data, status=200, cookie=None, public_cache=False):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        if public_cache and status == 200:
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        else:
            self.send_header("Cache-Control", "no-store")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def err(self, msg, status=400):
        self.send_json({"error": msg, "success": False}, status)

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    # ---- CMS admin routes ----
    def _cms(self, method, path, qs=None):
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

        if method == "GET" and path == "/api/admin/stats":
            def rows(t, cols="id,status"):
                try:
                    return sb.table(t).select(cols).execute().data
                except Exception:
                    return []
            gal, prj, svc = rows("gallery_items"), rows("projects"), rows("services")
            tst, loc, enq = rows("testimonials"), rows("locations", "id"), rows("enquiries", "id,status")
            faq_rows = rows("faqs")
            cnt = lambda r, s: len([x for x in r if x.get("status", "published") == s])
            cont = rows("site_content", "id,status,draft_value")
            content_drafts = len([c for c in cont if c.get("draft_value") is not None or c.get("status") != "published"])
            recent = []
            for t, label, titlef in (
                ("gallery_items", "Gallery", "title"),
                ("projects", "Project", "title"),
                ("services", "Service", "title"),
                ("testimonials", "Testimonial", "client_name"),
                ("faqs", "FAQ", "question"),
                ("site_content", "Site content", "content_key"),
            ):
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
                "faqs": len(faq_rows), "locations": len(loc), "enquiries": len(enq),
                "lead_stats": _lead_stats(enq),
                "storage_mode": "supabase" if getattr(sb, "is_persistent", False) else "ephemeral-sqlite",
                "drafts": cnt(gal, "draft") + cnt(prj, "draft") + cnt(svc, "draft") + cnt(tst, "draft") + content_drafts,
                "recent": recent[:8], "last_published": last_pub}})
            return True

        if method == "GET" and path == "/api/admin/content":
            data = sb.table("site_content").select("*").order("section").order("content_key").execute().data
            self.send_json({"success": True, "content": data})
            return True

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
            storage_bucket = sb.storage.from_(BUCKET)
            if hasattr(storage_bucket, "create_signed_upload_url"):
                res = storage_bucket.create_signed_upload_url(spath)
                signed = res.get("signed_url") or res.get("signedUrl") or res.get("signedURL")
                self.send_json({"success": True, "mode": "signed", "path": spath, "signed_url": signed,
                                "token": res.get("token"),
                                "public_url": storage_bucket.get_public_url(spath),
                                "content_type": SAFE_UPLOAD_EXT[ext]})
            else:
                self.send_json({"success": True, "mode": "direct", "upload_url": "/api/admin/upload",
                                "path": spath, "content_type": SAFE_UPLOAD_EXT[ext]})
            return True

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
                log_publish(sb, table, "create", row.get("title") or row.get("name") or row.get("question", ""), user)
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

    # ---- GET ----
    def do_GET(self):
        try:
            self._handle_get()
        except Exception:
            traceback.print_exc()
            self.err("Internal server error. Please try again.", 500)

    def _handle_get(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        if self._cms("GET", path, qs):
            return
        sb = get_supabase()

        if path.startswith("/api/media/"):
            name = urllib.parse.unquote(path[len("/api/media/"):]).strip("/")
            if not hasattr(sb, "_conn"):
                return self.err("Media not found", 404)
            rows = sb.table("media_files").select("content_type,data").eq("name", name).execute().data
            if not rows:
                return self.err("Media not found", 404)
            ct = rows[0]["content_type"]
            if "svg" in ct.lower():
                ct = "application/octet-stream"
            blob = bytes(rows[0]["data"])
            self.send_response(200)
            self.send_header("Content-Type", ct)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(blob)))
            self.send_header("Cache-Control", "public, max-age=31536000, immutable")
            self.end_headers()
            self.wfile.write(blob)
            return

        if path == "/api/services":
            try:
                rows = sb.table("services").select("*").eq("status", "published").order("display_order").order("id").execute().data
            except Exception:
                rows = sb.table("services").select("*").order("id").execute().data
            self.send_json({"success": True, "services": rows}, public_cache=True)
            return

        if path == "/api/gallery":
            try:
                rows = sb.table("gallery_items").select("*").eq("status", "published").order("display_order").order("id").execute().data
            except Exception:
                rows = None
            if not rows:
                try:
                    with open(SEED_PATH, "r", encoding="utf-8") as f:
                        rows = json.load(f).get("gallery", [])
                except Exception:
                    rows = []
            self.send_json({"success": True, "gallery": rows}, public_cache=True)
            return

        if path == "/api/gallery-categories":
            rows = sb.table("gallery_categories").select("*").eq("status", "published").order("display_order").order("id").execute().data
            self.send_json({"success": True, "categories": rows}, public_cache=True)
            return

        if path == "/api/locations":
            try:
                rows = sb.table("locations").select("*").eq("is_active", 1).order("display_order").execute().data
                self.send_json({"success": True, "locations": rows}, public_cache=True)
            except Exception:
                self.send_json({"success": True, "locations": []})
            return

        if path == "/api/testimonials":
            rows = get_testimonials(published_only=True)
            self.send_json({"success": True, "testimonials": rows}, public_cache=True)
            return

        if path == "/api/faqs":
            cat = qs.get("category", [None])[0]
            rows = get_faqs(published_only=True, category=cat)
            self.send_json({"success": True, "faqs": rows}, public_cache=True)
            return

        if path == "/api/projects":
            rows = sb.table("projects").select("*").eq("status", "published").order("display_order").order("id").execute().data
            self.send_json({"success": True, "projects": rows}, public_cache=True)
            return

        if path == "/api/content":
            section = qs.get("section", [None])[0]
            rows = get_site_content(section=section)
            cmap = {f'{r["section"]}.{r["content_key"]}': r["content_value"] for r in rows}
            self.send_json({"success": True, "content": rows, "map": cmap}, public_cache=True)
            return

        if path == "/api/admin/me":
            username = self.require_auth()
            if not username:
                return self.err("Unauthorized", 401)
            self.send_json({"success": True, "username": username})
            return

        if path == "/api/admin/services":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            rows = sb.table("services").select("*").order("display_order").order("id").execute().data
            self.send_json({"success": True, "services": rows})
            return

        if path == "/api/admin/gallery":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            try:
                rows = sb.table("gallery_items").select("*").order("display_order", desc=False).order("id").execute().data
            except Exception:
                rows = sb.table("gallery_items").select("*").order("id").execute().data
            self.send_json({"success": True, "gallery": rows})
            return

        if path == "/api/admin/locations":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            try:
                rows = sb.table("locations").select("*").order("display_order").execute().data
                self.send_json({"success": True, "locations": rows})
            except Exception:
                self.send_json({"success": True, "locations": []})
            return

        if path == "/api/admin/enquiries":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            all_rows = sb.table("enquiries").select("*").order("id", desc=True).execute().data
            stats = _lead_stats(all_rows)
            rows = list(all_rows)
            status_f = qs.get("status", [None])[0]
            service_f = qs.get("service", [None])[0]
            search_f = qs.get("search", [None])[0]
            date_from = qs.get("from", [None])[0]
            date_to = qs.get("to", [None])[0]
            if status_f and status_f != "All":
                rows = [r for r in rows if r.get("status") == status_f]
            if service_f and service_f != "All":
                rows = [r for r in rows if (r.get("event_type") or "") == service_f]
            if date_from:
                rows = [r for r in rows if (r.get("created_at") or "")[:10] >= date_from]
            if date_to:
                rows = [r for r in rows if (r.get("created_at") or "")[:10] <= date_to]
            if search_f:
                s = search_f.lower()
                rows = [r for r in rows if s in " ".join([
                    str(r.get("name", "")), str(r.get("phone", "")), str(r.get("email", "")),
                    str(r.get("address", "")), str(r.get("message", "")),
                    str(r.get("event_type", "")), str(r.get("notes", "")),
                    str(r.get("assigned_to", "")),
                ]).lower()]
            self.send_json({"success": True, "enquiries": rows, "stats": stats})
            return

        if path == "/api/admin/enquiries/export":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            rows = sb.table("enquiries").select("*").order("id", desc=True).execute().data
            out = io.StringIO()
            w = csv.writer(out)
            w.writerow([
                "ID", "Name", "Phone", "Email", "Location", "Event Type",
                "Event Date", "Guests", "Budget", "Source Page", "Status",
                "Assigned To", "Follow-up Date", "Internal Notes", "Requirements", "Received At"
            ])
            for r in rows:
                w.writerow([
                    r.get("id"), r.get("name"), r.get("phone"), r.get("email", ""),
                    r.get("address"), r.get("event_type", ""), r.get("preferred_date", ""),
                    r.get("guest_count", ""), r.get("budget", ""), r.get("source_page", ""),
                    r.get("status"), r.get("assigned_to", ""), r.get("follow_up_date", ""),
                    r.get("notes", ""), r.get("message", ""), r.get("created_at"),
                ])
            csv_bytes = out.getvalue().encode("utf-8-sig")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", "attachment; filename=occasios_enquiries.csv")
            self.send_header("Content-Length", str(len(csv_bytes)))
            self.end_headers()
            self.wfile.write(csv_bytes)
            return

        if path == "/api/admin/testimonials":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            rows = get_testimonials(published_only=False)
            self.send_json({"success": True, "testimonials": rows})
            return

        if path == "/api/health":
            self.send_json({
                "success": True,
                "status": "ok",
                "persistence": "supabase" if getattr(sb, "is_persistent", False) else "ephemeral-sqlite",
                "timestamp": time.time(),
            })
            return

        self.err("Not found", 404)

    # ---- POST ----
    def do_POST(self):
        try:
            self._handle_post()
        except Exception:
            traceback.print_exc()
            self.err("Internal server error. Please try again.", 500)

    def _handle_post(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if self._cms("POST", path):
            return
        sb = get_supabase()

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
            sec_flag = " Secure;" if self.is_https() else ""
            cookie = f"session_token={token}; Path=/; HttpOnly;{sec_flag} SameSite=Lax; Max-Age=604800"
            return self.send_json({"success": True, "token": token}, cookie=cookie)

        if path == "/api/admin/logout":
            destroy_session(self.get_token())
            cookie = "session_token=; Path=/; HttpOnly; Max-Age=0"
            return self.send_json({"success": True}, cookie=cookie)

        if path == "/api/enquiries":
            body = self.read_json()
            if not body:
                return self.err("Invalid request body.")
            # Honeypot spam trap
            if str(body.get("website", "")).strip() or str(body.get("company_url", "")).strip():
                return self.send_json({"success": True, "id": 0}, 201)

            if not check_enquiry_rate_limit(self.get_ip()):
                return self.err("Too many enquiries submitted recently. Please call or WhatsApp us directly on +91 6297194589.", 429)

            name = str(body.get("name", "")).strip()[:120]
            phone = str(body.get("phone", "")).strip()[:30]
            email = str(body.get("email", "")).strip()[:150]
            addr = str(body.get("address", "")).strip()[:200]
            event_type = str(body.get("eventType", body.get("event_type", ""))).strip()[:120]
            pref_date = str(body.get("preferredDate", body.get("preferred_date", "")) or "").strip()[:40]
            guest_count = str(body.get("guestCount", body.get("guest_count", "")) or "").strip()[:50]
            budget = str(body.get("budget", "") or "").strip()[:80]
            message = str(body.get("message", "") or "").strip()[:2000]
            source_page = str(body.get("sourcePage", body.get("source_page", "/")) or "/").strip()[:200]

            digits = _re.sub(r"\D", "", phone)
            if len(name) < 2:
                return self.err("Please enter your full name.", 400)
            if len(digits) < 7 or len(digits) > 15:
                return self.err("Please enter a valid phone number.", 400)
            if len(addr) < 2:
                return self.err("Please enter your event location or city.", 400)
            if email and not _re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
                return self.err("Please enter a valid email address.", 400)

            # Deduplicate identical phone+event_type submissions within 2 minutes
            try:
                recent = sb.table("enquiries").select("id,created_at").eq("phone", phone).eq("event_type", event_type).order("id", desc=True).limit(1).execute().data
                if recent:
                    last_ts = recent[0].get("created_at", "")
                    # Compare UTC date-time string if ISO/SQLite format
                    now_utc = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(time.time() - 120))
                    if last_ts.replace("T", " ")[:19] >= now_utc:
                        return self.send_json({
                            "success": True,
                            "duplicate": True,
                            "id": recent[0]["id"],
                            "message": "Your enquiry has already been received. Our team will connect shortly.",
                        }, 200)
            except Exception:
                pass

            lead_payload = {
                "name": name,
                "phone": phone,
                "email": email,
                "address": addr,
                "event_type": event_type,
                "preferred_date": pref_date,
                "guest_count": guest_count,
                "budget": budget,
                "message": message,
                "source_page": source_page,
                "status": "New",
            }
            row = sb.table("enquiries").insert(lead_payload).execute()
            new_id = row.data[0]["id"] if row.data else None
            notify_team_async(lead_payload)
            return self.send_json({"success": True, "id": new_id}, 201)

        if path == "/api/admin/services":
            user = self.require_auth()
            if not user:
                return self.err("Unauthorized", 401)
            body = self.read_json()
            if not body:
                return self.err("Invalid body.")
            row = sb.table("services").insert({
                "category": str(body.get("category", "")).strip(),
                "title": str(body.get("title", "")).strip(),
                "description": str(body.get("description", "")).strip(),
                "image": str(body.get("image", "")).strip(),
                "slug": str(body.get("slug", "")).strip(),
                "price_range": str(body.get("price_range", "")).strip(),
                "inclusions": str(body.get("inclusions", "")).strip(),
                "seo_title": str(body.get("seo_title", "")).strip(),
                "seo_description": str(body.get("seo_description", "")).strip(),
                "needs_image": 1 if body.get("needs_image") else 0,
                "status": "draft" if body.get("status") == "draft" else "published",
                "display_order": int(body.get("display_order", 999) or 999),
            }).execute()
            log_publish(sb, "services", "publish" if body.get("status") != "draft" else "create", str(body.get("title", "")), user)
            new_id = row.data[0]["id"] if row.data else None
            return self.send_json({"success": True, "id": new_id, "message": "Service added."})

        if path.startswith("/api/admin/services/") and path.endswith("/image"):
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            svc_id = int(path.strip("/").split("/")[3])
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
            mime = SAFE_UPLOAD_EXT[ext]
            pub_url = upload_to_storage(file_bytes, f"service_{svc_id}{ext}", mime)
            sb.table("services").update({"image": pub_url, "needs_image": 0}).eq("id", svc_id).execute()
            return self.send_json({"success": True, "url": pub_url})

        if path == "/api/admin/gallery":
            user = self.require_auth()
            if not user:
                return self.err("Unauthorized", 401)
            body = self.read_json()
            if not body:
                return self.err("Invalid body.")
            g_type = str(body.get("type", "photo"))
            if g_type not in ("photo", "video"):
                return self.err("type must be 'photo' or 'video'.")
            insert_data = {
                "type": g_type,
                "url": str(body.get("url", "")).strip(),
                "title": str(body.get("title", "")).strip(),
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
            if "description" in body:
                insert_data["description"] = str(body["description"]).strip()
            if "status" in body:
                insert_data["status"] = str(body["status"]).strip()
            if "is_featured" in body:
                insert_data["is_featured"] = 1 if body["is_featured"] else 0
            if "is_client_project" in body:
                insert_data["is_client_project"] = 1 if body["is_client_project"] else 0
            if "display_order" in body:
                insert_data["display_order"] = int(body["display_order"])
            row = sb.table("gallery_items").insert(insert_data).execute()
            new_id = row.data[0]["id"] if row.data else None
            if insert_data.get("status", "published") == "published":
                log_publish(sb, "gallery_items", "publish", insert_data["title"], user)
            return self.send_json({"success": True, "id": new_id, "message": "Gallery item added."})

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
            if ext not in SAFE_UPLOAD_EXT:
                return self.err("Invalid format. Allowed: JPG, PNG, WEBP, GIF, MP4, WEBM, MOV.", 400)
            file_bytes = base64.b64decode(raw)
            if len(file_bytes) > 50 * 1024 * 1024:
                return self.err("File exceeds 50 MB limit.", 400)
            mime = SAFE_UPLOAD_EXT[ext]
            pub_url = upload_to_storage(file_bytes, f"gallery{ext}", mime)
            return self.send_json({"success": True, "url": pub_url})

        if path == "/api/admin/locations":
            if not self.require_auth():
                return self.err("Unauthorized", 401)
            body = self.read_json()
            if not body or not body.get("name"):
                return self.err("Location name is required.", 400)
            res = sb.table("locations").insert({
                "name": str(body["name"]).strip(),
                "slug": str(body.get("slug", "")).strip(),
                "subtitle": str(body.get("subtitle", "")).strip(),
                "description": str(body.get("description", "")).strip(),
                "seo_title": str(body.get("seo_title", "")).strip(),
                "seo_description": str(body.get("seo_description", "")).strip(),
                "is_active": 1 if body.get("is_active", 1) else 0,
                "display_order": int(body.get("display_order", 0))
            }).execute()
            new_id = res.data[0]["id"] if res.data else None
            return self.send_json({"success": True, "id": new_id, "message": "Location added."})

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
            if ext not in SAFE_UPLOAD_EXT:
                return self.err("Unsupported file format. Allowed: JPG, PNG, WEBP, GIF, MP4, WEBM, MOV.", 400)
            file_bytes = base64.b64decode(raw)
            if len(file_bytes) > 50 * 1024 * 1024:
                return self.err("File exceeds 50 MB limit.", 400)
            mime = SAFE_UPLOAD_EXT[ext]
            if not getattr(sb, "is_persistent", False) and mime.startswith("image/") and len(file_bytes) <= 2 * 1024 * 1024:
                b64 = base64.b64encode(file_bytes).decode("ascii")
                pub_url = f"data:{mime};base64,{b64}"
                return self.send_json({"success": True, "url": pub_url, "path": "", "filename": fn})
            pub_url = upload_to_storage(file_bytes, fn, mime)
            spath = urllib.parse.unquote(pub_url.replace("/api/media/", "", 1)) if pub_url.startswith("/api/media/") else ""
            return self.send_json({"success": True, "url": pub_url, "path": spath, "filename": fn})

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
            except Exception:
                traceback.print_exc()
                return self.err("Failed to save testimonial.", 500)

        self.err("Not found", 404)

    # ---- PUT ----
    def do_PUT(self):
        try:
            self._handle_put()
        except Exception:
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
            for f in ("slug", "price_range", "inclusions", "seo_title", "seo_description"):
                if f in body:
                    update[f] = str(body[f] or "").strip()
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
            if "description" in body:
                update_data["description"] = str(body["description"]).strip()
            if "status" in body:
                update_data["status"] = str(body["status"]).strip()
            if "is_featured" in body:
                update_data["is_featured"] = 1 if body["is_featured"] else 0
            if "is_client_project" in body:
                update_data["is_client_project"] = 1 if body["is_client_project"] else 0
            if "display_order" in body:
                update_data["display_order"] = int(body["display_order"])
            sb.table("gallery_items").update(update_data).eq("id", item_id).execute()
            if update_data.get("status") == "published":
                log_publish(sb, "gallery_items", "publish", f"id {item_id}", user)
            return self.send_json({"success": True, "message": "Gallery item updated."})

        if path.startswith("/api/admin/enquiries/"):
            enq_id = int(path.strip("/").split("/")[3])
            body = self.read_json()
            if not body:
                return self.err("Invalid body.")
            update = {"updated_at": _now_iso()}
            if "status" in body:
                st = str(body["status"]).strip()
                if st not in LEAD_STATUSES and st not in ("Confirmed", "Archived"):
                    return self.err("Invalid lead status.", 422)
                update["status"] = st
            for f in ("assigned_to", "follow_up_date", "notes", "budget", "guest_count"):
                if f in body:
                    update[f] = str(body[f] or "").strip()[:1000]
            sb.table("enquiries").update(update).eq("id", enq_id).execute()
            return self.send_json({"success": True, "message": "Lead updated."})

        if path.startswith("/api/admin/locations/"):
            loc_id = int(path.strip("/").split("/")[3])
            body = self.read_json()
            if not body or not body.get("name"):
                return self.err("Location name is required.", 400)
            sb.table("locations").update({
                "name": str(body["name"]).strip(),
                "slug": str(body.get("slug", "")).strip(),
                "subtitle": str(body.get("subtitle", "")).strip(),
                "description": str(body.get("description", "")).strip(),
                "seo_title": str(body.get("seo_title", "")).strip(),
                "seo_description": str(body.get("seo_description", "")).strip(),
                "is_active": 1 if body.get("is_active", 1) else 0,
                "display_order": int(body.get("display_order", 0)),
                "updated_at": _now_iso(),
            }).eq("id", loc_id).execute()
            return self.send_json({"success": True, "message": "Location updated."})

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
            except Exception:
                traceback.print_exc()
                return self.err("Failed to update testimonial.", 500)

        self.err("Not found", 404)

    # ---- DELETE ----
    def do_DELETE(self):
        try:
            self._handle_delete()
        except Exception:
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
            try:
                item = sb.table("gallery_items").select("*").eq("id", item_id).execute()
                if item.data and item.data[0].get("storage_path"):
                    sb.storage.from_(BUCKET).remove([item.data[0]["storage_path"]])
                elif item.data and item.data[0].get("url", "").startswith("http"):
                    url = item.data[0]["url"]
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
