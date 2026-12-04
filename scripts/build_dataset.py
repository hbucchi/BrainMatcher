#!/usr/bin/env python3
"""Merge, deduplicate, and export the Ireland Universities Law & CS Faculty & PhD dataset
plus the crawler-ready sources catalog (sources.json, sources.csv, sources.md) and README.md.
"""
import csv
import json
import os
import re
from collections import Counter, defaultdict

RAW_FILES = [
    "data/raw/tcd_ucd.json",
    "data/raw/ucc_galway_dcu_ul.json",
    "data/raw/galway_ul_tud_mtu_tus.json",
    "data/raw/pure_and_remaining.json",
]

UNIVERSITIES_SOURCES = [
    {
        "University": "Trinity College Dublin (TCD)",
        "Type": "Traditional University",
        "Website": "https://www.tcd.ie/",
        "Law_Department": "School of Law",
        "Law_URL": "https://www.tcd.ie/law/",
        "Law_Faculty_Directory": "https://www.tcd.ie/law/people/professors/",
        "Law_PhD_Directory": "https://www.tcd.ie/law/programmes/postgraduate/research-programmes/current-postgraduate-students/",
        "CS_Department": "School of Computer Science and Statistics (SCSS)",
        "CS_URL": "https://www.tcd.ie/scss/",
        "CS_Faculty_Directory": "https://www.tcd.ie/scss/people/academic-staff/",
        "CS_Research_PhD_Directory": "https://www.tcd.ie/scss/people/research-staff/",
        "Research_Portal": "https://people.tcd.ie/",
        "Crawler_Notes": "Static HTML card__text blocks; individual profiles at /law/people/professors/<slug>/ and /scss/people/academic-staff/<slug>/ contain Biography and Research Expertise Keywords.",
    },
    {
        "University": "University College Dublin (UCD)",
        "Type": "Traditional University",
        "Website": "https://www.ucd.ie/",
        "Law_Department": "UCD Sutherland School of Law",
        "Law_URL": "https://www.ucd.ie/law/",
        "Law_Faculty_Directory": "https://www.ucd.ie/law/people/academicstaff/",
        "Law_PhD_Directory": "https://www.ucd.ie/law/people/researchstudents/",
        "CS_Department": "UCD School of Computer Science",
        "CS_URL": "https://www.ucd.ie/cs/",
        "CS_Faculty_Directory": "https://www.ucd.ie/cs/people/academicstaff/",
        "CS_Research_PhD_Directory": "https://www.ucd.ie/cs/people/researchstaff/",
        "Research_Portal": "https://people.ucd.ie/",
        "Crawler_Notes": "Law uses HTML <table>; CS uses <article> cards. Individual profiles on people.ucd.ie/<slug> return HTTP 200 with embedded JSON/bio text.",
    },
    {
        "University": "University College Cork (UCC)",
        "Type": "Traditional University",
        "Website": "https://www.ucc.ie/",
        "Law_Department": "School of Law",
        "Law_URL": "https://www.ucc.ie/en/law/",
        "Law_Faculty_Directory": "https://www.ucc.ie/en/law/people/",
        "Law_PhD_Directory": "https://www.ucc.ie/en/law/research/thebusinesslawnetwork/people/",
        "CS_Department": "School of Computer Science and Information Technology",
        "CS_URL": "https://www.ucc.ie/en/compsci/",
        "CS_Faculty_Directory": "https://www.ucc.ie/en/compsci/people/",
        "CS_Research_PhD_Directory": "https://www.ucc.ie/en/compsci/people/",
        "Research_Portal": "https://www.ucc.ie/pure/pure_researchers.json",
        "Crawler_Notes": "Best source for UCC faculty is the public JSON feed https://www.ucc.ie/pure/pure_researchers.json (filter org UUID: Law=9e8ee9df-56ce-4fba-87ef-09d4495b658d, CS=ae52ac71-426f-49be-bb1d-02c11bd265b3). UCC CS people page also has static HTML tables for Research Staff (table 6) and PhD Students with thesis topics (table 7).",
    },
    {
        "University": "University of Galway",
        "Type": "Traditional University",
        "Website": "https://www.universityofgalway.ie/",
        "Law_Department": "School of Law",
        "Law_URL": "https://www.universityofgalway.ie/law/",
        "Law_Faculty_Directory": "https://www.universityofgalway.ie/business-public-policy-law/school-of-law/staff/theacademicteam/",
        "Law_PhD_Directory": "https://www.universityofgalway.ie/business-public-policy-law/school-of-law/research/phdstudents/",
        "CS_Department": "School of Computer Science",
        "CS_URL": "https://www.universityofgalway.ie/science-engineering/school-of-computer-science/",
        "CS_Faculty_Directory": "https://www.universityofgalway.ie/science-engineering/school-of-computer-science/people/academicstaff/",
        "CS_Research_PhD_Directory": "https://research.universityofgalway.ie/en/organisations/school-of-computer-science/persons/",
        "Research_Portal": "https://research.universityofgalway.ie/",
        "Crawler_Notes": "Law faculty & PhD pages are static HTML <table>s. CS academic staff uses div.text blocks. Research portal (Elsevier Pure) uses bot protection for raw HTTP clients.",
    },
    {
        "University": "Dublin City University (DCU)",
        "Type": "Traditional University",
        "Website": "https://www.dcu.ie/",
        "Law_Department": "School of Law and Government",
        "Law_URL": "https://www.dcu.ie/lawandgovernment",
        "Law_Faculty_Directory": "https://www.dcu.ie/lawandgovernment/people-law-and-government",
        "Law_PhD_Directory": "https://www.dcu.ie/lawandgovernment/postgraduate-research-students-law-and-government",
        "CS_Department": "School of Computing",
        "CS_URL": "https://www.dcu.ie/computing",
        "CS_Faculty_Directory": "https://www.dcu.ie/computing/people",
        "CS_Research_PhD_Directory": "https://www.dcu.ie/computing/computing-research-research-dcu-school-computing",
        "Research_Portal": "https://www.dcu.ie/research",
        "Crawler_Notes": "Static HTML <table> directories with links to /lawandgovernment/people/<slug> and /computing/people/<slug>.",
    },
    {
        "University": "University of Limerick (UL)",
        "Type": "Traditional University",
        "Website": "https://www.ul.ie/",
        "Law_Department": "School of Law",
        "Law_URL": "https://www.ul.ie/artsoc/law",
        "Law_Faculty_Directory": "https://www.ul.ie/artsoc/law/staff/faculty",
        "Law_PhD_Directory": "https://pure.ul.ie/en/organisations/school-of-law/persons/",
        "CS_Department": "Department of Computer Science and Information Systems (CSIS)",
        "CS_URL": "https://www.ul.ie/scieng/schools-and-departments/department-computer-science-and-information-systems",
        "CS_Faculty_Directory": "https://www.ul.ie/scieng/schools-and-departments/department-computer-science-and-information-systems/staff",
        "CS_Research_PhD_Directory": "https://pure.ul.ie/en/organisations/department-of-computer-science-information-systems/persons/",
        "Research_Portal": "https://pure.ul.ie/",
        "Crawler_Notes": "Main ul.ie staff pages render article.pure-portal-profile-card directly in HTML (HTTP 200). Elsevier Pure portal pure.ul.ie also lists all PhD & PG Research students.",
    },
    {
        "University": "Maynooth University (MU)",
        "Type": "Traditional University",
        "Website": "https://www.maynoothuniversity.ie/",
        "Law_Department": "School of Law and Criminology",
        "Law_URL": "https://www.maynoothuniversity.ie/school-law-and-criminology",
        "Law_Faculty_Directory": "https://www.maynoothuniversity.ie/school-law-and-criminology/our-people",
        "Law_PhD_Directory": "https://www.maynoothuniversity.ie/school-law-and-criminology/research",
        "CS_Department": "Department of Computer Science",
        "CS_URL": "https://www.maynoothuniversity.ie/computer-science",
        "CS_Faculty_Directory": "https://www.maynoothuniversity.ie/computer-science/our-people",
        "CS_Research_PhD_Directory": "https://research.cs.nuim.ie/",
        "Research_Portal": "https://mural.maynoothuniversity.ie/",
        "Crawler_Notes": "maynoothuniversity.ie enforces bot protection for raw HTTP requests; cs.nuim.ie subdomains (research.cs.nuim.ie, cs.nuim.ie/research/aias/people.html, pact.cs.nuim.ie) are directly accessible static HTML.",
    },
    {
        "University": "Technological University Dublin (TU Dublin)",
        "Type": "Technological University",
        "Website": "https://www.tudublin.ie/",
        "Law_Department": "School of Social Sciences, Law, and Education (Law Discipline)",
        "Law_URL": "https://www.tudublin.ie/explore/faculties-and-schools/arts-humanities/schools/social-sciences-law-and-education/",
        "Law_Faculty_Directory": "https://www.tudublin.ie/explore/faculties-and-schools/arts-humanities/schools/social-sciences-law-and-education/people/academic-staff/law/",
        "Law_PhD_Directory": "https://www.tudublin.ie/research-innovation/",
        "CS_Department": "School of Computer Science",
        "CS_URL": "https://www.tudublin.ie/explore/faculties-and-schools/computing-digital-data/school-of-computer-science/",
        "CS_Faculty_Directory": "https://www.tudublin.ie/explore/faculties-and-schools/computing-digital-data/school-of-computer-science/people/academic-staff/",
        "CS_Research_PhD_Directory": "https://www.tudublin.ie/explore/faculties-and-schools/computing-digital-data/school-of-computer-science/research/",
        "Research_Portal": "https://arrow.tudublin.ie/",
        "Crawler_Notes": "Static HTML directory pages linking to individual .php profile pages with full biographies and research interests.",
    },
    {
        "University": "Munster Technological University (MTU)",
        "Type": "Technological University",
        "Website": "https://www.mtu.ie/",
        "Law_Department": "No standalone Law School (Business Law modules within Business Faculty)",
        "Law_URL": "",
        "Law_Faculty_Directory": "",
        "Law_PhD_Directory": "",
        "CS_Department": "Department of Computer Science",
        "CS_URL": "https://cs.cit.ie/",
        "CS_Faculty_Directory": "https://cs.cit.ie/staff",
        "CS_Research_PhD_Directory": "https://cs.cit.ie/research",
        "Research_Portal": "https://sword.mtu.ie/",
        "Crawler_Notes": "cs.cit.ie/staff is a clean static HTML <table> with Name, Role, Email, and ORCID/Research Profile links.",
    },
    {
        "University": "Atlantic Technological University (ATU)",
        "Type": "Technological University",
        "Website": "https://www.atu.ie/",
        "Law_Department": "Department of Law, Public Service and Education",
        "Law_URL": "https://www.atu.ie/study/undergraduate/study-law",
        "Law_Faculty_Directory": "https://pure.atu.ie/en/organisations/department-of-law-public-service-and-education/persons/",
        "Law_PhD_Directory": "https://pure.atu.ie/en/organisations/department-of-law-public-service-and-education/persons/",
        "CS_Department": "School of Computing / Dept of Computing & Applied Physics",
        "CS_URL": "https://www.atu.ie/faculties/engineering-computing",
        "CS_Faculty_Directory": "https://pure.atu.ie/en/organisations/school-of-computing/persons/",
        "CS_Research_PhD_Directory": "https://www.mishe.ie/team/",
        "Research_Portal": "https://pure.atu.ie/",
        "Crawler_Notes": "Uses Elsevier Pure (pure.atu.ie) with bot protection for raw HTTP; research group pages like mishe.ie/team/ and wisar.ie are directly accessible HTML.",
    },
    {
        "University": "South East Technological University (SETU)",
        "Type": "Technological University",
        "Website": "https://www.setu.ie/",
        "Law_Department": "Department of Law and Criminal Justice",
        "Law_URL": "https://www.setu.ie/disciplines/arts-subjects/law",
        "Law_Faculty_Directory": "https://research.setu.ie/en/organisations/department-of-law-and-criminal-justice/persons/",
        "Law_PhD_Directory": "https://research.setu.ie/en/organisations/department-of-law-and-criminal-justice/persons/",
        "CS_Department": "Department of Computing & Mathematics / Department of Computing",
        "CS_URL": "https://www.setu.ie/about/contact-us/staff-directory",
        "CS_Faculty_Directory": "https://research.setu.ie/en/organisations/department-of-computing-and-mathematics/persons/",
        "CS_Research_PhD_Directory": "https://research.setu.ie/en/organisations/department-of-computing/persons/",
        "Research_Portal": "https://research.setu.ie/",
        "Crawler_Notes": "Uses Elsevier Pure (research.setu.ie) listing both Faculty and PhD students (including Walton Institute PhDs); bot protection applies to raw HTTP requests.",
    },
    {
        "University": "Technological University of the Shannon (TUS)",
        "Type": "Technological University",
        "Website": "https://tus.ie/",
        "Law_Department": "Law (within Faculty of Business & Hospitality / Social Studies)",
        "Law_URL": "https://tus.ie/faculty-areas/",
        "Law_Faculty_Directory": "https://tus.ie/staff-directory/?_sf_s=Law",
        "Law_PhD_Directory": "https://research.tus.ie/",
        "CS_Department": "Department of Computer and Software Engineering / Dept of IT",
        "CS_URL": "https://tus.ie/faculty-engineering-technology-athlone/",
        "CS_Faculty_Directory": "https://tus.ie/staff-directory/?_sfm_department=66",
        "CS_Research_PhD_Directory": "https://research.tus.ie/en/organisations/department-of-computer-and-software-engineering/persons/",
        "Research_Portal": "https://research.tus.ie/",
        "Crawler_Notes": "tus.ie/staff-directory/ supports URL query filters (_sfm_department=66 for Comp/SW Eng, 74 for IT, 73 for Software Research Institute, _sf_s=Law) and returns static HTML. research.tus.ie (Elsevier Pure) lists PhD candidates.",
    },
]


