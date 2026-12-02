"""
tools/build_pages.py — Generates all SEO-optimised Service, Location, Legal, 404 pages and sitemap.xml
for OCCASIOS (https://occasios.in/).
"""
import os
import json
import html
import urllib.parse

BASE_URL = "https://occasios.in"
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LASTMOD = "2026-12-01"

SERVICES = [
    {
        "slug": "wedding-management",
        "name": "Wedding Management",
        "h1": "Luxury Wedding Management in Kolkata",
        "title": "Wedding Management in Kolkata | Turnkey Wedding Planners — OCCASIOS",
        "meta": "Complete luxury wedding management in Kolkata by OCCASIOS. Venue styling, vendor coordination, ritual timelines, catering & hospitality handled end-to-end.",
        "image": "/assets/images/services/wedding-planning.jpg",
        "intro": "Planning a multi-day wedding involves dozens of moving parts — from venue shortlisting and floral production to catering flow and guest hospitality. OCCASIOS provides calm, single-point wedding management across Kolkata so your family can experience every moment without operational stress.",
        "inclusions": [
            ("Venue & Layout Planning", "Floor plans, mandap placement, dining flow, and guest seating mapped to your chosen banquet, hotel, or lawn."),
            ("Decor & Floral Production", "Coordinated mandap design, entrance arches, stage styling, and warm architectural lighting."),
            ("Vendor & Timeline Control", "Centralised scheduling for decorators, caterers, photographers, priests, and entertainment crews."),
            ("Guest Hospitality & Logistics", "Welcome desks, airport/station transfers, accommodation coordination, and family concierge support.")
        ],
        "why": "With one dedicated planning desk overseeing budgets, vendor briefs, and on-day execution, nothing falls between the cracks.",
        "faqs": [
            ("What does full wedding management include?", "Full wedding management covers concept moodboards, budget tracking, vendor shortlisting and coordination, ritual run-sheets, decor supervision, and a dedicated on-site team throughout every function."),
            ("Can we hire OCCASIOS if we have already booked our venue?", "Yes. Many families approach us after finalising their banquet or hotel. We step in to handle decor, vendor orchestration, catering coordination, and day-of execution."),
            ("Do you manage both single-day and multi-day weddings?", "Yes, we manage everything from a single Biye or Reception evening to 3-to-5 day celebrations covering Aashirbaad, Gaye Holud, Mehendi, Biye, and Bou Bhaat.")
        ],
        "related": ["bengali-wedding-planning", "wedding-decoration", "reception-management", "catering-management"]
    },
    {
        "slug": "bengali-wedding-planning",
        "name": "Bengali Wedding Planning",
        "h1": "Authentic Bengali Wedding Planning in Kolkata",
        "title": "Bengali Wedding Planner in Kolkata | Biye, Gaye Holud & Bou Bhaat — OCCASIOS",
        "meta": "Specialised Bengali wedding planning in Kolkata. Thoughtful coordination for Aashirbaad, Gaye Holud, Chhadnatala Biye, Saat Paake Bandha & Bou Bhaat.",
        "image": "/assets/images/services/complete-planning.jpg",
        "intro": "A traditional Bengali wedding carries deep cultural rhythm — from the morning Tattwa and Gaye Holud to the evening Borjatri welcome, Shubho Drishti, Saat Paake Bandha, and Sindoor Daan. OCCASIOS plans Bengali weddings in Kolkata with genuine respect for every custom and modern comfort for your guests.",
        "inclusions": [
            ("Aashirbaad & Tattwa Coordination", "Auspicious family seating, floral accents, and organised gift/tattwa presentation support."),
            ("Gaye Holud & Morning Rituals", "Turmeric ceremony canopies, brass urlis, marigold backdrops, and coordinated Bor-Koner side timings."),
            ("Chhadnatala & Biye Execution", "Mandap styling, priest & ritual item readiness, Borjatri welcome, Shubho Drishti, and Sindoor Daan cues."),
            ("Bou Bhaat & Reception", "Evening reception stage, couple entry, traditional Bengali feast supervision, and photography alignment.")
        ],
        "why": "We understand the exact sequence and sensitivities of Bengali Biye rituals, ensuring elders feel respected and younger guests feel welcomed.",
        "faqs": [
            ("Do you coordinate both bride-side and groom-side functions?", "Yes. We can manage the bride's Biye, the groom's Bou Bhaat reception, or both families jointly with separate on-site coordinators."),
            ("Can you blend traditional Alpona and marigold decor with modern lighting?", "Absolutely. Many of our Kolkata couples choose heritage elements like Alpona motifs, rajnigandha, and brass lamps paired with warm fairy lights and contemporary floral structures."),
            ("Do you help arrange traditional Bengali performers like Shehnai or Dhakis?", "Yes, we coordinate live Shehnai players, Dhakis, and Baul folk performers as part of your ritual schedule.")
        ],
        "related": ["wedding-management", "haldi-mehendi-ceremonies", "wedding-decoration", "reception-management"]
    },
    {
        "slug": "wedding-decoration",
        "name": "Wedding Decoration",
        "h1": "Bespoke Wedding Decoration &amp; Theme Styling in Kolkata",
        "title": "Wedding Decoration in Kolkata | Mandap, Floral & Stage Decor — OCCASIOS",
        "meta": "Luxury wedding decoration in Kolkata by OCCASIOS. Custom Chhadnatala mandaps, fresh floral canopies, Alpona art, entrance styling, and architectural lighting.",
        "image": "/assets/images/services/decoration.jpg",
        "intro": "Your wedding decor sets the emotional tone the moment guests step into the venue. OCCASIOS designs and fabricates custom wedding environments in Kolkata — combining fresh flowers, heritage fabrics, Alpona detailing, and warm lighting tailored to your venue proportions.",
        "inclusions": [
            ("Mandap & Chhadnatala Design", "Traditional marigold & rajnigandha mandaps, contemporary pastel drapes, or heritage wooden & brass structures."),
            ("Entrance & Walkway Styling", "Floral arches, candlelit pathways, welcome signage, and photo-worthy foyer installations."),
            ("Stage & Backdrop Production", "Custom reception backdrops, floral walls, monogram panels, and layered seating lounges."),
            ("Lighting & Ambiance", "Warm fairy-light canopies, chandelier accents, pin-spotting for florals, and architectural uplighting.")
        ],
        "why": "Every decor concept is scaled to your actual venue dimensions and lighting conditions so the finished setup looks cohesive in person and in photographs.",
        "faqs": [
            ("Can we customise the colour palette and flower choices?", "Yes. We create a bespoke moodboard around your preferred palette — whether classic red-and-gold, marigold-and-white, or pastel florals."),
            ("Do you provide decoration-only packages without full planning?", "Yes. You can book OCCASIOS specifically for wedding, haldi, engagement, or reception decoration."),
            ("How early do you begin setup at the venue?", "Depending on the scale of the structure, our fabrication and floral teams coordinate load-in schedules directly with your venue management well before guest arrival.")
        ],
        "related": ["wedding-decoration-kolkata", "wedding-management", "reception-management", "haldi-mehendi-ceremonies"]
    },
    {
        "slug": "reception-management",
        "name": "Reception Management",
        "h1": "Wedding Reception Management in Kolkata",
        "title": "Reception Management in Kolkata | Bou Bhaat & Gala Planners — OCCASIOS",
        "meta": "Seamless wedding reception and Bou Bhaat management in Kolkata. Stage design, couple entry, sound & lighting, dining flow, and guest hospitality.",
        "image": "/assets/images/services/sound-lighting.jpg",
        "intro": "The evening reception or Bou Bhaat is where families, colleagues, and friends gather to congratulate the newlyweds. OCCASIOS orchestrates reception evenings across Kolkata's banquet halls, hotels, and lawns with polished stage styling, smooth guest circulation, and disciplined dining supervision.",
        "inclusions": [
            ("Reception Stage & Lounge", "Bespoke couple seating backdrop, floral framing, and comfortable VIP family lounge areas."),
            ("Couple Entry & Entertainment", "Coordinated music cues, emcee hosting, live acoustic sets, or DJ programming."),
            ("Dining & Buffet Supervision", "Queue-friendly counter layout, VIP table service coordination, and timely replenishment checks."),
            ("Photo-Op & Guest Flow", "Dedicated photo-queue management so the couple meets guests smoothly without delays.")
        ],
        "why": "Our reception coordinators balance stage aesthetics with practical crowd flow so guests enjoy both the celebration and the dinner service.",
        "faqs": [
            ("Can you manage a 500+ guest reception at a large Kolkata banquet or lawn?", "Yes. We plan separate entry, photo-stage, seating, and buffet zones so large guest counts move comfortably."),
            ("Do you arrange live music or DJs for receptions?", "Yes, we coordinate acoustic performers, instrumentalists, bilingual emcees, and DJ sound setups."),
            ("Can reception management be booked independently of the wedding day?", "Yes, many groom-side families book us exclusively for Bou Bhaat and evening reception management.")
        ],
        "related": ["bengali-wedding-planning", "wedding-decoration", "catering-management", "wedding-photography-coordination"]
    },
    {
        "slug": "engagement-ceremony-management",
        "name": "Engagement Ceremony Management",
        "h1": "Engagement &amp; Ring Ceremony Management in Kolkata",
        "title": "Engagement & Ring Ceremony Planner in Kolkata | Aashirbaad — OCCASIOS",
        "meta": "Elegant engagement, ring ceremony, and Aashirbaad planning in Kolkata. Floral backdrops, ring platters, intimate seating, and catering coordination.",
        "image": "/assets/images/services/engagement.jpg",
        "intro": "Your engagement or Aashirbaad marks the first formal celebration of two families coming together. OCCASIOS curates refined, warm settings in Kolkata — whether at a boutique hotel salon, banquet hall, or private residence.",
        "inclusions": [
            ("Ring Exchange & Aashirbaad Setup", "Custom floral backdrop, couple seating, and personalised ring presentation platters."),
            ("Intimate Family Hosting", "Coordinated family welcome, seating arrangements, and ritual timing."),
            ("Music & Photography Alignment", "Soft background instrumentation and dedicated photo-moment scheduling."),
            ("Refreshments & Dining", "Curated high-tea, cocktail snacks, or full sit-down family dinner coordination.")
        ],
        "why": "We keep the atmosphere personal and unhurried while ensuring the decor and hospitality feel unmistakably special.",
        "faqs": [
            ("Do you handle small 50–100 guest engagements?", "Yes, engagement and Aashirbaad ceremonies are among our most popular intimate events."),
            ("Can you combine Aashirbaad rituals with an evening ring ceremony?", "Yes, we plan smooth transitions between daytime family rituals and evening celebrations.")
        ],
        "related": ["bengali-wedding-planning", "haldi-mehendi-ceremonies", "wedding-decoration", "private-parties"]
    },
    {
        "slug": "birthday-party-planning",
        "name": "Birthday Party Planning",
        "h1": "Birthday Party Planning in Kolkata",
        "title": "Birthday Party Planner in Kolkata | Kids & Milestone Parties — OCCASIOS",
        "meta": "Creative birthday party planning in Kolkata by OCCASIOS. First birthdays, themed kids parties, and milestone 25th, 50th & 60th birthday celebrations.",
        "image": "/assets/images/services/birthday.jpg",
        "intro": "From joyful first birthdays to elegant 50th and 60th milestone dinners, OCCASIOS designs birthday celebrations in Kolkata that delight guests of every age. We handle theme styling, entertainment, cake tables, and hospitality end-to-end.",
        "inclusions": [
            ("Custom Theme & Backdrops", "Tailored 3D backdrops, balloon & floral installations, welcome boards, and dessert table styling."),
            ("Entertainment & Activities", "Emcees, games hosts, magicians, live music, and kid-friendly activity corners."),
            ("Menu & Cake Table Styling", "Coordinated kids and adult menus, live snack counters, and focal cake presentation."),
            ("Photography & Return Favours", "Candid event coverage and neatly arranged guest favour stations.")
        ],
        "why": "Parents and hosts get to enjoy the party with their guests instead of managing setup and timelines.",
        "faqs": [
            ("Do you organise milestone adult birthdays like 50th or 60th celebrations?", "Yes, we design sophisticated dinner galas, live-music lounges, and nostalgia photo walls for milestone birthdays."),
            ("Can you set up at residential clubhouses or home terraces?", "Yes, we regularly style apartment clubhouses, banquet halls, and private terraces across Kolkata.")
        ],
        "related": ["anniversary-celebrations", "private-parties", "catering-management", "social-events"]
    },
    {
        "slug": "anniversary-celebrations",
        "name": "Anniversary Celebrations",
        "h1": "Anniversary Celebration Planners in Kolkata",
        "title": "Anniversary Celebration Planner in Kolkata | Silver & Golden — OCCASIOS",
        "meta": "Plan memorable Silver, Golden, and milestone wedding anniversaries in Kolkata with OCCASIOS. Candlelit decor, live music, memory walls, and curated dining.",
        "image": "/assets/images/services/anniversary.jpg",
        "intro": "Celebrating 10, 25, or 50 years together deserves warmth, elegance, and thoughtful storytelling. OCCASIOS designs intimate anniversary dinners and grand family galas in Kolkata with candlelit tablescapes, nostalgic photo displays, and seamless hospitality.",
        "inclusions": [
            ("Romantic & Heritage Decor", "Floral centrepieces, warm candlelight, and refined dining table styling."),
            ("Memory Wall & Video Tributes", "Curated family photo timelines and AV setup for tribute films and toasts."),
            ("Live Acoustic & Instrumental Music", "Violinists, acoustic bands, or classic Bengali & retro playlists."),
            ("Multi-Generational Comfort", "Thoughtful seating, accessible layouts, and attentive dining service for elders and children.")
        ],
        "why": "We craft warm, dignified celebrations that honour the couple's journey without feeling generic.",
        "faqs": [
            ("Can we surprise our parents for their 25th or 50th anniversary?", "Yes, we frequently work with children planning surprise silver or golden anniversary dinners for their parents."),
            ("What guest sizes do you handle for anniversaries?", "Everything from intimate 20-person family dinners to 250-guest banquet celebrations.")
        ],
        "related": ["birthday-party-planning", "private-parties", "catering-management", "social-events"]
    },
    {
        "slug": "corporate-event-management",
        "name": "Corporate Event Management",
        "h1": "Corporate Event Management in Kolkata",
        "title": "Corporate Event Management in Kolkata | Conferences & Galas — OCCASIOS",
        "meta": "Reliable corporate event management in Kolkata by OCCASIOS. Annual galas, conferences, product launches, dealer meets, and award nights.",
        "image": "/assets/images/services/emcee.jpg",
        "intro": "Corporate events demand punctual execution, clean brand presentation, and dependable AV production. OCCASIOS partners with businesses in Kolkata, Salt Lake Sector V, and New Town to deliver conferences, annual galas, dealer meets, and product launches.",
        "inclusions": [
            ("Stage, LED & AV Production", "Concert-grade sound, clear stage lighting, LED backdrops, and technical rehearsals."),
            ("Brand Signage & Registration", "Check-in desks, standees, backdrop branding, and smooth delegate flow."),
            ("Hospitality & Catering", "Corporate breakfast, working lunches, high-tea, and gala dinner coordination."),
            ("Emcee & Entertainment", "Professional anchors, panel moderation support, and evening cultural or musical acts.")
        ],
        "why": "We bring disciplined run-sheets and single-point accountability so your internal team can focus on guests and stakeholders.",
        "faqs": [
            ("Do you manage events in Salt Lake Sector V and New Town?", "Yes, we regularly serve corporate venues, hotels, and convention spaces across Sector V, New Town, and Central Kolkata."),
            ("Can you provide GST-compliant invoicing and itemised proposals?", "Yes, we provide clear, itemised commercial proposals for corporate procurement.")
        ],
        "related": ["cultural-events", "catering-management", "social-events", "wedding-planner-new-town"]
    },
    {
        "slug": "private-parties",
        "name": "Private Parties",
        "h1": "Private Parties &amp; Boutique Gatherings in Kolkata",
        "title": "Private Party Planners in Kolkata | House Parties & Soirees — OCCASIOS",
        "meta": "Curated private party planning in Kolkata by OCCASIOS. Terrace soirees, housewarming celebrations, Annaprashan, Upanayan, and cocktail evenings.",
        "image": "/assets/images/services/house-parties.jpg",
        "intro": "Intimate gatherings at home, on a terrace, or in a boutique lounge need careful spatial styling so the space feels elevated without feeling crowded. OCCASIOS plans private parties and family milestones across Kolkata with compact elegance.",
        "inclusions": [
            ("Boutique Space Styling", "Low seating, floral accents, warm fairy lights, and tailored table settings."),
            ("Family Ritual Support", "Annaprashan, Upanayan, and housewarming decor and hospitality coordination."),
            ("Curated Food & Mocktails", "Finger-food platters, live stations, and attentive serving staff."),
            ("Ambient Sound & Cleanup", "Pleasant acoustic or lounge music and tidy post-event wrap-up.")
        ],
        "why": "We treat a 35-guest home celebration with the same design care as a large ballroom event.",
        "faqs": [
            ("Is there a minimum guest count for private parties?", "No, we design boutique setups for intimate gatherings starting from 20–30 guests."),
            ("Do you handle Annaprashan and Upanayan ceremonies?", "Yes, we style traditional floral backdrops, ritual seating, and family dining for Annaprashan and Upanayan.")
        ],
        "related": ["social-events", "birthday-party-planning", "catering-management", "anniversary-celebrations"]
    },
    {
        "slug": "catering-management",
        "name": "Catering Management",
        "h1": "Wedding &amp; Event Catering Management in Kolkata",
        "title": "Catering Management in Kolkata | Bengali & Multi-Cuisine — OCCASIOS",
        "meta": "End-to-end catering management in Kolkata by OCCASIOS. Authentic Bengali wedding feasts, live counters, menu planning, and five-star service coordination.",
        "image": "/assets/images/services/catering.jpg",
        "intro": "Food is often the most remembered part of any Kolkata celebration. OCCASIOS coordinates menu planning, tasting sessions, counter design, and service supervision so both traditional Bengali feasts and global live stations are served fresh, hot, and on schedule.",
        "inclusions": [
            ("Menu Curation & Tastings", "Balanced starter, main-course, and dessert menus tailored to your guest profile."),
            ("Authentic Bengali & Global Counters", "From classic Bengali delicacies to North Indian, Continental, and live chaat/dessert stations."),
            ("Dining Area & Hygiene Setup", "Well-spaced buffet islands, VIP sit-down service, and clean dishware presentation."),
            ("On-Site Service Supervision", "Monitoring food temperatures, refill speed, and guest queue comfort throughout service.")
        ],
        "why": "We align catering timelines with ceremony cues so guests never wait unnecessarily for starters or main dining.",
        "faqs": [
            ("Can we customise purely vegetarian or traditional non-vegetarian Bengali menus?", "Yes, we coordinate both pure-veg ceremonial menus and classic Bengali non-vegetarian spreads."),
            ("Do you manage catering for both small house parties and large weddings?", "Yes, we scale staffing and counter layouts for 30 guests up to large wedding receptions.")
        ],
        "related": ["wedding-management", "bengali-wedding-planning", "reception-management", "private-parties"]
    },
    {
        "slug": "haldi-mehendi-ceremonies",
        "name": "Haldi and Mehendi Ceremonies",
        "h1": "Haldi, Gaye Holud &amp; Mehendi Ceremony Planners in Kolkata",
        "title": "Haldi, Gaye Holud & Mehendi Planners in Kolkata — OCCASIOS",
        "meta": "Vibrant Haldi, Gaye Holud, and Mehendi event styling in Kolkata by OCCASIOS. Marigold canopies, brass urlis, colourful lounges, and festive music.",
        "image": "/assets/images/services/family-events.jpg",
        "intro": "Gaye Holud, Haldi, and Mehendi are the most joyful, colour-filled pre-wedding moments. OCCASIOS designs sunlit marigold pavilions, brass urli settings, vibrant bolster lounges, and relaxed daytime hospitality across Kolkata.",
        "inclusions": [
            ("Gaye Holud & Haldi Canopies", "Fresh marigold strings, yellow drapes, floral swings, and traditional brass urlis."),
            ("Mehendi Lounge Styling", "Colourful cushions, umbrella canopies, photo corners, and artist seating."),
            ("Ritual & Platter Prep", "Coordinated turmeric platters, kulo, floral jewellery accents, and seating cues."),
            ("Daytime Music & Refreshments", "Folk/dholak beats, acoustic playlists, and refreshing daytime chaat & beverages.")
        ],
        "why": "We build bright, photogenic daytime setups that feel comfortable even in warm outdoor or terrace settings.",
        "faqs": [
            ("Can you style a Haldi or Mehendi on a home terrace or lawn?", "Yes, we regularly convert home terraces, courtyards, and club lawns into vibrant Haldi and Mehendi venues."),
            ("Do you also arrange Mehendi artists?", "Yes, we can coordinate experienced bridal and guest Mehendi artists as part of your package.")
        ],
        "related": ["bengali-wedding-planning", "wedding-decoration", "wedding-photography-coordination", "wedding-management"]
    },
    {
        "slug": "wedding-photography-coordination",
        "name": "Wedding Photography Coordination",
        "h1": "Wedding Photography &amp; Film Coordination in Kolkata",
        "title": "Wedding Photography Coordination in Kolkata | Candid & 4K Films — OCCASIOS",
        "meta": "Seamless wedding photography and videography coordination in Kolkata. Aligning candid photographers, 4K film crews, lighting, and ritual timelines.",
        "image": "/assets/images/services/photography.jpg",
        "intro": "Great wedding photographs happen when lighting, decor angles, and ritual timing work together. OCCASIOS coordinates experienced candid photographers and cinematic film crews in Kolkata and integrates their shot-list directly into your wedding timeline.",
        "inclusions": [
            ("Crew Matching & Briefing", "Pairing you with documentary and candid teams suited to your style and budget."),
            ("Timeline & Shot-List Sync", "Protecting dedicated time for couple portraits, family groups, and key rituals."),
            ("Lighting & Angle Coordination", "Ensuring stage and mandap lighting supports natural, flattering skin tones on camera."),
            ("Pre-Wedding & Multi-Day Coverage", "Consistent visual direction across Aashirbaad, Gaye Holud, Biye, and Reception.")
        ],
        "why": "Because we manage both decor lighting and event scheduling, your photographers never miss a sacred ritual cue.",
        "faqs": [
            ("Can we book photography coordination as part of full wedding planning?", "Yes, it integrates seamlessly into our wedding management packages, or we can coordinate standalone coverage."),
            ("Do you help schedule family portrait sessions so rituals aren't delayed?", "Yes, our coordinators assemble family groups efficiently so portraits wrap up smoothly.")
        ],
        "related": ["wedding-management", "bengali-wedding-planning", "wedding-decoration", "reception-management"]
    },
    {
        "slug": "destination-wedding-planning",
        "name": "Destination Wedding Planning",
        "h1": "Destination Wedding Planning from Kolkata",
        "title": "Destination Wedding Planners in Kolkata & West Bengal — OCCASIOS",
        "meta": "Destination wedding planning from Kolkata by OCCASIOS. Heritage rajbaris, riverside resorts, Shantiniketan, Mandarmani, and hill retreats across West Bengal.",
        "image": "/assets/images/services/logistics.jpg",
        "intro": "Hosting a wedding at a heritage rajbari, riverside resort, or hill retreat requires careful logistics alongside aesthetic design. OCCASIOS plans destination weddings for Kolkata families across West Bengal — managing travel, room blocks, vendor transport, and multi-day hospitality.",
        "inclusions": [
            ("Venue Scouting & Logistics", "Site recce, power/backup checks, weather contingency, and load-in planning."),
            ("Guest Travel & Rooming", "Train/airport pickups, shuttle schedules, welcome hampers, and check-in desks."),
            ("Multi-Day Event Design", "Distinct decor themes for Welcome Dinner, Haldi, Biye, and Reception."),
            ("On-Site Production Crew", "Our core team travels and stays on location for the entire celebration.")
        ],
        "why": "We bridge Kolkata-grade decor and catering standards with smooth outstation logistics.",
        "faqs": [
            ("Which destination locations do you cover?", "We manage destination celebrations across West Bengal — including riverside resorts near Kolkata, Shantiniketan, Digha/Mandarmani, and North Bengal hill retreats."),
            ("How do you handle vendors for outstation venues?", "We either deploy our trusted Kolkata production crew or combine local resources with our core design and supervision team.")
        ],
        "related": ["wedding-management", "bengali-wedding-planning", "wedding-decoration", "catering-management"]
    },
    {
        "slug": "cultural-events",
        "name": "Cultural Events",
        "h1": "Cultural Event Management in Kolkata",
        "title": "Cultural Event Management in Kolkata | Stage, Sound & Artist — OCCASIOS",
        "meta": "Professional cultural event management in Kolkata by OCCASIOS. Stage production, sound & lighting, artist coordination, and audience management.",
        "image": "/assets/images/services/artist-celebrity.jpg",
        "intro": "Kolkata's cultural calendar thrives on music, dance, theatre, and community festivals. OCCASIOS provides structured production, acoustic sound, stage lighting, and artist coordination for cultural programmes and community celebrations.",
        "inclusions": [
            ("Stage, Sound & Lighting", "Balanced acoustic rigs for live vocals and instruments, plus clean stage illumination."),
            ("Artist & Backstage Management", "Green-room hospitality, soundcheck schedules, and cue-sheet management."),
            ("Seating & Crowd Flow", "Organised auditorium or open-ground seating, entry passes, and volunteer coordination."),
            ("Emcee & Programme Flow", "Bilingual anchoring in Bengali, Hindi, and English to keep schedules on track.")
        ],
        "why": "We combine technical production discipline with deep appreciation for Bengali performing arts.",
        "faqs": [
            ("Do you manage community Puja cultural nights and club programmes?", "Yes, we support residential associations, clubs, and cultural organisations with stage, sound, lighting, and artist logistics."),
            ("Can you handle outdoor ground events as well as auditoriums?", "Yes, we plan weather-safe staging, power backup, and sound dispersion for both indoor and outdoor venues.")
        ],
        "related": ["corporate-event-management", "social-events", "private-parties", "wedding-planner-kolkata"]
    },
    {
        "slug": "social-events",
        "name": "Social Events",
        "h1": "Social Event Planners in Kolkata",
        "title": "Social Event Management in Kolkata | Family & Milestone Galas — OCCASIOS",
        "meta": "Thoughtful social event planning in Kolkata by OCCASIOS. Housewarmings, baby showers, reunions, festive get-togethers, and family milestones.",
        "image": "/assets/images/services/bachelorette.jpg",
        "intro": "From bridal showers and baby showers to alumni reunions and festive family get-togethers, OCCASIOS brings warm styling and effortless coordination to social events across Kolkata.",
        "inclusions": [
            ("Theme & Floral Styling", "Pastel, festive, or contemporary lounge setups tailored to your venue."),
            ("Games, Music & Hosting", "Interactive activities, curated playlists, and engaging hosts."),
            ("Food & Beverage Flow", "High-tea, grazing tables, mocktail bars, or full dinner service."),
            ("Photography & Keepsakes", "Candid coverage and personalised guest favours.")
        ],
        "why": "Every social gathering feels polished, relaxed, and genuinely enjoyable for both hosts and guests.",
        "faqs": [
            ("What kinds of social events do you plan?", "Bridal showers, bachelor/bachelorette evenings, baby showers, housewarmings, reunions, and festive family dinners."),
            ("Can you work within compact clubrooms or restaurants?", "Yes, we adapt our decor footprint to fit boutique lounges, restaurants, and residential clubs.")
        ],
        "related": ["private-parties", "birthday-party-planning", "anniversary-celebrations", "engagement-ceremony-management"]
    }
]

