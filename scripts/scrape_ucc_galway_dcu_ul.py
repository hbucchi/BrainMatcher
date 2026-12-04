#!/usr/bin/env python3
"""Scraper for UCC, University of Galway, DCU, and University of Limerick (UL)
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

ADMIN_KEYWORDS = [
    "secretary", "administrator", "manager", "officer", "pa to", "assistant to",
    "coordinator", "co-ordinator", "technician", "technical officer", "support",
    "receptionist", "librarian", "clerk", "executive assistant",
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


def strip_html(html_str: str) -> str:
    if not html_str:
        return ""
    return clean(BeautifulSoup(html_str, "lxml").get_text(" "))


# ---------------------------------------------------------------------------
# 1. University College Cork (UCC)
# ---------------------------------------------------------------------------
def scrape_ucc():
    records = []
    seen = set()

    # 1a. Pure researchers JSON for Law & CS Academic Staff
    json_url = "https://www.ucc.ie/pure/pure_researchers.json"
    data = SESSION.get(json_url, timeout=30).json()
    LAW_UUID = "9e8ee9df-56ce-4fba-87ef-09d4495b658d"
    CS_UUID = "ae52ac71-426f-49be-bb1d-02c11bd265b3"

    for item in data:
        orgs = item.get("org") or []
        org_uuids = {o.get("organization_uuid") for o in orgs if isinstance(o, dict)}
        field = None
        src_url = None
        if LAW_UUID in org_uuids:
            field = "Law"
            src_url = "https://www.ucc.ie/en/law/people/"
        elif CS_UUID in org_uuids:
            field = "Computer Science"
            src_url = "https://www.ucc.ie/en/compsci/people/"
        else:
            continue

        p = item.get("person") or {}
        name = clean(f"{p.get('first_name', '')} {p.get('last_name', '')}")
        if not name:
            continue
        role = clean(p.get("title", "") or "Academic Staff")
        profile_url = p.get("profile_url", "") or src_url

        # Extract specialty from Research Interests or keywords
        specialty = ""
        for pi in (item.get("profile_info") or []):
            if isinstance(pi, dict) and "research" in (pi.get("profileInfo_type") or "").lower():
                txt = strip_html(pi.get("profileInfo_description", ""))
                if txt:
                    m = re.match(r"(.{30,220}?[.!?])(?:\s|$)", txt)
                    specialty = m.group(1) if m else txt[:220]
                    break
        if not specialty:
            kws = [
                clean(k.get("keyword_term", ""))
                for k in (item.get("keyword") or [])
                if isinstance(k, dict)
                and "supervision" not in (k.get("keyword_type") or "").lower()
                and "futures" not in (k.get("keyword_term") or "").lower()
                and k.get("keyword_term")
            ]
            if kws:
                specialty = "; ".join(dict.fromkeys(kws))[:220]

        key = (field, name.lower())
        if key not in seen:
            seen.add(key)
            records.append({
                "University": "University College Cork (UCC)",
                "Field": field,
                "Category": "Faculty",
                "Name": name,
                "Role": role,
                "Specialty": specialty or field,
                "Profile_URL": profile_url,
                "Source_URL": src_url,
            })

    # 1b. UCC Law Researchers table + Business Law Network PhDs
    law_url = "https://www.ucc.ie/en/law/people/"
    r = SESSION.get(law_url, timeout=20)
    if r.status_code == 200:
        soup = BeautifulSoup(r.text, "lxml")
        tables = soup.find_all("table")
        if len(tables) >= 3:
            for tr in tables[2].find_all("tr")[1:]:
                tds = [clean(td.get_text(" ")) for td in tr.find_all("td")]
                if len(tds) >= 2 and tds[0]:
                    raw_name = tds[0]
                    if "," in raw_name:
                        parts = [clean(x) for x in raw_name.split(",", 1)]
                        name = f"{parts[1]} {parts[0]}"
                    else:
                        name = raw_name
                    area = tds[1]
                    key = ("Law", name.lower())
                    if key not in seen:
                        seen.add(key)
                        cat = "PhD" if "phd" in area.lower() or "doctoral" in area.lower() else "Researcher"
                        records.append({
                            "University": "University College Cork (UCC)",
                            "Field": "Law",
                            "Category": cat,
                            "Name": name,
                            "Role": "Researcher" if cat == "Researcher" else "PhD Candidate",
                            "Specialty": area or "Law",
                            "Profile_URL": law_url,
                            "Source_URL": law_url,
                        })

    # UCC Business Law Network PhDs
    bln_url = "https://www.ucc.ie/en/law/research/thebusinesslawnetwork/people/"
    r_bln = SESSION.get(bln_url, timeout=15)
    if r_bln.status_code == 200:
        soup_b = BeautifulSoup(r_bln.text, "lxml")
        for li in soup_b.find_all("li"):
            txt = clean(li.get_text(" "))
            if "supervisor" in txt.lower() and ("phd" in txt.lower() or "working on" in txt.lower() or "researching" in txt.lower()):
                m_n = re.match(r"^([A-Z][a-zA-Z\s'-]{2,40}?)(?:'s PhD| is working| is researching)", txt)
                if m_n:
                    name = clean(m_n.group(1))
                    m_q = re.search(r'["“\']([^"”\']{15,200})["”\']', txt)
                    spec = clean(m_q.group(1)) if m_q else "Business Law (PhD)"
                    key = ("Law", name.lower())
                    if key not in seen:
                        seen.add(key)
                        records.append({
                            "University": "University College Cork (UCC)",
                            "Field": "Law",
                            "Category": "PhD",
                            "Name": name,
                            "Role": "PhD Student",
                            "Specialty": spec,
                            "Profile_URL": bln_url,
                            "Source_URL": bln_url,
                        })

    # 1c. UCC CS Research Staff (Table 6) and PhD Students (Table 7)
    cs_url = "https://www.ucc.ie/en/compsci/people/"
    r2 = SESSION.get(cs_url, timeout=20)
    if r2.status_code == 200:
        soup2 = BeautifulSoup(r2.text, "lxml")
        tables2 = soup2.find_all("table")
        # Table 6: Research Staff Contacts (Surname, First Name, Email, Research Centre, Position, ...)
        if len(tables2) > 6:
            for tr in tables2[6].find_all("tr")[1:]:
                tds = [clean(td.get_text(" ")) for td in tr.find_all("td")]
                if len(tds) >= 5 and (tds[0] or tds[1]):
                    name = clean(f"{tds[1]} {tds[0]}")
                    centre = tds[3]
                    pos = tds[4] or "Research Staff"
                    key = ("Computer Science", name.lower())
                    if name and key not in seen:
                        seen.add(key)
                        cat = "PhD" if "phd" in pos.lower() else "Researcher"
                        records.append({
                            "University": "University College Cork (UCC)",
                            "Field": "Computer Science",
                            "Category": cat,
                            "Name": name,
                            "Role": pos,
                            "Specialty": centre or "Computer Science",
                            "Profile_URL": cs_url,
                            "Source_URL": cs_url,
                        })
        # Table 7: PhD Students (Student Surname, Student First Name, Research Group, Location, Thesis topic/title)
        if len(tables2) > 7:
            for tr in tables2[7].find_all("tr")[1:]:
                tds = [clean(td.get_text(" ")) for td in tr.find_all("td")]
                if len(tds) >= 5 and (tds[0] or tds[1]):
                    fn = "" if tds[1] in ("-", "—") else tds[1]
                    sn = "" if tds[0] in ("-", "—") else tds[0]
                    name = clean(f"{fn} {sn}")
                    if not name:
                        continue
                    group = tds[2]
                    thesis = tds[4]
                    spec = thesis if thesis and thesis not in ("-", "—") else (group or "Computer Science (PhD)")
                    if group and thesis and group.lower() not in thesis.lower():
                        spec = f"{group}: {thesis}"
                    key = ("Computer Science", name.lower())
                    if key not in seen:
                        seen.add(key)
                        records.append({
                            "University": "University College Cork (UCC)",
                            "Field": "Computer Science",
                            "Category": "PhD",
                            "Name": name,
                            "Role": "PhD Student",
                            "Specialty": spec,
                            "Profile_URL": cs_url,
                            "Source_URL": cs_url,
                        })
    return records


# ---------------------------------------------------------------------------
# 2. University of Galway
# ---------------------------------------------------------------------------
def scrape_galway():
    records = []
    seen = set()

    # 2a. Law Academic Staff
    law_url = "https://www.universityofgalway.ie/business-public-policy-law/school-of-law/staff/theacademicteam/"
    r = SESSION.get(law_url, timeout=20)
    if r.status_code == 200:
        soup = BeautifulSoup(r.text, "lxml")
        tbl = soup.find("table")
        if tbl:
            for tr in tbl.find_all("tr")[1:]:
                tds = tr.find_all("td")
                if len(tds) < 2:
                    continue
                raw_name = clean(tds[0].get_text(" "))
                if not raw_name:
                    continue
                if "," in raw_name:
                    parts = [clean(x) for x in raw_name.split(",", 1)]
                    name = f"{parts[1]} {parts[0]}"
                else:
                    name = raw_name
                role = clean(tds[1].get_text(" ")) or "Academic Staff"
                a = tds[0].find("a", href=True)
                profile_url = urljoin(law_url, a["href"]) if a else law_url
                key = ("Law", name.lower())
                if key not in seen:
                    seen.add(key)
                    records.append({
                        "University": "University of Galway",
                        "Field": "Law",
                        "Category": "Faculty",
                        "Name": name,
                        "Role": role,
                        "Specialty": role if "law" in role.lower() else "Law",
                        "Profile_URL": profile_url,
                        "Source_URL": law_url,
                    })

    # 2b. Law PhD Students
    phd_url = "https://www.universityofgalway.ie/business-public-policy-law/school-of-law/research/phdstudents/"
    r2 = SESSION.get(phd_url, timeout=20)
    if r2.status_code == 200:
        soup2 = BeautifulSoup(r2.text, "lxml")
        tbl2 = soup2.find("table")
        if tbl2:
            for tr in tbl2.find_all("tr")[1:]:
                tds = [clean(td.get_text(" ")) for td in tr.find_all("td")]
                if len(tds) >= 3 and (tds[0] or tds[1]):
                    name = clean(f"{tds[1]} {tds[0]}")
                    area = tds[2] or "Law (Doctoral Research)"
                    sup = tds[3] if len(tds) > 3 else ""
                    spec = f"{area} (Supervisor: {sup})" if sup else area
                    key = ("Law", name.lower())
                    if name and key not in seen:
                        seen.add(key)
                        records.append({
                            "University": "University of Galway",
                            "Field": "Law",
                            "Category": "PhD",
                            "Name": name,
                            "Role": "PhD Candidate",
                            "Specialty": spec,
                            "Profile_URL": phd_url,
                            "Source_URL": phd_url,
                        })

    # 2c. Computer Science Academic Staff
    cs_url = "https://www.universityofgalway.ie/science-engineering/school-of-computer-science/people/academicstaff/"
    r3 = SESSION.get(cs_url, timeout=20)
    if r3.status_code == 200:
        soup3 = BeautifulSoup(r3.text, "lxml")
        # Each staff entry is in a block containing Dr./Prof. name and email/Research Profile link
        for block in soup3.select("div.staff, div.profile, tr, li, div.row, div.col-md-4, div.col-sm-6, div.card"):
            txt = clean(block.get_text(" "))
            if "universityofgalway.ie" not in txt.lower() and "research profile" not in txt.lower():
                continue
            if len(txt) > 500:
                continue
            # Look for heading or strong/b with Dr/Prof
            h = block.find(["h2", "h3", "h4", "h5", "strong", "b"])
            if not h:
                continue
            name = clean(h.get_text(" "))
            if not re.search(r"\b(Dr\.?|Prof\.?|Professor|Mr\.?|Ms\.?)\b", name, re.I) or len(name) > 70:
                continue
            role = "Academic Staff"
            for r_kw in ["Head of School", "Professor", "Senior Lecturer", "Associate Professor", "Assistant Professor", "Lecturer"]:
                if r_kw.lower() in txt.lower():
                    role = r_kw
                    break
            profile_url = cs_url
            for a in block.find_all("a", href=True):
                if "research.universityofgalway" in a["href"] or "personal" in a.get_text().lower() or "research profile" in a.get_text().lower():
                    profile_url = urljoin(cs_url, a["href"])
                    break
            key = ("Computer Science", name.lower())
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
                    "Source_URL": cs_url,
                })
    return records


# ---------------------------------------------------------------------------
# 3. Dublin City University (DCU)
# ---------------------------------------------------------------------------
def extract_dcu_profile_specialty(url: str) -> str:
    if not url:
        return ""
    try:
        r = SESSION.get(url, timeout=15)
        if r.status_code != 200:
            return ""
        soup = BeautifulSoup(r.text, "lxml")
        # Look for research interests or expertise in DCU profile
        for h in soup.find_all(["h2", "h3", "h4", "div", "span"]):
            ht = clean(h.get_text())
            if ht.lower() in ("research interests", "expertise", "research areas", "about"):
                nxt = h.find_next_sibling()
                if nxt:
                    t = clean(nxt.get_text(" "))
                    if 10 < len(t) < 300:
                        return t[:220]
        # Fallback: first paragraph inside main content mentioning research
        for p in soup.find_all("p"):
            t = clean(p.get_text(" "))
            if any(w in t.lower() for w in ["research interests", "research focuses", "specialises in", "expertise in", "works on"]):
                if 20 < len(t) < 400:
                    m = re.match(r"(.{25,220}?[.!?])(?:\s|$)", t)
                    return m.group(1) if m else t[:220]
    except Exception:
        pass
    return ""


def scrape_dcu():
    records = []
    seen = set()

    for field, url in [
        ("Law", "https://www.dcu.ie/lawandgovernment/people-law-and-government"),
        ("Computer Science", "https://www.dcu.ie/computing/people"),
    ]:
        r = SESSION.get(url, timeout=20)
        if r.status_code != 200:
            continue
        soup = BeautifulSoup(r.text, "lxml")
        tbl = soup.find("table")
        if not tbl:
            continue
        for tr in tbl.find_all("tr")[1:]:
            tds = tr.find_all("td")
            if len(tds) < 3:
                continue
            name = clean(tds[0].get_text(" "))
            role = clean(tds[2].get_text(" "))
            if not name or is_admin(role):
                continue
            a = tds[0].find("a", href=True)
            profile_url = urljoin(url, a["href"]) if a else url
            cat = "PhD" if "phd" in role.lower() or "doctoral" in role.lower() else (
                "Researcher" if "postdoc" in role.lower() or "research fellow" in role.lower() else "Faculty"
            )
            key = (field, name.lower())
            if key not in seen:
                seen.add(key)
                records.append({
                    "University": "Dublin City University (DCU)",
                    "Field": field,
                    "Category": cat,
                    "Name": name,
                    "Role": role or "Academic Staff",
                    "Specialty": "",
                    "Profile_URL": profile_url,
                    "Source_URL": url,
                })

    # Enrich DCU faculty specialties concurrently
    to_enrich = [rec for rec in records if rec["Profile_URL"] != rec["Source_URL"]]
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(extract_dcu_profile_specialty, rec["Profile_URL"]): rec for rec in to_enrich}
        for fut in as_completed(futs):
            rec = futs[fut]
            spec = fut.result()
            rec["Specialty"] = spec or rec["Role"]
    for rec in records:
        if not rec["Specialty"]:
            rec["Specialty"] = rec["Role"]

    # DCU Law Postgraduate Research Students
    phd_url = "https://www.dcu.ie/lawandgovernment/postgraduate-research-students-law-and-government"
    r_phd = SESSION.get(phd_url, timeout=20)
    if r_phd.status_code == 200:
        soup_p = BeautifulSoup(r_phd.text, "lxml")
        # Each student is often in accordion/heading + body with topic
        for h in soup_p.find_all(["h3", "h4", "button", "a"]):
            if "accordion" in " ".join(h.get("class", [])).lower() or h.name in ("h3", "h4"):
                name = clean(h.get_text(" "))
                # Check if looks like a person's name (2-5 words, title case, not nav)
                if 2 <= len(name.split()) <= 5 and re.match(r"^[A-ZÁÉÍÓÚ][a-zA-ZáéíóúÁÉÍÓÚ'-]+(?:\s+[A-ZÁÉÍÓÚa-z'-]+){1,4}$", name):
                    if any(bad in name.lower() for bad in ["postgraduate", "research", "school of", "dublin city", "quick links", "useful", "contact", "study", "faculty", "law and government"]):
                        continue
                    nxt = h.find_next_sibling(["div", "p"])
                    topic = clean(nxt.get_text(" "))[:220] if nxt else "Law & Government (PhD)"
                    key = ("Law", name.lower())
                    if key not in seen:
                        seen.add(key)
                        records.append({
                            "University": "Dublin City University (DCU)",
                            "Field": "Law",
                            "Category": "PhD",
                            "Name": name,
                            "Role": "PhD Student",
                            "Specialty": topic or "Law & Government (PhD)",
                            "Profile_URL": phd_url,
                            "Source_URL": phd_url,
                        })
    return records


# ---------------------------------------------------------------------------
# 4. University of Limerick (UL)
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
        for art in soup.find_all("article"):
            txt = clean(art.get_text(" | "))
            if "UL Home" in txt or len(txt) > 600:
                continue
            # Format: "Name | Role | ... | Research Profile"
            h = art.find(["h2", "h3", "h4"])
            raw = clean(h.get_text(" ")) if h else ""
            if "|" in raw:
                parts = [clean(x) for x in raw.split("|", 1)]
                name, role = parts[0], parts[1]
            else:
                parts = [clean(x) for x in txt.split("|")]
                name = parts[0] if parts else ""
                role = parts[1] if len(parts) > 1 else "Academic Staff"
            if not name or len(name) > 70 or is_admin(role):
                continue
            if role.lower() in ("research profile", "image"):
                role = "Academic Staff"
            profile_url = url
            for a in art.find_all("a", href=True):
                if "pure.ul.ie" in a["href"] or "/staff/" in a["href"] or "dr-" in a["href"]:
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


if __name__ == "__main__":
    os.makedirs("data/raw", exist_ok=True)
    all_recs = []
    for label, fn in [
        ("UCC", scrape_ucc),
        ("Galway", scrape_galway),
        ("DCU", scrape_dcu),
        ("UL", scrape_ul),
    ]:
        recs = fn()
        by_f = {}
        for rec in recs:
            k = (rec["Field"], rec["Category"])
            by_f[k] = by_f.get(k, 0) + 1
        print(f"{label:10s}: {len(recs):3d} records | {by_f}")
        all_recs.extend(recs)

    with open("data/raw/ucc_galway_dcu_ul.json", "w", encoding="utf-8") as f:
        json.dump(all_recs, f, indent=2, ensure_ascii=False)
    print(f"Total UCC+Galway+DCU+UL: {len(all_recs)}")
