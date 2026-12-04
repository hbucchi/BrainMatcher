#!/usr/bin/env python3
"""Apply strictly author-agnostic (blind) abstract tags from data/blind_chunks/tags_*.json
back to the papers and researcher directory, exporting:
  - ireland_papers_tagged.csv
  - ireland_law_cs_enriched.csv
  - web/data.js
"""
import csv
import glob
import hashlib
import json
import os
from collections import Counter


def paper_key(p: dict) -> str:
    k = (p.get("doi") or "").strip().lower() or (p.get("title") or "").strip().lower()
    return hashlib.md5(k.encode()).hexdigest()[:12]


def main():
    # 1. Load all blind tag chunks
    tag_map = {}
    chunk_files = sorted(glob.glob("data/blind_chunks/tags_*.json"))
    assert chunk_files, "No data/blind_chunks/tags_*.json files found!"
    for path in chunk_files:
        items = json.load(open(path, encoding="utf-8"))
        for it in items:
            pid = it["paper_id"]
            bt = [str(t).strip() for t in (it.get("broad_tags") or []) if str(t).strip()][:3]
            st = [str(t).strip() for t in (it.get("specific_tags") or []) if str(t).strip()][:7]
            tag_map[pid] = (bt, st)
    print(f"Loaded blind tags for {len(tag_map)} unique anonymized papers.")

    # 2. Join back to data/papers_raw.json (strictly per-paper, no cross-paper/author assumptions)
    raw = json.load(open("data/papers_raw.json", encoding="utf-8"))
    paper_rows = []
    author_summary = {}

    tagged_paper_count = 0
    untagged_paper_count = 0

    for entry in raw:
        person = entry["person"]
        orcid = entry.get("orcid", "")
        uni = person["University"]
        field = person["Field"]
        cat = person["Category"]
        name = person["Name"]

        author_broad = Counter()
        author_specific = Counter()
        author_papers_compact = []

        for p in entry.get("papers") or []:
            abs_txt = (p.get("abstract") or "").strip()
            pid = paper_key(p)
            if len(abs_txt) >= 50 and pid in tag_map:
                b_tags, s_tags = tag_map[pid]
            else:
                b_tags, s_tags = [], []

            if b_tags or s_tags:
                tagged_paper_count += 1
            else:
                untagged_paper_count += 1

            for bt in b_tags:
                author_broad[bt] += 1
            for st in s_tags:
                author_specific[st] += 1

            paper_rows.append({
                "University": uni,
                "Field": field,
                "Category": cat,
                "Author_Name": name,
                "ORCID": orcid,
                "Paper_Title": p["title"],
                "Year": p.get("year", ""),
                "Venue": p.get("venue", ""),
                "DOI": p.get("doi", ""),
                "Paper_URL": p.get("url", ""),
                "Abstract": abs_txt,
                "Broad_Tags": "; ".join(b_tags),
                "Specific_Tags": "; ".join(s_tags),
            })

            author_papers_compact.append({
                "t": p["title"],
                "y": p.get("year", ""),
                "v": p.get("venue", ""),
                "u": p.get("url", ""),
                "a": (abs_txt[:650] + ("..." if len(abs_txt) > 650 else "")) if abs_txt else "",
                "b": b_tags,
                "s": s_tags,
            })

        # Sort author's papers so papers WITH abstracts/tags appear first in the UI drawer
        author_papers_compact.sort(key=lambda x: (0 if x["b"] else 1, -(int(x["y"]) if str(x["y"]).isdigit() else 0)))

        author_summary[(uni, field, name)] = {
            "orcid": orcid,
            "paper_count": len(author_papers_compact),
            "tagged_paper_count": sum(1 for x in author_papers_compact if x["b"]),
            "broad_tags": [t for t, _ in author_broad.most_common(6)],
            "specific_tags": [t for t, _ in author_specific.most_common(12)],
            "papers": author_papers_compact[:8],
        }

    # 3. Export ireland_papers_tagged.csv
    paper_cols = [
        "University", "Field", "Category", "Author_Name", "ORCID",
        "Paper_Title", "Year", "Venue", "DOI", "Paper_URL",
        "Abstract", "Broad_Tags", "Specific_Tags",
    ]
    with open("ireland_papers_tagged.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=paper_cols)
        w.writeheader()
        w.writerows(paper_rows)

    # 4. Export ireland_law_cs_enriched.csv and web/data.js
    with open("ireland_law_cs_directory.csv", encoding="utf-8") as f:
        people = list(csv.DictReader(f))

    enriched_rows = []
    web_people = []
    for p in people:
        key = (p["University"], p["Field"], p["Name"])
        info = author_summary.get(key, {
            "orcid": "", "paper_count": 0, "tagged_paper_count": 0,
            "broad_tags": [], "specific_tags": [], "papers": [],
        })
        enriched = dict(p)
        enriched["ORCID"] = info["orcid"]
        enriched["Paper_Count"] = info["paper_count"]
        enriched["Tagged_Abstract_Count"] = info["tagged_paper_count"]
        enriched["Broad_Tags_From_Abstracts"] = "; ".join(info["broad_tags"])
        enriched["Specific_Tags_From_Abstracts"] = "; ".join(info["specific_tags"])
        enriched_rows.append(enriched)

        web_people.append({
            "u": p["University"],
            "f": p["Field"],
            "c": p["Category"],
            "n": p["Name"],
            "r": p["Role"],
            "sp": p["Specialty"],
            "url": p["Profile_URL"],
            "o": info["orcid"],
            "pc": info["paper_count"],
            "bt": info["broad_tags"],
            "st": info["specific_tags"],
            "p": info["papers"],
        })

    enr_cols = [
        "University", "Field", "Category", "Name", "Role", "Specialty",
        "Profile_URL", "Source_URL", "ORCID", "Paper_Count",
        "Tagged_Abstract_Count", "Broad_Tags_From_Abstracts", "Specific_Tags_From_Abstracts",
    ]
    with open("ireland_law_cs_enriched.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=enr_cols)
        w.writeheader()
        w.writerows(enriched_rows)

    os.makedirs("web", exist_ok=True)
    with open("web/data.js", "w", encoding="utf-8") as f:
        f.write("window.BRAINMATCHER_DATA = ")
        json.dump(web_people, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")

    print(f"Exported {len(paper_rows)} papers: {tagged_paper_count} blind-tagged from abstracts, {untagged_paper_count} left untagged (no/unclear abstract).")
    print(f"Unique broad tags across corpus: {len({t for r in enriched_rows for t in r['Broad_Tags_From_Abstracts'].split('; ') if t})}")


if __name__ == "__main__":
    main()