LOCATIONS = [
    ("wedding-planner-kolkata", "Kolkata", "Central, South & North Kolkata", "Across Central, South, and North Kolkata — from heritage mansions and club lawns to luxury five-star ballrooms — OCCASIOS plans and executes weddings, receptions, and private & corporate events."),
    ("wedding-planner-salt-lake", "Salt Lake", "Salt Lake (Bidhannagar) & Sector V", "Serving Salt Lake (Bidhannagar) and Sector V from our Kolkata planning base, OCCASIOS manages weddings, receptions, corporate galas, and family celebrations at banquet halls, hotels, and residential clubs across the township."),
    ("wedding-planner-new-town", "New Town", "New Town & Eco Park Corridor", "Serving New Town from our Kolkata base, we coordinate luxury hotel weddings, convention events, and contemporary reception galas with modern staging, lighting, and hospitality."),
    ("wedding-planner-rajarhat", "Rajarhat", "Rajarhat & Airport Corridor", "Serving Rajarhat's spacious resorts, lawn venues, and banquet properties from our Kolkata base, OCCASIOS delivers full mandap decor, Haldi pavilions, catering management, and guest logistics."),
    ("event-management-howrah", "Howrah", "Howrah & Riverside Banquets", "Serving Howrah and nearby riverside venues from our Kolkata base, we provide complete Bengali wedding planning, reception decor, catering coordination, and family event management."),
    ("wedding-planner-barasat", "Barasat", "Barasat & North 24 Parganas", "Serving Barasat from our Kolkata planning base, OCCASIOS brings structured wedding management, custom mandap decoration, sound & lighting, and catering supervision to local banquet halls and lawns."),
    ("wedding-planner-madhyamgram", "Madhyamgram", "Madhyamgram", "Serving Madhyamgram from our Kolkata base, we handle Bengali Biye rituals, Gaye Holud setups, engagement ceremonies, and reception decor with transparent pricing."),
    ("wedding-planner-dum-dum", "Dum Dum", "Dum Dum & Nagerbazar", "Serving Dum Dum and surrounding neighbourhoods from our Kolkata base, OCCASIOS manages banquet weddings, birthday parties, anniversaries, and family ceremonies end-to-end."),
    ("wedding-planner-sodepur", "Sodepur", "Sodepur & BT Road Belt", "Serving Sodepur from our Kolkata planning base, we offer complete wedding coordination, floral & mandap decoration, and catering management for local banquets and family venues."),
    ("wedding-planner-belgharia", "Belgharia", "Belgharia & Dunlop", "Serving Belgharia from our Kolkata base, OCCASIOS plans Bengali weddings, receptions, Annaprashan ceremonies, and milestone celebrations with dependable on-site supervision."),
    ("wedding-planner-garia", "Garia", "Garia & EM Bypass South", "Serving Garia and the southern EM Bypass corridor from our Kolkata base, we coordinate boutique banquets, terrace Haldi setups, wedding decor, and reception hospitality."),
    ("wedding-planner-jadavpur", "Jadavpur", "Jadavpur & South Kolkata", "Serving Jadavpur from our Kolkata base, OCCASIOS delivers thoughtful Bengali wedding planning, intimate house & terrace parties, engagement decor, and reception management."),
    ("wedding-decoration-kolkata", "Kolkata (Wedding Decoration)", "Kolkata & Greater Kolkata", "Looking for bespoke wedding decoration in Kolkata? From our Kolkata base, OCCASIOS designs and installs custom Chhadnatala mandaps, fresh floral canopies, Alpona stages, and warm lighting across the city.")
]

