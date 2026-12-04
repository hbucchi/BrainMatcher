#!/usr/bin/env python3
"""Scraper for Galway CS, UL Law & CS, TU Dublin Law & CS, MTU CS, and TUS Law & CS."""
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

ADMIN_KEYWORDS = [
    "secretary", "administrator", "manager", "officer", "pa to", "assistant to",
    "technician", "technical officer", "support", "receptionist", "librarian",
    "clerk", "executive assistant",
]


def clean(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def is_admin(role: str) -> bool:
    rl = (role or "").lower()
    return any(k in rl for k in ADMIN_KEYWORDS) and not any(
        a in rl for a in ["professor", "lecturer", "fellow", "researcher", "phd", "doctoral", "head of"]
    )


# ---------------------------------------------------------------------------
# 1. University of Galway - Computer Science Academic Staff
# ---------------------------------------------------------------------------
def scrape_galway_cs():
    url = "https://www.universityofgalway.ie/science-engineering/school-of-computer-science/people/academicstaff/"
    r = SESSION.get(url, timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "lxml")
    records = []
    seen = set()
    for div in soup.select("div.text"):
        h = div.find(["h3", "h4", "h2"])
        if not h:
            continue
        name = clean(h.get_text(" "))
        if not name or len(name) > 70:
            continue
        if not any(t in name.lower() for t in ["dr", "prof", "mr", "ms"]) and len(name.split()) < 2:
            continue
        strong = div.find("strong")
        role = clean(strong.get_text(" ")) if strong else "Academic Staff"
        if role.lower() == name.lower():
            role = "Academic Staff"
        if is_admin(role):
            continue
        profile_url = url
        for a in div.find_all("a", href=True):
            href = a["href"]
            if "research.universityofgalway" in href or "nuigalway" in href or "scholar.google" in href or "personal" in a.get_text().lower() or "research profile" in a.get_text().lower():
                if not href.startswith("javascript:"):
                    profile_url = urljoin(url, href)
                    break
        key = name.lower()
        if key not in seen:
            seen.add(key)
            records.append({
                "University": "University of Galway",
                "Field": "Computer Science",
                "Category": "Faculty",
                "Name": name,
                "Role": role,
                "Specialty": "Computer Science",
                "Profile_URL": profile_url,
                "Source_URL": url,
            })
    return records


# ---------------------------------------------------------------------------
# 2. University of Limerick (UL) - Law & CS
# ---------------------------------------------------------------------------
def scrape_ul():
    records = []
    seen = set()
    for field, url in [
        ("Law", "https://www.ul.ie/artsoc/law/staff/faculty"),
        ("Computer Science", "https://www.ul.ie/scieng/schools-and-departments/department-computer-science-and-information-systems/staff"),
    ]:
        r = SESSION.get(url, timeout=20)
        if r.status_code != 200:
            continue
        soup = BeautifulSoup(r.text, "lxml")
        for art in soup.select("article.pure-portal-profile-card"):
            # Extract name and role from text parts
            parts = [clean(x) for x in art.get_text("\n").splitlines() if clean(x)]
            # Filter out 'Image', 'Research Profile', etc.
            parts = [p for p in parts if p.lower() not in ("image", "research profile", "view profile")]
            if not parts:
                continue
            name = parts[0]
            role = parts[1] if len(parts) > 1 else "Academic Staff"
            if is_admin(role):
                continue
            profile_url = url
            for a in art.find_all("a", href=True):
                if "pure.ul.ie" in a["href"] or "/staff/" in a["href"]:
                    profile_url = urljoin(url, a["href"])
                    break
            cat = "PhD" if ("phd" in role.lower() or "masters research" in role.lower()) else "Faculty"
            key = (field, name.lower())
            if key not in seen:
                seen.add(key)
                records.append({
                    "University": "University of Limerick (UL)",
                    "Field": field,
                    "Category": cat,
                    "Name": name,
                    "Role": role,
                    "Specialty": field,
                    "Profile_URL": profile_url,
                    "Source_URL": url,
                })
    return records


# ---------------------------------------------------------------------------
# 3. Technological University Dublin (TU Dublin) - CS & Law
# ---------------------------------------------------------------------------
def extract_tud_profile(url: str):
    try:
        r = SESSION.get(url, timeout=15)
        if r.status_code != 200:
            return "", ""
        soup = BeautifulSoup(r.text, "lxml")
        main = soup.find("main") or soup.body
        h1 = main.find("h1")
        name = clean(h1.get_text(" ")) if h1 else ""
        # Find research interests / bio paragraph
        spec = ""
        for p in main.find_all(["p", "li"]):
            t = clean(p.get_text(" "))
            if any(w in t.lower() for w in ["research interests", "research spans", "research focuses", "specialises in", "expertise in", "research areas"]):
                if 20 < len(t) < 600:
                    m = re.match(r"(.{25,220}?[.!?])(?:\s|$)", t)
                    spec = m.group(1) if m else t[:220]
                    break
        if not spec:
            for p in main.find_all("p"):
                t = clean(p.get_text(" "))
                if len(t) > 50 and "cookie" not in t.lower() and "tudublin" not in t.lower():
                    m = re.match(r"(.{25,220}?[.!?])(?:\s|$)", t)
                    spec = m.group(1) if m else t[:220]
                    break
        return name, spec
    except Exception:
        return "", ""


def scrape_tudublin():
    records = []
    seen = set()
    sources = [
        ("Computer Science", "https://www.tudublin.ie/explore/faculties-and-schools/computing-digital-data/school-of-computer-science/people/academic-staff/"),
        ("Law", "https://www.tudublin.ie/explore/faculties-and-schools/arts-humanities/schools/social-sciences-law-and-education/people/academic-staff/law/"),
    ]
    to_fetch = []
    for field, url in sources:
        r = SESSION.get(url, timeout=20)
        if r.status_code != 200:
            continue
        soup = BeautifulSoup(r.text, "lxml")
        # Collect unique profile .php links
        prof_urls = []
        seen_urls = set()
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href.endswith(".php") and "/people/" in href:
                full = urljoin(url, href)
                if full not in seen_urls:
                    seen_urls.add(full)
                    prof_urls.append(full)
        # Also parse cards that may NOT have a .php profile link
        for h in soup.find_all(["h3", "h4"]):
            name = clean(h.get_text(" "))
            parent = h.find_parent(["div", "article", "li"])
            if not parent:
                continue
            ptxt = clean(parent.get_text(" "))
            if "@tudublin.ie" not in ptxt.lower() or len(name) > 70 or len(name) < 3:
                continue
            if any(b in name.lower() for b in ["contact", "school", "staff", "people", "tu dublin"]):
                continue
            link_a = parent.find("a", href=re.compile(r"\.php$"))
            prof_url = urljoin(url, link_a["href"]) if link_a else url
            key = (field, name.lower())
            if key not in seen:
                seen.add(key)
                rec = {
                    "University": "Technological University Dublin (TU Dublin)",
                    "Field": field,
                    "Category": "Faculty",
                    "Name": name,
                    "Role": "Academic Staff",
                    "Specialty": field,
                    "Profile_URL": prof_url,
                    "Source_URL": url,
                }
                records.append(rec)
                if prof_url.endswith(".php"):
                    to_fetch.append(rec)

        # Make sure any .php URLs not caught by card heading are also included
        caught_urls = {rec["Profile_URL"] for rec in records}
        for pu in prof_urls:
            if pu not in caught_urls:
                rec = {
                    "University": "Technological University Dublin (TU Dublin)",
                    "Field": field,
                    "Category": "Faculty",
                    "Name": "",
                    "Role": "Academic Staff",
                    "Specialty": field,
                    "Profile_URL": pu,
                    "Source_URL": url,
                }
                records.append(rec)
                to_fetch.append(rec)

    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(extract_tud_profile, rec["Profile_URL"]): rec for rec in to_fetch}
        for fut in as_completed(futs):
            rec = futs[fut]
            name, spec = fut.result()
            if not rec["Name"] and name:
                rec["Name"] = name
            if spec:
                rec["Specialty"] = spec

    return [r for r in records if r["Name"]]


