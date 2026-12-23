#!/usr/bin/env python3
"""Generate a clean, tailored 1-page live preview website for any business lead.

Used by both local `app/server.py` (`/preview/<slug>`) and Vercel `api/preview.py`
so every No-Website / Social-Only / Broken-Site lead has an instant shareable
live demo website link to include in WhatsApp & cold-email outreach.
"""

from __future__ import annotations

import html
import json
import re
import urllib.parse
from typing import Any


INDUSTRY_THEMES: dict[str, dict[str, Any]] = {
    "Healthcare & Clinics": {
        "accent": "#0071e3",
        "accent_soft": "#e8f3ff",
        "cta_en": "Book an Appointment",
        "cta_ar": "احجز موعدك الآن",
        "tagline_en": "Modern care, trusted specialists, and effortless online appointment booking.",
        "tagline_ar": "رعاية طبية متكاملة، أطباء متخصصون، وحجز مواعيد سريع ومباشر عبر واتساب.",
        "services_en": [
            ("Consultations & Diagnostics", "Comprehensive assessments with modern digital equipment and clear treatment plans."),
            ("Specialized Treatments", "Evidence-based care tailored to every patient with comfortable, hygienic facilities."),
            ("Fast Follow-Up Care", "Direct WhatsApp reminders, easy rescheduling, and ongoing specialist support."),
        ],
        "services_ar": [
            ("كشف وتشخيص متكامل", "فحص دقيق بأحدث الأجهزة الطبية وخطة علاج واضحة لكل حالة."),
            ("علاجات متخصصة", "أعلى معايير التعقيم والجودة مع فريق طبي ذو خبرة واسعة."),
            ("متابعة وحجز فوري", "حجز سريع عبر واتساب وتذكير بالمواعيد بدون انتظار."),
        ],
    },
    "Real Estate": {
        "accent": "#0f766e",
        "accent_soft": "#e6f7f5",
        "cta_en": "Schedule a Consultation",
        "cta_ar": "احجز استشارة عقارية",
        "tagline_en": "Curated residential and commercial properties with transparent advisory.",
        "tagline_ar": "وحدات سكنية وتجارية مميزة مع استشارات عقارية شفافة وخطط سداد مرنة.",
        "services_en": [
            ("Property Brokerage", "Handpicked apartments, villas, and commercial spaces in prime locations."),
            ("Investment Advisory", "Data-backed ROI comparisons across top developers and payment plans."),
            ("Private Site Visits", "Book guided tours directly with a dedicated senior property consultant."),
        ],
        "services_ar": [
            ("وساطة وبيع عقاري", "أفضل الوحدات السكنية والتجارية في أرقى المواقع والمشاريع."),
            ("استشارات استثمارية", "مقارنات دقيقة للعائد الاستثماري وأنظمة السداد مع كبار المطورين."),
            ("معاينات ميدانية خاصة", "تنسيق زيارات فورية للمواقع مع مستشار عقاري متخصص."),
        ],
    },
    "Food & Beverage": {
        "accent": "#c2410c",
        "accent_soft": "#fff1e8",
        "cta_en": "Reserve a Table / Order",
        "cta_ar": "احجز طاولتك أو اطلب الآن",
        "tagline_en": "Fresh ingredients, signature flavors, and instant table reservations.",
        "tagline_ar": "نكهات مميزة، مكونات طازجة يومياً، وحجز طاولات أو طلب مباشر بسهولة.",
        "services_en": [
            ("Signature Menu", "Crafted daily with fresh ingredients, specialty drinks, and seasonal favorites."),
            ("Instant Table Booking", "Reserve for families, friends, or private gatherings in seconds."),
            ("Direct Delivery & Takeaway", "Order directly via WhatsApp with zero third-party commission delays."),
        ],
        "services_ar": [
            ("قائمة طعام مميزة", "أطباق ومشروبات مختصة محضرة يومياً بأجود المكونات الطازجة."),
            ("حجز طاولات فوري", "احجز طاولتك للعائلة أو الأصدقاء في ثوانٍ بدون انتظار."),
            ("طلب مباشر وتوصيل", "اطلب مباشرة عبر واتساب بسرعة وبدون عمولات إضافية."),
        ],
    },
    "Fitness & Wellness": {
        "accent": "#15803d",
        "accent_soft": "#e8f8ee",
        "cta_en": "Claim a Free Trial",
        "cta_ar": "احجز حصة تجريبية مجانية",
        "tagline_en": "Certified coaches, modern equipment, and personalized training programs.",
        "tagline_ar": "مدربون معتمدون، أحدث الأجهزة الرياضية، وبرامج تدريب مخصصة لهدفك.",
        "services_en": [
            ("Personal Training", "1-on-1 coaching plans built around your fitness goals and schedule."),
            ("Group Classes", "High-energy sessions for strength, mobility, conditioning, and recovery."),
            ("Flexible Memberships", "Simple monthly & quarterly plans with instant onboarding."),
        ],
        "services_ar": [
            ("تدريب شخصي", "برامج تدريبية مصممة خصيصاً لهدفك ومستواك مع متابعة مستمرة."),
            ("حصص جماعية متنوعة", "تمارين لياقة وقوة ومرونة في بيئة محفزة ومجهزة بالكامل."),
            ("اشتراكات مرنة", "باقات شهرية وربع سنوية بحجز وتجديد فوري عبر واتساب."),
        ],
    },
    "Beauty & Salons": {
        "accent": "#9d174d",
        "accent_soft": "#fdf2f8",
        "cta_en": "Book Your Session",
        "cta_ar": "احجزي جلستك الآن",
        "tagline_en": "Bespoke beauty, styling, and self-care delivered by experienced artists.",
        "tagline_ar": "عناية فائقة بالجمال والشعر والبشرة بأيدي خبراء متخصصين.",
        "services_en": [
            ("Hair & Styling", "Precision cuts, color treatments, and event styling using premium products."),
            ("Skin & Spa Care", "Rejuvenating facials and relaxing treatments tailored to your skin type."),
            ("Easy Online Booking", "Pick your preferred specialist and time slot directly via WhatsApp."),
        ],
        "services_ar": [
            ("تصفيف وعناية بالشعر", "أحدث القصات والصبغات وعلاجات الشعر بمنتجات عالمية."),
            ("عناية بالبشرة وسبا", "جلسات نضارة واسترخاء مصممة خصيصاً لنوع بشرتك."),
            ("حجز مواعيد سريع", "اختاري الموعد والخدمة بسهولة عبر واتساب بدون انتظار."),
        ],
    },
}