LEGAL_PAGES = [
    {
        "slug": "privacy-policy",
        "title": "Privacy Policy | OCCASIOS",
        "h1": "Privacy Policy",
        "meta": "Privacy Policy for OCCASIOS (occasios.in). How we collect, use, and protect your event enquiry details.",
        "body": """
          <p><strong>Effective Date:</strong> December 1, 2026</p>
          <p>OCCASIOS ("we", "our", "us") respects your privacy. This Privacy Policy explains how we collect, use, and safeguard information submitted through <strong>https://occasios.in/</strong>.</p>
          <h2>1. Information We Collect</h2>
          <p>When you submit an enquiry or quotation request, we collect the details you provide: your name, phone number, optional email address, event type, preferred date, event location, estimated guest count, approximate budget, and event requirements.</p>
          <h2>2. How We Use Your Information</h2>
          <ul>
            <li>To respond to your event enquiry and prepare a customised quotation.</li>
            <li>To coordinate event planning consultations via phone, email, or WhatsApp at your request.</li>
            <li>To improve website performance and understand which services visitors explore (only with your consent when analytics are enabled).</li>
          </ul>
          <h2>3. Data Sharing &amp; Storage</h2>
          <p>We do not sell or rent your personal contact details to third-party marketers. Information is accessed only by authorised OCCASIOS team members to plan and deliver your requested services.</p>
          <h2>4. Your Rights &amp; Contact</h2>
          <p>You may request access to, correction of, or deletion of your enquiry details at any time by emailing <a href="mailto:info@occasios.in" style="color:var(--color-gold-warm);">info@occasios.in</a> or calling <a href="tel:+916297194589" style="color:var(--color-gold-warm);">+91 6297194589</a>.</p>
        """
    },
    {
        "slug": "terms-and-conditions",
        "title": "Terms & Conditions | OCCASIOS",
        "h1": "Terms &amp; Conditions",
        "meta": "Terms and Conditions for using the OCCASIOS website and booking event management services in Kolkata.",
        "body": """
          <p><strong>Effective Date:</strong> December 1, 2026</p>
          <p>By accessing <strong>https://occasios.in/</strong> or engaging OCCASIOS for event management services, you agree to the following terms.</p>
          <h2>1. Quotations &amp; Bookings</h2>
          <p>All website descriptions are indicative. Final scope, deliverables, timelines, and pricing are confirmed only in a written service proposal signed by both the client and OCCASIOS, accompanied by the agreed booking advance.</p>
          <h2>2. Client Responsibilities</h2>
          <p>Clients are responsible for securing venue permissions, local municipal or sound clearances where applicable, and timely approvals on decor designs, menus, and guest counts prior to production deadlines.</p>
          <h2>3. Third-Party Venues &amp; Vendors</h2>
          <p>While OCCASIOS coordinates vetted vendors with due care, venue-specific rules, power supply, and weather conditions at outdoor venues remain subject to site realities and agreed contingency plans.</p>
          <h2>4. Contact</h2>
          <p>For questions regarding these terms, contact <a href="mailto:info@occasios.in" style="color:var(--color-gold-warm);">info@occasios.in</a>.</p>
        """
    },
    {
        "slug": "cancellation-policy",
        "title": "Cancellation & Refund Policy | OCCASIOS",
        "h1": "Cancellation &amp; Refund Policy",
        "meta": "Cancellation, rescheduling, and refund policy for OCCASIOS wedding and event management bookings.",
        "body": """
          <p><strong>Effective Date:</strong> December 1, 2026</p>
          <p>Event production involves reserving specialist dates, custom fabrication materials, and third-party vendor slots well in advance. Our cancellation and rescheduling policy is designed to be transparent and fair.</p>
          <h2>1. Written Notice</h2>
          <p>All cancellation or date-change requests must be submitted in writing to <a href="mailto:info@occasios.in" style="color:var(--color-gold-warm);">info@occasios.in</a>.</p>
          <h2>2. Rescheduling</h2>
          <p>If you need to postpone your event, we make every reasonable effort to transfer your booking advance to a new mutually available date within 12 months, subject to third-party vendor availability.</p>
          <h2>3. Refunds &amp; Incurred Costs</h2>
          <ul>
            <li>Booking retainers cover initial planning, design work, and date reservation and are generally non-refundable once planning commences.</li>
            <li>Custom-ordered florals, fabrication, and non-refundable third-party vendor deposits already committed on your behalf are deducted from any refundable balance.</li>
            <li>Specific refund milestones, if applicable, are stated clearly in your individual event agreement before any payment is made.</li>
          </ul>
        """
    }
]

