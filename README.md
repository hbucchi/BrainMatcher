# BrainMatcher — Ireland Universities Law & Computer Science Directory

Public academic directory and searchable web app mapping **Law** and **Computer Science** faculty, PhD candidates, researchers, and their published papers across all 12 publicly-funded universities in Ireland (with Law/CS schools).

## Repository Contents

- **[`web/`](./web/index.html)** — Interactive **BrainMatcher Ireland** website where students can search and filter PhD students, researchers, and faculty by University, Field (Law / Computer Science), Broad Research Topics, Specific Paper Tags, and full-text search across paper titles and abstracts.
- **[`ireland_law_cs_directory.csv`](./ireland_law_cs_directory.csv)** & **[`ireland_law_cs_directory.md`](./ireland_law_cs_directory.md)** — Core directory table (`University`, `Field`, `Category`, `Name`, `Role`, `Specialty`, `Profile_URL`, `Source_URL`) covering **1,047** people.
- **[`ireland_papers_tagged.csv`](./ireland_papers_tagged.csv)** — **2,729** published papers matched via ORCID & Crossref with `Paper_Title`, `Year`, `Venue`, `DOI`, `Abstract`, **`Broad_Tags_3`** (3 broad subject tags), and **`Specific_Tags_7`** (7 very specific subject tags extracted from the title & abstract).
- **[`ireland_law_cs_enriched.csv`](./ireland_law_cs_enriched.csv)** — Directory table enriched with `ORCID`, `Paper_Count`, `Top_Broad_Tags`, and `Top_Specific_Tags`.
- **[`sources.json`](./sources.json)** / **[`sources.csv`](./sources.csv)** / **[`sources.md`](./sources.md)** — Crawler-ready catalog of all 12 university websites, department URLs, faculty & PhD directory URLs, research portals, JSON feeds, and crawler notes.
- **`scripts/`** — Reproducible Python scrapers, paper fetcher, NLP tagger, and dataset builder.

## Running the Pipeline

```bash
pip install requests beautifulsoup4 lxml

# 1. Scrape university directories & build base table
python3 scripts/scrape_tcd_ucd.py
python3 scripts/scrape_ucc_galway_dcu_ul.py
python3 scripts/scrape_galway_cs_ul_tud_mtu_tus.py
python3 scripts/add_pure_and_remaining.py
python3 scripts/build_dataset.py

# 2. Fetch published papers & abstracts via ORCID + Crossref
python3 scripts/fetch_papers.py

# 3. Generate 3 broad tags + 7 specific tags per paper & export web/data.js
python3 scripts/tag_papers.py
```

## Opening the Website

Open `web/index.html` directly in any browser (or enable GitHub Pages pointing to `/web` or copy `web/` to `docs/`).
