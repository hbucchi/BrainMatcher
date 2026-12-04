#!/usr/bin/env python3
"""Fetch published papers (title, abstract, year, venue, DOI) for every person in
ireland_law_cs_directory.csv using ORCID Public API + Crossref Polite Pool API.

Saves results to data/papers_raw.json and data/papers.csv.
"""
import csv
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

UNI_SEARCH_TERMS = {
    "Trinity College Dublin (TCD)": "Trinity College Dublin",
    "University College Dublin (UCD)": "University College Dublin",
    "University College Cork (UCC)": "University College Cork",
    "University of Galway": "Galway",
    "Dublin City University (DCU)": "Dublin City University",
    "University of Limerick (UL)": "University of Limerick",
    "Maynooth University (MU)": "Maynooth",
    "Technological University Dublin (TU Dublin)": "Technological University Dublin",
    "Munster Technological University (MTU)": "Munster Technological",
    "Atlantic Technological University (ATU)": "Atlantic Technological",
    "South East Technological University (SETU)": "South East Technological",
    "Technological University of the Shannon (TUS)": "Technological University of the Shannon",
}

UNI_ALT_TOKENS = {
    "Trinity College Dublin (TCD)": ["trinity college", "tcd", "university of dublin"],
    "University College Dublin (UCD)": ["university college dublin", "ucd"],
    "University College Cork (UCC)": ["university college cork", "ucc"],
    "University of Galway": ["galway", "nuig"],
    "Dublin City University (DCU)": ["dublin city university", "dcu"],
    "University of Limerick (UL)": ["limerick", "lero"],
    "Maynooth University (MU)": ["maynooth", "nuim"],
    "Technological University Dublin (TU Dublin)": ["technological university dublin", "tu dublin", "dit", "dublin institute of technology"],
    "Munster Technological University (MTU)": ["munster technological", "cork institute of technology", "mtu", "cit"],
    "Atlantic Technological University (ATU)": ["atlantic technological", "galway-mayo", "it sligo", "letterkenny", "atu"],
    "South East Technological University (SETU)": ["south east technological", "waterford institute", "it carlow", "walton institute", "setu"],
    "Technological University of the Shannon (TUS)": ["technological university of the shannon", "athlone institute", "limerick institute of technology", "tus"],
}


def clean_text(s: str) -> str:
    if not s:
        return ""
    # Strip JATS XML tags from Crossref abstracts
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"^\s*Abstract\s*[:.\-]?\s*", "", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip()


def split_name(full_name: str):
    n = re.sub(r"\b(prof\.?|professor|dr\.?|mr\.?|ms\.?|mrs\.?|miss)\b", "", full_name, flags=re.I)
    n = re.sub(r"\([^)]*\)", "", n)
    n = re.sub(r"\s+", " ", n).strip(" ,.-")
    parts = n.split()
    if len(parts) < 2:
        return n, ""
    given = parts[0]
    # Handle Irish surnames like O'Sullivan, Mac Maolain, de Paor, Ni Mhuirthile
    if len(parts) >= 3 and parts[-2].lower() in ("o", "o'", "de", "da", "van", "von", "mac", "mc", "ni", "ní", "nic", "le", "la", "fitzgerald"):
        family = " ".join(parts[-2:])
    else:
        family = parts[-1]
    return given, family


def get_year(item: dict) -> str:
    for k in ("published-print", "published-online", "published", "issued", "created"):
        val = item.get(k)
        if isinstance(val, dict) and val.get("date-parts"):
            dp = val["date-parts"][0]
            if dp and dp[0]:
                return str(dp[0])
    return ""


def author_matches(item: dict, given: str, family: str, uni: str) -> bool:
    authors = item.get("author") or []
    fam_l = family.lower().replace("'", "").replace("’", "")
    giv_init = given[0].lower() if given else ""
    uni_tokens = UNI_ALT_TOKENS.get(uni, [uni.lower()])

    name_matched = False
    affil_seen = False
    affil_matched = False

    for a in authors:
        afam = (a.get("family") or "").lower().replace("'", "").replace("’", "")
        agiv = (a.get("given") or "").lower().strip()
        if not afam:
            continue
        if fam_l == afam or (len(fam_l) >= 5 and fam_l in afam):
            if not giv_init or not agiv or agiv[0] == giv_init:
                name_matched = True
                affs = a.get("affiliation") or []
                for af in affs:
                    aname = (af.get("name") or "").lower()
                    if aname:
                        affil_seen = True
                        if any(tok in aname for tok in uni_tokens) or "ireland" in aname:
                            affil_matched = True
    if not name_matched:
        return False
    # If affiliation is present on the matched author, require Ireland/uni match
    if affil_seen and not affil_matched:
        return False
    return True