HEADER_HTML = """  <div class="announcement-bar" id="announcement-bar" hidden role="status"></div>
  <a href="#main" class="skip-link">Skip to main content</a>
  <header class="site-header scrolled" id="site-header">
    <div class="header-inner container">
      <a href="/" class="brand-link" aria-label="OCCASIOS Event Management - Home">
        <img src="/assets/images/occasios-crest.jpg" alt="OCCASIOS Logo" class="brand-logo-img" width="52" height="52">
        <span class="brand-text">
          <span class="brand-title">OCCASIOS</span>
          <span class="brand-subtitle">EVENT MANAGEMENT &bull; KOLKATA</span>
        </span>
      </a>
      <nav class="site-nav" id="site-nav" aria-label="Primary Navigation">
        <ul class="nav-list">
          <li class="nav-item"><a href="/#services" class="nav-link">Services</a></li>
          <li class="nav-item"><a href="/#gallery" class="nav-link">Portfolio</a></li>
          <li class="nav-item"><a href="/#process" class="nav-link">Process</a></li>
          <li class="nav-item"><a href="/#service-area" class="nav-link">Areas</a></li>
          <li class="nav-item"><a href="/#faq" class="nav-link">FAQ</a></li>
          <li class="nav-item"><a href="#contact" class="nav-link nav-cta-link">Get Quote</a></li>
          <li class="nav-item"><a href="/admin" class="admin-icon-link" aria-label="Admin Portal" title="Admin Portal">A</a></li>
        </ul>
      </nav>
      <button type="button" class="mobile-menu-toggle" id="mobile-menu-toggle" aria-controls="site-nav" aria-expanded="false" aria-label="Toggle navigation menu">
        <span class="hamburger-bar"></span><span class="hamburger-bar"></span><span class="hamburger-bar"></span>
      </button>
    </div>
  </header>"""

