#!/usr/bin/env python3
"""Enrich missing abstracts/summaries in data/papers_raw.json using:
  1. Zenodo API (records/{id} and search)
  2. DataCite API (concept DOIs, Zenodo, Figshare, OSF, institutional repos)
  3. arXiv API (arXiv DOIs)
  4. OpenAIRE Graph API (European/Irish open-science graph: Springer, Cambridge, Elsevier, TARA, CORA, etc.)
  5. Europe PMC API (biomedical, MDPI, interdisciplinary open-access)
  6. Crossref /works/{doi} (for ORCID-sourced DOIs not previously queried on Crossref)

Updates data/papers_raw.json in place and saves newly discovered anonymized abstracts
to data/blind_abstracts_new.json for strictly blind tagging.
"""
import hashlib
import html
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

HEADERS = {
    "User-Agent": "BrainMatcher/1.0 (https://github.com/hbucchi/BrainMatcher; mailto:brainmatcher@example.org)",
    "Accept": "application/json",
}


def clean_text(s: str) -> str:
    if not s:
        return ""
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"^\s*(?:Abstract|Summary)\s*[:.\-]?\s*", "", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip()


def paper_key(p: dict) -> str:
    k = (p.get("doi") or "").strip().lower() or (p.get("title") or "").strip().lower()
    return hashlib.md5(k.encode()).hexdigest()[:12]


def fetch_zenodo(session: requests.Session, doi: str, title: str) -> str:
    zid = doi.lower().split("zenodo.")[-1].strip()
    # Try direct record ID first
    try:
        r = session.get(f"https://zenodo.org/api/records/{zid}", timeout=10)
        if r.status_code == 200:
            desc = clean_text(r.json().get("metadata", {}).get("description", ""))
            if len(desc) >= 50:
                return desc
    except Exception:
        pass
    # Try DataCite (works for Zenodo concept DOIs!)
    try:
        r = session.get(f"https://api.datacite.org/dois/{doi}", timeout=10)
        if r.status_code == 200:
            descs = r.json().get("data", {}).get("attributes", {}).get("descriptions", []) or []
            desc = clean_text(" ".join(d.get("description", "") for d in descs if isinstance(d, dict)))
            if len(desc) >= 50:
                return desc
    except Exception:
        pass
    # Fallback: Zenodo search by exact title
    if title and len(title) > 15:
        try:
            r = session.get("https://zenodo.org/api/records", params={"q": f'"{title[:100]}"', "size": 2}, timeout=10)
            if r.status_code == 200:
                hits = r.json().get("hits", {}).get("hits", []) or []
                for h in hits:
                    desc = clean_text(h.get("metadata", {}).get("description", ""))
                    if len(desc) >= 50:
                        return desc
        except Exception:
            pass
    return ""


def fetch_arxiv(session: requests.Session, doi: str) -> str:
    aid = doi.lower().split("arxiv.")[-1].strip()
    try:
        r = session.get("http://export.arxiv.org/api/query", params={"id_list": aid}, timeout=10)
        if r.status_code == 200:
            m = re.search(r"<summary>(.*?)</summary>", r.text, re.S)
            if m:
                desc = clean_text(m.group(1))
                if len(desc) >= 50:
                    return desc
    except Exception:
        pass
    return ""


def fetch_openaire(session: requests.Session, doi: str) -> str:
    try:
        r = session.get(
            "https://api.openaire.eu/search/publications",
            params={"doi": doi, "format": "json"},
            timeout=10,
        )
        if r.status_code == 200:
            body = r.json() or {}
            res = (((body.get("response") or {}).get("results") or {}).get("result")) or []
            if isinstance(res, dict):
                res = [res]
            for item in res:
                oaf = (((item or {}).get("metadata") or {}).get("oaf:entity") or {}).get("oaf:result") or {}
                d = oaf.get("description")
                parts = []
                if isinstance(d, list):
                    for x in d:
                        parts.append(x.get("$", "") if isinstance(x, dict) else str(x or ""))
                elif isinstance(d, dict):
                    parts.append(d.get("$", ""))
                elif isinstance(d, str):
                    parts.append(d)
                desc = clean_text(" ".join(parts))
                if len(desc) >= 60:
                    return desc
    except Exception:
        pass
    return ""


def fetch_europepmc(session: requests.Session, doi: str) -> str:
    try:
        r = session.get(
            "https://www.ebi.ac.uk/europepmc/webservices/rest/search",
            params={"query": f'DOI:"{doi}"', "format": "json", "resultType": "core"},
            timeout=10,
        )
        if r.status_code == 200:
            res = ((r.json().get("resultList") or {}).get("result")) or []
            for item in res:
                desc = clean_text(item.get("abstractText") or "")
                if len(desc) >= 60:
                    return desc
    except Exception:
        pass
    return ""


