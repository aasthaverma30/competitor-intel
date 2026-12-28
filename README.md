# Competitor Intel

**An AI research agent that does a full competitor analysis for you.** Type in your brand, or a list of
competitors, and it researches each one across social media, ad libraries, review sites and online communities.
It gathers their ads with the real ad images, their offers and prices, and what customers complain about. It then
writes a plain-English strategy you can act on, all in one dashboard you can share as an HTML file or an Excel
workbook.

What would take a marketer two or three days of tab-hopping (ad libraries, G2, Trustpilot, Reddit threads,
pricing pages, Instagram profiles) takes well under an hour here, and every fact links back to where it was found.

---

## Contents

- [What it can do](#what-it-can-do)
- [What you get for each competitor (every field)](#what-you-get-for-each-competitor-every-field)
- [The dashboard](#the-dashboard)
- [Exports](#exports)
- [How the research works](#how-the-research-works)
- [Run it on your computer](#run-it-on-your-computer)
- [Deploy on Vercel](#deploy-on-vercel)
- [Configuration](#configuration)
- [Costs](#costs)
- [Project structure](#project-structure)
- [HTTP API](#http-api)
- [Limits and honest caveats](#limits-and-honest-caveats)
- [FAQ](#faq)

---

## What it can do

### Two ways to start

| Mode | You enter | The agent does |
|---|---|---|
| **Brand mode** | Your brand name (and optionally your website) | Researches your brand, works out your **niche, category, audience and market**, then finds your most relevant **real competitors**. These are mostly direct, with at most 2 indirect or aspirational ones, and each comes with a one-line reason why it competes with you. It searches "&lt;brand&gt; competitors", "&lt;brand&gt; alternatives", G2/Capterra comparison pages and "best &lt;category&gt; in &lt;market&gt;". |
| **Competitor mode** | Up to 12 competitor names (and optionally your own brand) | Finds each one's official website, confirms what it sells, and works out the niche they share. It researches exactly the names you gave, in your order, and adds no others. |

For every run you also choose:
- **Market or country**, for example India, US or global. It steers searches, ad-library regions and pricing currency.
- **Depth**: Quick (3 competitors in brand mode), Standard (5) or Deep (8, with bigger search budgets and more ads, complaint themes and pain points).
- **Model**: Sonnet (default), Opus (best quality) or Haiku (cheapest).
- **Apify on or off**: Apify scrapers reach JS-heavy ad libraries and social profiles, but cost Apify credit.
- **Notes**: any extra context, such as "we sell to hospitals" or "ignore the consumer product".

Before anything else, discovery also returns 8–15 **search phrases real customers use** in your niche, and the
**communities where they talk** (subreddits, Facebook groups, Quora spaces, forums, Discords). The later steps use
both.

### 1. Ads, with the real ad images

The agent checks every ad source it can reach and records each distinct ad it actually saw:

| Source | What it covers | How it gets in |
|---|---|---|
| **Meta Ad Library** | Facebook + Instagram ads | Firecrawl scrape or an Apify Facebook Ads Library actor (the page is JS-heavy) |
| **Google Ads Transparency Center** | Search, Display and YouTube ads | Web fetch or an Apify actor |
| **LinkedIn Ad Library** | Sponsored content and message ads | Web fetch |
| **TikTok** | TikTok Creative Center / EU ad library | Web fetch where available |
| Search results | Sponsored search ads and promoted posts | Used only when the libraries show nothing |

**Ad creatives (the images)**
- It copies the **direct creative image URL** exactly from the library data. Examples are Meta's
  `snapshot.images[].original_image_url`, Google's `tpc.googlesyndication.com/archive/simgad/...` images, the
  YouTube thumbnail for video ads, and LinkedIn's `media.licdn.com/...` images. It also keeps the **video URL**
  for video ads.
- If an ad has no image in the data, it takes a **Firecrawl screenshot** of that ad's library page, for up to
  4 ads.
- It **never guesses or builds an image URL**: if there is no real one, the field is empty.
- On the PC version, every image is **downloaded straight away** into `runs/<id>/media/`, because Meta's links
  expire. Downloads are checked to be real images and capped at 6 MB each. In the HTML export the images are
  built into the file itself, so they keep working offline.

**Per ad:** platform, format (image, video, carousel, text, search, display), status, start date, headline, primary
text, CTA, landing page, **hook or angle**, offer, the source link, and the image or video.

**Per competitor:** whether it is running ads, on which platforms, roughly how many are active, its **main ad
angles**, and notes on which libraries were checked and what couldn't be reached.

It collects up to 12 ads per competitor (25 on Deep) and prefers ads that have images.

### 2. Social media profiles

- Finds the **official** accounts on Instagram, Facebook, LinkedIn, X/Twitter, YouTube, TikTok, Pinterest and
  Threads, starting from the links in the website header and footer.
- For each: URL, handle, **follower count** as shown (for example "12.4K"), **how often they post**, **date of
  the last post**, **main content themes**, and **engagement** (the typical range of likes and comments).
- It also captures the website's **tagline and positioning**.

### 3. Offers and pricing

- Reads the pricing, plans and product pages, plus any "deal" or "offer" banners.
- For every plan, package or main product: **name, price as shown (with currency), billing** (monthly, yearly,
  one-time, per user), **what's included**, **free trial or free plan**, **promotion** (discount, coupon,
  limited-time deal, bonus, free setup), **guarantee** (money-back, SLA), **who it's best for**, and the source
  link.
- Hidden prices ("contact sales") are marked as hidden, not guessed. Offers seen in their ads are noted too.
- An **offer summary** in plain words, for example: *"Free plan + 21-day trial; paid plans from ₹X/user/month."*

### 4. Complaints and reputation for each competitor

- **Review sites:** Trustpilot, G2, Capterra, Google reviews, App Store / Play Store, Amazon, Yelp, BBB
  (whichever fit the niche), with the **rating and review count on each site**.
- **Discussions:** Reddit (searching the name with words like *review, scam, worth it, alternative, problem,
  support, refund, cancel*), Quora, public Facebook groups and page comments, X replies, YouTube comments and niche
  forums.
- Complaints are **grouped into themes** (for example "slow customer support", "hidden fees", "hard to cancel"),
  4–8 themes (8–12 on Deep). Each theme has:
  - a detail line
  - **severity**: high, medium or low
  - **how often it comes up**: many, several or few
  - **1–4 real quotes**, each under 35 words, copied from a page that was actually read, with the platform, link and date
- Also collects **praise themes** (what they do well), **reasons people switch away**, and an overall
  **sentiment summary**.

### 5. Everyday problems in the niche

Not about one company, but about the whole space: what customers struggle with every day.

- Searches the communities and phrases from discovery: relevant subreddits, posts like *"struggling with",
  "how do you", "frustrated", "anyone else", "worst part of"*, Quora questions, public Facebook groups, forums and
  YouTube comments. **It reads the threads, not just the titles.**
- 7–12 distinct **pain points** (12–18 on Deep). Each has:
  - the problem and who has it
  - how common it is: very common, common or occasional
  - where it shows up
  - 1–3 real quotes with links
  - **the business opportunity it opens for your brand**
- Also returns **the questions people keep asking**, **the outcomes they want**, **the exact words and phrases
  they use** (ready-made language for ad copy and landing pages), and **the communities** with their sizes where
  shown.

### 6. Strategy, written for you

The last step reads all of the research (and nothing else, with no new facts allowed) and writes, in plain English:

- **Executive summary**: 5–8 sentences a founder can act on.
- **Market snapshot**: who leads, how they market, and the weaknesses they share.
- **Comparison matrix**, one row per competitor:
  - what they are, in 15 words
  - their headline offer
  - their positioning
  - strengths and weaknesses
  - social strength (strong / medium / weak)
  - ad activity (heavy / moderate / light / none)
  - reputation (good / mixed / poor)
  - **threat level** (high / medium / low)
- **Opportunities**: 5–8 gaps you can use, each tied to real complaints or pain points, with *why*, *how* and an
  impact rating.
- **Ad angles**: 6–10 hooks to test, each saying which research it is based on.
- **Content ideas**: 6–10 ideas, each tied to a real pain point.
- **Positioning recommendation**: one paragraph.
- **Quick wins**: 5 things to do this week.

### Rules the agent follows

- **No made-up data.** It never invents a profile, follower count, ad, rating, quote or URL. If it couldn't
  find or check something, the field is empty and the section's **coverage note** says what couldn't be reached.
- Quotes are short (under 35 words), copied from pages it actually read, and come with their exact link.
- It prefers primary sources: the platform pages, ad libraries, review sites and the threads themselves.
- Every section lists its **sources**.

---

## What you get for each competitor (every field)

| Section | Fields |
|---|---|
| Identity | name, website, type (direct / indirect / aspirational), why it competes, tagline, positioning |
| Offers | name, price, billing, what's included, free trial, promotion, guarantee, best for, source; plus key offers and an offer summary |
| Social | platform, URL, handle, followers, posting frequency, last post, content themes, engagement notes |
| Ads | platform, format, status, start date, headline, body, CTA, landing URL, hook/angle, offer, source URL, image URL, video URL, saved image |
| Ad summary | running ads (yes/no), platforms, estimated active ads, main angles, notes |
| Ratings | site, rating, review count, URL |
| Complaints | theme, detail, severity, frequency, quotes (text, platform, URL, date) |
| Praise | theme, detail |
| Other | reasons people switch away, sentiment summary, coverage notes, sources |

And for the niche: pain points (problem, detail, who, frequency, platforms, quotes, opportunity), questions people
ask, desired outcomes, the language people use, communities (platform, name, URL, size), niche keywords.

---

## The dashboard

Each research run gets its own dashboard page. It updates live while the run is going.

| Tab | What's on it |
|---|---|
| **Dashboard** | KPIs (competitors, ads found, complaints, pain points), the summary split into short points, a **"Do this week"** checklist, one **card per competitor** (offer, ads, followers, rating, top complaint, what it's known for) and a preview strip of ad images |
| **Offers & pricing** | Every competitor's plans side by side: price, billing, trial, promotion, guarantee |
| **Ads gallery** | All ads as cards with the **real creative images**, filterable by competitor or "has image", with hook, copy, CTA and links to the library and landing page |
| **Complaints** | Complaint themes per competitor with **severity dots**, frequency and real quotes with links, plus ratings |
| **Niche problems** | Pain points with quotes and opportunities, the questions people ask, and the words they use |
| **What to do** | Opportunities, ad angles, content ideas, positioning and quick wins |
| **Full details** | Per-competitor tabs with everything collected |
| **Sources** | Every page the agent used, grouped by step |
| **Progress log** | A live log of every search, fetch and scraper run, with each step's status, tool calls and cost |

There are also **Stop** and **Resume** buttons. A stopped, failed or interrupted run carries on from where it left
off, re-running only the steps that have no result yet.

The home page lists all your past research as **"Your dashboards"**, each showing its status.

---

## Exports

- **Standalone HTML report**: the whole dashboard in one file with **the ad images built in**. It opens offline
  and can be emailed or shared. It prints cleanly too: every tab goes to its own page.
- **Excel workbook** with 11 sheets: Summary, Competitors, Social profiles, Offers, Ads (with image links),
  Complaints, Ratings, Niche pain points, Opportunities, Ad angles and Sources.

---

## How the research works

```
                  ┌─────────────────────────────┐
  your input ───► │ 1. Discovery                │  niche, audience, competitors,
                  │    (brand or competitor     │  customer search phrases, communities
                  │     mode)                   │
                  └──────────────┬──────────────┘
                                 │
        ┌────────────────────────┼─────────────────────────────┐   up to 3 at a time
        ▼                        ▼                             ▼
 for EACH competitor:                                   ┌────────────────────┐
 ┌──────────────────┐ ┌──────────────────┐ ┌─────────┐  │ Niche pain points  │
 │ Social & offers  │ │ Ads & creatives  │ │ Reviews │  │ (Reddit, Quora,    │
 │ (profiles,       │ │ (4 ad libraries, │ │ & com-  │  │  FB groups, forums)│
 │  pricing)        │ │  images saved)   │ │ plaints │  └────────────────────┘
 └──────────────────┘ └──────────────────┘ └─────────┘
        └────────────────────────┬─────────────────────────────┘
                                 ▼
                  ┌─────────────────────────────┐
                  │ Strategy (no tools: written │  comparison, opportunities,
                  │ only from the research)     │  ad angles, quick wins
                  └─────────────────────────────┘
```

- Each box is one **AI research step**: a prompt, a set of allowed tools, a search budget, and a **JSON schema**
  the answer must match. Structured answers are what make the dashboard and Excel export reliable.
- Steps run **in parallel** (3 by default, up to 5) and each step's result is saved the moment it finishes, so a
  crash or a stop never loses finished work.
- Number of steps: 2 + 3 per competitor + 1. Quick (3 competitors) is 12 steps, Standard (5) is 18, Deep (8) is 27.

### Two engines

| | On your PC (default when Claude Code is installed) | On Vercel (or `INTEL_ENGINE=api`) |
|---|---|---|
| AI | Headless **Claude Code** (`claude -p`) on your Claude subscription, no API key | **Claude API** (Sonnet 5.6 / Opus 5.6 / Haiku 5.5) with an API key |
| Web | WebSearch, WebFetch, **Firecrawl** (for JS-heavy pages such as the Meta Ad Library) and the **agent-reach** CLI (Reddit, YouTube and more) | Claude's server-side **web search** and **web fetch** |
| Scrapers | Your claude.ai **Apify** connector | **Apify REST API** (`APIFY_TOKEN`): the agent searches the Apify Store and runs actors |
| How it runs | A background thread runs the whole pipeline | **The dashboard page drives it**: one step per request, 3 in parallel, each within the function time limit |
| Ad images | Downloaded to `runs/<id>/media/` | Shown from the original image links |
| Storage | `runs/<id>/data.json` plus a transcript of every step | A **private Vercel Blob store**, one file per step |
| Access | localhost | Behind a **password** (`APP_PASSWORD`) |
| Search budget per step | 12–50 tool calls, depending on step and depth | 8 web searches + 6 page fetches (+ Apify) |

The Apify safety limits are the same in both engines: about 30 items per run and `maxTotalChargeUsd` ≤ $0.50 per
actor run where the actor supports it. If Apify fails (no credit, an actor error), the agent notes it and falls
back to web tools.

---

## Run it on your computer

```powershell
git clone https://github.com/aasthaverma30/competitor-intel
cd competitor-intel
$env:PYTHONIOENCODING="utf-8"; uv run python app.py
```

Then open http://localhost:8790. To use a different port, set `INTEL_PORT`.

**One click on Windows:** double-click **`start-competitor-intel.bat`**. It starts the app if it isn't running yet
and opens http://localhost:8790 in your browser. Keep its black window open while you use the app, and close it to
stop the app. Tip: right-click the file → *Send to → Desktop (create shortcut)* so it's always one click away.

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

---

## Configuration

| Variable | Where | What it does |
|---|---|---|
| `INTEL_PORT` | Local | Port for the local server (default `8790`) |
| `INTEL_ENGINE` | Local / Vercel | `claude-code` or `api`. Default: `api` on Vercel or when the `claude` CLI isn't installed, otherwise `claude-code` |
| `ANTHROPIC_API_KEY` | API engine | Claude API key (required for the API engine) |
| `APIFY_TOKEN` | API engine | Apify token for ad-library and social scrapers (optional) |
| `BLOB_READ_WRITE_TOKEN` | Vercel | Added automatically when you connect a Blob store; without it, runs are saved in `runs/` |
| `APP_PASSWORD` | Vercel (optional locally) | Password for opening the app; required on Vercel |
| `PYTHONIOENCODING=utf-8` | Windows | Avoids console encoding errors |

---

## Costs

- **PC engine:** runs on your Claude subscription, so there's no API bill. The cost on the dashboard is what the
  same usage *would* cost at API list prices. The first full Quick run (3 competitors, 12 steps) showed about $11
  this way.
- **API engine:** you pay for Claude API usage (tokens + $10 per 1,000 web searches). Very roughly, Quick
  costs $1–4 per run and Standard $3–8, with Deep costing more. Opus costs about twice as much as Sonnet, and
  Haiku is much cheaper.
- **Apify:** pay-per-use from your Apify credit. Each actor run is capped at about $0.50, and Apify's free plan
  includes monthly credit.
- **Vercel:** the Hobby plan and Blob storage's free tier are enough for personal use.

---

## Project structure

```
app.py                 FastAPI app: pages, run API, exports, password gate, engine switch
intel/
  prompts.py           The research prompts and JSON schemas for each step (the "brain")
  pipeline.py          PC engine: runs the whole pipeline in a thread, parallel steps, resume
  agent.py             Runs one step through headless Claude Code (`claude -p`, stream-json)
  api_agent.py         Runs one step through the Claude API (web search/fetch + Apify tools)
  cloud.py             API engine: one step per request, each step saved separately
  store.py             Storage: local folder or a private Vercel Blob store
  media.py             Downloads ad images; embeds them in the HTML export
  excel.py             Builds the 11-sheet Excel workbook
static/
  index.html           Home page: the form, the mode switch, your dashboards
  report.html          The dashboard (also the standalone HTML export)
tests/
  cloud_mode_test.py   End-to-end test of the API engine with a fake Claude (spends nothing)
  fake_server.py       Runs the app with a fake, slow Claude on port 8791 to watch the dashboard
```

---

## HTTP API

| Method | Path | What it does |
|---|---|---|
| `GET` | `/` | Home page |
| `GET` | `/r/{id}` | Dashboard for one research run |
| `GET` | `/api/health` | Which engine is active and whether it's ready |
| `POST` | `/api/runs` | Start a run. Body: `mode` (`brand` / `competitors`), `brand`, `website`, `competitors[]`, `market`, `notes`, `depth`, `model`, `use_apify`, `parallel` |
| `GET` | `/api/runs` | List runs |
| `GET` | `/api/runs/{id}` | All data for a run (status, steps, log, results) |
| `POST` | `/api/runs/{id}/next` | API engine: run the next pending step |
| `POST` | `/api/runs/{id}/stop` | Stop a run (results are kept) |
| `POST` | `/api/runs/{id}/resume` | Resume: re-run the missing and failed steps |
| `GET` | `/api/runs/{id}/export.xlsx` | Excel workbook |
| `GET` | `/api/runs/{id}/export.html` | Standalone HTML report with the images built in |

---

## Limits and honest caveats

- **Logged-in content:** private Facebook groups and Instagram/LinkedIn feeds that need a login are only reached
  through public pages, search snippets or Apify actors. Each section's **coverage note** says what couldn't be
  reached.
- **Ad libraries change and block bots.** The Meta Ad Library in particular needs Firecrawl or Apify. Without
  Apify, expect fewer ads and fewer images.
- **Follower counts and ratings are snapshots**, taken as shown on the day of the run.
- **Meta image links expire.** The PC version downloads the images. The Vercel version links to them, so some
  may stop loading after a few days.
- **Vercel runs are lighter** (fewer searches per step) so that each step fits the function time limit. **Keep
  the dashboard tab open** while a Vercel run is going: if you close it, the run pauses and carries on when you
  reopen it.
- AI research can be wrong. Everything links to its source, so check what matters before acting on it.

---

## FAQ

**Can it run for free?** On your PC, yes: it uses your Claude subscription through Claude Code. On Vercel it needs
a Claude API key, which is pay-as-you-go.

**How long does a run take?** Roughly 20–60 minutes for Quick. It depends on how much the competitors advertise, how busy their communities are, and the engine; steps run 3 at a time.
competitors advertise and how busy their communities are.

**Can I research competitors in a specific country?** Yes. Set **Market**. It steers searches, ad-library
regions and pricing.

**What if a step fails?** The rest carry on. Click **Resume** to re-run only the failed and missing steps.

**Where is my data?** On your PC it's in `runs/` (git-ignored). On Vercel it's in your own private Blob store. Nothing
is sent anywhere except to the AI, search and scraping services the run uses.
