# Competitor Intel

**An AI research agent that does a full competitor analysis for you.** Type in your brand, or a list of
competitors, and it researches each one across social media, ad libraries, review sites and online communities.
It gathers their ads with the real ad images, their offers and prices, and what customers complain about. It then
writes a plain-English strategy you can act on, all in one dashboard.

## What it can do

### Two ways to start
- **Brand mode**: enter your own brand (and website). The agent works out your niche, category, audience and
  market, then finds your real direct, indirect and aspirational competitors, and explains why each one counts.
- **Competitor mode**: type in up to 12 competitor names yourself and it researches exactly those.
- Pick a market or country, a depth (Quick: 3 competitors, Standard: 5, Deep: 8) and the model (Sonnet, Opus or Haiku).

### 1. Ad research, with the ad images
- Searches the **Meta Ad Library** (Facebook and Instagram), **Google Ads Transparency Center** (Search, Display,
  YouTube), the **LinkedIn Ad Library** and the **TikTok** ad library.
- For each ad it records the platform, format (image, video, carousel, text), whether it is active, its start date,
  headline, body copy, call to action, landing page, offer and **hook or angle**.
- **Scrapes the ad creatives**: the actual image URLs from the ad libraries (with a screenshot fallback). On the
  local version it **downloads every image** straight away, because Meta's image links expire.
- An ad summary for each competitor: is it running ads, on which platforms, roughly how many, and its main angles.
- An **Ads gallery** in the dashboard showing the ad images, filterable by competitor or "has image".

### 2. Social media profiles
- Finds each competitor's Instagram, Facebook, LinkedIn, X/Twitter, YouTube and TikTok.
- Records followers, how often they post, their last post date, content themes, engagement and the best-performing
  content types.

### 3. Offers and pricing
- Every plan and product: price, billing period, what's included, free trial, current promotions, guarantees,
  and who it's best for, with the source page.
- A plain-language summary of each competitor's main offer, so you can compare them side by side.

### 4. Complaints and reputation for each competitor
- Reads **Trustpilot, G2, Capterra, app stores, Reddit, Quora and Facebook** for what customers say.
- Groups complaints into themes (bad support, hidden fees, bugs, and so on) with **severity, how often they come
  up, and real short quotes with links**.
- Collects star ratings per review site, what people praise, and **why people switch away**.

### 5. Everyday problems in the niche
- Searches **Reddit, Quora, Facebook groups and forums** for the problems people in your niche deal with every day,
  even when no brand is mentioned.
- Pain points with quotes and sources, the questions people keep asking, the outcomes they want, and the
  **exact words they use**, ready for your ads and landing pages.

### 6. Strategy, written for you
- An executive summary and a market snapshot.
- A **comparison matrix**: each competitor's main offer, positioning, strengths, weaknesses, social strength,
  ad activity, reputation and threat level.
- **Opportunities** (gaps the competitors leave open), **ad angles** to test, **content ideas** tied to real pain
  points, a positioning recommendation, and a **"do this week" quick-win checklist**.

### Dashboard and exports
- A tabbed dashboard: Dashboard (KPIs plus one card per competitor), Offers & pricing, Ads gallery, Complaints,
  Niche problems, What to do, Full details, Sources and a live Progress log.
- **Download a standalone HTML report** (the images are built in, so it works offline and can be emailed) or an
  **Excel workbook** with 11 sheets: Summary, Competitors, Social profiles, Offers, Ads with image links,
  Complaints, Ratings, Niche pain points, Opportunities, Ad angles and Sources.
- No made-up data: every quote, rating and ad links back to where it was found, and each section says what it
  couldn't reach.
- Stop and Resume: a stopped or failed run carries on from where it left off, without redoing finished steps.

### Two engines
| | On your PC | On Vercel |
|---|---|---|
| AI | Headless **Claude Code** (`claude -p`) on your Claude subscription | **Claude API** (needs an API key) |
| Web | WebSearch/WebFetch, **Firecrawl**, **agent-reach** (Reddit, YouTube) | Claude's web search and web fetch |
| Scrapers | Your **Apify** connector (ad libraries, social, reviews) | Apify REST with `APIFY_TOKEN` |
| Storage | `runs/` folder | Private Vercel Blob store, behind a password |

