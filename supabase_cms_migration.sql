-- ============================================================
-- OCCASIOS CMS MIGRATION  (idempotent - safe to re-run)
-- Run in Supabase Dashboard -> SQL Editor, AFTER supabase_schema.sql.
-- Then run supabase_cms_seed.sql once to load default site text.
-- ============================================================

-- ---- Gallery: new columns -----------------------------------
ALTER TABLE gallery_items
  ADD COLUMN IF NOT EXISTS description       TEXT    NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS status            TEXT    NOT NULL DEFAULT 'published',
  ADD COLUMN IF NOT EXISTS is_featured       INTEGER NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS is_client_project INTEGER NOT NULL DEFAULT 1,
  ADD COLUMN IF NOT EXISTS display_order     INTEGER NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS storage_path      TEXT;

-- ---- Services: publish status + order + pricing + SEO -------
ALTER TABLE services
  ADD COLUMN IF NOT EXISTS slug            TEXT    NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS price_range     TEXT    NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS inclusions      TEXT    NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS seo_title       TEXT    NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS seo_description TEXT    NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS status          TEXT    NOT NULL DEFAULT 'published',
  ADD COLUMN IF NOT EXISTS display_order   INTEGER NOT NULL DEFAULT 0;

-- ---- Locations: slug + SEO ----------------------------------
ALTER TABLE locations
  ADD COLUMN IF NOT EXISTS slug            TEXT NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS seo_title       TEXT NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS seo_description TEXT NOT NULL DEFAULT '';

-- ---- Enquiries: Lead Management CRM fields ------------------
ALTER TABLE enquiries
  ADD COLUMN IF NOT EXISTS email          TEXT NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS guest_count    TEXT DEFAULT '',
  ADD COLUMN IF NOT EXISTS budget         TEXT DEFAULT '',
  ADD COLUMN IF NOT EXISTS source_page    TEXT DEFAULT '/',
  ADD COLUMN IF NOT EXISTS assigned_to    TEXT DEFAULT '',
  ADD COLUMN IF NOT EXISTS follow_up_date TEXT DEFAULT '',
  ADD COLUMN IF NOT EXISTS notes          TEXT DEFAULT '';

-- ---- FAQs ---------------------------------------------------
CREATE TABLE IF NOT EXISTS faqs (
  id            SERIAL PRIMARY KEY,
  category      TEXT NOT NULL DEFAULT 'general',
  question      TEXT NOT NULL,
  answer        TEXT NOT NULL,
  status        TEXT NOT NULL DEFAULT 'published',
  display_order INTEGER NOT NULL DEFAULT 0,
  created_at    TIMESTAMPTZ DEFAULT NOW(),
  updated_at    TIMESTAMPTZ DEFAULT NOW()
);

-- ---- Gallery categories -------------------------------------
CREATE TABLE IF NOT EXISTS gallery_categories (
  id            SERIAL PRIMARY KEY,
  name          TEXT UNIQUE NOT NULL,
  description   TEXT NOT NULL DEFAULT '',
  status        TEXT NOT NULL DEFAULT 'published',
  display_order INTEGER NOT NULL DEFAULT 0,
  created_at    TIMESTAMPTZ DEFAULT NOW(),
  updated_at    TIMESTAMPTZ DEFAULT NOW()
);

-- ---- Site content (key/value, draft + published) ------------
CREATE TABLE IF NOT EXISTS site_content (
  id            SERIAL PRIMARY KEY,
  section       TEXT NOT NULL,
  content_key   TEXT NOT NULL,
  content_value TEXT NOT NULL DEFAULT '',   -- LIVE (published) value
  draft_value   TEXT,                       -- unpublished edit, NULL when none
  status        TEXT NOT NULL DEFAULT 'published',
  published_at  TIMESTAMPTZ DEFAULT NOW(),
  updated_at    TIMESTAMPTZ DEFAULT NOW(),
  UNIQUE (section, content_key)
);
ALTER TABLE site_content ADD COLUMN IF NOT EXISTS draft_value  TEXT;
ALTER TABLE site_content ADD COLUMN IF NOT EXISTS published_at TIMESTAMPTZ DEFAULT NOW();
CREATE UNIQUE INDEX IF NOT EXISTS site_content_section_key_uq ON site_content (section, content_key);

-- ---- Testimonials -------------------------------------------
CREATE TABLE IF NOT EXISTS testimonials (
  id            SERIAL PRIMARY KEY,
  client_name   TEXT NOT NULL,
  event_type    TEXT NOT NULL DEFAULT '',
  review_text   TEXT NOT NULL,
  rating        INTEGER NOT NULL DEFAULT 5,
  status        TEXT NOT NULL DEFAULT 'published',
  display_order INTEGER NOT NULL DEFAULT 0,
  created_at    TIMESTAMPTZ DEFAULT NOW(),
  updated_at    TIMESTAMPTZ DEFAULT NOW()
);