def normalize_name(name: str) -> str:
    n = re.sub(r"\b(prof\.?|professor|dr\.?|mr\.?|ms\.?|mrs\.?|miss)\b", "", name, flags=re.I)
    n = re.sub(r"[^a-zA-ZÀ-ÿ\s'-]", " ", n)
    return re.sub(r"\s+", " ", n).strip().lower()


def clean_cell(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"\s+", " ", text).strip()
    text = text.replace("|", "/")
    return text


def is_valid_record(rec: dict) -> bool:
    name = clean_cell(rec.get("Name", ""))
    if not name or len(name) < 3 or len(name) > 80:
        return False
    bad_phrases = [
        "current students", "academic staff", "research staff", "phd students",
        "school of", "department of", "quick links", "contact us", "cookie",
        "university college", "trinity college", "dublin city university",
        "maynooth university", "privacy", "skip to", "view all", "click here",
        "meet our", "staff directory", "our people", "search results",
    ]
    nl = name.lower()
    if any(bp in nl for bp in bad_phrases):
        return False
    return True


def main():
    raw_records = []
    for path in RAW_FILES:
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                raw_records.extend(json.load(f))

    # Deduplicate by (University, Field, normalized_name)
    merged = {}
    for rec in raw_records:
        if not is_valid_record(rec):
            continue
        uni = clean_cell(rec["University"])
        field = clean_cell(rec["Field"])
        raw_name = rec["Name"]
        role = clean_cell(rec.get("Role", ""))
        if " | " in raw_name:
            parts = [p.strip() for p in raw_name.split(" | ", 1)]
            raw_name = parts[0]
            if not role or role == "Academic Staff" or role == raw_name:
                role = parts[1]
        name = clean_cell(raw_name)
        cat = clean_cell(rec.get("Category", "Faculty"))
        if role.lower() in ("phd", "masters research"):
            cat = "PhD"
        spec = clean_cell(rec.get("Specialty", ""))
        purl = clean_cell(rec.get("Profile_URL", ""))
        surl = clean_cell(rec.get("Source_URL", ""))

        key = (uni, field, normalize_name(name))
        cleaned = {
            "University": uni,
            "Field": field,
            "Category": cat,
            "Name": name,
            "Role": role,
            "Specialty": spec or field,
            "Profile_URL": purl,
            "Source_URL": surl,
        }
        if key not in merged:
            merged[key] = cleaned
        else:
            existing = merged[key]
            # Prefer record with richer specialty or non-generic role/profile URL
            generic = {field.lower(), "academic staff", "lecturer", "law", "computer science", ""}
            if existing["Specialty"].lower() in generic and cleaned["Specialty"].lower() not in generic:
                existing["Specialty"] = cleaned["Specialty"]
            elif len(cleaned["Specialty"]) > len(existing["Specialty"]) + 15:
                existing["Specialty"] = cleaned["Specialty"]
            if len(cleaned["Name"]) > len(existing["Name"]):
                existing["Name"] = cleaned["Name"]
            if cleaned["Profile_URL"] and cleaned["Profile_URL"] != cleaned["Source_URL"] and existing["Profile_URL"] == existing["Source_URL"]:
                existing["Profile_URL"] = cleaned["Profile_URL"]

    rows = sorted(
        merged.values(),
        key=lambda r: (r["University"], r["Field"], 0 if r["Category"] == "Faculty" else (1 if r["Category"] == "PhD" else 2), normalize_name(r["Name"])),
    )

    # 1. Write master CSV
    csv_cols = ["University", "Field", "Category", "Name", "Role", "Specialty", "Profile_URL", "Source_URL"]
    with open("ireland_law_cs_directory.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=csv_cols)
        w.writeheader()
        w.writerows(rows)

    # 2. Write master Markdown table
    # Compute summary counts
    uni_stats = defaultdict(lambda: Counter())
    total_by_cat = Counter()
    total_by_field = Counter()
    for r in rows:
        uni_stats[r["University"]][(r["Field"], r["Category"])] += 1
        uni_stats[r["University"]]["TOTAL"] += 1
        total_by_cat[r["Category"]] += 1
        total_by_field[r["Field"]] += 1

    md_lines = [
        "# Ireland Universities — Law & Computer Science Faculty & PhD Directory",
        "",
        f"**Total People Mapped:** {len(rows)} across **{len(UNIVERSITIES_SOURCES)}** publicly-funded Irish universities "
        f"(**Law:** {total_by_field['Law']} | **Computer Science:** {total_by_field['Computer Science']}; "
        f"**Faculty:** {total_by_cat['Faculty']} | **PhDs:** {total_by_cat['PhD']} | **Researchers:** {total_by_cat['Researcher']}).",
        "",
        "> Note: RCSI University of Medicine and Health Sciences is medical/health-sciences only (no Law or Computer Science school) and is therefore excluded. Munster Technological University (MTU) has no standalone Law school.",
        "",
        "## Coverage Summary by University",
        "",
        "| University | Law Faculty | Law PhDs / Res. | CS Faculty | CS PhDs / Res. | Total |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for u in UNIVERSITIES_SOURCES:
        uname = u["University"]
        st = uni_stats[uname]
        lf = st[("Law", "Faculty")]
        lp = st[("Law", "PhD")] + st[("Law", "Researcher")]
        cf = st[("Computer Science", "Faculty")]
        cp = st[("Computer Science", "PhD")] + st[("Computer Science", "Researcher")]
        tot = st["TOTAL"]
        md_lines.append(f"| {uname} | {lf} | {lp} | {cf} | {cp} | {tot} |")
    md_lines.append(
        f"| **Total** | **{sum(uni_stats[u['University']][('Law','Faculty')] for u in UNIVERSITIES_SOURCES)}** "
        f"| **{sum(uni_stats[u['University']][('Law','PhD')]+uni_stats[u['University']][('Law','Researcher')] for u in UNIVERSITIES_SOURCES)}** "
        f"| **{sum(uni_stats[u['University']][('Computer Science','Faculty')] for u in UNIVERSITIES_SOURCES)}** "
        f"| **{sum(uni_stats[u['University']][('Computer Science','PhD')]+uni_stats[u['University']][('Computer Science','Researcher')] for u in UNIVERSITIES_SOURCES)}** "
        f"| **{len(rows)}** |"
    )
    md_lines += [
        "",
        "## Full Directory Table (University, Name, Specialty)",
        "",
        "| University | Field | Category | Name | Role | Specialty | Profile |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        link = f"[Profile]({r['Profile_URL']})" if r["Profile_URL"] else ""
        md_lines.append(
            f"| {r['University']} | {r['Field']} | {r['Category']} | {r['Name']} | {r['Role']} | {r['Specialty']} | {link} |"
        )

    with open("ireland_law_cs_directory.md", "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines) + "\n")

    # 3. Write crawler-ready sources catalog (sources.json, sources.csv, sources.md)
    with open("sources.json", "w", encoding="utf-8") as f:
        json.dump(UNIVERSITIES_SOURCES, f, indent=2, ensure_ascii=False)

    src_cols = list(UNIVERSITIES_SOURCES[0].keys())
    with open("sources.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=src_cols)
        w.writeheader()
        w.writerows(UNIVERSITIES_SOURCES)

    src_md = [
        "# Irish Universities — Crawler Sources & Directory Pages (Law & Computer Science)",
        "",
        "Machine-readable versions are also saved in [`sources.json`](./sources.json) and [`sources.csv`](./sources.csv) for downstream crawler pipelines.",
        "",
        "| University | Website | Law Faculty & PhD Pages | CS Faculty & PhD Pages | Research Portal | Crawler Notes |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for u in UNIVERSITIES_SOURCES:
        law_links = []
        if u["Law_URL"]:
            law_links.append(f"[Dept]({u['Law_URL']})")
        if u["Law_Faculty_Directory"]:
            law_links.append(f"[Faculty]({u['Law_Faculty_Directory']})")
        if u["Law_PhD_Directory"]:
            law_links.append(f"[PhDs]({u['Law_PhD_Directory']})")
        cs_links = []
        if u["CS_URL"]:
            cs_links.append(f"[Dept]({u['CS_URL']})")
        if u["CS_Faculty_Directory"]:
            cs_links.append(f"[Faculty]({u['CS_Faculty_Directory']})")
        if u["CS_Research_PhD_Directory"]:
            cs_links.append(f"[PhDs/Res]({u['CS_Research_PhD_Directory']})")
        rp = f"[Portal]({u['Research_Portal']})" if u["Research_Portal"] else ""
        src_md.append(
            f"| {u['University']} | [{u['Website']}]({u['Website']}) | {' · '.join(law_links) or 'N/A'} | {' · '.join(cs_links) or 'N/A'} | {rp} | {u['Crawler_Notes']} |"
        )
    with open("sources.md", "w", encoding="utf-8") as f:
        f.write("\n".join(src_md) + "\n")

    # 4. Write README.md
    readme = [
        "# BrainMatcher — Ireland Universities Law & Computer Science Directory",
        "",
        "Public academic directory mapping **Law** and **Computer Science** faculty, PhD candidates, and researchers across all 12 publicly-funded universities in Ireland (with Law/CS schools), along with all source websites and directory URLs for future crawling.",
        "",
        "## Repository Contents",
        "",
        "- [`ireland_law_cs_directory.csv`](./ireland_law_cs_directory.csv) — Full structured dataset (`University`, `Field`, `Category`, `Name`, `Role`, `Specialty`, `Profile_URL`, `Source_URL`).",
        "- [`ireland_law_cs_directory.md`](./ireland_law_cs_directory.md) — Human-readable Markdown summary and full table.",
        "- [`sources.json`](./sources.json) / [`sources.csv`](./sources.csv) / [`sources.md`](./sources.md) — Complete catalog of university websites, department pages, faculty & PhD directory URLs, research portals, JSON feeds, and crawler notes.",
        "- `scripts/` — Reproducible Python scraping and dataset-building scripts.",
        "- `data/raw/` — Raw scraped JSON snapshots per batch.",
        "",
        "## Quick Stats",
        "",
        f"- **Universities Covered:** {len(UNIVERSITIES_SOURCES)} (7 Traditional Universities + 5 Technological Universities)",
        f"- **Total People Mapped:** {len(rows)}",
        f"  - **Law:** {total_by_field['Law']} | **Computer Science:** {total_by_field['Computer Science']}",
        f"  - **Faculty:** {total_by_cat['Faculty']} | **PhD Candidates:** {total_by_cat['PhD']} | **Researchers:** {total_by_cat['Researcher']}",
        "",
        "## Re-running the Scrapers",
        "",
        "```bash",
        "pip install requests beautifulsoup4 lxml",
        "python3 scripts/scrape_tcd_ucd.py",
        "python3 scripts/scrape_ucc_galway_dcu_ul.py",
        "python3 scripts/scrape_galway_cs_ul_tud_mtu_tus.py",
        "python3 scripts/add_pure_and_remaining.py",
        "python3 scripts/build_dataset.py",
        "```",
    ]
    with open("README.md", "w", encoding="utf-8") as f:
        f.write("\n".join(readme) + "\n")

    print(f"Built dataset successfully: {len(rows)} deduplicated records!")
    for u in UNIVERSITIES_SOURCES:
        uname = u["University"]
        st = uni_stats[uname]
        print(f"  {uname:48s} | Total={st['TOTAL']:3d} (Law F={st[('Law','Faculty')]:2d} P/R={st[('Law','PhD')]+st[('Law','Researcher')]:2d} | CS F={st[('Computer Science','Faculty')]:2d} P/R={st[('Computer Science','PhD')]+st[('Computer Science','Researcher')]:2d})")


if __name__ == "__main__":
    main()