# ---------------------------------------------------------------------------
# 4. Munster Technological University (MTU) - CS
# ---------------------------------------------------------------------------
def scrape_mtu():
    records = []
    seen = set()
    url = "https://cs.cit.ie/staff"
    r = SESSION.get(url, timeout=20)
    if r.status_code == 200:
        soup = BeautifulSoup(r.text, "lxml")
        tbl = soup.find("table")
        if tbl:
            for tr in tbl.find_all("tr")[1:]:
                tds = tr.find_all("td")
                if len(tds) < 2:
                    continue
                name = clean(tds[0].get_text(" "))
                role = clean(tds[1].get_text(" "))
                if not name or is_admin(role):
                    continue
                profile_url = url
                for a in tr.find_all("a", href=True):
                    if not a["href"].startswith("mailto:"):
                        profile_url = urljoin(url, a["href"])
                        break
                key = name.lower()
                if key not in seen:
                    seen.add(key)
                    records.append({
                        "University": "Munster Technological University (MTU)",
                        "Field": "Computer Science",
                        "Category": "Faculty",
                        "Name": name,
                        "Role": role or "Lecturer",
                        "Specialty": "Computer Science",
                        "Profile_URL": profile_url,
                        "Source_URL": url,
                    })
    return records


# ---------------------------------------------------------------------------
# 5. Technological University of the Shannon (TUS) - CS & Law
# ---------------------------------------------------------------------------
def extract_tus_profile(url: str):
    try:
        r = SESSION.get(url, timeout=15)
        if r.status_code != 200:
            return ""
        soup = BeautifulSoup(r.text, "lxml")
        for p in soup.find_all("p"):
            t = clean(p.get_text(" "))
            if len(t) > 50 and not any(b in t.lower() for b in ["cookie", "athlone campus", "university road", "copyright", "privacy"]):
                m = re.match(r"(.{25,220}?[.!?])(?:\s|$)", t)
                return m.group(1) if m else t[:220]
    except Exception:
        pass
    return ""