-- ---- Portfolio / projects -----------------------------------
CREATE TABLE IF NOT EXISTS projects (
  id            SERIAL PRIMARY KEY,
  title         TEXT NOT NULL,
  event_type    TEXT NOT NULL DEFAULT '',
  location      TEXT NOT NULL DEFAULT '',
  description   TEXT NOT NULL DEFAULT '',
  image         TEXT NOT NULL DEFAULT '',
  event_date    TEXT NOT NULL DEFAULT '',
  status        TEXT NOT NULL DEFAULT 'draft',
  display_order INTEGER NOT NULL DEFAULT 0,
  created_at    TIMESTAMPTZ DEFAULT NOW(),
  updated_at    TIMESTAMPTZ DEFAULT NOW()
);

-- ---- Publish log (dashboard: "last published") --------------
CREATE TABLE IF NOT EXISTS publish_log (
  id         SERIAL PRIMARY KEY,
  entity     TEXT NOT NULL,
  action     TEXT NOT NULL,
  detail     TEXT NOT NULL DEFAULT '',
  actor      TEXT NOT NULL DEFAULT '',
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- ROW LEVEL SECURITY
-- All writes go through the server-side API (service role key,
-- only after an authenticated admin session). The anon/public
-- key can ONLY read published content. Private tables
-- (admin_users, sessions, login_attempts, enquiries, publish_log)
-- have RLS enabled and NO policies => no public access at all.
-- ============================================================
ALTER TABLE admin_users        ENABLE ROW LEVEL SECURITY;
ALTER TABLE sessions           ENABLE ROW LEVEL SECURITY;
ALTER TABLE login_attempts     ENABLE ROW LEVEL SECURITY;
ALTER TABLE enquiries          ENABLE ROW LEVEL SECURITY;
ALTER TABLE publish_log        ENABLE ROW LEVEL SECURITY;
ALTER TABLE services           ENABLE ROW LEVEL SECURITY;
ALTER TABLE gallery_items      ENABLE ROW LEVEL SECURITY;
ALTER TABLE gallery_categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE locations          ENABLE ROW LEVEL SECURITY;
ALTER TABLE site_content       ENABLE ROW LEVEL SECURITY;
ALTER TABLE testimonials       ENABLE ROW LEVEL SECURITY;
ALTER TABLE projects           ENABLE ROW LEVEL SECURITY;
ALTER TABLE faqs               ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS public_read_services   ON services;
DROP POLICY IF EXISTS public_read_gallery    ON gallery_items;
DROP POLICY IF EXISTS public_read_galcats    ON gallery_categories;
DROP POLICY IF EXISTS public_read_locations  ON locations;
DROP POLICY IF EXISTS public_read_content    ON site_content;
DROP POLICY IF EXISTS public_read_testi      ON testimonials;
DROP POLICY IF EXISTS public_read_projects   ON projects;
DROP POLICY IF EXISTS public_read_faqs       ON faqs;

CREATE POLICY public_read_services  ON services           FOR SELECT TO anon, authenticated USING (status = 'published');
CREATE POLICY public_read_gallery   ON gallery_items      FOR SELECT TO anon, authenticated USING (status = 'published');
CREATE POLICY public_read_galcats   ON gallery_categories FOR SELECT TO anon, authenticated USING (status = 'published');
CREATE POLICY public_read_locations ON locations          FOR SELECT TO anon, authenticated USING (is_active = 1);
CREATE POLICY public_read_content   ON site_content       FOR SELECT TO anon, authenticated USING (status = 'published');
CREATE POLICY public_read_testi     ON testimonials       FOR SELECT TO anon, authenticated USING (status = 'published');
CREATE POLICY public_read_projects  ON projects           FOR SELECT TO anon, authenticated USING (status = 'published');
CREATE POLICY public_read_faqs      ON faqs               FOR SELECT TO anon, authenticated USING (status = 'published');

-- Defence in depth: public roles may never write via PostgREST.
REVOKE INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public FROM anon, authenticated;
REVOKE ALL ON admin_users, sessions, login_attempts, enquiries, publish_log FROM anon, authenticated;

-- ============================================================
-- STORAGE: create a PUBLIC bucket named "uploads" in the dashboard
-- (Storage -> New bucket -> Public ON). Public buckets allow reads
-- by URL only; uploads/deletes happen server-side with the service
-- role (signed upload URLs), so no storage write policies are added.
-- ============================================================
