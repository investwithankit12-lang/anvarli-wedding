-- Seed default content (matches current live site text). Safe to re-run: existing keys are kept.
INSERT INTO site_content (section, content_key, content_value, status) VALUES
('hero','headline','Where Bengali tradition becomes an unforgettable celebration','published'),
('hero','subhead','Weddings, receptions, mehendi, haldi, birthdays and corporate events — planned and styled across Kolkata and West Bengal.','published'),
('services','title','Bespoke Event Management & Styling','published'),
('services','description','From sacred Vedic rituals to high-energy private celebrations and grand corporate productions, we curate atmospheres with royal Bengali elegance, meticulous logistics, and single-point vendor accountability.','published'),
('gallery','title','Moments of Heritage & Grandeur','published'),
('gallery','description','A curated glimpse into signature mandaps, Gaye Holud pavilions, and grand evening receptions across Kolkata and beyond.','published'),
('testimonials','title','Reflections From Our Families','published'),
('testimonials','description','Authentic words from couples and hosts who trusted us with their defining moments.','published'),
('contact','title','Start Planning Your Celebration','published'),
('contact','description','Every celebration begins with an unhurried conversation. Share your preferred date, location, and vision, and our senior stylists will prepare an initial styling framework.','published'),
('contact','phone_display','(+91) 6297194589','published'),
('contact','email','info@occasios.in','published'),
('contact','address','South Kolkata Studio, Ballygunge Circular Road, Kolkata 700019, West Bengal','published'),
('footer','tagline','Plan • Celebrate • Cherish — Where Bengali tradition becomes an unforgettable celebration.','published'),
('footer','location_line','Based in Kolkata • Serving all 23 districts across West Bengal','published'),
('social','instagram','https://www.instagram.com/occasios.in?lqvp=MWMwN3NkcjF6ZWx1OQ==','published'),
('social','facebook','https://www.facebook.com/share/1FkShpUn9b/','published'),
('contact','phone_number','916297194589','published'),
('contact','whatsapp_message','Hi, I''d like to enquire about an event.','published'),
('seo','title','OCCASIOS | Luxury Bengali Wedding & Event Management Kolkata','published'),
('seo','description','Occasios is Kolkata''s premier luxury Bengali wedding and event management company. Plan • Celebrate • Cherish. Turnkey planning, decor styling, catering, entertainment, and logistics across West Bengal.','published'),
('seo','keywords','Occasios, Occasios Event Management, Bengali wedding planner Kolkata, event management Kolkata, luxury wedding decor West Bengal, Gaye Holud styling, Bengali reception planner, corporate events Kolkata, wedding catering, celebrity booking','published'),
('announcement','text','','published'),
('announcement','link','','published'),
('announcement','enabled','false','published'),
('banner','image','','published'),
('banner','image_alt','','published'),
('projects','title','Our Recent Celebrations','published'),
('projects','description','Weddings and events we have had the privilege of creating.','published'),
('hero','loader_text','Weaving tradition into celebration...','published'),
('services','label','Our Service Spectrum','published'),
('gallery','label','Selected Works','published'),
('process','label','How We Work','published'),
('testimonials','label','Client Stories','published'),
('area','label','Geographic Presence','published'),
('contact','label','Get in Touch','published'),
('process','title','A Thoughtful Four-Stage Journey','published'),
('process','description','We bring structure to emotion. Every detail is mapped well ahead of time so your family remains fully immersed in the joy of the day.','published'),
('process','step1_title','Enquire','published'),
('process','step1_text','Tell us your date, city and occasion. We begin by listening closely to your family’s traditions and expectations.','published'),
('process','step2_title','Consult & plan','published'),
('process','step2_text','A styling and budget plan built around your vision, complete with moodboards, vendor shortlists, and ritual timelines.','published'),
('process','step3_title','Execution','published'),
('process','step3_text','Our team handles setup, vendors and on-day coordination — overseeing florals, lighting, catering flow, and sound.','published'),
('process','step4_title','Celebrate','published'),
('process','step4_text','You and your guests, nothing else to worry about. Experience every sacred ritual and toast with complete peace of mind.','published'),
('area','title','Based in Kolkata, Serving All of West Bengal','published'),
('area','lead','We operate from central Kolkata and deploy dedicated production and styling crews to venues, heritage rajbaris, and banquets across the state.','published'),
('area','note','Planning an intimate heritage wedding at a zamindar bari or a destination gala in the hills? Our logistical framework covers full transport, vendor coordination, and on-ground management throughout West Bengal.','published'),
('contact','confirmation_text','We have received your enquiry. Our lead event stylist will connect with you via phone or WhatsApp within 24 hours to begin planning.','published'),
('footer','sub_credit','Royally designed for timeless Bengali heritage and modern luxury.','published'),
('about','label','About Occasios','published'),
('about','title','Our Story','published'),
('about','text','','published'),
('about','image','','published'),
('banner','link','','published')
ON CONFLICT (section, content_key) DO NOTHING;