def fetch_for_person(person: dict) -> dict:
    session = requests.Session()
    session.headers.update(HEADERS)

    name = person["Name"]
    uni = person["University"]
    given, family = split_name(name)
    if not given or not family:
        return {"person": person, "orcid": "", "papers": []}

    uni_q = UNI_SEARCH_TERMS.get(uni, uni)
    orcid = ""
    papers = []
    seen_dois = set()
    seen_titles = set()

    # 1. ORCID lookup
    try:
        q = f'family-name:"{family}" AND given-names:"{given}" AND affiliation-org-name:"{uni_q}"'
        r = session.get(
            "https://pub.orcid.org/v3.0/expanded-search/",
            params={"q": q, "rows": 2},
            timeout=10,
        )
        if r.status_code == 200:
            res = r.json().get("expanded-result") or []
            if res:
                orcid = res[0].get("orcid-id", "")
    except Exception:
        pass

    # 2. If ORCID found, fetch Crossref works by ORCID (abstract-first, then general)
    if orcid:
        for filt in (f"orcid:{orcid},has-abstract:true", f"orcid:{orcid}"):
            if len(papers) >= 8:
                break
            try:
                cr = session.get(
                    "https://api.crossref.org/works",
                    params={
                        "filter": filt,
                        "rows": 8,
                        "sort": "published",
                        "order": "desc",
                        "select": "DOI,title,abstract,published,published-print,published-online,issued,container-title,subject",
                    },
                    timeout=12,
                )
                if cr.status_code == 200:
                    for it in cr.json().get("message", {}).get("items", []):
                        doi = (it.get("DOI") or "").strip().lower()
                        title = clean_text((it.get("title") or [""])[0])
                        if not title or (doi and doi in seen_dois) or title.lower() in seen_titles:
                            continue
                        seen_titles.add(title.lower())
                        if doi:
                            seen_dois.add(doi)
                        papers.append({
                            "title": title,
                            "abstract": clean_text(it.get("abstract") or ""),
                            "year": get_year(it),
                            "venue": clean_text((it.get("container-title") or [""])[0]),
                            "doi": doi,
                            "url": f"https://doi.org/{doi}" if doi else "",
                            "subjects": [clean_text(s) for s in (it.get("subject") or []) if s],
                            "source": "crossref_orcid",
                        })
                        if len(papers) >= 8:
                            break
            except Exception:
                pass

        # If Crossref had <3 works for this ORCID, supplement titles/DOIs directly from ORCID works
        if len(papers) < 3:
            try:
                rw = session.get(f"https://pub.orcid.org/v3.0/{orcid}/works", timeout=10)
                if rw.status_code == 200:
                    groups = rw.json().get("group") or []
                    for g in groups[:8]:
                        ws = (g.get("work-summary") or [{}])[0]
                        title = clean_text(((ws.get("title") or {}).get("title") or {}).get("value", ""))
                        if not title or title.lower() in seen_titles:
                            continue
                        ext = (ws.get("external-ids") or {}).get("external-id") or []
                        doi = next(
                            (e.get("external-id-value", "").strip().lower() for e in ext if e.get("external-id-type") == "doi"),
                            "",
                        )
                        if doi and doi in seen_dois:
                            continue
                        pub_yr = ((ws.get("publication-date") or {}).get("year") or {}).get("value", "") or ""
                        venue = clean_text((ws.get("journal-title") or {}).get("value", ""))
                        seen_titles.add(title.lower())
                        if doi:
                            seen_dois.add(doi)
                        papers.append({
                            "title": title,
                            "abstract": "",
                            "year": str(pub_yr),
                            "venue": venue,
                            "doi": doi,
                            "url": f"https://doi.org/{doi}" if doi else "",
                            "subjects": [],
                            "source": "orcid_works",
                        })
                        if len(papers) >= 6:
                            break
            except Exception:
                pass

    # 3. Fallback: Crossref author + affiliation search (when no ORCID or 0 papers found)
    if not papers:
        try:
            cr = session.get(
                "https://api.crossref.org/works",
                params={
                    "query.author": f"{given} {family}",
                    "query.affiliation": uni_q,
                    "filter": "has-abstract:true",
                    "rows": 8,
                    "select": "DOI,title,abstract,published,published-print,published-online,issued,container-title,author,subject",
                },
                timeout=12,
            )
            if cr.status_code == 200:
                for it in cr.json().get("message", {}).get("items", []):
                    if not author_matches(it, given, family, uni):
                        continue
                    doi = (it.get("DOI") or "").strip().lower()
                    title = clean_text((it.get("title") or [""])[0])
                    if not title or (doi and doi in seen_dois) or title.lower() in seen_titles:
                        continue
                    seen_titles.add(title.lower())
                    if doi:
                        seen_dois.add(doi)
                    papers.append({
                        "title": title,
                        "abstract": clean_text(it.get("abstract") or ""),
                        "year": get_year(it),
                        "venue": clean_text((it.get("container-title") or [""])[0]),
                        "doi": doi,
                        "url": f"https://doi.org/{doi}" if doi else "",
                        "subjects": [clean_text(s) for s in (it.get("subject") or []) if s],
                        "source": "crossref_affil",
                    })
                    if len(papers) >= 6:
                        break
        except Exception:
            pass

    return {"person": person, "orcid": orcid, "papers": papers}


def main():
    os.makedirs("data", exist_ok=True)
    with open("ireland_law_cs_directory.csv", encoding="utf-8") as f:
        people = list(csv.DictReader(f))

    print(f"Fetching papers for {len(people)} people across Ireland...", flush=True)
    t0 = time.time()
    results = []
    done = 0
    with_orcid = 0
    with_papers = 0
    total_papers = 0
    total_with_abs = 0

    with ThreadPoolExecutor(max_workers=16) as ex:
        futs = [ex.submit(fetch_for_person, p) for p in people]
        for fut in as_completed(futs):
            res = fut.result()
            results.append(res)
            done += 1
            if res["orcid"]:
                with_orcid += 1
            if res["papers"]:
                with_papers += 1
                total_papers += len(res["papers"])
                total_with_abs += sum(1 for x in res["papers"] if x.get("abstract"))
            if done % 100 == 0 or done == len(people):
                elapsed = time.time() - t0
                print(
                    f"  [{done:4d}/{len(people)}] {elapsed:5.1f}s | ORCIDs={with_orcid} | "
                    f"AuthorsWithPapers={with_papers} | Papers={total_papers} (with abstract={total_with_abs})",
                    flush=True,
                )

    with open("data/papers_raw.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"Saved data/papers_raw.json in {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