def scrape_tus():
    records = []
    seen = set()
    queries = [
        ("Computer Science", "https://tus.ie/staff-directory/?_sfm_department=66"),  # Computer & Software Engineering
        ("Computer Science", "https://tus.ie/staff-directory/?_sfm_department=74"),  # Information Technology
        ("Computer Science", "https://tus.ie/staff-directory/?_sfm_department=73"),  # Software Research Institute
        ("Law", "https://tus.ie/staff-directory/?_sf_s=Law"),
    ]
    for field, base_url in queries:
        for page in range(1, 5):
            url = base_url if page == 1 else f"{base_url}&sf_paged={page}"
            r = SESSION.get(url, timeout=20)
            if r.status_code != 200:
                break
            soup = BeautifulSoup(r.text, "lxml")
            cards = soup.select("a[href*='/staff-directory/']")
            found_on_page = 0
            for a in cards:
                href = a.get("href", "")
                if href.rstrip("/") == "https://tus.ie/staff-directory" or "?" in href:
                    continue
                parent = a.find_parent(["div", "article", "li"]) or a
                txt = clean(parent.get_text(" | "))
                if len(txt) > 400:
                    txt = clean(a.get_text(" | "))
                name_el = parent.find(["h2", "h3", "h4", "h5"]) or a
                name = clean(name_el.get_text(" "))
                if not name or len(name) > 70 or any(b in name.lower() for b in ["staff directory", "view profile", "read more"]):
                    continue
                # Extract role
                role = "Lecturer"
                for r_kw in ["Head of Department", "Senior Lecturer", "Assistant Lecturer", "Lecturer in Law", "Lecturer", "Professor", "Researcher", "PhD"]:
                    if r_kw.lower() in txt.lower():
                        role = r_kw
                        break
                if is_admin(txt):
                    continue
                if field == "Law" and "law" not in txt.lower():
                    continue
                key = (field, name.lower())
                if key not in seen:
                    seen.add(key)
                    found_on_page += 1
                    records.append({
                        "University": "Technological University of the Shannon (TUS)",
                        "Field": field,
                        "Category": "PhD" if "phd" in role.lower() else "Faculty",
                        "Name": name,
                        "Role": role,
                        "Specialty": field,
                        "Profile_URL": href,
                        "Source_URL": base_url,
                    })
            if found_on_page == 0:
                break

    # Enrich TUS profiles concurrently
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(extract_tus_profile, rec["Profile_URL"]): rec for rec in records}
        for fut in as_completed(futs):
            rec = futs[fut]
            spec = fut.result()
            if spec:
                rec["Specialty"] = spec
    return records


if __name__ == "__main__":
    os.makedirs("data/raw", exist_ok=True)
    all_recs = []
    for label, fn in [
        ("Galway CS", scrape_galway_cs),
        ("UL", scrape_ul),
        ("TU Dublin", scrape_tudublin),
        ("MTU CS", scrape_mtu),
        ("TUS", scrape_tus),
    ]:
        recs = fn()
        by_f = {}
        for rec in recs:
            k = (rec["Field"], rec["Category"])
            by_f[k] = by_f.get(k, 0) + 1
        print(f"{label:12s}: {len(recs):3d} records | {by_f}")
        all_recs.extend(recs)

    with open("data/raw/galway_ul_tud_mtu_tus.json", "w", encoding="utf-8") as f:
        json.dump(all_recs, f, indent=2, ensure_ascii=False)
    print(f"Total Batch 3: {len(all_recs)}")