DEFAULT_THEME = {
    "accent": "#007aff",
    "accent_soft": "#ebf4ff",
    "cta_en": "Get in Touch",
    "cta_ar": "تواصل معنا الآن",
    "tagline_en": "Trusted local service, clear pricing, and fast direct customer support.",
    "tagline_ar": "خدمة احترافية موثوقة، جودة عالية، وتواصل مباشر وسريع مع فريقنا.",
    "services_en": [
        ("Quality Service", "Delivered by experienced professionals focused on reliability and results."),
        ("Transparent Quotes", "Clear timelines and upfront estimates with zero surprises."),
        ("Direct Support", "Fast WhatsApp & phone communication from inquiry to completion."),
    ],
    "services_ar": [
        ("خدمة عالية الجودة", "تنفيذ احترافي بأعلى معايير الدقة والالتزام بالمواعيد."),
        ("أسعار واضحة وشفافة", "عروض أسعار مفصلة بدون أي تكاليف مخفية."),
        ("دعم وتواصل مباشر", "رد سريع عبر واتساب والهاتف لمتابعة طلبك خطوة بخطوة."),
    ],
}


def slugify_lead(rec: dict[str, Any]) -> str:
    name = (rec.get("business_name") or "business").strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", name).strip("-")
    pid = (rec.get("place_id") or "")[-6:].lower()
    pid = re.sub(r"[^a-z0-9]", "", pid)
    if not slug:
        slug = f"business-{pid or 'preview'}"
    return f"{slug[:48]}-{pid}" if pid else slug[:54]


def find_lead_by_slug(leads: list[dict[str, Any]], slug: str) -> dict[str, Any] | None:
    target = slug.strip().lower().rstrip("/")
    for rec in leads:
        if slugify_lead(rec) == target:
            return rec
    # Fallback: match by prefix or place_id
    for rec in leads:
        if (rec.get("place_id") or "").lower() == target or target in slugify_lead(rec):
            return rec
    return None