FOOTER_HTML = """  <footer class="site-footer">
    <div class="container footer-inner">
      <div class="footer-top-4">
        <div class="footer-brand-col">
          <div class="footer-brand-header">
            <img src="/assets/images/occasios-logo.jpg" alt="OCCASIOS Event Management Kolkata" class="footer-logo-img" width="220" height="77" loading="lazy">
          </div>
          <p class="footer-tagline">Plan &bull; Celebrate &bull; Cherish &mdash; Luxury Wedding &amp; Event Management in Kolkata.</p>
          <p class="footer-location-line">Based in Kolkata &bull; Serving Greater Kolkata &amp; West Bengal</p>
        </div>
        <div class="footer-nav-col">
          <span class="footer-heading">Popular Services</span>
          <ul class="footer-links">
            <li><a href="/wedding-management">Wedding Management</a></li>
            <li><a href="/bengali-wedding-planning">Bengali Wedding Planning</a></li>
            <li><a href="/wedding-decoration">Wedding Decoration</a></li>
            <li><a href="/reception-management">Reception Management</a></li>
            <li><a href="/corporate-event-management">Corporate Events</a></li>
            <li><a href="/catering-management">Catering Management</a></li>
          </ul>
        </div>
        <div class="footer-nav-col">
          <span class="footer-heading">Areas We Serve</span>
          <ul class="footer-links">
            <li><a href="/wedding-planner-kolkata">Kolkata</a></li>
            <li><a href="/wedding-planner-salt-lake">Salt Lake</a></li>
            <li><a href="/wedding-planner-new-town">New Town</a></li>
            <li><a href="/wedding-planner-rajarhat">Rajarhat</a></li>
            <li><a href="/event-management-howrah">Howrah</a></li>
            <li><a href="/wedding-decoration-kolkata">Wedding Decor Kolkata</a></li>
          </ul>
        </div>
        <div class="footer-social-col">
          <span class="footer-heading">Connect &amp; Policies</span>
          <ul class="footer-links">
            <li><a href="https://wa.me/916297194589" target="_blank" rel="noopener noreferrer">WhatsApp ((+91) 6297194589)</a></li>
            <li><a href="https://www.instagram.com/occasios.in?lqvp=MWMwN3NkcjF6ZWx1OQ==" target="_blank" rel="noopener noreferrer">Instagram (@occasios.in)</a></li>
            <li><a href="https://www.facebook.com/share/1FkShpUn9b/" target="_blank" rel="noopener noreferrer">Facebook (OCCASIOS)</a></li>
            <li><a href="/privacy-policy">Privacy Policy</a></li>
            <li><a href="/terms-and-conditions">Terms &amp; Conditions</a></li>
            <li><a href="/cancellation-policy">Cancellation &amp; Refund Policy</a></li>
          </ul>
        </div>
      </div>
      <div class="footer-bottom">
        <p class="copyright-line">&copy; 2026 OCCASIOS. All rights reserved.</p>
        <p class="footer-sub-credit">Crafted for timeless Bengali heritage and modern celebrations.</p>
      </div>
    </div>
  </footer>
  <a href="https://wa.me/916297194589?text={wa_encoded}" class="floating-wa-btn" target="_blank" rel="noopener noreferrer" aria-label="Chat with OCCASIOS on WhatsApp">
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true"><path d="M12.04 2c-5.52 0-10 4.48-10 10 0 1.77.46 3.48 1.34 5L2 22l5.18-1.36c1.47.8 3.12 1.24 4.86 1.24 5.52 0 10-4.48 10-10s-4.48-10-10-10zm0 18.25c-1.54 0-3.05-.41-4.38-1.2l-.31-.19-3.25.85.87-3.17-.21-.33c-.87-1.39-1.33-3-1.33-4.66 0-4.73 3.84-8.57 8.58-8.57 4.74 0 8.58 3.84 8.58 8.57 0 4.73-3.84 8.57-8.58 8.57zm4.7-6.42c-.26-.13-1.53-.76-1.77-.85-.24-.09-.41-.13-.58.13s-.67.85-.82 1.02c-.15.18-.3.2-.56.07-.26-.13-1.09-.4-2.08-1.28-.77-.69-1.29-1.54-1.44-1.8-.15-.26-.02-.4.11-.53.12-.12.26-.3.39-.45.13-.15.17-.26.26-.43.09-.17.04-.32-.02-.45s-.58-1.4-.8-1.92c-.21-.5-.42-.43-.58-.44h-.49c-.17 0-.45.06-.68.32-.23.26-.9.88-.9 2.14s.92 2.48 1.05 2.65c.13.17 1.81 2.76 4.38 3.87.61.26 1.09.42 1.46.54.61.19 1.17.16 1.61.1.49-.07 1.53-.63 1.74-1.24.21-.61.21-1.13.15-1.24-.06-.11-.23-.17-.49-.3z"/></svg>
    <span>WhatsApp</span>
  </a>
  <div class="consent-banner" id="consent-banner" hidden role="dialog" aria-label="Privacy and analytics preferences">
    <p>We use privacy-friendly analytics to understand which event services visitors explore. You can accept or decline optional analytics cookies.</p>
    <div class="consent-actions">
      <button type="button" class="btn btn-primary" id="consent-accept" style="padding:0.45rem 0.9rem;font-size:0.82rem;">Accept</button>
      <button type="button" class="btn btn-secondary" id="consent-decline" style="padding:0.45rem 0.9rem;font-size:0.82rem;">Decline</button>
    </div>
  </div>
  <script src="/assets/js/analytics-config.js?v=20261201"></script>
  <script src="/script.js?v=20261201"></script>"""