-- Seed the 3 testimonials currently shown on the site (only if table is empty)
INSERT INTO testimonials (client_name, event_type, review_text, rating, status, display_order)
SELECT * FROM (VALUES
  ('Debolina & Sourav Roy', 'Traditional Bengali Wedding • Ballygunge, Kolkata', 'The mandap styling was beyond our dreams — every guest commended the traditional marigold arrangements and seamless coordination during the Sindoor Khela.', 5, 'published', 1),
  ('Priyanka Mukherjee & Aniket Sen', 'Haldi & Reception • New Town, Kolkata', 'From the vibrant yellow canopy for our Gaye Holud to the evening reception at Rajarhat, Occasios managed every vendor with calm perfection and utter grace.', 5, 'published', 2),
  ('Anirban Sengupta', 'Corporate Leadership Gala • Kolkata', 'Our corporate annual gala at Biswa Bangla Convention Centre ran like clockwork. Elegant decor, impeccable timing, and warm Bengali hospitality throughout.', 5, 'published', 3)
) AS v(client_name, event_type, review_text, rating, status, display_order)
WHERE NOT EXISTS (SELECT 1 FROM testimonials);

-- Default gallery categories (from existing gallery items + common event types)
INSERT INTO gallery_categories (name, display_order)
SELECT DISTINCT category, 0 FROM gallery_items WHERE category <> ''
ON CONFLICT (name) DO NOTHING;
INSERT INTO gallery_categories (name, display_order) VALUES ('Weddings',1),('Gaye Holud',2),('Receptions',3),('Birthdays',4),('Corporate',5)
ON CONFLICT (name) DO NOTHING;

-- Seed / update admin account (bcrypt hash only)
DELETE FROM admin_users WHERE username <> 'occasios';
INSERT INTO admin_users (username, password_hash)
VALUES ('occasios', '$2b$12$/wQg6yt5uAKjgzq95dYJTeNK86AP0303CegL1PxVhKZp8xJkm3l4O')
ON CONFLICT (username) DO UPDATE SET password_hash = EXCLUDED.password_hash;

-- Seed all 16 real gallery photos & videos
INSERT INTO gallery_categories (name, display_order) VALUES
  ('Events', 1), ('Bengali Wedding', 2), ('Gaye Holud', 3), ('Mehendi', 4), ('Engagement', 5), ('Reception', 6)
ON CONFLICT (name) DO NOTHING;