def render_preview_html(rec: dict[str, Any], lang: str = "en") -> str:
    is_ar = lang == "ar"
    group = rec.get("category_group") or "Other Local Business"
    theme = INDUSTRY_THEMES.get(group, DEFAULT_THEME)

    name = html.escape(rec.get("business_name") or "Local Business")
    cat = html.escape(rec.get("category") or group)
    address = html.escape(rec.get("address") or "Cairo, Egypt")
    phone = html.escape(rec.get("phone") or "")
    phone_norm = rec.get("phone_norm") or re.sub(r"\D", "", rec.get("phone") or "")
    rating = rec.get("rating")
    reviews = rec.get("review_count") or 0
    emails = rec.get("emails_list") or []
    email = html.escape(emails[0]) if emails else ""
    slug = slugify_lead(rec)

    accent = theme["accent"]
    accent_soft = theme["accent_soft"]
    cta = theme["cta_ar"] if is_ar else theme["cta_en"]
    tagline = theme["tagline_ar"] if is_ar else theme["tagline_en"]
    services = theme["services_ar"] if is_ar else theme["services_en"]

    wa_msg = urllib.parse.quote(
        f"مرحباً {rec.get('business_name', '')}، أود الاستفسار أو الحجز."
        if is_ar
        else f"Hi {rec.get('business_name', '')}, I would like to inquire or book an appointment."
    )
    wa_href = f"https://wa.me/{phone_norm}?text={wa_msg}" if phone_norm else "#contact"
    map_q = urllib.parse.quote_plus(f"{rec.get('business_name', '')} {rec.get('address', '')}")
    map_embed = f"https://maps.google.com/maps?q={map_q}&t=&z=15&ie=UTF8&iwloc=&output=embed"
    maps_link = html.escape(rec.get("maps_link") or f"https://www.google.com/maps/search/?api=1&query={map_q}")

    rating_badge = ""
    if rating:
        rev_lbl = f"{reviews} تقييم" if is_ar else f"{reviews} Google reviews"
        rating_badge = f'<div class="rating-pill">★ {html.escape(str(rating))} &middot; {rev_lbl}</div>'

    services_html = "".join(
        f"""<div class="svc-card">
          <div class="svc-num">0{i}</div>
          <h3>{html.escape(title)}</h3>
          <p>{html.escape(desc)}</p>
        </div>"""
        for i, (title, desc) in enumerate(services, start=1)
    )

    dir_attr = "rtl" if is_ar else "ltr"
    other_lang = "en" if is_ar else "ar"
    other_lbl = "English" if is_ar else "العربية"
    nav_services = "الخدمات" if is_ar else "Services"
    nav_location = "الموقع والتواصل" if is_ar else "Location & Contact"
    sec_services = "خدماتنا المميزة" if is_ar else "What We Offer"
    sec_contact = "تواصل معنا أو زرنا" if is_ar else "Visit or Contact Us"
    lbl_addr = "العنوان" if is_ar else "Address"
    lbl_phone = "الهاتف / واتساب" if is_ar else "Phone / WhatsApp"
    lbl_email = "البريد الإلكتروني" if is_ar else "Email"
    lbl_maps = "افتح في خرائط جوجل" if is_ar else "Open in Google Maps"
    banner_txt = (
        f"نموذج موقع تفاعلي مبدئي لـ {name} — مصمم ليظهر بأفضل شكل على الموبايل"
        if is_ar
        else f"Interactive Website Preview for {name} — Mobile-first & booking-ready"
    )

    return f"""<!DOCTYPE html>
<html lang="{lang}" dir="{dir_attr}">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{name} — Official Website Preview</title>
<style>
  :root {{
    --accent: {accent};
    --accent-soft: {accent_soft};
    --ink: #1d1d1f;
    --ink-2: #515154;
    --ink-3: #86868b;
    --bg: #f8fafc;
    --card: #ffffff;
    --border: rgba(15, 23, 42, 0.08);
    --font: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Segoe UI", Roboto, sans-serif;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; -webkit-font-smoothing: antialiased; }}
  body {{ font-family: var(--font); background: var(--bg); color: var(--ink); line-height: 1.55; padding-bottom: 86px; }}
  .container {{ max-width: 1080px; margin: 0 auto; padding: 0 22px; }}

  header {{
    position: sticky; top: 0; z-index: 30;
    background: rgba(255, 255, 255, 0.82); backdrop-filter: blur(20px);
    border-bottom: 1px solid var(--border);
  }}
  .nav {{ display: flex; align-items: center; justify-content: space-between; height: 68px; gap: 16px; }}
  .logo {{ font-weight: 750; font-size: 1.08rem; letter-spacing: -0.02em; color: var(--ink); text-decoration: none; }}
  .nav-links {{ display: flex; align-items: center; gap: 18px; }}
  .nav-links a {{ color: var(--ink-2); text-decoration: none; font-size: 0.9rem; font-weight: 500; }}
  .nav-links a:hover {{ color: var(--accent); }}
  .btn {{
    display: inline-flex; align-items: center; justify-content: center; gap: 8px;
    padding: 11px 22px; border-radius: 999px; font-weight: 600; font-size: 0.92rem;
    text-decoration: none; transition: transform 0.2s ease, opacity 0.2s ease; cursor: pointer; border: none;
  }}
  .btn:hover {{ transform: translateY(-1px); opacity: 0.94; }}
  .btn-primary {{ background: var(--accent); color: #fff; box-shadow: 0 10px 24px rgba(0, 0, 0, 0.12); }}
  .btn-soft {{ background: var(--accent-soft); color: var(--accent); }}
  .btn-outline {{ background: #fff; color: var(--ink); border: 1px solid var(--border); }}

  .hero {{
    padding: 76px 0 64px;
    background: radial-gradient(circle at 80% 10%, var(--accent-soft), transparent 55%), #fff;
    border-bottom: 1px solid var(--border);
  }}
  .hero-grid {{ display: grid; grid-template-columns: 1.25fr 0.85fr; gap: 36px; align-items: center; }}
  @media (max-width: 820px) {{ .hero-grid {{ grid-template-columns: 1fr; }} .nav-links .hide-sm {{ display: none; }} }}
  .cat-pill {{
    display: inline-block; padding: 6px 14px; border-radius: 999px;
    background: var(--accent-soft); color: var(--accent); font-size: 0.8rem; font-weight: 700;
    margin-bottom: 16px;
  }}
  h1 {{ font-size: clamp(2rem, 4.2vw, 3.1rem); font-weight: 800; letter-spacing: -0.035em; line-height: 1.12; margin-bottom: 16px; }}
  .tagline {{ font-size: 1.08rem; color: var(--ink-2); max-width: 560px; margin-bottom: 26px; }}
  .hero-actions {{ display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }}
  .rating-pill {{
    display: inline-flex; align-items: center; gap: 6px; padding: 8px 14px;
    border-radius: 999px; background: #fff; border: 1px solid var(--border);
    font-size: 0.86rem; font-weight: 650; color: var(--ink); margin-top: 22px;
    box-shadow: 0 4px 16px rgba(0,0,0,0.04);
  }}
  .hero-card {{
    background: var(--card); border: 1px solid var(--border); border-radius: 26px;
    padding: 26px; box-shadow: 0 22px 50px rgba(15, 23, 42, 0.08);
  }}
  .hero-card-row {{ padding: 12px 0; border-bottom: 1px solid var(--border); font-size: 0.9rem; }}
  .hero-card-row:last-child {{ border-bottom: none; }}
  .hero-card-lbl {{ font-size: 0.74rem; color: var(--ink-3); text-transform: uppercase; letter-spacing: 0.05em; font-weight: 600; margin-bottom: 3px; }}

  section {{ padding: 64px 0; }}
  h2 {{ font-size: 1.8rem; font-weight: 750; letter-spacing: -0.03em; margin-bottom: 28px; }}
  .svc-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 20px; }}
  .svc-card {{
    background: #fff; border: 1px solid var(--border); border-radius: 22px; padding: 26px;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.04);
  }}
  .svc-num {{
    width: 36px; height: 36px; border-radius: 10px; background: var(--accent-soft); color: var(--accent);
    display: grid; place-items: center; font-weight: 800; font-size: 0.85rem; margin-bottom: 14px;
  }}
  .svc-card h3 {{ font-size: 1.08rem; margin-bottom: 8px; }}
  .svc-card p {{ font-size: 0.92rem; color: var(--ink-2); }}

  .contact-grid {{ display: grid; grid-template-columns: 1fr 1.15fr; gap: 24px; align-items: stretch; }}
  @media (max-width: 820px) {{ .contact-grid {{ grid-template-columns: 1fr; }} }}
  .map-frame {{ width: 100%; min-height: 300px; border: 0; border-radius: 22px; box-shadow: 0 10px 28px rgba(15, 23, 42, 0.06); }}

  .preview-bar {{
    position: fixed; bottom: 16px; left: 50%; transform: translateX(-50%); z-index: 50;
    width: min(760px, calc(100% - 28px));
    background: rgba(29, 29, 31, 0.92); backdrop-filter: blur(18px); color: #fff;
    padding: 12px 18px; border-radius: 999px;
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    box-shadow: 0 16px 40px rgba(0,0,0,0.25); font-size: 0.84rem;
  }}
  .preview-bar a {{ color: #60a5fa; text-decoration: none; font-weight: 600; white-space: nowrap; }}
</style>
</head>
<body>
<header>
  <div class="container nav">
    <a class="logo" href="#">{name}</a>
    <div class="nav-links">
      <a class="hide-sm" href="#services">{nav_services}</a>
      <a class="hide-sm" href="#contact">{nav_location}</a>
      <a href="/preview/{slug}?lang={other_lang}">{other_lbl}</a>
      <a class="btn btn-primary" style="padding:8px 16px; font-size:0.84rem;" href="{wa_href}" target="_blank" rel="noopener">{cta}</a>
    </div>
  </div>
</header>

<div class="hero">
  <div class="container hero-grid">
    <div>
      <span class="cat-pill">{cat}</span>
      <h1>{name}</h1>
      <p class="tagline">{tagline}</p>
      <div class="hero-actions">
        <a class="btn btn-primary" href="{wa_href}" target="_blank" rel="noopener">{cta}</a>
        <a class="btn btn-outline" href="{maps_link}" target="_blank" rel="noopener">{lbl_maps}</a>
      </div>
      {rating_badge}
    </div>
    <div class="hero-card">
      <div class="hero-card-row">
        <div class="hero-card-lbl">{lbl_addr}</div>
        <div>{address}</div>
      </div>
      {f'<div class="hero-card-row"><div class="hero-card-lbl">{lbl_phone}</div><div><strong>{phone}</strong></div></div>' if phone else ''}
      {f'<div class="hero-card-row"><div class="hero-card-lbl">{lbl_email}</div><div>{email}</div></div>' if email else ''}
    </div>
  </div>
</div>

<section id="services">
  <div class="container">
    <h2>{sec_services}</h2>
    <div class="svc-grid">{services_html}</div>
  </div>
</section>

<section id="contact" style="padding-top:12px;">
  <div class="container">
    <h2>{sec_contact}</h2>
    <div class="contact-grid">
      <div class="hero-card" style="display:flex; flex-direction:column; justify-content:space-between; gap:18px;">
        <div>
          <div class="hero-card-row"><div class="hero-card-lbl">{lbl_addr}</div><div>{address}</div></div>
          {f'<div class="hero-card-row"><div class="hero-card-lbl">{lbl_phone}</div><div><strong>{phone}</strong></div></div>' if phone else ''}
          {f'<div class="hero-card-row"><div class="hero-card-lbl">{lbl_email}</div><div>{email}</div></div>' if email else ''}
        </div>
        <a class="btn btn-primary" href="{wa_href}" target="_blank" rel="noopener">{cta}</a>
      </div>
      <iframe class="map-frame" loading="lazy" allowfullscreen src="{map_embed}"></iframe>
    </div>
  </div>
</section>

<div class="preview-bar">
  <span>{banner_txt}</span>
  <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">
    <a href="https://jiryan.vercel.app/" target="_blank" rel="noopener">{"شركة جريان للبرمجيات (Jiryan)" if is_ar else "Jiryan Software"}</a>
    <a href="/preview/{slug}?lang={other_lang}">{other_lbl}</a>
  </div>
</div>
<script>(function(){{try{{var sp=new URLSearchParams(location.search);if(sp.get("preview_admin")==="1")return;var base={{scope:"main",key:{json.dumps(rec.get("place_id") or rec.get("business_name") or slug)},business_name:{json.dumps(rec.get("business_name") or "Local Business")},lang:{json.dumps(lang)}}};function send(act){{var p=JSON.stringify(Object.assign({{}},base,{{action:act}}));if(navigator.sendBeacon){{navigator.sendBeacon("/api/track",new Blob([p],{{type:"application/json"}}));}}else{{fetch("/api/track",{{method:"POST",headers:{{"Content-Type":"application/json"}},body:p,keepalive:true}}).catch(function(){{}});}}}}send("demo_view");document.addEventListener("click",function(e){{var a=e.target&&e.target.closest?e.target.closest("a.btn-primary"):null;if(a)send("demo_cta_click");}});}}catch(e){{}}}})();</script>
</body>
</html>
"""
