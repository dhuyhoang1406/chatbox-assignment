# Chatbox Assignment

A Python 3.12 job refreshes OptiBot’s English knowledge base in one pass:
Zendesk → Markdown → Gemini File Search. The [sample export](data/index.json)
contains 86 articles, including the [YouTube guide](data/articles/360051014713.md).

## Run locally

[Runtime settings](src/orbit/config.py) cover paths, API limits, retries and chunking.
Use Python 3.12 and host pip 22.3+ on Linux or macOS. Tests and scraping need no key.

```sh
python3 -m venv .venv --without-pip
python3 -m pip --python .venv install -r requirements-dev.txt
.venv/bin/python -m pytest -q
.venv/bin/python main.py scrape
```

Copy [`.env.sample`](.env.sample) to `.env` and set `GEMINI_API_KEY` for the
project that owns the store. Keep the file private. Gemini requests use project
quota. Run `.venv/bin/python main.py sync` to index the current export or
omit `sync` to refresh it first. Docker runs the same full job once and exits.

```sh
docker build -t orbit .
docker run --rm --env-file .env orbit
```

## How the design evolved

The initial plan paired OpenAI File Search with a Railway cron job and SQLite.
The goal was to run the demo without enabling paid services.

- **OpenAI → Gemini File Search.** OpenAI prepaid billing would have required
  an upfront credit purchase. A one-article trial on Gemini’s free tier
  retrieved the YouTube guide with citations, so I used Gemini for all 86
  articles. Free-tier quotas still apply.
- **Railway → [GitHub Actions](.github/workflows/daily.yml).** The Docker job
  exits after one run. Actions can schedule it and retain logs within the
  repository’s included allowance, avoiding a separate hosting budget.
  The daily target is 00:17 UTC (07:17 Vietnam). Updates may lag a day or
  longer if a run fails or exhausts its allowance.
- **SQLite → Gemini document names.** A fresh runner would lose a local
  SQLite file between runs. Storing the article ID and Markdown SHA-256 in
  each document name lets the next run skip unchanged files without a volume.
  Run one writer at a time. Old versions are removed only after replacements
  become active.

The original [69 IDs](selection.txt) missed newly published articles.
Each run now scans all Zendesk pages for those IDs and new posts in
[four sections](sections.txt). Articles leaving scope remain indexed.

## Chunking and delta sync

Keep short articles whole. For longer ones, repeat the title, URL and heading
path within 512 words. Prefer paragraphs, then sentences, then word boundaries.
Repeat a short step or sentence only when it fits. Split tables repeat headers.
Gemini applies zero additional overlap.

Hash each part independently. Upload missing parts and verify all replacements
before deleting obsolete ones. Unchanged legacy articles stay intact until edited.
The initial migration verified 485 active parts across 86 articles. `chunks_embedded` counts newly verified active Markdown
parts, not internal vectors. `files_embedded` counts their completed articles.

## Verification

The local Docker rerun skipped all 86 unchanged articles and uploaded zero.
In AI Studio Build, OptiBot answered “How do I add a YouTube video?” with
five steps and cited [the source article](https://support.optisigns.com/hc/en-us/articles/360051014713).

[Daily job logs](https://github.com/dhuyhoang1406/chatbox-assignment/actions/workflows/daily.yml) · [Verified run](https://github.com/dhuyhoang1406/chatbox-assignment/actions/runs/50646187073)

The scheduled workflow uses the `GEMINI_API_KEY` Actions secret. Each run
publishes totals and a seven-day `sync-log` artifact. The first manual run
on GitHub skipped all 86 articles and uploaded zero parts.
