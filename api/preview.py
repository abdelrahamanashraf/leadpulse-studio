"""Vercel Python Serverless Function: Live 1-Click Business Demo Website (`/preview/<slug>`)."""

from __future__ import annotations

import html
import json
import re
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
RAW_LEADS_URL = "https://raw.githubusercontent.com/abdelrahamanashraf/leadpulse-studio/main/public/data/leads.json"

INDUSTRY_THEMES: dict[str, dict[str, Any]] = {
    "Healthcare & Clinics": {
        "accent": "#0071e3", "accent_soft": "#e8f3ff",
        "cta_en": "Book an Appointment", "cta_ar": "احجز موعدك الآن",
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
        "accent": "#0f766e", "accent_soft": "#e6f7f5",
        "cta_en": "Schedule a Consultation", "cta_ar": "احجز استشارة عقارية",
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
        "accent": "#c2410c", "accent_soft": "#fff1e8",
        "cta_en": "Reserve a Table / Order", "cta_ar": "احجز طاولتك أو اطلب الآن",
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
        "accent": "#15803d", "accent_soft": "#e8f8ee",
        "cta_en": "Claim a Free Trial", "cta_ar": "احجز حصة تجريبية مجانية",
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
        "accent": "#9d174d", "accent_soft": "#fdf2f8",
        "cta_en": "Book Your Session", "cta_ar": "احجزي جلستك الآن",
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
    "accent": "#007aff", "accent_soft": "#ebf4ff",
    "cta_en": "Get in Touch", "cta_ar": "تواصل معنا الآن",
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
    pid = re.sub(r"[^a-z0-9]", "", (rec.get("place_id") or "")[-6:].lower())
    if not slug:
        slug = f"business-{pid or 'preview'}"
    return f"{slug[:48]}-{pid}" if pid else slug[:54]


def load_leads() -> list[dict[str, Any]]:
    local = ROOT / "public" / "data" / "leads.json"
    if local.exists():
        return json.loads(local.read_text(encoding="utf-8"))
    with urllib.request.urlopen(RAW_LEADS_URL, timeout=8) as r:
        return json.loads(r.read().decode("utf-8"))


def render_html(rec: dict[str, Any], lang: str = "en") -> str:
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

    accent, accent_soft = theme["accent"], theme["accent_soft"]
    cta = theme["cta_ar"] if is_ar else theme["cta_en"]
    tagline = theme["tagline_ar"] if is_ar else theme["tagline_en"]
    services = theme["services_ar"] if is_ar else theme["services_en"]

    wa_msg = urllib.parse.quote(
        f"مرحباً {rec.get('business_name', '')}، أود الاستفسار أو الحجز."
        if is_ar else f"Hi {rec.get('business_name', '')}, I would like to inquire or book an appointment."
    )
    wa_href = f"https://wa.me/{phone_norm}?text={wa_msg}" if phone_norm else "#contact"
    map_q = urllib.parse.quote_plus(f"{rec.get('business_name', '')} {rec.get('address', '')}")
    map_embed = f"https://maps.google.com/maps?q={map_q}&t=&z=15&ie=UTF8&iwloc=&output=embed"
    maps_link = html.escape(rec.get("maps_link") or f"https://www.google.com/maps/search/?api=1&query={map_q}")
    rating_badge = f'<div class="rating-pill">★ {html.escape(str(rating))} &middot; {reviews} {"تقييم" if is_ar else "Google reviews"}</div>' if rating else ""
    services_html = "".join(
        f'<div class="svc-card"><div class="svc-num">0{i}</div><h3>{html.escape(t)}</h3><p>{html.escape(d)}</p></div>'
        for i, (t, d) in enumerate(services, start=1)
    )
    dir_attr = "rtl" if is_ar else "ltr"
    other_lang, other_lbl = ("en", "English") if is_ar else ("ar", "العربية")
    banner_txt = f"نموذج موقع تفاعلي مبدئي لـ {name} — مصمم ليظهر بأفضل شكل على الموبايل" if is_ar else f"Interactive Website Preview for {name} — Mobile-first & booking-ready"

    track_key = json.dumps(rec.get("place_id") or rec.get("business_name") or slug)
    track_name = json.dumps(rec.get("business_name") or "Local Business")
    track_script = f"""<script>(function(){{try{{var sp=new URLSearchParams(location.search);if(sp.get("preview_admin")==="1")return;var base={{scope:"main",key:{track_key},business_name:{track_name},lang:{json.dumps(lang)}}};function send(act){{var p=JSON.stringify(Object.assign({{}},base,{{action:act}}));if(navigator.sendBeacon){{navigator.sendBeacon("/api/track",new Blob([p],{{type:"application/json"}}));}}else{{fetch("/api/track",{{method:"POST",headers:{{"Content-Type":"application/json"}},body:p,keepalive:true}}).catch(function(){{}});}}}}send("demo_view");document.addEventListener("click",function(e){{var a=e.target&&e.target.closest?e.target.closest("a.btn-primary"):null;if(a)send("demo_cta_click");}});}}catch(e){{}}}})();</script>"""

    return f"""<!DOCTYPE html>
<html lang="{lang}" dir="{dir_attr}">
<head>
<meta charset="UTF-8" /><meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{name} — Official Website Preview</title>
<style>
  :root {{ --accent:{accent}; --accent-soft:{accent_soft}; --ink:#1d1d1f; --ink-2:#515154; --ink-3:#86868b; --bg:#f8fafc; --border:rgba(15,23,42,0.08); --font:-apple-system,BlinkMacSystemFont,"SF Pro Display","Segoe UI",Roboto,sans-serif; }}
  * {{ box-sizing:border-box; margin:0; padding:0; -webkit-font-smoothing:antialiased; }}
  body {{ font-family:var(--font); background:var(--bg); color:var(--ink); line-height:1.55; padding-bottom:86px; }}
  .container {{ max-width:1080px; margin:0 auto; padding:0 22px; }}
  header {{ position:sticky; top:0; z-index:30; background:rgba(255,255,255,0.84); backdrop-filter:blur(20px); border-bottom:1px solid var(--border); }}
  .nav {{ display:flex; align-items:center; justify-content:space-between; height:68px; gap:16px; }}
  .logo {{ font-weight:750; font-size:1.06rem; letter-spacing:-0.02em; color:var(--ink); text-decoration:none; }}
  .nav-links {{ display:flex; align-items:center; gap:16px; }}
  .nav-links a {{ color:var(--ink-2); text-decoration:none; font-size:0.88rem; font-weight:500; }}
  .btn {{ display:inline-flex; align-items:center; justify-content:center; padding:11px 22px; border-radius:999px; font-weight:600; font-size:0.9rem; text-decoration:none; transition:transform 0.2s ease; }}
  .btn:hover {{ transform:translateY(-1px); }}
  .btn-primary {{ background:var(--accent); color:#fff; box-shadow:0 10px 24px rgba(0,0,0,0.12); }}
  .btn-outline {{ background:#fff; color:var(--ink); border:1px solid var(--border); }}
  .hero {{ padding:72px 0 60px; background:radial-gradient(circle at 80% 10%,var(--accent-soft),transparent 55%),#fff; border-bottom:1px solid var(--border); }}
  .hero-grid {{ display:grid; grid-template-columns:1.25fr 0.85fr; gap:34px; align-items:center; }}
  @media (max-width:820px) {{ .hero-grid,.contact-grid {{ grid-template-columns:1fr; }} }}
  .cat-pill {{ display:inline-block; padding:6px 14px; border-radius:999px; background:var(--accent-soft); color:var(--accent); font-size:0.8rem; font-weight:700; margin-bottom:16px; }}
  h1 {{ font-size:clamp(2rem,4.2vw,3rem); font-weight:800; letter-spacing:-0.035em; line-height:1.12; margin-bottom:14px; }}
  .tagline {{ font-size:1.06rem; color:var(--ink-2); max-width:560px; margin-bottom:24px; }}
  .hero-actions {{ display:flex; flex-wrap:wrap; gap:12px; }}
  .rating-pill {{ display:inline-flex; padding:8px 14px; border-radius:999px; background:#fff; border:1px solid var(--border); font-size:0.86rem; font-weight:650; margin-top:20px; }}
  .hero-card {{ background:#fff; border:1px solid var(--border); border-radius:26px; padding:24px; box-shadow:0 20px 46px rgba(15,23,42,0.07); }}
  .hero-card-row {{ padding:11px 0; border-bottom:1px solid var(--border); font-size:0.9rem; }}
  .hero-card-row:last-child {{ border-bottom:none; }}
  .hero-card-lbl {{ font-size:0.73rem; color:var(--ink-3); text-transform:uppercase; font-weight:600; margin-bottom:2px; }}
  section {{ padding:60px 0; }}
  h2 {{ font-size:1.75rem; font-weight:750; letter-spacing:-0.03em; margin-bottom:26px; }}
  .svc-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(250px,1fr)); gap:18px; }}
  .svc-card {{ background:#fff; border:1px solid var(--border); border-radius:22px; padding:24px; }}
  .svc-num {{ width:34px; height:34px; border-radius:10px; background:var(--accent-soft); color:var(--accent); display:grid; place-items:center; font-weight:800; font-size:0.84rem; margin-bottom:12px; }}
  .svc-card h3 {{ font-size:1.05rem; margin-bottom:8px; }}
  .svc-card p {{ font-size:0.91rem; color:var(--ink-2); }}
  .contact-grid {{ display:grid; grid-template-columns:1fr 1.15fr; gap:24px; }}
  .map-frame {{ width:100%; min-height:300px; border:0; border-radius:22px; }}
  .preview-bar {{ position:fixed; bottom:16px; left:50%; transform:translateX(-50%); z-index:50; width:min(760px,calc(100% - 28px)); background:rgba(29,29,31,0.92); backdrop-filter:blur(18px); color:#fff; padding:12px 18px; border-radius:999px; display:flex; align-items:center; justify-content:space-between; gap:12px; font-size:0.84rem; }}
  .preview-bar a {{ color:#60a5fa; text-decoration:none; font-weight:600; white-space:nowrap; }}
</style>
</head>
<body>
<header><div class="container nav"><a class="logo" href="#">{name}</a><div class="nav-links"><a href="/preview/{slug}?lang={other_lang}">{other_lbl}</a><a class="btn btn-primary" style="padding:8px 16px;font-size:0.83rem" href="{wa_href}" target="_blank" rel="noopener">{cta}</a></div></div></header>
<div class="hero"><div class="container hero-grid"><div><span class="cat-pill">{cat}</span><h1>{name}</h1><p class="tagline">{tagline}</p><div class="hero-actions"><a class="btn btn-primary" href="{wa_href}" target="_blank" rel="noopener">{cta}</a><a class="btn btn-outline" href="{maps_link}" target="_blank" rel="noopener">{"افتح في خرائط جوجل" if is_ar else "Open in Google Maps"}</a></div>{rating_badge}</div><div class="hero-card"><div class="hero-card-row"><div class="hero-card-lbl">{"العنوان" if is_ar else "Address"}</div><div>{address}</div></div>{f'<div class="hero-card-row"><div class="hero-card-lbl">{"الهاتف / واتساب" if is_ar else "Phone / WhatsApp"}</div><div><strong>{phone}</strong></div></div>' if phone else ''}{f'<div class="hero-card-row"><div class="hero-card-lbl">{"البريد الإلكتروني" if is_ar else "Email"}</div><div>{email}</div></div>' if email else ''}</div></div></div>
<section><div class="container"><h2>{"خدماتنا المميزة" if is_ar else "What We Offer"}</h2><div class="svc-grid">{services_html}</div></div></section>
<section id="contact" style="padding-top:10px"><div class="container"><h2>{"تواصل معنا أو زرنا" if is_ar else "Visit or Contact Us"}</h2><div class="contact-grid"><div class="hero-card" style="display:flex;flex-direction:column;justify-content:space-between;gap:16px"><div><div class="hero-card-row"><div class="hero-card-lbl">{"العنوان" if is_ar else "Address"}</div><div>{address}</div></div>{f'<div class="hero-card-row"><div class="hero-card-lbl">{"الهاتف / واتساب" if is_ar else "Phone / WhatsApp"}</div><div><strong>{phone}</strong></div></div>' if phone else ''}</div><a class="btn btn-primary" href="{wa_href}" target="_blank" rel="noopener">{cta}</a></div><iframe class="map-frame" loading="lazy" allowfullscreen src="{map_embed}"></iframe></div></div></section>
<div class="preview-bar"><span>{"نموذج مجاني من استوديو جريان (Jiryan) — نطلقهولك لايف مع إعلاناتك" if is_ar else "Custom preview by Jiryan Studio — Launch live with ads & care"}</span><div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap"><a href="https://jiryan.vercel.app/{"ar" if is_ar else "en"}" target="_blank" rel="noopener">{"موقع جريان" if is_ar else "Jiryan Studio"}</a><a href="https://wa.me/201094422065" target="_blank" rel="noopener" style="color:#4ade80">{"واتساب 01094422065" if is_ar else "WhatsApp 01094422065"}</a><a href="/preview/{slug}?lang={other_lang}">{other_lbl}</a></div></div>
{track_script}
</body></html>"""


class handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        lang = (qs.get("lang") or ["en"])[0]
        slug = parsed.path.rstrip("/").rsplit("/", 1)[-1].lower()
        leads = load_leads()

        match = None
        for r in leads:
            if slugify_lead(r) == slug:
                match = r
                break
        if match is None:
            for r in leads:
                if (r.get("place_id") or "").lower() == slug or slug in slugify_lead(r):
                    match = r
                    break

        if match is None:
            body = b"<h1>Preview not found</h1>"
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)
            return

        data = render_html(match, lang=lang).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "public, max-age=300")
        self.end_headers()
        self.wfile.write(data)
