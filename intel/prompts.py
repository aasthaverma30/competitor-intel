"""Prompts and JSON Schemas for each research step."""
from __future__ import annotations

import json
from datetime import date

S = {"type": "string"}
N = {"type": ["number", "null"]}
SN = {"type": ["string", "null"]}


def arr(items: dict) -> dict:
    return {"type": "array", "items": items}


def obj(props: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": props, "required": required or list(props)}


SOURCE = obj({"title": S, "url": S})

# ---------------------------------------------------------------- schemas
DISCOVER_SCHEMA = obj({
    "brand": obj({
        "name": S, "website": SN, "niche": S, "category": S,
        "description": S, "audience": S, "market": S,
    }),
    "competitors": arr(obj({
        "name": S, "website": SN, "type": {"type": "string", "enum": ["direct", "indirect", "aspirational"]},
        "why": S,
    })),
    "niche_keywords": arr(S),
    "communities": arr(obj({"platform": S, "name": S, "url": SN})),
})

PRESENCE_SCHEMA = obj({
    "name": S,
    "website": SN,
    "tagline": SN,
    "positioning": S,
    "pricing": SN,
    "key_offers": arr(S),
    "offer_summary": S,
    "offers": arr(obj({
        "name": S, "price": SN, "billing": SN, "whats_included": S,
        "free_trial": SN, "promotion": SN, "guarantee": SN, "best_for": SN, "source_url": SN,
    })),
    "social_profiles": arr(obj({
        "platform": S, "url": S, "handle": SN, "followers": SN,
        "posting_frequency": SN, "last_post": SN, "content_themes": arr(S),
        "engagement_notes": SN,
    })),
    "coverage_notes": S,
    "sources": arr(SOURCE),
})

ADS_SCHEMA = obj({
    "ads": arr(obj({
        "platform": S, "format": S, "status": SN, "started": SN,
        "headline": SN, "body": SN, "cta": SN, "landing_url": SN,
        "hook_angle": S, "offer": SN, "source_url": SN,
        "image_url": SN, "video_url": SN,
    })),
    "ad_summary": obj({
        "running_ads": {"type": "boolean"},
        "platforms": arr(S),
        "estimated_active_ads": SN,
        "main_angles": arr(S),
        "notes": S,
    }),
    "coverage_notes": S,
    "sources": arr(SOURCE),
})

REPUTATION_SCHEMA = obj({
    "name": S,
    "ratings": arr(obj({"site": S, "rating": SN, "review_count": SN, "url": SN})),
    "complaints": arr(obj({
        "theme": S, "detail": S,
        "severity": {"type": "string", "enum": ["high", "medium", "low"]},
        "frequency": {"type": "string", "enum": ["many", "several", "few"]},
        "quotes": arr(obj({"text": S, "platform": S, "url": S, "date": SN})),
    })),
    "praise": arr(obj({"theme": S, "detail": S})),
    "switching_reasons": arr(S),
    "sentiment_summary": S,
    "coverage_notes": S,
    "sources": arr(SOURCE),
})

NICHE_SCHEMA = obj({
    "pain_points": arr(obj({
        "problem": S, "detail": S, "who": S,
        "frequency": {"type": "string", "enum": ["very common", "common", "occasional"]},
        "platforms": arr(S),
        "quotes": arr(obj({"text": S, "platform": S, "url": S})),
        "opportunity": S,
    })),
    "questions_people_ask": arr(S),
    "desired_outcomes": arr(S),
    "language_people_use": arr(S),
    "communities": arr(obj({"platform": S, "name": S, "url": SN, "size": SN})),
    "coverage_notes": S,
    "sources": arr(SOURCE),
})

SYNTH_SCHEMA = obj({
    "executive_summary": S,
    "market_snapshot": S,
    "comparison": arr(obj({
        "name": S, "one_liner": S, "main_offer": S, "positioning": S, "strengths": arr(S), "weaknesses": arr(S),
        "social_strength": {"type": "string", "enum": ["strong", "medium", "weak", "unknown"]},
        "ad_activity": {"type": "string", "enum": ["heavy", "moderate", "light", "none", "unknown"]},
        "reputation": {"type": "string", "enum": ["good", "mixed", "poor", "unknown"]},
        "threat": {"type": "string", "enum": ["high", "medium", "low"]},
    })),
    "opportunities": arr(obj({"title": S, "why": S, "how": S,
                              "impact": {"type": "string", "enum": ["high", "medium", "low"]}})),
    "ad_angles": arr(obj({"angle": S, "hook": S, "based_on": S})),
    "content_ideas": arr(obj({"title": S, "format": S, "pain_point": S})),
    "positioning_recommendation": S,
    "quick_wins": arr(S),
})

# ---------------------------------------------------------------- shared rules
RULES = f"""
Today is {date.today().isoformat()}.
Research rules:
- Use real, current sources only. Never invent a profile, follower count, ad, rating, quote or URL.
  If you could not find or verify something, leave it out or use null and say so in coverage_notes.
- Every quote must be copied from a page you actually read, kept short (under 35 words), with its exact URL.
- Prefer primary sources: the platform pages themselves, ad libraries, review sites, Reddit threads.
- Tools you may use: WebSearch, WebFetch, Firecrawl (scrape/search, good for JS-heavy pages),
  the local `agent-reach` CLI via Bash (e.g. `agent-reach reddit search "query" --limit 10`,
  `agent-reach reddit read <url>`, `agent-reach youtube search ...`, `agent-reach channels` for help),
  and Apify actors when allowed below.
- Be efficient: plan your searches, avoid fetching the same page twice, stop when you have enough.
- Finish by returning the structured output. Do not write files.
"""

APIFY_ON = """
Apify is ALLOWED for this step (it costs the user money, so keep runs small):
- Find actors with the Apify search-actors tool; prefer popular, well-rated ones. Read the input schema before calling.
- Always cap runs: small maxItems/resultsLimit (≤ 30 items) and set maxTotalChargeUsd ≤ 0.50 where supported.
- If an Apify call fails (no credit, actor error), note it in coverage_notes and fall back to web tools.
"""
APIFY_OFF = "\nApify is NOT allowed for this step. Use web search, fetch, Firecrawl and agent-reach only.\n"


def _ctx(brand: dict, market: str) -> str:
    return (f"Brand being served: {brand.get('name') or 'n/a'} ({brand.get('website') or 'no website given'}).\n"
            f"Niche: {brand.get('niche', '')}. Category: {brand.get('category', '')}.\n"
            f"Target market / country: {market or brand.get('market') or 'global'}.\n")


def discover_prompt(mode: str, brand: str, website: str, competitors: list[str], market: str,
                    n_competitors: int, notes: str) -> str:
    if mode == "brand":
        task = f"""
The user gave their OWN brand: "{brand}" (website: {website or 'not given'}).
1. Research this brand: what it sells, its niche/category, audience and market.
2. Find its {n_competitors} most relevant real competitors in that niche and market
   (mostly direct competitors; at most 2 indirect/aspirational). Use searches like
   "{brand} competitors", "{brand} alternatives", "best <category> in <market>", G2/Capterra/
   comparison pages, and the brand's own comparison pages.
3. For each competitor give the official website and one line on why it competes.
"""
    else:
        task = f"""
The user gave these COMPETITORS: {json.dumps(competitors)}.
Their own brand: "{brand or 'not given'}" (website: {website or 'not given'}).
1. Identify each competitor's official website and confirm what it sells.
2. Work out the shared niche/category, audience and market from them.
3. Return exactly these competitors (keep the user's spelling of names, fix only obvious typos),
   in the same order. Do not add others.
4. In "brand": describe the user's brand if given; if not, set name to "Your brand" and describe
   the niche the competitors share.
"""
    return f"""You are a senior competitive-intelligence analyst.
{task}
Also return:
- niche_keywords: 8-15 search phrases real customers in this niche use (for finding discussions).
- communities: real places this niche's customers talk (subreddits, Facebook groups, Quora spaces,
  forums, Discords) with URLs where you found them.
Extra context from the user: {notes or 'none'}.
Target market: {market or 'global'}.
{RULES}
Keep this step quick: about 6-12 searches/fetches.
"""


def presence_prompt(comp: dict, brand: dict, market: str, use_apify: bool, depth: str) -> str:
    return f"""You are researching the competitor "{comp['name']}" (website: {comp.get('website') or 'find it'}).
{_ctx(brand, market)}
You are doing PART A and A2 only (ads are researched separately).
PART A — Social profiles and positioning
- Find the competitor's OFFICIAL accounts: Instagram, Facebook, LinkedIn, X/Twitter, YouTube, TikTok,
  Pinterest, Threads (whichever exist). Start from links on their website header/footer.
- For each: URL, handle, follower count (as shown, e.g. "12.4K"), how often they post, date of last post,
  main content themes, and engagement notes (likes/comments typical range) where you can see them.
- Also capture tagline and positioning from the website.

PART A2 — Offers (what they sell and how they sell it)
- Read the pricing page, plans page, product pages and any "deals"/"offer" banners.
- For each plan / package / main product: name, price as shown (with currency), billing (monthly,
  yearly, one-time, per user…), what is included (one plain sentence), free trial or free plan,
  any promotion (discount, coupon, limited-time deal, bonus, free setup), any guarantee
  (money-back, SLA), who it is best for, and the source URL.
- If prices are hidden ("contact sales"), say so in price. Also note offers seen in their ads.
- offer_summary: 1-2 plain sentences a non-marketer understands: what they sell, the price range,
  and their main hook offer (e.g. "Free plan + 21-day trial; paid plans from ₹X/user/month").

{APIFY_ON if use_apify else APIFY_OFF}
{RULES}
Budget: about {'20-30' if depth == 'deep' else '12-18'} tool calls. Do not research ads in this step.
Prefer the follower counts shown on the profile pages or in search results; use Apify profile scrapers
only for platforms where you cannot see the count otherwise.
"""


def ads_prompt(comp: dict, brand: dict, market: str, use_apify: bool, depth: str) -> str:
    return f"""You are researching the ADS of the competitor "{comp['name']}" (website: {comp.get('website') or 'find it'}).
{_ctx(brand, market)}
Check every ad source you can reach and record each distinct ad you actually saw:
- Meta Ad Library (Facebook + Instagram): https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country=ALL&q=<name>
  (JS-heavy: use Firecrawl scrape or an Apify Facebook Ads Library actor).
- Google Ads Transparency Center: https://adstransparency.google.com/?region=anywhere&domain=<domain>
  (search, display, YouTube ads; Apify actors exist for it).
- LinkedIn Ad Library: https://www.linkedin.com/ad-library/search?accountOwner=<name>
- TikTok ads: TikTok Creative Center / TikTok ad library (EU) where available.
- Also search for their sponsored/search ads and promoted posts if libraries show nothing.
For each ad: platform, format (image/video/carousel/text/search/display), status and start date,
headline, primary text (short), CTA, landing URL, the hook/angle used, the offer, and the source URL.
AD CREATIVE IMAGES — important, the user wants to SEE the ads:
- image_url: a direct link to the creative image, copied exactly from the data you received. Examples:
  Meta Ad Library actor output (snapshot.images[].original_image_url / resized_image_url, or
  snapshot.videos[].video_preview_image_url, or cards[].original_image_url); Google Ads Transparency
  (tpc.googlesyndication.com/archive/simgad/... image URLs, or the YouTube thumbnail
  https://i.ytimg.com/vi/<id>/hqdefault.jpg for video ads); LinkedIn Ad Library (media.licdn.com/... images).
- video_url: a direct video link if the ad is a video and one is given.
- If an ad has no image URL in the data, you may take a Firecrawl screenshot of that single ad's
  library page (formats ["screenshot"]) for up to 4 such ads and use the returned screenshot URL.
- Never guess or construct an image URL; null if you do not have a real one.
Prefer ads that have images.
Collect up to {'25' if depth == 'deep' else '12'} ads. Then summarise: are they running ads, on which
platforms, rough number active, and the main angles.
{APIFY_ON if use_apify else APIFY_OFF}
{RULES}
Budget: about {'20-30' if depth == 'deep' else '12-20'} tool calls. Only ads in this step: no social profiles, no pricing.
Fill coverage_notes with which ad libraries you checked and what you could not reach.
"""


def reputation_prompt(comp: dict, brand: dict, market: str, use_apify: bool, depth: str) -> str:
    return f"""You are researching what customers say about the competitor "{comp['name']}" (website: {comp.get('website') or 'unknown'}).
{_ctx(brand, market)}
Find complaints, criticism and praise from real customers:
- Review sites: Trustpilot, G2, Capterra, Google reviews, App Store / Play Store, Amazon, Yelp,
  BBB, Glassdoor (only if it reveals customer-facing problems), whichever fit this niche.
  Record rating + review count per site.
- Discussions: Reddit (search "{comp['name']}" with words like review, scam, worth it, alternative,
  problem, support, refund, cancel), Quora, public Facebook groups/pages comments, X/Twitter replies,
  YouTube comments, niche forums.
Group complaints into themes (e.g. "slow customer support", "hidden fees", "product quality",
"delivery delays", "hard to cancel"). For each theme: detail, severity, how often it appears, and
1-4 short verbatim quotes with platform, URL and date.
Also list praise themes (what they do well), reasons people switch away from them, and an overall
sentiment summary.
{APIFY_ON if use_apify else APIFY_OFF}
{RULES}
Budget: about {'30-45' if depth == 'deep' else '15-25'} tool calls. Aim for {'8-12' if depth == 'deep' else '4-8'} complaint themes if they exist.
"""


def niche_prompt(brand: dict, competitors: list[dict], keywords: list[str], communities: list[dict],
                 market: str, use_apify: bool, depth: str) -> str:
    return f"""You are researching the day-to-day problems people face in this niche — not about one company,
about the whole space.
{_ctx(brand, market)}
Competitors in the space: {', '.join(c['name'] for c in competitors)}.
Search phrases customers use: {json.dumps(keywords)}.
Known communities: {json.dumps(communities)}.

Search Reddit (relevant subreddits, plus posts like "struggling with", "how do you", "frustrated",
"anyone else", "recommend", "worst part of"), Quora questions, public Facebook groups, niche forums
and YouTube comments. Read the threads, not just titles.
Return {'12-18' if depth == 'deep' else '7-12'} distinct pain points: what the problem is, who has it,
how common it seems, where it shows up, 1-3 short verbatim quotes with URLs, and the business
opportunity it opens for "{brand.get('name')}".
Also return the questions people keep asking, the outcomes they want, and the exact words/phrases
they use (useful for ad copy), plus the communities you found with sizes if shown.
{APIFY_ON if use_apify else APIFY_OFF}
{RULES}
Budget: about {'35-50' if depth == 'deep' else '20-30'} tool calls.
"""


def synth_prompt(data: dict) -> str:
    slim = {
        "brand": data.get("brand"),
        "competitors": data.get("competitors"),
        "niche": data.get("niche"),
    }
    return f"""You are a senior marketing strategist. Below is research gathered about a brand's competitors
and its niche (JSON). Using ONLY this research, write the strategy layer for "{(data.get('brand') or {}).get('name')}".
Do not use tools. Do not invent facts beyond the research; where data is missing say "unknown".

- executive_summary: 5-8 sentences a founder can act on.
- market_snapshot: how the space looks (who leads, how they market, common weaknesses).
- comparison: one row per competitor. one_liner = what they are in plain words (max 15 words);
  main_offer = their headline offer/price in plain words (max 20 words).
Write everything in plain, simple English a busy founder can skim: short sentences, no jargon.
- opportunities: 5-8 concrete gaps the brand can exploit (each tied to complaints or pain points found).
- ad_angles: 6-10 ad angles/hooks, each saying what research it is based on.
- content_ideas: 6-10 ideas tied to real pain points.
- positioning_recommendation: one paragraph.
- quick_wins: 5 things to do this week.

RESEARCH JSON:
{json.dumps(slim, ensure_ascii=False)[:180000]}
"""
