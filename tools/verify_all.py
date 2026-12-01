"""tools/verify_all.py — End-to-end SEO, HTML, asset, link, and API verification for OCCASIOS."""
import os
import re
import sys
import json
import threading
import urllib.request
import urllib.error
import http.cookiejar
from http.server import HTTPServer
import xml.etree.ElementTree as ET

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import api.index as idx

# 1. Validate sitemap.xml, HTML files, SEO tags, JSON-LD, internal links & images
tree = ET.parse("sitemap.xml")
ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
locs = [el.text for el in tree.findall(".//s:loc", ns)]
assert len(locs) == 32, f"Expected 32 URLs, got {len(locs)}"

titles, metas = set(), set()
for loc in locs:
    slug = loc.replace("https://occasios.in", "").strip("/")
    fn = "index.html" if not slug else f"{slug}.html"
    assert os.path.isfile(fn), f"Missing {fn}"
    txt = open(fn, encoding="utf-8").read()
    t = re.search(r"<title>(.*?)</title>", txt, re.S)
    m = re.search(r'<meta name="description" content="(.*?)"', txt, re.S)
    c = re.search(r'<link rel="canonical" href="(.*?)"', txt)
    h1 = re.search(r"<h1\b[^>]*>(.*?)</h1>", txt, re.S)
    assert t and m and c and h1, f"Missing SEO tag in {fn}"
    assert c.group(1) == loc, f"Canonical mismatch in {fn}: {c.group(1)} != {loc}"
    assert t.group(1) not in titles, f"Duplicate title in {fn}"
    assert m.group(1) not in metas, f"Duplicate meta in {fn}"
    titles.add(t.group(1))
    metas.add(m.group(1))
    for ld in re.findall(r'<script type="application/ld\+json">(.*?)</script>', txt, re.S):
        json.loads(ld)
    for src in re.findall(r'(?:src|href)="(/assets/[^"]+|/favicon[^"]+|/apple-touch-icon\.png)"', txt):
        path_only = src.split("?")[0].lstrip("/")
        assert os.path.isfile(path_only), f"Missing asset {path_only} referenced in {fn}"
    for href in re.findall(r'href="(/[a-z0-9-]+)"', txt):
        if href in ("/admin",):
            continue
        assert os.path.isfile(href.lstrip("/") + ".html"), f"Broken internal link {href} in {fn}"

assert os.path.isfile("404.html")
print("SEO/HTML/Asset/Link check PASSED for all 32 pages + 404.html!")

# 2. Live API server test
srv = HTTPServer(("127.0.0.1", 0), idx.handler)
port = srv.server_address[1]
t = threading.Thread(target=srv.serve_forever, daemon=True)
t.start()
base = f"http://127.0.0.1:{port}"
cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))


def req(path, method="GET", body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    r = urllib.request.Request(base + path, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with opener.open(r, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


st, d = req("/api/health")
assert st == 200 and d["success"]
for ep in ("/api/services", "/api/gallery", "/api/content", "/api/faqs"):
    st, _ = req(ep)
    assert st == 200, f"{ep} returned {st}"

# Enquiry validation + honeypot + create + dedupe
st, _ = req("/api/enquiries", "POST", {"name": "A", "phone": "123", "address": "K"})
assert st == 400
st, d = req("/api/enquiries", "POST", {"name": "Bot", "phone": "9830011111", "address": "Kolkata", "website": "http://spam.com"})
assert st == 201 and d["id"] == 0
st, d = req("/api/enquiries", "POST", {
    "name": "Test Client",
    "phone": "9830012345",
    "email": "test@example.com",
    "address": "Salt Lake",
    "eventType": "Wedding Management",
    "guestCount": "250",
    "budget": "₹5 – ₹10 Lakhs",
    "sourcePage": "/wedding-management",
})
assert st == 201 and d["id"]
enq_id = d["id"]
st, d2 = req("/api/enquiries", "POST", {
    "name": "Test Client",
    "phone": "9830012345",
    "address": "Salt Lake",
    "eventType": "Wedding Management",
})
assert st == 200 and d2.get("duplicate")

# Auth + SVG block + Lead update + FAQ CRUD + cleanup
st, _ = req("/api/admin/login", "POST", {"username": "12345", "password": "wrong"})
assert st == 401
st, _ = req("/api/admin/login", "POST", {"username": "12345", "password": "54321"})
assert st == 200
st, d = req("/api/admin/stats")
assert st == 200 and "lead_stats" in d["stats"]
st, _ = req("/api/admin/upload", "POST", {"filename": "xss.svg", "file_data": "PHN2Zz48L3N2Zz4="})
assert st == 400
st, _ = req(f"/api/admin/enquiries/{enq_id}", "PUT", {"status": "Quotation Sent", "assigned_to": "Team", "notes": "Sent"})
assert st == 200
st, fd = req("/api/admin/faqs", "POST", {"category": "general", "question": "Test Q?", "answer": "Test A."})
assert st == 200 and fd["id"]
st, _ = req(f"/api/admin/faqs/{fd['id']}", "DELETE")
assert st == 200
st, _ = req(f"/api/admin/enquiries/{enq_id}", "DELETE")
assert st == 200
srv.shutdown()
print("API end-to-end verification PASSED!")
