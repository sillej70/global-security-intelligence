# Global Security Intelligence (GSI)

A bilingual (EN/CZ) static OSINT dashboard for public reporting on physical security, cyber threats, the war in Ukraine and unmanned systems, with an emphasis on Europe.

## Features in v0.1

- Responsive dark dashboard with EN/CZ switch.
- RSS/Atom collection from official CERT/security agencies and Google News RSS topic searches.
- Four scheduled collections daily using GitHub Actions (`Europe/Prague`).
- Optional AI enrichment through the OpenAI Responses API. Without an API key, the collector still gathers, deduplicates and classifies reports.
- Category, region, confidence and free-text filters.
- Leaflet map with approximate country-level markers. Locations are deliberately not represented as precise incident coordinates.
- Original source link, publisher, publication time and confidence label on every item.

## Deploy to GitHub Pages

1. Create a **new public or private GitHub repository** (for example `global-security-intelligence`). GitHub Pages availability and visibility depend on your GitHub plan/repository settings.
2. Upload the contents of this folder to the repository root and push to the `main` branch.
3. In **Settings → Pages → Build and deployment**, select **GitHub Actions** as the source.
4. Open **Actions → Collect OSINT data → Run workflow** once to perform the initial collection. The scheduled job then runs at 06:17, 12:17, 18:17 and 23:17 Prague time.
5. The `Deploy GSI to GitHub Pages` workflow publishes the site. If it does not run on the first push, run it manually from Actions.

GitHub Actions schedules are best-effort and can be delayed by platform load. They are not a guaranteed real-time alerting system.

## Optional AI analysis

1. Create an OpenAI API key in your OpenAI API account.
2. In repository **Settings → Secrets and variables → Actions → New repository secret**, add `OPENAI_API_KEY`.
3. Optionally add repository variable `OPENAI_MODEL` (default: `gpt-6.2-astra`).
4. Run the collector workflow again.

The API key is used only by the GitHub Actions collector and is never sent to the browser. AI output is an editorial aid based only on the RSS headline and publisher excerpt. It does not independently verify a claim. API usage may incur charges.

## Sources

Configured in `feeds.json`: CERT-EU, CERT Polska, CISA, UK NCSC, German BSI and topic-specific Google News RSS searches for Europe security, Ukraine, drones and cyber incidents. Feed endpoints and terms should be reviewed periodically. Google News is a discovery layer; the original publisher remains the source linked in the item.

## Important limitations

- This is an OSINT aggregation prototype, not an intelligence product or an official government service.
- `confirmed` means an item originates from an official advisory/agency feed or contains official-source indicators; it does not mean every factual detail was independently checked. All other media reports are marked `reported`.
- Country- or region-level locations are approximate and derived from text matching. Unknown locations are not plotted.
- RSS feeds can fail, change format, omit content or publish corrections. Absence of a feed item is not evidence that no incident occurred.
- The first version does not geolocate precise incident sites, scrape paywalled articles, or provide tactical details. It is intended for strategic awareness.
- OpenStreetMap tiles are used with attribution; follow the tile usage policy for sustained/high-volume production traffic. Consider a dedicated tile provider if traffic grows.

## Local preview

```bash
python -m http.server 8000
```

Open http://localhost:8000. To populate data locally, install `requirements.txt` and run `python scripts/collect.py`.
