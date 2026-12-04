#!/usr/bin/env python3
"""Scraper for Trinity College Dublin (TCD) and University College Dublin (UCD)
Law & Computer Science faculty and PhD students.
"""
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}
SESSION = requests.Session()
SESSION.headers.update(HEADERS)


def clean(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def extract_tcd_profile_specialty(url: str) -> str:
    """Fetch a TCD profile page and extract Research Keywords or first sentence of Bio."""
    if not url:
        return ""
    try:
        r = SESSION.get(url, timeout=15)
        if r.status_code != 200:
            return ""
        soup = BeautifulSoup(r.text, "lxml")
        # Check for Keywords tab/section in Research Expertise
        keywords = []
        for h in soup.find_all(["h2", "h3", "h4", "button", "a"]):
            if clean(h.get_text()).lower() == "keywords":
                # Often keywords are in a sibling or panel
                parent = h.find_parent(["div", "section"])
                if parent:
                    for li in parent.find_all("li"):
                        t = clean(li.get_text())
                        if t and len(t) < 60 and t.lower() not in ("projects", "keywords"):
                            keywords.append(t)
        # Also look for specific TCD keywords container
        for div in soup.find_all(["div", "ul"], id=re.compile("keyword", re.I)):
            for item in div.find_all(["li", "span", "a", "p"]):
                t = clean(item.get_text())
                if t and len(t) < 60:
                    keywords.append(t)
        # Deduplicate
        seen = set()
        uniq_kw = []
        for k in keywords:
            kl = k.lower()
            if kl not in seen and not kl.startswith("summary") and not kl.startswith("title"):
                seen.add(kl)
                uniq_kw.append(k)
        if uniq_kw:
            return "; ".join(uniq_kw[:8])

        # Fallback: first sentence of Biography
        for h in soup.find_all(["h2", "h3"]):
            if "biography" in clean(h.get_text()).lower():
                nxt = h.find_next_sibling(["div", "p"])
                if nxt:
                    bio = clean(nxt.get_text(" "))
                    # Take first 1-2 sentences up to 220 chars
                    m = re.match(r"(.{30,220}?[.!?])(?:\s|$)", bio)
                    return m.group(1) if m else bio[:220]
    except Exception:
        pass
    return ""


def scrape_tcd_law_faculty():
    url = "https://www.tcd.ie/law/people/professors/"
    r = SESSION.get(url, timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "lxml")
    records = []
    for card in soup.select(".card__text"):
        name_el = card.select_one(".card__name")
        role_el = card.select_one(".card__role")
        link_el = card.select_one("a.card__profile")
        if not name_el:
            continue
        name = clean(name_el.get_text())
        role = clean(role_el.get_text()) if role_el else "Academic Staff"
        profile_url = urljoin(url, link_el["href"]) if link_el and link_el.get("href") else ""
        records.append({
            "University": "Trinity College Dublin (TCD)",
            "Field": "Law",
            "Category": "Faculty",
            "Name": name,
            "Role": role,
            "Specialty": "",
            "Profile_URL": profile_url,
            "Source_URL": url,
        })

    # Enrich specialty from profile pages concurrently
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(extract_tcd_profile_specialty, rec["Profile_URL"]): rec for rec in records}
        for fut in as_completed(futs):
            rec = futs[fut]
            spec = fut.result()
            rec["Specialty"] = spec or rec["Role"]
    return records


def scrape_tcd_law_phds():
    url = "https://www.tcd.ie/law/programmes/postgraduate/research-programmes/current-postgraduate-students/"
    r = SESSION.get(url, timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "lxml")
    main = soup.find("main") or soup.body
    records = []
    seen = set()

    # Structure has blocks containing Thesis : "..." and Name (PhD Student)
    # Let's parse paragraphs / list items / divs
    text = main.get_text("\n")
    lines = [clean(l) for l in text.splitlines() if clean(l)]
    i = 0
    while i < len(lines):
        line = lines[i]
        m_name = re.match(r"^(.+?)\s*\((PhD|Ph\.D\.|M\.Litt\.|MLitt)\s*(?:Student|Candidate)?\)$", line, re.I)
        if m_name:
            name = clean(m_name.group(1))
            deg = m_name.group(2)
            # Look backwards 1-3 lines for Thesis :
            thesis = ""
            for j in range(max(0, i - 3), i):
                if "thesis" in lines[j].lower():
                    thesis = re.sub(r"^thesis\s*:\s*", "", lines[j], flags=re.I).strip(' "“”')
                    break
            # Or forward 1-3 lines
            if not thesis:
                for j in range(i + 1, min(len(lines), i + 4)):
                    if "thesis" in lines[j].lower():
                        thesis = re.sub(r"^thesis\s*:\s*", "", lines[j], flags=re.I).strip(' "“”')
                        break
            if name and name.lower() not in seen:
                seen.add(name.lower())
                records.append({
                    "University": "Trinity College Dublin (TCD)",
                    "Field": "Law",
                    "Category": "PhD",
                    "Name": name,
                    "Role": f"{deg} Student",
                    "Specialty": thesis or "Law (Doctoral Research)",
                    "Profile_URL": url,
                    "Source_URL": url,
                })
        i += 1
    return records