def quote_section(default_service="", default_location="", wa_encoded=""):
    options = [s["name"] for s in SERVICES]
    opt_html = '<option value="" disabled {}>Select an occasion</option>'.format("" if default_service else "selected")
    for o in options:
        sel = "selected" if o == default_service else ""
        opt_html += f'<option value="{html.escape(o)}" {sel}>{html.escape(o)}</option>'
    loc_val = html.escape(default_location)
    return f"""    <section class="contact-section section-padding" id="contact" aria-labelledby="contact-heading">
      <div class="container">
        <div class="contact-layout">
          <div class="contact-info-column">
            <header class="section-header text-left">
              <span class="section-label">Free Consultation</span>
              <h2 class="section-title" id="contact-heading">Request a Tailored Event Quote</h2>
              <p class="section-description">Share your event date, area, and guest estimate. Our Kolkata planning team responds within 24 hours.</p>
            </header>
            <div class="direct-channels">
              <div class="channel-item whatsapp-channel">
                <a href="https://wa.me/916297194589?text={wa_encoded}" class="btn btn-whatsapp" target="_blank" rel="noopener noreferrer">Chat on WhatsApp</a>
              </div>
              <div class="channel-item">
                <span class="channel-label">Direct Phone</span>
                <a href="tel:+916297194589" class="channel-value">(+91) 6297194589</a>
              </div>
              <div class="channel-item">
                <span class="channel-label">Email Enquiries</span>
                <a href="mailto:info@occasios.in" class="channel-value">info@occasios.in</a>
              </div>
            </div>
          </div>
          <div class="contact-form-column">
            <div class="form-container" id="form-container">
              <form class="enquiry-form" id="enquiry-form" novalidate>
                <div class="honeypot-field" aria-hidden="true">
                  <label for="website-hp">Website</label>
                  <input type="text" id="website-hp" name="website" tabindex="-1" autocomplete="off">
                </div>
                <div class="form-row-dual">
                  <div class="form-group">
                    <label for="client-name" class="form-label">Full Name <span class="required-mark">*</span></label>
                    <input type="text" id="client-name" name="name" class="form-control" placeholder="Your full name" required autocomplete="name">
                    <span class="form-error-msg">Please enter your full name.</span>
                  </div>
                  <div class="form-group">
                    <label for="client-phone" class="form-label">Phone / WhatsApp <span class="required-mark">*</span></label>
                    <input type="tel" id="client-phone" name="phone" class="form-control" placeholder="+91 98300 00000" required autocomplete="tel">
                    <span class="form-error-msg">Please enter a valid phone number.</span>
                  </div>
                </div>
                <div class="form-row-dual">
                  <div class="form-group">
                    <label for="client-email" class="form-label">Email (Optional)</label>
                    <input type="email" id="client-email" name="email" class="form-control" placeholder="you@example.com" autocomplete="email">
                    <span class="form-error-msg">Please enter a valid email address.</span>
                  </div>
                  <div class="form-group">
                    <label for="event-type" class="form-label">Event Type <span class="required-mark">*</span></label>
                    <select id="event-type" name="eventType" class="form-control form-select" required>{opt_html}</select>
                    <span class="form-error-msg">Please select an event type.</span>
                  </div>
                </div>
                <div class="form-row-dual">
                  <div class="form-group">
                    <label for="event-date" class="form-label">Event Date</label>
                    <input type="date" id="event-date" name="preferredDate" class="form-control">
                  </div>
                  <div class="form-group">
                    <label for="client-address" class="form-label">Event Location <span class="required-mark">*</span></label>
                    <input type="text" id="client-address" name="address" class="form-control" value="{loc_val}" placeholder="e.g. Salt Lake, Kolkata" required>
                    <span class="form-error-msg">Please enter the event location.</span>
                  </div>
                </div>
                <div class="form-row-dual">
                  <div class="form-group">
                    <label for="guest-count" class="form-label">Expected Guests</label>
                    <input type="text" id="guest-count" name="guestCount" class="form-control" placeholder="e.g. 200 guests">
                  </div>
                  <div class="form-group">
                    <label for="event-budget" class="form-label">Approximate Budget</label>
                    <select id="event-budget" name="budget" class="form-control form-select">
                      <option value="">Prefer to discuss</option>
                      <option value="Under ₹2 Lakhs">Under ₹2 Lakhs</option>
                      <option value="₹2 – ₹5 Lakhs">₹2 – ₹5 Lakhs</option>
                      <option value="₹5 – ₹10 Lakhs">₹5 – ₹10 Lakhs</option>
                      <option value="₹10 – ₹25 Lakhs">₹10 – ₹25 Lakhs</option>
                      <option value="₹25 Lakhs+">₹25 Lakhs+</option>
                    </select>
                  </div>
                </div>
                <div class="form-group">
                  <label for="event-message" class="form-label">Additional Requirements</label>
                  <textarea id="event-message" name="message" class="form-control" rows="3" placeholder="Venue details, theme preferences, or special rituals..."></textarea>
                </div>
                <div id="form-api-error" class="form-status-error" hidden role="alert"></div>
                <div class="form-actions">
                  <button type="submit" class="btn btn-primary" id="submit-enquiry-btn">Get a Free Event Quote</button>
                </div>
              </form>
              <div class="form-confirmation" id="form-confirmation" hidden tabindex="-1">
                <div class="confirmation-icon">&#10003;</div>
                <h3 class="confirmation-title">Enquiry Received</h3>
                <p class="confirmation-message" id="confirmation-text">We have received your enquiry and will connect with you within 24 hours.</p>
                <button type="button" class="btn btn-secondary" id="reset-form-btn">Send Another Enquiry</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>"""

