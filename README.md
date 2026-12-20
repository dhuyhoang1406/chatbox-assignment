# Chatbox Assignment

Python 3.12 ingestion pipeline for English support articles. The curated
[selection](selection.txt) covers screen setup, YouTube, playlists, scheduling,
apps, troubleshooting and API tutorials. Add a Zendesk article ID per line
to expand coverage. Comments after `#` are for reviewers.

## Local run

```sh
python3 -m venv .venv --without-pip
python3 -m pip --python .venv install -r requirements-dev.txt
.venv/bin/python main.py
.venv/bin/python -m pytest -q
```

Copy `.env.sample` to `.env` for local credentials. Keep keys out of Git.

Requires pip 22.3+ on the host. No API key or paid services required.
The scraper paginates the public Zendesk API, reads article bodies, removes
navigation and promotional boilerplate, and writes UTF-8 Markdown to
`data/articles/<id>.md`. IDs stay stable across title changes.
Use [the index](data/index.json) for the current selection and source URLs.
Removing an ID from the selection does not delete previous exports.

[YouTube example](data/articles/360051014713.md) · [Original article](https://support.optisigns.com/hc/en-us/articles/360051014713-How-to-Use-YouTube-with-OptiSigns)
