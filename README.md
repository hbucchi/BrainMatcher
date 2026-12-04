# BrainMatcher — Ireland Universities Law & Computer Science Directory

Public academic directory mapping **Law** and **Computer Science** faculty, PhD candidates, and researchers across all 12 publicly-funded universities in Ireland (with Law/CS schools), along with all source websites and directory URLs for future crawling.

## Repository Contents

- [`ireland_law_cs_directory.csv`](./ireland_law_cs_directory.csv) — Full structured dataset (`University`, `Field`, `Category`, `Name`, `Role`, `Specialty`, `Profile_URL`, `Source_URL`).
- [`ireland_law_cs_directory.md`](./ireland_law_cs_directory.md) — Human-readable Markdown summary and full table.
- [`sources.json`](./sources.json) / [`sources.csv`](./sources.csv) / [`sources.md`](./sources.md) — Complete catalog of university websites, department pages, faculty & PhD directory URLs, research portals, JSON feeds, and crawler notes.
- `scripts/` — Reproducible Python scraping and dataset-building scripts.
- `data/raw/` — Raw scraped JSON snapshots per batch.

## Quick Stats

- **Universities Covered:** 12 (7 Traditional Universities + 5 Technological Universities)
- **Total People Mapped:** 1047
  - **Law:** 422 | **Computer Science:** 625
  - **Faculty:** 733 | **PhD Candidates:** 223 | **Researchers:** 91

## Re-running the Scrapers

```bash
pip install requests beautifulsoup4 lxml
python3 scripts/scrape_tcd_ucd.py
python3 scripts/scrape_ucc_galway_dcu_ul.py
python3 scripts/scrape_galway_cs_ul_tud_mtu_tus.py
python3 scripts/add_pure_and_remaining.py
python3 scripts/build_dataset.py
```