def head_html(title, meta, canonical, schema_obj, noindex=False):
    robots = '<meta name="robots" content="noindex, follow">' if noindex else '<meta name="robots" content="index, follow">'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <!-- Google tag (gtag.js) -->
  <script async src="https://www.googletagmanager.com/gtm.js?id=GTM-PTL352W4"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', 'AW-18600715836');
  </script>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(meta)}">
  {robots}
  <meta name="theme-color" content="#0E0205">
  <link rel="icon" href="/favicon.ico" sizes="any">
  <link rel="icon" type="image/png" sizes="96x96" href="/favicon-96.png">
  <link rel="icon" type="image/png" sizes="512x512" href="/favicon.png">
  <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
  <link rel="canonical" href="{canonical}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="{canonical}">
  <meta property="og:title" content="{html.escape(title)}">
  <meta property="og:description" content="{html.escape(meta)}">
  <meta property="og:image" content="https://occasios.in/assets/images/og-cover.jpg">
  <meta property="og:locale" content="en_IN">
  <meta property="og:site_name" content="OCCASIOS">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{html.escape(title)}">
  <meta name="twitter:description" content="{html.escape(meta)}">
  <meta name="twitter:image" content="https://occasios.in/assets/images/og-cover.jpg">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,500;0,600;0,700;1,400&family=Hind+Siliguri:wght@400;500;600;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="/style.css?v=20261201">
  <script type="application/ld+json">{json.dumps(schema_obj, ensure_ascii=False)}</script>
</head>"""

def build_service_pages():
    svc_by_slug = {s["slug"]: s for s in SERVICES}
    urls = []
    for s in SERVICES:
        canonical = f"{BASE_URL}/{s['slug']}"
        urls.append((canonical, "0.9"))
        wa_msg = f"Hello OCCASIOS, I am interested in {s['name']} (from /{s['slug']}). I would like to discuss my upcoming event and receive a quotation."
        wa_enc = urllib.parse.quote(wa_msg)

        schema = {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "Service",
                    "name": s["name"],
                    "serviceType": s["name"],
                    "description": s["meta"],
                    "provider": {"@type": "LocalBusiness", "name": "OCCASIOS", "url": BASE_URL, "telephone": "+916297194589"},
                    "areaServed": {"@type": "City", "name": "Kolkata"}
                },
                {
                    "@type": "BreadcrumbList",
                    "itemListElement": [
                        {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{BASE_URL}/"},
                        {"@type": "ListItem", "position": 2, "name": s["name"], "item": canonical}
                    ]
                },
                {
                    "@type": "FAQPage",
                    "mainEntity": [
                        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                        for q, a in s["faqs"]
                    ]
                }
            ]
        }

        inc_html = "\n".join(
            f'<div class="inclusion-card"><h3>{html.escape(t)}</h3><p>{html.escape(d)}</p></div>'
            for t, d in s["inclusions"]
        )
        faq_html = "\n".join(
            f'<details class="faq-item"><summary>{html.escape(q)}</summary><div class="faq-answer">{html.escape(a)}</div></details>'
            for q, a in s["faqs"]
        )
        rel_html = "\n".join(
            f'<a href="/{r}" class="related-pill">{html.escape(svc_by_slug[r]["name"] if r in svc_by_slug else r.replace("-", " ").title())}</a>'
            for r in s["related"]
        )

        body = f"""<body data-page-type="service">
{HEADER_HTML}
  <main id="main">
    <section class="page-hero">
      <div class="container">
        <nav class="breadcrumbs" aria-label="Breadcrumb">
          <a href="/">Home</a><span>/</span><a href="/#services">Services</a><span>/</span><span>{html.escape(s['name'])}</span>
        </nav>
        <div class="page-hero-grid">
          <div>
            <span class="section-label">OCCASIOS Kolkata</span>
            <h1 class="hero-headline" style="font-size:clamp(2rem,4vw,3.3rem);">{s['h1']}</h1>
            <p class="hero-subhead">{html.escape(s['intro'])}</p>
            <div class="hero-cta-group">
              <a href="#contact" class="btn btn-primary">Get a Free Quote</a>
              <a href="https://wa.me/916297194589?text={wa_enc}" class="btn btn-whatsapp" target="_blank" rel="noopener noreferrer">Chat on WhatsApp</a>
            </div>
          </div>
          <div class="page-hero-media">
            <img src="{s['image']}" alt="{html.escape(s['name'])} by OCCASIOS Kolkata" width="800" height="500" fetchpriority="high">
          </div>
        </div>
      </div>
    </section>

    <section class="services-section section-padding">
      <div class="container">
        <header class="section-header">
          <span class="section-label">What Is Included</span>
          <h2 class="section-title">{html.escape(s['name'])} Inclusions</h2>
          <p class="section-description">{html.escape(s['why'])}</p>
        </header>
        <div class="inclusions-grid">{inc_html}</div>
      </div>
    </section>

    <section class="process-section section-padding">
      <div class="container">
        <header class="section-header">
          <span class="section-label">Planning Process</span>
          <h2 class="section-title">How We Deliver Your {html.escape(s['name'])}</h2>
        </header>
        <div class="process-sequence">
          <div class="process-step"><div class="process-step-header"><span class="process-number">01</span><div class="process-rule"></div></div><h3 class="process-title">Enquire</h3><p class="process-summary">Share your date, Kolkata area, and guest estimate.</p></div>
          <div class="process-step"><div class="process-step-header"><span class="process-number">02</span><div class="process-rule"></div></div><h3 class="process-title">Consult &amp; Plan</h3><p class="process-summary">Review moodboards, inclusions, and an itemised budget.</p></div>
          <div class="process-step"><div class="process-step-header"><span class="process-number">03</span><div class="process-rule"></div></div><h3 class="process-title">Production</h3><p class="process-summary">We coordinate vendors, decor fabrication, and schedules.</p></div>
          <div class="process-step"><div class="process-step-header"><span class="process-number">04</span><div class="process-rule"></div></div><h3 class="process-title">Celebrate</h3><p class="process-summary">On-day supervision so your family enjoys every moment.</p></div>
        </div>
      </div>
    </section>

    <section class="faq-section section-padding">
      <div class="container">
        <header class="section-header">
          <span class="section-label">Questions</span>
          <h2 class="section-title">{html.escape(s['name'])} FAQs</h2>
        </header>
        <div class="faq-list">{faq_html}</div>
        <div style="margin-top:2.5rem;">
          <h3 style="font-family:var(--font-display);font-size:1.45rem;color:var(--color-gold-light);">Related Services &amp; Areas</h3>
          <div class="related-links-grid">
            {rel_html}
            <a href="/wedding-planner-kolkata" class="related-pill">Kolkata</a>
            <a href="/wedding-planner-salt-lake" class="related-pill">Salt Lake</a>
            <a href="/wedding-planner-new-town" class="related-pill">New Town</a>
          </div>
        </div>
      </div>
    </section>