## Tech
Python 3.11, FastAPI, uv, xlsxwriter, a vanilla-JS dashboard, the Anthropic Python SDK, and Vercel Blob.

## Run it on your computer

```powershell
git clone https://github.com/aasthaverma30/competitor-intel
cd competitor-intel
$env:PYTHONIOENCODING="utf-8"; uv run python app.py
```

Then open http://localhost:8790. To use a different port, set `INTEL_PORT`.

## Deploy on Vercel

On Vercel the app uses the **Claude API engine** (Claude Code can't run there): Claude's own web search and web
fetch, plus Apify for ad libraries and social scrapers. Results are saved in a **private Vercel Blob store**, and the
app sits behind a password because every run spends your API credit.

1. On vercel.com: **Add New → Project** and import this GitHub repo. The framework preset is FastAPI (detected
   automatically). If it deploys right away, the first deploy opens a "Setup needed" page until steps 2–3 are done.
2. In the project: **Storage → Create → Blob**, access **Private**, connected to Production and Preview.
   This adds `BLOB_READ_WRITE_TOKEN`.
3. **Settings → Environment Variables**:
   - `APP_PASSWORD`: the password for opening the app (required)
   - `ANTHROPIC_API_KEY`: a Claude API key from https://platform.claude.com (required)
   - `APIFY_TOKEN`: an Apify API token (optional, recommended). It enables the Meta/LinkedIn/TikTok ad-library and social scrapers. Without it, only web search and fetch are used.
4. **Deployments → Redeploy**, open the URL, sign in and start a research.

How a run works on Vercel: a serverless function can't run a 20-minute job, so **the dashboard page drives it**.
It asks the server to run one step at a time (3 in parallel), and each step has to finish within one function call,
which is up to 5 minutes on the Hobby plan. Each step's result is saved as soon as it finishes. **Keep the dashboard
tab open while it runs.** If you close it, the run pauses and carries on when you open the dashboard again.

Models: Sonnet = `claude-sonnet-5-6`, Opus = `claude-opus-5-6`, Haiku = `claude-haiku-5-5`. Requests opt into
Claude's server-side refusal fallback on Sonnet and Opus. Per run, Quick costs roughly $1–4 of API usage,
Standard $3–8 and Deep more. The cost on the dashboard is an estimate at list prices.

To try the API engine locally: `$env:INTEL_ENGINE="api"; $env:ANTHROPIC_API_KEY="..."; uv run python app.py`
(results go to `runs/`). `uv run python tests/cloud_mode_test.py` checks the whole API-engine path with a fake
Claude, so it spends nothing.

## How it works (on your PC, Claude Code engine)

On a computer with Claude Code installed, each research step runs **headless Claude Code** (`claude -p`) on this PC with a JSON schema, so it uses:

- your Claude Code login (no API key needed)
- WebSearch / WebFetch
- your claude.ai **Apify** connector for ad libraries and social scrapers (can be turned off per run; it uses Apify credit)
- your claude.ai **Firecrawl** connector, for JS-heavy pages like the Meta Ad Library
- the local **agent-reach** CLI, for Reddit, YouTube and others

Pipeline: discovery → (for each competitor: *social & offers* + *ads & creatives* + *complaints & reviews*) and *niche pain points* in parallel → strategy.
Each step's full agent transcript is saved in `runs/<id>/steps/<step>/transcript.jsonl`; all results are in `runs/<id>/data.json`.

| Depth | Competitors (brand mode) | Steps |
|---|---|---|
| Quick | 3 | 12 |
| Standard | 5 | 18 |
| Deep | 8 | 27, with more sources each |

In competitor mode, the competitors you list are researched (up to 12), whatever the depth.

## Limits

- Facebook groups and Instagram/LinkedIn feeds that need a login are only reached through public pages, search snippets or Apify actors. Each section's **Coverage** note says what could not be reached.
- The cost shown is Claude's list-price usage. On a Claude subscription it counts against your plan limits instead.
- Apify runs are capped small in the prompts (about 30 items, about $0.50 per run where the actor supports a cap).

Ad images are downloaded into `runs/<id>/media/` as soon as the ads step finishes, because Meta's image links expire after a while. The Vercel version links to the original image URLs instead, so some Meta images may stop loading after a few days.
- On Vercel, each step gets fewer searches (8 searches, 6 page fetches) so that it finishes within the function time limit. The local Claude Code engine digs deeper.