INSERT INTO gallery_items (type, url, title, category, description, status, is_featured, display_order) SELECT 'photo', '/gallery/event.jpeg', 'Grand Bengali Event Showcase', 'Events', 'Signature Occasios luxury event decor and ambiance in Kolkata.', 'published', 1, 1 WHERE NOT EXISTS (SELECT 1 FROM gallery_items WHERE url = '/gallery/event.jpeg');
INSERT INTO gallery_items (type, url, title, category, description, status, is_featured, display_order) SELECT 'video', '/gallery/bengali%20wedding.mp4', 'Royal Bengali Wedding Highlights', 'Bengali Wedding', 'Traditional Bengali Biye rituals, floral mandap, and family celebration.', 'published', 1, 2 WHERE NOT EXISTS (SELECT 1 FROM gallery_items WHERE url = '/gallery/bengali%20wedding.mp4');
INSERT INTO gallery_items (type, url, title, category, description, status, is_featured, display_order) SELECT 'video', '/gallery/saatpake%20badha%20and%20sidurdan.mp4', 'Saat Paake Bandha & Sindoor Daan', 'Bengali Wedding', 'Sacred Bengali wedding rituals framed with traditional marigold florals.', 'published', 1, 3 WHERE NOT EXISTS (SELECT 1 FROM gallery_items WHERE url = '/gallery/saatpake%20badha%20and%20sidurdan.mp4');
INSERT INTO gallery_items (type, url, title, category, description, status, is_featured, display_order) SELECT 'video', '/gallery/gaye%20holud.mp4', 'Vibrant Gaye Holud Celebration', 'Gaye Holud', 'Sunlit turmeric ceremony with yellow canopies and fresh marigold decor.', 'published', 1, 4 WHERE NOT EXISTS (SELECT 1 FROM gallery_items WHERE url = '/gallery/gaye%20holud.mp4');
INSERT INTO gallery_items (type, url, title, category, description, status, is_featured, display_order) SELECT 'video', '/gallery/recepion.mp4', 'Royal Wedding Reception Gala', 'Reception', 'Grand evening reception stage, chandelier lighting, and warm hospitality.', 'published', 1, 5 WHERE NOT EXISTS (SELECT 1 FROM gallery_items WHERE url = '/gallery/recepion.mp4');
INSERT INTO gallery_items (type, url, title, category, description, status, is_featured, display_order) SELECT 'video', '/gallery/bengali%20wedding%202.mp4', 'Bengali Wedding Grandeur II', 'Bengali Wedding', 'Bespoke Bengali wedding styling, lighting, and ceremonial moments.', 'published', 0, 6 WHERE NOT EXISTS (SELECT 1 FROM gallery_items WHERE url = '/gallery/bengali%20wedding%202.mp4');
INSERT INTO gallery_items (type, url, title, category, description, status, is_featured, display_order) SELECT 'video', '/gallery/bengali%20wedding%203.mp4', 'Bengali Wedding Celebration III', 'Bengali Wedding', 'Intimate rituals and royal wedding coordination across Kolkata.', 'published', 0, 7 WHERE NOT EXISTS (SELECT 1 FROM gallery_items WHERE url = '/gallery/bengali%20wedding%203.mp4');
INSERT INTO gallery_items (type, url, title, category, description, status, is_featured, display_order) SELECT 'video', '/gallery/sidurdan.mp4', 'Sacred Sindoor Daan Moment', 'Bengali Wedding', 'Timeless Sindoor Daan ceremony curated with grace and heritage elegance.', 'published', 0, 8 WHERE NOT EXISTS (SELECT 1 FROM gallery_items WHERE url = '/gallery/sidurdan.mp4');
INSERT INTO gallery_items (type, url, title, category, description, status, is_featured, display_order) SELECT 'video', '/gallery/gaye%20holud%202.mp4', 'Gaye Holud Rituals & Florals II', 'Gaye Holud', 'Joyful morning Gaye Holud setup with brass urlis and floral accents.', 'published', 0, 9 WHERE NOT EXISTS (SELECT 1 FROM gallery_items WHERE url = '/gallery/gaye%20holud%202.mp4');
INSERT INTO gallery_items (type, url, title, category, description, status, is_featured, display_order) SELECT 'video', '/gallery/gaye%20holud%203.mp4', 'Gaye Holud Festivities III', 'Gaye Holud', 'Traditional family blessings and vibrant Gaye Holud styling.', 'published', 0, 10 WHERE NOT EXISTS (SELECT 1 FROM gallery_items WHERE url = '/gallery/gaye%20holud%203.mp4');
INSERT INTO gallery_items (type, url, title, category, description, status, is_featured, display_order) SELECT 'video', '/gallery/mehendi.mp4', 'Colour-Led Mehendi Soiree', 'Mehendi', 'Festive Mehendi lounge with rich textiles, floral backdrops, and music.', 'published', 0, 11 WHERE NOT EXISTS (SELECT 1 FROM gallery_items WHERE url = '/gallery/mehendi.mp4');
INSERT INTO gallery_items (type, url, title, category, description, status, is_featured, display_order) SELECT 'video', '/gallery/mehendi%202.mp4', 'Mehendi Afternoon Elegance II', 'Mehendi', 'Bespoke Mehendi decor and lively pre-wedding celebration.', 'published', 0, 12 WHERE NOT EXISTS (SELECT 1 FROM gallery_items WHERE url = '/gallery/mehendi%202.mp4');
INSERT INTO gallery_items (type, url, title, category, description, status, is_featured, display_order) SELECT 'video', '/gallery/mehendi%203.mp4', 'Mehendi Celebration Highlights III', 'Mehendi', 'Joyful Mehendi moments styled by Occasios Kolkata.', 'published', 0, 13 WHERE NOT EXISTS (SELECT 1 FROM gallery_items WHERE url = '/gallery/mehendi%203.mp4');
INSERT INTO gallery_items (type, url, title, category, description, status, is_featured, display_order) SELECT 'video', '/gallery/engagement.mp4', 'Aashirbaad & Ring Ceremony', 'Engagement', 'Elegant engagement styling with fragrant florals and warm lighting.', 'published', 0, 14 WHERE NOT EXISTS (SELECT 1 FROM gallery_items WHERE url = '/gallery/engagement.mp4');
INSERT INTO gallery_items (type, url, title, category, description, status, is_featured, display_order) SELECT 'video', '/gallery/engagement%201.mp4', 'Engagement Evening Highlights', 'Engagement', 'Intimate ring exchange celebration curated with modern luxury.', 'published', 0, 15 WHERE NOT EXISTS (SELECT 1 FROM gallery_items WHERE url = '/gallery/engagement%201.mp4');
INSERT INTO gallery_items (type, url, title, category, description, status, is_featured, display_order) SELECT 'video', '/gallery/reception%20.mp4', 'Grand Reception Decor & Celebration', 'Reception', 'Bespoke Bengali reception styling and evening banquet production.', 'published', 0, 16 WHERE NOT EXISTS (SELECT 1 FROM gallery_items WHERE url = '/gallery/reception%20.mp4');