{quote_section(default_service=s['name'], default_location="Kolkata", wa_encoded=wa_enc)}
  </main>
{FOOTER_HTML.format(wa_encoded=wa_enc)}
</body>
</html>"""

        out_path = os.path.join(ROOT, f"{s['slug']}.html")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(head_html(s["title"], s["meta"], canonical, schema) + "\n" + body)
    return urls

def build_location_pages():
    urls = []
    for slug, area, subtitle, intro in LOCATIONS:
        canonical = f"{BASE_URL}/{slug}"
        urls.append((canonical, "0.85"))
        is_decor = "decoration" in slug
        title = (
            f"Wedding Decoration in {area} | Mandap & Floral Decor — OCCASIOS"
            if is_decor else
            f"Wedding & Event Planner in {area} | OCCASIOS Kolkata"
        )
        h1 = (
            f"Luxury Wedding Decoration in {area}"
            if is_decor else
            f"Luxury Wedding &amp; Event Planner in {area}"
        )
        meta = f"OCCASIOS serves {area} ({subtitle}) from our Kolkata planning base for Bengali weddings, mandap decoration, receptions, birthdays, and corporate events."
        wa_msg = f"Hello OCCASIOS, I am looking for event management services in {area}. I would like to discuss my upcoming event and receive a quotation."
        wa_enc = urllib.parse.quote(wa_msg)

        faqs = [
            (f"Does OCCASIOS provide full wedding and event planning in {area}?", f"Yes. Operating from our Kolkata planning base, our production, decor, and coordination teams serve venues, banquet halls, and private residences throughout {area}."),
            (f"Do you have a physical branch office in {area}?", f"Our planning operations are coordinated centrally from Kolkata, and our team travels to your venue in {area} for site recce, setup, and full on-day execution."),
            (f"What types of events do you manage in {area}?", f"We manage Bengali weddings, Haldi & Mehendi ceremonies, receptions, engagements, birthday parties, anniversaries, and corporate events in {area}.")
        ]

        schema = {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "LocalBusiness",
                    "name": "OCCASIOS",
                    "description": meta,
                    "url": canonical,
                    "telephone": "+916297194589",
                    "email": "info@occasios.in",
                    "areaServed": {"@type": "Place", "name": area}
                },
                {
                    "@type": "BreadcrumbList",
                    "itemListElement": [
                        {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{BASE_URL}/"},
                        {"@type": "ListItem", "position": 2, "name": area, "item": canonical}
                    ]
                },
                {
                    "@type": "FAQPage",
                    "mainEntity": [
                        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                        for q, a in faqs
                    ]
                }
            ]
        }

        faq_html = "\n".join(
            f'<details class="faq-item"><summary>{html.escape(q)}</summary><div class="faq-answer">{html.escape(a)}</div></details>'
            for q, a in faqs
        )
        svc_links = "\n".join(
            f'<a href="/{s["slug"]}" class="related-pill">{html.escape(s["name"])}</a>'
            for s in SERVICES[:8]
        )

        body = f"""<body data-page-type="location">
{HEADER_HTML}
  <main id="main">
    <section class="page-hero">
      <div class="container">
        <nav class="breadcrumbs" aria-label="Breadcrumb">
          <a href="/">Home</a><span>/</span><a href="/#service-area">Service Areas</a><span>/</span><span>{html.escape(area)}</span>
        </nav>
        <div class="page-hero-grid">
          <div>
            <span class="section-label">Serving {html.escape(subtitle)}</span>
            <h1 class="hero-headline" style="font-size:clamp(2rem,4vw,3.3rem);">{h1}</h1>
            <p class="hero-subhead">{html.escape(intro)}</p>
            <div class="hero-cta-group">
              <a href="#contact" class="btn btn-primary">Get a Quote for {html.escape(area)}</a>
              <a href="https://wa.me/916297194589?text={wa_enc}" class="btn btn-whatsapp" target="_blank" rel="noopener noreferrer">Chat on WhatsApp</a>
            </div>
          </div>
          <div class="page-hero-media">
            <img src="/assets/images/services/decoration.jpg" alt="Event styling in {html.escape(area)} by OCCASIOS" width="800" height="500" fetchpriority="high">
          </div>
        </div>
      </div>
    </section>

    <section class="services-section section-padding">
      <div class="container">
        <header class="section-header">
          <span class="section-label">Available Services</span>
          <h2 class="section-title">What We Deliver in {html.escape(area)}</h2>
          <p class="section-description">Full planning, decor fabrication, catering coordination, and on-site supervision for venues across {html.escape(area)}.</p>
        </header>
        <div class="inclusions-grid">
          <div class="inclusion-card"><h3>Bengali Weddings &amp; Receptions</h3><p>Complete ritual scheduling, Chhadnatala mandaps, Borjatri hospitality, and reception stage styling.</p></div>
          <div class="inclusion-card"><h3>Gaye Holud, Haldi &amp; Mehendi</h3><p>Marigold canopies, colourful lounges, and daytime seating tailored to lawns, banquets, and terraces.</p></div>
          <div class="inclusion-card"><h3>Social &amp; Milestone Parties</h3><p>Engagements, birthdays, anniversaries, Annaprashan, and intimate residential gatherings.</p></div>
          <div class="inclusion-card"><h3>Corporate &amp; Cultural Events</h3><p>Stage &amp; AV production, branding setups, and disciplined timeline execution.</p></div>
        </div>
        <div style="margin-top:2rem;">
          <h3 style="font-family:var(--font-display);font-size:1.4rem;color:var(--color-gold-light);">Explore Services Available in {html.escape(area)}</h3>
          <div class="related-links-grid">{svc_links}</div>
        </div>
      </div>
    </section>

    <section class="faq-section section-padding">
      <div class="container">
        <header class="section-header">
          <span class="section-label">Local Information</span>
          <h2 class="section-title">FAQs for {html.escape(area)} Events</h2>
        </header>
        <div class="faq-list">{faq_html}</div>
      </div>
    </section>

{quote_section(default_service="", default_location=area, wa_encoded=wa_enc)}
  </main>
{FOOTER_HTML.format(wa_encoded=wa_enc)}
</body>
</html>"""

        out_path = os.path.join(ROOT, f"{slug}.html")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(head_html(title, meta, canonical, schema) + "\n" + body)
    return urls

def build_legal_and_404():
    urls = []
    wa_enc = urllib.parse.quote("Hello OCCASIOS, I have a question about your event management services.")
    for p in LEGAL_PAGES:
        canonical = f"{BASE_URL}/{p['slug']}"
        urls.append((canonical, "0.3"))
        schema = {"@context": "https://schema.org", "@type": "WebPage", "name": p["title"], "url": canonical}
        body = f"""<body data-page-type="legal">
{HEADER_HTML}
  <main id="main">
    <section class="page-hero">
      <div class="container">
        <nav class="breadcrumbs" aria-label="Breadcrumb"><a href="/">Home</a><span>/</span><span>{p['h1']}</span></nav>
        <h1 class="hero-headline" style="font-size:clamp(2rem,4vw,3rem);">{p['h1']}</h1>
      </div>
    </section>
    <section class="services-section section-padding">
      <div class="container legal-prose">{p['body']}</div>
    </section>
  </main>
{FOOTER_HTML.format(wa_encoded=wa_enc)}
</body>
</html>"""
        with open(os.path.join(ROOT, f"{p['slug']}.html"), "w", encoding="utf-8") as f:
            f.write(head_html(p["title"], p["meta"], canonical, schema) + "\n" + body)

    # 404 page
    schema_404 = {"@context": "https://schema.org", "@type": "WebPage", "name": "Page Not Found | OCCASIOS"}
    body_404 = f"""<body data-page-type="404">
{HEADER_HTML}
  <main id="main">
    <section class="page-hero" style="min-height:70vh;display:flex;align-items:center;">
      <div class="container" style="text-align:center;max-width:680px;">
        <span class="section-label">404 &bull; Page Not Found</span>
        <h1 class="hero-headline">We Couldn't Find That Page</h1>
        <p class="hero-subhead" style="margin:0 auto 2rem;">The link may have moved or been mistyped. Explore our Kolkata wedding &amp; event services or request a free quote directly.</p>
        <div class="final-cta-actions">
          <a href="/" class="btn btn-primary">Return to Home</a>
          <a href="/#services" class="btn btn-secondary">Explore Services</a>
          <a href="/#contact" class="btn btn-whatsapp">Request a Quote</a>
        </div>
      </div>
    </section>
  </main>
{FOOTER_HTML.format(wa_encoded=wa_enc)}
</body>
</html>"""
    with open(os.path.join(ROOT, "404.html"), "w", encoding="utf-8") as f:
        f.write(head_html("Page Not Found | OCCASIOS", "Page not found on OCCASIOS.in.", f"{BASE_URL}/404", schema_404, noindex=True) + "\n" + body_404)
    return urls

def build_sitemap(all_urls):
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, prio in all_urls:
        lines.append(f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{LASTMOD}</lastmod>\n    <changefreq>weekly</changefreq>\n    <priority>{prio}</priority>\n  </url>")
    lines.append("</urlset>")
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

if __name__ == "__main__":
    all_urls = [(f"{BASE_URL}/", "1.0")]
    all_urls.extend(build_service_pages())
    all_urls.extend(build_location_pages())
    all_urls.extend(build_legal_and_404())
    build_sitemap(all_urls)
    print(f"Generated {len(all_urls)} sitemap URLs + 404.html")