def scrape_tcd_cs():
    records = []
    for sub_url, category, default_role in [
        ("https://www.tcd.ie/scss/people/academic-staff/", "Faculty", "Academic Staff"),
        ("https://www.tcd.ie/scss/people/research-staff/", "PhD / Researcher", "Research Staff"),
    ]:
        r = SESSION.get(sub_url, timeout=20)
        if r.status_code != 200:
            continue
        soup = BeautifulSoup(r.text, "lxml")
        for card in soup.select(".card__text"):
            name_el = card.select_one(".card__name")
            role_el = card.select_one(".card__role")
            desc_el = card.select_one(".card__description")
            link_el = card.select_one("a.card__profile")
            if not name_el:
                continue
            name = clean(name_el.get_text())
            role = clean(role_el.get_text()) if role_el else default_role
            role = re.sub(r",\s*$", "", role)
            disc = clean(desc_el.get_text()) if desc_el else ""
            profile_url = urljoin(sub_url, link_el["href"]) if link_el and link_el.get("href") else ""
            cat = category
            if "phd" in role.lower() or "doctoral" in role.lower():
                cat = "PhD"
            elif category == "PhD / Researcher":
                # Keep Research Fellows / Postdocs / Research Assistants as Researcher
                cat = "Researcher"
            records.append({
                "University": "Trinity College Dublin (TCD)",
                "Field": "Computer Science",
                "Category": cat,
                "Name": name,
                "Role": role,
                "Specialty": disc,
                "Profile_URL": profile_url,
                "Source_URL": sub_url,
            })

    # Enrich TCD CS Faculty with profile keywords where available
    faculty_recs = [r for r in records if r["Category"] == "Faculty" and r["Profile_URL"]]
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(extract_tcd_profile_specialty, rec["Profile_URL"]): rec for rec in faculty_recs}
        for fut in as_completed(futs):
            rec = futs[fut]
            spec = fut.result()
            if spec and rec["Specialty"]:
                rec["Specialty"] = f"{rec['Specialty']} — {spec}"
            elif spec:
                rec["Specialty"] = spec
    return records


def extract_ucd_profile_specialty(url: str) -> str:
    """Extract research interests or bio sentence from people.ucd.ie profile."""
    if not url or "people.ucd.ie" not in url:
        return ""
    try:
        r = SESSION.get(url, timeout=15)
        if r.status_code != 200:
            return ""
        html = r.text
        # Look for RESEARCH INTERESTS or BIO in rendered text or embedded scripts
        # In people.ucd.ie (React/Angular), text is often inside JSON strings
        # Try extracting bio text
        m_bio = re.search(
            r'(?:research\s+(?:focuses\s+on|interests?\s+(?:include|are|lie\s+in)|spans|engages\s+with|areas?\s+include)|specialis(?:es|ing)\s+in)\s+([^"\\<]{15,240})',
            html,
            re.I,
        )
        if m_bio:
            s = clean(m_bio.group(1))
            s = re.split(r"[.!?](?:\s|$)", s)[0]
            return s.strip(" ,;:")
        # Fallback: extract research interests tags if present
        m_kw = re.findall(r'"(?:keyword|interest|researchInterest)":"([^"]{3,60})"', html, re.I)
        if m_kw:
            return "; ".join(dict.fromkeys(m_kw))[:220]
    except Exception:
        pass
    return ""


