# OptiBot · Chatbox Assignment

One Python job syncs English Zendesk articles to Gemini File Search.
[Daily logs](https://github.com/dhuyhoang1406/chatbox-assignment/actions/workflows/daily.yml) · [Verified run](https://github.com/dhuyhoang1406/chatbox-assignment/actions/runs/50646187073) · [86 articles](data/index.json)

## Run locally

Use Python 3.12 and pip 22.3+ on Linux or macOS. Tests and scraping need no key.

```sh
python3 -m venv .venv --without-pip
python3 -m pip --python .venv install -r requirements-dev.txt
.venv/bin/python -m pytest -q
.venv/bin/python main.py scrape
```

Copy [`.env.sample`](.env.sample) to `.env` and set `GEMINI_API_KEY` privately.
Run `.venv/bin/python main.py sync` to index the export. Omit `sync` to refresh
first. Docker runs the full job once and exits.

```sh
docker build -t orbit .
docker run --rm --env-file .env orbit
```

## Design and limits

- Gemini’s free tier handled the YouTube trial without OpenAI’s upfront credit purchase.
  API quotas still apply. [GitHub Actions](.github/workflows/daily.yml) replaced Railway
  to avoid separate hosting. It uses the same key as an Actions secret at 00:17 UTC daily (07:17 Vietnam).
- Each run scans all pages for [69 articles](selection.txt) and new posts in
  [four sections](sections.txt). Updates wait for the next successful run.
- Short articles stay whole. Longer ones split by heading, paragraph, sentence,
  then word. Each part includes its title, URL and heading path within 512 words.
  Short steps or sentences may overlap. Gemini adds no further overlap.
- Fresh runners lose local SQLite state. Document names carry article IDs and
  part hashes instead. One writer verifies replacements before retiring old parts.
  The migration confirmed 485 active Markdown parts. Logs count newly active parts,
  independently of Gemini’s internal vector count.

## AI Studio Build · [YouTube guide](https://support.optisigns.com/hc/en-us/articles/360051014713)

[<img src="docs/assistant-screenshot.png" width="445" alt="OptiBot answers the YouTube question and cites the support article">](docs/assistant-screenshot.png)