def fetch_datacite_or_crossref(session: requests.Session, doi: str, check_crossref: bool) -> str:
    if check_crossref:
        try:
            r = session.get(f"https://api.crossref.org/works/{doi}", timeout=10)
            if r.status_code == 200:
                desc = clean_text((r.json().get("message") or {}).get("abstract") or "")
                if len(desc) >= 50:
                    return desc
        except Exception:
            pass
    try:
        r = session.get(f"https://api.datacite.org/dois/{doi}", timeout=10)
        if r.status_code == 200:
            descs = (((r.json().get("data") or {}).get("attributes") or {}).get("descriptions")) or []
            desc = clean_text(" ".join(d.get("description", "") for d in descs if isinstance(d, dict)))
            if len(desc) >= 50:
                return desc
    except Exception:
        pass
    return ""


def enrich_one(item: tuple) -> tuple:
    doi, title, source = item
    session = requests.Session()
    session.headers.update(HEADERS)
    dl = doi.lower()

    if "zenodo." in dl:
        txt = fetch_zenodo(session, doi, title)
        if txt:
            return doi, txt, "zenodo"
    if "arxiv." in dl:
        txt = fetch_arxiv(session, doi)
        if txt:
            return doi, txt, "arxiv"

    txt = fetch_openaire(session, doi)
    if txt:
        return doi, txt, "openaire"

    txt = fetch_europepmc(session, doi)
    if txt:
        return doi, txt, "europepmc"

    if source == "orcid_works" or dl.startswith("10.5281/") or dl.startswith("10.6084/") or dl.startswith("10.17605/"):
        txt = fetch_datacite_or_crossref(session, doi, check_crossref=(source == "orcid_works"))
        if txt:
            return doi, txt, "datacite_or_crossref"

    return doi, "", ""


def main():
    raw = json.load(open("data/papers_raw.json", encoding="utf-8"))

    # Collect unique DOIs that are currently missing abstracts
    to_fetch = {}
    for entry in raw:
        for p in entry.get("papers") or []:
            doi = (p.get("doi") or "").strip().lower()
            abs_txt = (p.get("abstract") or "").strip()
            if doi and len(abs_txt) < 50 and doi not in to_fetch:
                to_fetch[doi] = (doi, p.get("title", ""), p.get("source", ""))

    print(f"Enriching {len(to_fetch)} unique DOIs missing abstracts via Zenodo/arXiv/OpenAIRE/EuropePMC/DataCite...", flush=True)
    t0 = time.time()
    found_map = {}
    src_counts = {}
    done = 0

    with ThreadPoolExecutor(max_workers=20) as ex:
        futs = [ex.submit(enrich_one, item) for item in to_fetch.values()]
        for fut in as_completed(futs):
            doi, txt, src = fut.result()
            done += 1
            if txt:
                found_map[doi] = txt
                src_counts[src] = src_counts.get(src, 0) + 1
            if done % 200 == 0 or done == len(to_fetch):
                print(
                    f"  [{done:4d}/{len(to_fetch)}] {time.time()-t0:5.1f}s | Newly found={len(found_map)} | {src_counts}",
                    flush=True,
                )

    # Update data/papers_raw.json with newly found summaries/abstracts
    updated_rows = 0
    for entry in raw:
        for p in entry.get("papers") or []:
            doi = (p.get("doi") or "").strip().lower()
            if doi in found_map and len((p.get("abstract") or "").strip()) < 50:
                p["abstract"] = found_map[doi]
                updated_rows += 1

    with open("data/papers_raw.json", "w", encoding="utf-8") as f:
        json.dump(raw, f, indent=2, ensure_ascii=False)

    # Load already blind-tagged paper_ids so we only blind-tag the NEWLY discovered abstracts
    already_tagged = set()
    for i in range(20):
        path = f"data/blind_chunks/tags_{i}.json"
        if os.path.exists(path):
            for it in json.load(open(path, encoding="utf-8")):
                already_tagged.add(it["paper_id"])

    new_blind = {}
    for entry in raw:
        for p in entry.get("papers") or []:
            abs_txt = (p.get("abstract") or "").strip()
            if len(abs_txt) < 50:
                continue
            pid = paper_key(p)
            if pid not in already_tagged and pid not in new_blind:
                new_blind[pid] = {
                    "paper_id": pid,
                    "title": p["title"].strip(),
                    "abstract": abs_txt[:1200],
                }

    new_list = list(new_blind.values())
    with open("data/blind_abstracts_new.json", "w", encoding="utf-8") as f:
        json.dump(new_list, f, indent=2, ensure_ascii=False)

    print(f"Done in {time.time()-t0:.1f}s! Updated {updated_rows} paper rows. New unique abstracts to blind-tag: {len(new_list)}", flush=True)


if __name__ == "__main__":
    main()