def scrape_ucd_law():
    records = []
    # 1. Academic Staff
    url = "https://www.ucd.ie/law/people/academicstaff/"
    r = SESSION.get(url, timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "lxml")
    tbl = soup.find("table")
    if tbl:
        for tr in tbl.find_all("tr"):
            tds = tr.find_all("td")
            if not tds:
                continue
            links = tr.find_all("a", href=True)
            profile_url = ""
            for a in links:
                if "people.ucd.ie" in a["href"]:
                    profile_url = a["href"]
                    break
            # Extract text lines from row
            txt_lines = [clean(l) for l in tr.get_text("\n").splitlines() if clean(l)]
            # Filter out noise
            filtered = [
                l for l in txt_lines
                if not l.startswith("(opens in")
                and not l.startswith("Tel:")
                and not l.startswith("+353")
                and "@" not in l
            ]
            if not filtered:
                continue
            name = filtered[0]
            role = filtered[1] if len(filtered) > 1 else "Academic Staff"
            records.append({
                "University": "University College Dublin (UCD)",
                "Field": "Law",
                "Category": "Faculty",
                "Name": name,
                "Role": role,
                "Specialty": "",
                "Profile_URL": profile_url,
                "Source_URL": url,
            })

    # Enrich UCD Law Faculty specialties
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(extract_ucd_profile_specialty, rec["Profile_URL"]): rec for rec in records}
        for fut in as_completed(futs):
            rec = futs[fut]
            spec = fut.result()
            rec["Specialty"] = spec or rec["Role"]

    # 2. Law PhD Students
    phd_url = "https://www.ucd.ie/law/people/researchstudents/"
    r2 = SESSION.get(phd_url, timeout=20)
    if r2.status_code == 200:
        soup2 = BeautifulSoup(r2.text, "lxml")
        tbl2 = soup2.find("table")
        if tbl2:
            for tr in tbl2.find_all("tr"):
                txt = tr.get_text("\n")
                lines = [clean(l) for l in txt.splitlines() if clean(l)]
                if not lines:
                    continue
                name = lines[0]
                if name.lower().startswith("meet some") or len(name) > 80:
                    continue
                # Extract Research Area
                full_txt = " ".join(lines)
                m_ra = re.search(r"Research Area:\s*(.+?)(?:Supervisor:|Email:|Tel:|$)", full_txt, re.I)
                specialty = clean(m_ra.group(1)) if m_ra else "Law (Doctoral Research)"
                profile_url = ""
                for a in tr.find_all("a", href=True):
                    if "people.ucd.ie" in a["href"] or "linkedin.com" in a["href"]:
                        profile_url = a["href"]
                        break
                records.append({
                    "University": "University College Dublin (UCD)",
                    "Field": "Law",
                    "Category": "PhD",
                    "Name": name,
                    "Role": "PhD Candidate",
                    "Specialty": specialty,
                    "Profile_URL": profile_url or phd_url,
                    "Source_URL": phd_url,
                })
    return records


def scrape_ucd_cs():
    records = []
    for sub_url, category in [
        ("https://www.ucd.ie/cs/people/academicstaff/", "Faculty"),
        ("https://www.ucd.ie/cs/people/researchstaff/", "Researcher"),
    ]:
        r = SESSION.get(sub_url, timeout=20)
        if r.status_code != 200:
            continue
        soup = BeautifulSoup(r.text, "lxml")
        for art in soup.find_all("article"):
            h = art.find(["h2", "h3", "h4"])
            if not h:
                continue
            name = clean(h.get_text())
            p = art.find("p")
            role = clean(p.get_text()) if p else ("Academic Staff" if category == "Faculty" else "Research Staff")
            profile_url = ""
            for a in art.find_all("a", href=True):
                if "people.ucd.ie" in a["href"]:
                    profile_url = a["href"]
                    break
            cat = "PhD" if "phd" in role.lower() or "doctoral" in role.lower() else category
            records.append({
                "University": "University College Dublin (UCD)",
                "Field": "Computer Science",
                "Category": cat,
                "Name": name,
                "Role": role,
                "Specialty": "",
                "Profile_URL": profile_url or sub_url,
                "Source_URL": sub_url,
            })

    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(extract_ucd_profile_specialty, rec["Profile_URL"]): rec for rec in records if "people.ucd.ie" in rec["Profile_URL"]}
        for fut in as_completed(futs):
            rec = futs[fut]
            spec = fut.result()
            rec["Specialty"] = spec or "Computer Science"
    for rec in records:
        if not rec["Specialty"]:
            rec["Specialty"] = "Computer Science"
    return records


if __name__ == "__main__":
    os.makedirs("data/raw", exist_ok=True)
    all_recs = []
    for label, fn in [
        ("TCD Law Faculty", scrape_tcd_law_faculty),
        ("TCD Law PhDs", scrape_tcd_law_phds),
        ("TCD CS", scrape_tcd_cs),
        ("UCD Law", scrape_ucd_law),
        ("UCD CS", scrape_ucd_cs),
    ]:
        recs = fn()
        print(f"{label:20s}: {len(recs)} records")
        all_recs.extend(recs)

    with open("data/raw/tcd_ucd.json", "w", encoding="utf-8") as f:
        json.dump(all_recs, f, indent=2, ensure_ascii=False)
    print(f"Total TCD+UCD: {len(all_recs)}")
