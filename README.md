# Competitor Intel

An AI research agent for competitor analysis. Give it **your brand** (it finds the niche and the
competitors) or **a list of competitors**, and it researches:

1. **Social profiles**: Instagram, Facebook, LinkedIn, X, YouTube, TikTok, with followers, posting cadence, last post, content themes and engagement
2. **Ads of every type**: Meta Ad Library (FB/IG), Google Ads Transparency (search/display/YouTube), LinkedIn Ad Library, TikTok, with hooks, offers, CTAs and landing pages
3. **Complaints per competitor**: Trustpilot, G2, Capterra, app stores, Reddit, Quora, Facebook, grouped into themes with severity, quotes and links, plus ratings, praise and reasons people switch
4. **Day-to-day problems in the niche**: Reddit, Quora, Facebook groups and forums. Pain points with quotes, the questions people ask, and the words they use
5. **Offers**: each competitor's plans, prices, free trials, promotions and guarantees
6. **Strategy**: comparison matrix, opportunities, ad angles, content ideas, positioning and quick wins

Output: a **dashboard** per research (open http://localhost:8790 and click it under "Your dashboards"), with tabs:
Dashboard (one card per competitor), Offers & pricing, Ads gallery (with the real ad images), Complaints, Niche problems,
What to do, Full details, Sources. You can also download it as a standalone HTML file (images included) or an Excel workbook.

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
