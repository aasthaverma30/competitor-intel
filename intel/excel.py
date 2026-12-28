"""Excel export of a finished (or partial) run."""
from __future__ import annotations

import io

import xlsxwriter


def _j(v) -> str:
    if v is None:
        return ""
    if isinstance(v, list):
        return "; ".join(_j(x) for x in v)
    if isinstance(v, dict):
        return ", ".join(f"{k}: {_j(x)}" for k, x in v.items())
    return str(v)


def build_xlsx(data: dict) -> bytes:
    buf = io.BytesIO()
    wb = xlsxwriter.Workbook(buf, {"in_memory": True, "strings_to_urls": False})
    head = wb.add_format({"bold": True, "bg_color": "#1F2A44", "font_color": "white", "border": 1, "text_wrap": True, "valign": "top"})
    wrap = wb.add_format({"text_wrap": True, "valign": "top"})
    link = wb.add_format({"font_color": "#2563EB", "underline": 1, "valign": "top"})

    def sheet(name, cols, rows, widths=None):
        ws = wb.add_worksheet(name[:31])
        for i, c in enumerate(cols):
            ws.write(0, i, c, head)
            ws.set_column(i, i, (widths or {}).get(c, 22))
        for r, row in enumerate(rows, 1):
            for i, v in enumerate(row):
                s = _j(v)
                if s.startswith("http") and len(s) < 250:
                    ws.write_url(r, i, s, link, string=s)
                else:
                    ws.write(r, i, s, wrap)
        ws.freeze_panes(1, 0)
        if rows:
            ws.autofilter(0, 0, len(rows), len(cols) - 1)
        return ws

    brand = data.get("brand") or {}
    strat = data.get("strategy") or {}
    comps = data.get("competitors") or []

    ws = wb.add_worksheet("Summary")
    ws.set_column(0, 0, 26)
    ws.set_column(1, 1, 110)
    rows = [("Brand", brand.get("name")), ("Website", brand.get("website")), ("Niche", brand.get("niche")),
            ("Category", brand.get("category")), ("Audience", brand.get("audience")), ("Market", brand.get("market")),
            ("Executive summary", strat.get("executive_summary")), ("Market snapshot", strat.get("market_snapshot")),
            ("Positioning recommendation", strat.get("positioning_recommendation")),
            ("Quick wins", "\n".join(f"• {q}" for q in strat.get("quick_wins") or []))]
    for r, (k, v) in enumerate(rows):
        ws.write(r, 0, k, head)
        ws.write(r, 1, _j(v), wrap)

    sheet("Competitors", ["Name", "Website", "Type", "Why", "Positioning", "Tagline", "Pricing", "Key offers", "Threat", "Strengths", "Weaknesses"],
          [[c.get("name"), c.get("website"), c.get("type"), c.get("why"),
            (c.get("presence") or {}).get("positioning"), (c.get("presence") or {}).get("tagline"),
            (c.get("presence") or {}).get("pricing"), (c.get("presence") or {}).get("key_offers"),
            *next(([m.get("threat"), m.get("strengths"), m.get("weaknesses")] for m in strat.get("comparison") or []
                   if m.get("name", "").lower() == c.get("name", "").lower()), ["", "", ""])]
           for c in comps], {"Why": 40, "Positioning": 50, "Strengths": 45, "Weaknesses": 45})

    sheet("Social profiles", ["Competitor", "Platform", "URL", "Handle", "Followers", "Posting frequency", "Last post", "Content themes", "Engagement"],
          [[c["name"], s.get("platform"), s.get("url"), s.get("handle"), s.get("followers"), s.get("posting_frequency"),
            s.get("last_post"), s.get("content_themes"), s.get("engagement_notes")]
           for c in comps for s in ((c.get("presence") or {}).get("social_profiles") or [])],
          {"URL": 40, "Content themes": 45, "Engagement": 40})

    sheet("Offers", ["Competitor", "Summary", "Offer / plan", "Price", "Billing", "What's included", "Free trial", "Promotion", "Guarantee", "Best for", "Source"],
          [[c["name"], (c.get("presence") or {}).get("offer_summary"), o.get("name"), o.get("price"), o.get("billing"),
            o.get("whats_included"), o.get("free_trial"), o.get("promotion"), o.get("guarantee"), o.get("best_for"), o.get("source_url")]
           for c in comps for o in ((c.get("presence") or {}).get("offers") or [])],
          {"Summary": 50, "What's included": 50})

    sheet("Ads", ["Competitor", "Platform", "Format", "Status", "Started", "Headline", "Body", "CTA", "Hook / angle", "Offer", "Landing URL", "Source", "Image URL"],
          [[c["name"], a.get("platform"), a.get("format"), a.get("status"), a.get("started"), a.get("headline"), a.get("body"),
            a.get("cta"), a.get("hook_angle"), a.get("offer"), a.get("landing_url"), a.get("source_url"), a.get("image_url")]
           for c in comps for a in ((c.get("adlib") or c.get("presence") or {}).get("ads") or [])],
          {"Body": 60, "Hook / angle": 40, "Headline": 35})

    sheet("Complaints", ["Competitor", "Theme", "Severity", "Frequency", "Detail", "Quote", "Platform", "URL", "Date"],
          [[c["name"], t.get("theme"), t.get("severity"), t.get("frequency"), t.get("detail"),
            q.get("text"), q.get("platform"), q.get("url"), q.get("date")]
           for c in comps for t in ((c.get("reputation") or {}).get("complaints") or [])
           for q in (t.get("quotes") or [{}])],
          {"Detail": 50, "Quote": 60, "URL": 40})

    sheet("Ratings", ["Competitor", "Site", "Rating", "Reviews", "URL"],
          [[c["name"], r.get("site"), r.get("rating"), r.get("review_count"), r.get("url")]
           for c in comps for r in ((c.get("reputation") or {}).get("ratings") or [])])

    niche = data.get("niche") or {}
    sheet("Niche pain points", ["Problem", "Detail", "Who", "Frequency", "Platforms", "Quotes", "Opportunity"],
          [[p.get("problem"), p.get("detail"), p.get("who"), p.get("frequency"), p.get("platforms"),
            "\n".join(f"\"{q.get('text')}\" — {q.get('platform')} {q.get('url')}" for q in p.get("quotes") or []),
            p.get("opportunity")] for p in niche.get("pain_points") or []],
          {"Detail": 50, "Quotes": 70, "Opportunity": 50})

    sheet("Opportunities", ["Title", "Impact", "Why", "How"],
          [[o.get("title"), o.get("impact"), o.get("why"), o.get("how")] for o in strat.get("opportunities") or []],
          {"Why": 60, "How": 60, "Title": 35})
    sheet("Ad angles", ["Angle", "Hook", "Based on"],
          [[a.get("angle"), a.get("hook"), a.get("based_on")] for a in strat.get("ad_angles") or []],
          {"Hook": 60, "Based on": 50})

    srcs = []
    for c in comps:
        for part in ("presence", "adlib", "reputation"):
            for s in ((c.get(part) or {}).get("sources") or []):
                srcs.append([c["name"], part, s.get("title"), s.get("url")])
    for s in niche.get("sources") or []:
        srcs.append(["Niche", "pain points", s.get("title"), s.get("url")])
    sheet("Sources", ["About", "Section", "Title", "URL"], srcs, {"Title": 50, "URL": 70})

    wb.close()
    return buf.getvalue()
