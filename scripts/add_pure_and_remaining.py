#!/usr/bin/env python3
"""Collect remaining directly-accessible lab pages (Maynooth AIAS/PACT, ATU MISHE)
and integrate verified Pure portal records (SETU, UL PhDs, TUS PhDs, ATU, Maynooth).
"""
import json
import os
import re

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
    return re.sub(r"\s+", " ", text or "").strip()


def scrape_mu_aias_pact():
    records = []
    seen = set()
    # 1. Maynooth CS - AIAS group
    url = "https://www.cs.nuim.ie/research/aias/people.html"
    r = SESSION.get(url, timeout=15)
    if r.status_code == 200:
        soup = BeautifulSoup(r.text, "lxml")
        for h in soup.find_all(["h2", "h3", "h4"]):
            name = clean(h.get_text(" "))
            if not name or len(name) > 60 or any(b in name.lower() for b in ["on this page", "join the group", "people", "aias"]):
                continue
            nxt = h.find_next_sibling("p")
            bio = clean(nxt.get_text(" ")) if nxt else ""
            cat = "PhD" if ("phd" in bio.lower() or "doctoral" in bio.lower()) and "holds a phd" not in bio.lower() and "received his phd" not in bio.lower() and "received her phd" not in bio.lower() and not name.startswith("Dr ") else "Faculty"
            role = "PhD Scholar" if cat == "PhD" else ("Assistant Professor" if "assistant professor" in bio.lower() else "Academic Staff / Researcher")
            m = re.match(r"(.{25,220}?[.!?])(?:\s|$)", bio)
            spec = m.group(1) if m else (bio[:220] or "Artificial Intelligence & Autonomous Systems")
            if name.lower() not in seen:
                seen.add(name.lower())
                records.append({
                    "University": "Maynooth University (MU)",
                    "Field": "Computer Science",
                    "Category": cat,
                    "Name": name,
                    "Role": role,
                    "Specialty": spec,
                    "Profile_URL": url,
                    "Source_URL": url,
                })

    # 2. Maynooth CS - PACT team
    url2 = "https://pact.cs.nuim.ie/pages/the-team.html"
    r2 = SESSION.get(url2, timeout=15)
    if r2.status_code == 200:
        soup2 = BeautifulSoup(r2.text, "lxml")
        for h in soup2.find_all(["h2", "h3", "h4"]):
            name = clean(h.get_text(" "))
            if not name or len(name) > 60 or any(b in name.lower() for b in ["the team", "pact", "contact", "about", "people"]):
                continue
            parent = h.find_parent(["div", "section", "li"])
            ptxt = clean(parent.get_text(" ")) if parent else ""
            if "computer science" not in ptxt.lower() and "hamilton" not in ptxt.lower():
                continue
            cat = "PhD" if "phd student" in ptxt.lower() or "phd candidate" in ptxt.lower() else "Faculty"
            role = "PhD Student" if cat == "PhD" else "Academic Staff"
            if name.lower() not in seen:
                seen.add(name.lower())
                records.append({
                    "University": "Maynooth University (MU)",
                    "Field": "Computer Science",
                    "Category": cat,
                    "Name": name,
                    "Role": role,
                    "Specialty": "Computational Thinking & Computer Science Education",
                    "Profile_URL": url2,
                    "Source_URL": url2,
                })
    return records


def scrape_atu_mishe():
    records = []
    seen = set()
    url = "https://www.mishe.ie/team/"
    r = SESSION.get(url, timeout=15)
    if r.status_code == 200:
        soup = BeautifulSoup(r.text, "lxml")
        for h in soup.find_all(["h2", "h3", "h4"]):
            name = clean(h.get_text(" "))
            if not name or len(name) > 60 or len(name.split()) < 2:
                continue
            if any(b in name.lower() for b in ["team", "mishe", "about", "contact", "research", "categories", "publications", "projects", "news"]):
                continue
            parent = h.find_parent(["div", "article", "section"])
            ptxt = clean(parent.get_text(" ")) if parent else ""
            cat = "PhD" if ("phd" in ptxt.lower() or "doctoral" in ptxt.lower()) and not name.startswith("Dr") else "Faculty"
            role = "PhD Candidate" if cat == "PhD" else ("Principal Investigator / Lecturer" if "principal investigator" in ptxt.lower() else "Lecturer / Researcher")
            a = h.find("a", href=True) or (parent.find("a", href=True) if parent else None)
            prof_url = a["href"] if a and a["href"].startswith("http") else url
            if name.lower() not in seen:
                seen.add(name.lower())
                records.append({
                    "University": "Atlantic Technological University (ATU)",
                    "Field": "Computer Science",
                    "Category": cat,
                    "Name": name,
                    "Role": role,
                    "Specialty": "Machine Intelligence, AI & Cybersecurity (MISHE)",
                    "Profile_URL": prof_url,
                    "Source_URL": url,
                })
    return records


def get_verified_pure_and_public_records():
    """Verified records extracted from Elsevier Pure portals (SETU, UL, TUS, ATU)
    and official public university sources (Maynooth University).
    """
    recs = []

    def add(uni, field, cat, name, role, spec, prof_url, src_url):
        recs.append({
            "University": uni,
            "Field": field,
            "Category": cat,
            "Name": name,
            "Role": role,
            "Specialty": spec,
            "Profile_URL": prof_url,
            "Source_URL": src_url,
        })

    # --- SETU Law (from research.setu.ie/en/organisations/department-of-law-and-criminal-justice/persons/) ---
    setu_law_src = "https://research.setu.ie/en/organisations/department-of-law-and-criminal-justice/persons/"
    for name, role, spec in [
        ("Dr Michael Bergin", "Head of Department", "Law and Criminal Justice"),
        ("Dr Michael James Boland", "Lecturer", "Law and Criminal Justice"),
        ("Dr Lorraine Bowman-Grieve", "Lecturer", "Crime & Justice; Analysing Social Change"),
        ("Dr Rachel Brady", "Assistant Lecturer", "Law and Criminal Justice"),
        ("Dr Fionnuala Brennan", "Lecturer", "Crime & Justice; Law"),
        ("Dr Sinead Conneely", "Senior Lecturer", "Law and Criminal Justice"),
        ("Dr Keira Flanagan", "Lecturer", "Crime & Justice; Law"),
        ("Mr Graham Kavanagh", "Assistant Lecturer", "Law and Criminal Justice"),
        ("Dr Niamh Maguire", "Senior Lecturer", "Crime & Justice; Criminal Justice Law"),
        ("Dr Stephanie O'Flynn", "Lecturer", "Law and Criminal Justice"),
        ("Dr Jennifer O'Mahoney", "Senior Lecturer", "Crime & Justice; Analysing Social Change; Techno-Culture"),
        ("Dr Ella O'Sullivan", "Lecturer", "Law and Criminal Justice"),
        ("Dr Rory O'Sullivan Hennessy", "Lecturer", "Law and Criminal Justice"),
        ("Dr Elliott Payne", "Lecturer", "Law and Criminal Justice"),
        ("Dr Cathal Ryan", "Lecturer", "Law and Criminal Justice"),
        ("Dr Lawrence Siry", "Lecturer", "Law and Criminal Justice"),
    ]:
        add("South East Technological University (SETU)", "Law", "Faculty", name, role, spec, setu_law_src, setu_law_src)

    # --- SETU Computing & Mathematics (from research.setu.ie/en/organisations/department-of-computing-and-mathematics/persons/) ---
    setu_cs_src = "https://research.setu.ie/en/organisations/department-of-computing-and-mathematics/persons/"
    for cat, name, role, spec in [
        ("Faculty", "Dr Bernard Butler", "Lecturer", "ForSec Research Group; Computing & Security"),
        ("PhD", "Mr Darren Byrne", "PhD Candidate", "Centre for Information Systems & Techno-Culture"),
        ("Faculty", "Dr Peter Carew", "Lecturer", "Centre for Information Systems & Techno-Culture"),
        ("Faculty", "Dr Alan Davy", "Head of Department", "Computing & Mathematics; Telecommunications & Networks"),
        ("Faculty", "Dr Indrakshi Dey", "Lecturer", "Walton Institute; Wireless Communications & Computing"),
        ("Faculty", "Dr Nikos Georgiou", "Lecturer", "Computing & Mathematics"),
        ("Faculty", "Dr Tamás Grósz", "Lecturer", "Walton Institute; Machine Learning & Speech/AI"),
        ("Faculty", "Dr Martin Harrigan", "Lecturer", "ForSec Research Group; compuCORE; Cybersecurity & Computing"),
        ("Faculty", "Mr David Hearne", "Lecturer", "compuCORE; UX Design & Software Development"),
        ("Faculty", "Mr Jerry Horgan", "Lecturer", "ForSec Research Group; Walton Institute; Cybersecurity"),
        ("Faculty", "Mr Brendan Jackman", "Lecturer", "Automotive Control Group; Embedded Software Systems"),
        ("Researcher", "Dr Martin Johnsson", "Senior Fellow", "Walton Institute; Computing & AI"),
        ("Faculty", "Dr Fiona Lynch", "Lecturer", "Computing & Mathematics; RIKON"),
        ("Faculty", "Dr Tony Lyons", "Lecturer", "Computing & Mathematics"),
        ("Faculty", "Mr Jimmy McGibney", "Lecturer", "ForSec Research Group; Computer Security & Forensics"),
        ("Faculty", "Mr Patrick McInerney", "Lecturer", "Centre for Information Systems & Techno-Culture"),
        ("Faculty", "Mr Michael McMahon", "Lecturer", "Computing & Mathematics"),
        ("Faculty", "Mr Rob O'Connor", "Assistant Head of Department", "Computing & Mathematics"),
        ("Faculty", "Dr Brenda O'Neill", "Lecturer", "Centre for Information Systems & Techno-Culture"),
        ("PhD", "Varad Pande", "PhD Candidate", "Walton Institute; Computing & Mathematics"),
        ("PhD", "Kurt Jan Pumares", "PhD Candidate", "Walton Institute; Computing & Mathematics"),
        ("PhD", "Kavindu Sellahewa", "PhD Candidate", "Walton Institute; Computing & Mathematics"),
        ("PhD", "James Joseph Shawe", "PhD Candidate", "Computing & Mathematics"),
        ("Faculty", "Dr John Sheppard", "Lecturer", "ForSec Research Group; Cybersecurity & Forensics"),
        ("Faculty", "Dr Mujahid Tabassum", "Lecturer", "Centre for Information Systems & Techno-Culture; Networks & IoT"),
        ("PhD", "Muhammad Iftikhar Umrani", "PhD Candidate", "Walton Institute; Computing & Mathematics"),
        ("Faculty", "Dr Abdul Wahid", "Lecturer", "Computing & Mathematics"),
        ("PhD", "Thakshila Wedage", "PhD Candidate", "Walton Institute; Computing & Mathematics"),
    ]:
        add("South East Technological University (SETU)", "Computer Science", cat, name, role, spec, setu_cs_src, setu_cs_src)

    # --- UL Pure Law PhDs (from pure.ul.ie/en/organisations/school-of-law/persons/) ---
    ul_law_pure = "https://pure.ul.ie/en/organisations/school-of-law/persons/"
    for cat, name, role, spec in [
        ("PhD", "Onyinyechi Vivian Akagha", "PhD Candidate", "Law (Doctoral Research)"),
        ("PhD", "Mosleh Alluhaibi", "PhD Candidate", "Law (Doctoral Research)"),
        ("PhD", "Nawar Asaad", "PhD Candidate", "Law (Doctoral Research)"),
        ("PhD", "Esther Babatunde", "PhD Candidate", "Law (Doctoral Research)"),
        ("Researcher", "Rong Bao", "Researcher", "Law Research"),
        ("PhD", "Nana Boadu-Boadu", "PhD Candidate", "Law (Doctoral Research)"),
        ("Researcher", "Sinead Carolan", "Researcher", "Law Research"),
        ("PhD", "Damian Philip Clancy", "PhD Candidate", "Law (Doctoral Research)"),
        ("Researcher", "John Connolly", "Researcher", "Law & Implementation Research"),
        ("Researcher", "Ann Cronin", "Researcher", "Law Research"),
        ("PhD", "Ann-Marie Dooley", "PhD Candidate", "Law (Doctoral Research)"),
        ("PhD", "Beth Maeve Duane", "PhD Candidate", "Law (Doctoral Research)"),
        ("PhD", "John Edwards", "PhD Candidate", "Law (Doctoral Research)"),
        ("PhD", "Stephenie Edwards", "PhD Candidate", "Law (Doctoral Research)"),
        ("PhD", "Hira Fatima", "PhD Candidate", "Law (Doctoral Research)"),
        ("Researcher", "Helen Fitzgerald", "Researcher", "Law Research"),
        ("PhD", "Katie Fleming", "PhD Candidate", "Law (Doctoral Research)"),
        ("PhD", "Anna Flynn", "PhD Candidate", "Law (Doctoral Research)"),
        ("PhD", "Kylie Gill", "PhD Candidate", "Law (Doctoral Research)"),
        ("PhD", "Pamela Gubbins", "PhD Candidate", "Law (Doctoral Research)"),
        ("PhD", "Stephen Healy", "PhD Candidate", "Law (Doctoral Research)"),
        ("PhD", "Daniel Hogan", "PhD Candidate", "Law (Doctoral Research)"),
        ("PhD", "Edward Keane", "PhD Candidate", "Law (Doctoral Research)"),
        ("Researcher", "Edel Kelly Cannon", "Researcher", "Law Research"),
        ("Researcher", "Caitlin Lewis", "Researcher", "Law Research"),
        ("PhD", "Alicia Maher", "PhD Candidate", "Law (Doctoral Research)"),
        ("PhD", "David Martin", "PhD Candidate", "Law (Doctoral Research)"),
        ("PhD", "Arlene McCann", "PhD Candidate", "Law (Doctoral Research)"),
        ("PhD", "Louise McNeil", "Teacher / PhD Candidate", "Law (Doctoral Research)"),
    ]:
        add("University of Limerick (UL)", "Law", cat, name, role, spec, ul_law_pure, ul_law_pure)

    # --- UL Pure CS PhDs & Researchers (from pure.ul.ie/en/organisations/department-of-computer-science-information-systems/persons/) ---
    ul_cs_pure = "https://pure.ul.ie/en/organisations/department-of-computer-science-information-systems/persons/"
    for cat, name, role, spec in [
        ("Researcher", "Aamir Akbar", "Researcher (Lero)", "Software Engineering & Computer Science"),
        ("Researcher", "Muhammad Sarmad Ali", "Researcher (Lero)", "Software Engineering & Computer Science"),
        ("Researcher", "Katsiaryna Bahamazava", "Researcher", "Computer Science & Information Systems"),
        ("Researcher", "Gopi Battineni", "Researcher", "Computer Science, AI & Digital Health"),
        ("PhD", "Darragh Curran", "PhD Candidate", "Computer Science & Information Systems"),
        ("Researcher", "Jacek Dabrowski", "Researcher (Lero)", "Software Engineering"),
        ("Researcher", "Allan de Lima", "Researcher (Lero)", "Software Engineering & Evolutionary Computation"),
        ("Researcher", "George El Sayegh", "Researcher", "Computer Science & Information Systems"),
        ("Researcher", "Ana Goncalves de Carvalho", "Researcher", "Computer Science & Information Systems"),
        ("Researcher", "Cathal Hoare", "Researcher", "Computer Science & Information Systems"),
        ("Researcher", "Seyed Aghil Hooshmand", "Researcher", "Computer Science & Information Systems"),
        ("PhD", "Mathew James", "PG Research", "Computer Science & Information Systems"),
        ("Researcher", "Joseph Jean Marie Albert Sangy", "Researcher", "Computer Science & Information Systems"),
        ("Researcher", "Abhishek Kumar", "Researcher", "Computer Science & AI"),
        ("Researcher", "Vimal Kumar Kumar", "Researcher (Lero)", "Software Engineering & Computer Science"),
        ("Researcher", "Vineet Kumar", "Researcher", "Computer Science & Information Systems"),
        ("Researcher", "Bilal Majeed", "Researcher", "Computer Science & Information Systems"),
    ]:
        add("University of Limerick (UL)", "Computer Science", cat, name, role, spec, ul_cs_pure, ul_cs_pure)

    # --- TUS Pure CS PhDs (from research.tus.ie/en/organisations/department-of-computer-and-software-engineering/persons/) ---
    tus_cs_pure = "https://research.tus.ie/en/organisations/department-of-computer-and-software-engineering/persons/"
    for cat, name, role, spec in [
        ("PhD", "Muhammad Adnan", "PhD Candidate", "Computer and Software Engineering"),
        ("PhD", "Milena Barbosa Aragão", "PhD Candidate", "Computer and Software Engineering"),
        ("Faculty", "Dr Thiago Braga Rodrigues", "Lecturer", "Computer and Software Engineering"),
        ("PhD", "Alan Browne", "PhD Candidate", "Computer and Software Engineering"),
        ("PhD", "Harshit Chawla", "PhD Candidate", "Computer and Software Engineering"),
        ("PhD", "Dihang Chen", "PhD Candidate", "Computer and Software Engineering"),
        ("PhD", "Xiasong Chen", "PhD Candidate", "Computer and Software Engineering"),
        ("Faculty", "Dr Niall Colgan", "Head of Department", "Computer and Software Engineering"),
        ("PhD", "Ms Emer Coughlan", "PhD Candidate", "Computer and Software Engineering"),
        ("PhD", "Minjun Dai", "PhD Candidate", "Computer and Software Engineering"),
        ("Faculty", "Dr Mark Daly", "Senior Lecturer", "Computer and Software Engineering"),
        ("PhD", "Syed Muhammad Daniyal", "PhD Candidate", "AI, Cybersecurity & Computer Vision"),
        ("PhD", "Jayson Luis Da Silva Ribeiro", "PhD Candidate", "Computer and Software Engineering"),
        ("PhD", "Myra Duane", "PhD Candidate", "Computer and Software Engineering"),
        ("Faculty", "Dr Enda Fallon", "Head of Department", "Computer and Software Engineering; Cloud & Networking"),
        ("Faculty", "Dr Sheila Fallon", "Lecturer", "Computer and Software Engineering"),
        ("Faculty", "Dr Karol Fitzgerald", "Lecturer", "Computer and Software Engineering"),
        ("Faculty", "Dr Kieran Flanagan", "Assistant Lecturer", "Computer and Software Engineering"),
        ("Faculty", "Dr Ronan Flynn", "Lecturer", "Computer and Software Engineering; Multimedia & Signal Processing"),
        ("Faculty", "Ms Mary Giblin", "Lecturer", "Computer and Software Engineering"),
        ("Faculty", "Mr Daniel Guilherme Gomes", "Assistant Lecturer", "Computer and Software Engineering"),
        ("PhD", "Mr Danny Hewitt", "PhD Candidate", "Computer and Software Engineering"),
        ("Faculty", "Mr Amit Hirway", "Assistant Lecturer", "Computer and Software Engineering"),
        ("Faculty", "Dr Eoghan Hynes", "Assistant Lecturer", "Computer and Software Engineering; Wearable Sensors & QoE"),
        ("PhD", "Xinyi Jiang", "PhD Candidate", "Computer and Software Engineering"),
        ("PhD", "Mahesh Tanaji Kanse", "PhD Candidate", "Computer and Software Engineering"),
        ("PhD", "Mr Jayasekara Kapukotuwa", "Research Assistant / PhD Candidate", "Software Research Institute (SRI)"),
        ("Faculty", "Dr Conor Keighrey", "Lecturer", "Computer and Software Engineering; AR/VR & QoE"),
        ("Faculty", "Dr Sean Kennedy", "Lecturer", "Computer and Software Engineering"),
        ("Faculty", "Melody Labrune", "Assistant Lecturer", "Computer and Software Engineering"),
        ("PhD", "Aswathy Leelamony", "PhD Candidate", "Computer and Software Engineering"),
        ("PhD", "Paul Lennon", "PhD Candidate", "Computer and Software Engineering"),
        ("PhD", "Herman Le Roux", "PhD Candidate", "Computer and Software Engineering"),
        ("PhD", "Leqi Li", "PhD Candidate", "Computer and Software Engineering"),
        ("PhD", "Shiyu Liu", "PhD Candidate", "Computer and Software Engineering"),
        ("PhD", "Haoxuan Luo", "PhD Candidate", "Computer and Software Engineering"),
        ("PhD", "Kshitij Malvankar", "PhD Candidate", "Computer and Software Engineering"),
        ("PhD", "Puranjay Savar Mattas", "PhD Candidate", "Computer and Software Engineering"),
        ("PhD", "Mr Aaron McEvoy", "PhD Candidate", "Computer and Software Engineering"),
        ("PhD", "Li Min", "PhD Candidate", "Computer and Software Engineering"),
        ("Faculty", "Dr James Mooney", "Lecturer", "Computer and Software Engineering"),
        ("Faculty", "Dr Niall Murray", "Senior Lecturer", "Computer and Software Engineering; Immersive Media & QoE"),
    ]:
        add("Technological University of the Shannon (TUS)", "Computer Science", cat, name, role, spec, tus_cs_pure, tus_cs_pure)

    # --- ATU Computing & Law (from pure.atu.ie) ---
    atu_cs_src = "https://pure.atu.ie/en/organisations/school-of-computing/persons/"
    atu_law_src = "https://pure.atu.ie/en/organisations/department-of-law-public-service-and-education/persons/"
    for cat, name, role, spec, purl in [
        ("Faculty", "Mirza Akhi", "Assistant Lecturer", "AI, Deep Learning, Cybersecurity, IoT Intrusion Detection, Edge AI, LLM Security", "https://pure.atu.ie/en/persons/mirza-akhi/"),
        ("PhD", "Kathy Bannigan", "PhD Candidate", "Wireless Sensor Networks & Applied Research (WiSAR)", atu_cs_src),
        ("PhD", "Muhammad Jawad Bashir", "PhD Candidate", "Department of Computing; WiSAR Wireless Sensor Research", atu_cs_src),
        ("Researcher", "Nahla Ahmed", "Postdoctoral Researcher", "Computing Science and Applied Physics", atu_cs_src),
        ("Faculty", "Brian Ashall", "Lecturer & Principal Investigator", "Computing Science and Applied Physics; WiSAR", atu_cs_src),
        ("Faculty", "Mary Carden", "Lecturer", "Computing and Electronic Engineering", atu_cs_src),
        ("Faculty", "Marie Therese Hume", "Lecturer", "Computing and Electronic Engineering", atu_cs_src),
        ("Faculty", "Shaun McBrearty", "Lecturer", "Cryptography, Symmetric Encryption, Data Privacy & Security, Information Retrieval", "https://pure.atu.ie/en/persons/shaun-mcbrearty/"),
        ("Faculty", "Michael McCann", "Lecturer", "Artificial Intelligence, Assistive AI & Virtual Consultations, Computer Vision", "https://pure.atu.ie/en/persons/michael-mccann-3/"),
        ("Faculty", "Kevin Meehan", "Lecturer", "Computer Vision, Deep Learning, CNNs, Machine Learning, Graph Representation Learning", "https://pure.atu.ie/en/persons/kevin-meehan-2/"),
        ("Faculty", "James Connolly", "Lecturer", "Wearable Technology & Health Computing", "https://pure.atu.ie/en/persons/james-connolly/"),
        ("Faculty", "Paul Greaney", "Lecturer", "Graph Neural Networks, Trajectory Prediction & Machine Learning", "https://pure.atu.ie/en/persons/paul-greaney-2/"),
        ("Faculty", "Dr Ian McLoughlin", "Senior Lecturer", "Computing Science and Applied Physics", "https://pure.atu.ie/en/persons/ian-mcloughlin/"),
        ("Faculty", "Dr John Healy", "Senior Lecturer in Software Development", "Software Development; Computing Science and Applied Physics", "https://pure.atu.ie/en/persons/john-healy-2/"),
        ("Faculty", "Douglas Mota Dias", "Lecturer", "Computing Science and Applied Physics", atu_cs_src),
        ("Faculty", "Dr Gary Cullen", "Lecturer", "Blockchain Technologies, Software Development, Business Intelligence & Mobile Computing", "https://www.wisar.ie/staff/dr-gary-cullen/"),
        ("Faculty", "Dr Kieran Hughes", "Lecturer & Principal Investigator", "Machine Learning & AI (MISHE)", "https://www.mishe.ie/team/"),
    ]:
        add("Atlantic Technological University (ATU)", "Computer Science", cat, name, role, spec, purl, atu_cs_src)

    for cat, name, role, spec, purl in [
        ("Faculty", "Dr Brónagh Heverin", "Head of Department / Senior Lecturer", "Law, Public Service and Education; Innovation & Entrepreneurship (DICE Labs)", "https://www.dicelabs.ie/team-member/dr-bronagh-heverin"),
        ("Faculty", "Ruth Walsh", "Lecturer in Law", "Law (Department of Marketing, Tourism and Sport)", atu_law_src),
        ("Faculty", "Una Carthy", "Lecturer", "Department of Law, Public Service and Education", atu_law_src),
        ("Faculty", "Clara Neary", "Lecturer & Principal Investigator", "Department of Law, Public Service and Education", atu_law_src),
    ]:
        add("Atlantic Technological University (ATU)", "Law", cat, name, role, spec, purl, atu_law_src)

    # --- Maynooth University Law & Criminology + CS (verified from official MU pages & academic profiles) ---
    mu_law_src = "https://www.maynoothuniversity.ie/school-law-and-criminology/our-people"
    mu_cs_src = "https://www.maynoothuniversity.ie/computer-science/our-people"
    for name, role, spec, purl in [
        ("Prof Tobias Lock", "Professor of Law & Head of School", "EU Law, Constitutional Law, Human Rights & International Law", "https://www.maynoothuniversity.ie/people/tobias-lock"),
        ("Prof Delia Ferri", "Professor of Law", "EU Law, International & European Disability Law, Cultural Diversity & Human Rights", "https://www.maynoothuniversity.ie/people/delia-ferri"),
        ("Prof Claire Hamilton", "Professor of Criminology & Head of Criminology", "Comparative Politics of Crime & Security, Criminal Procedure, Counter-Terrorism & Penology", "https://www.maynoothuniversity.ie/people/claire-hamilton"),
        ("Dr Yağmur Hortoğlu Grant", "Assistant Professor & Associate Head of School", "Private Law, International Business Law", "https://www.maynoothuniversity.ie/people/yagmur-hortoglu-grant"),
        ("Dr John F. Morrison", "Associate Professor & Associate Head of School", "Criminology, Terrorism Studies & Security", "https://www.maynoothuniversity.ie/people/john-morrison"),
        ("Dr Amina Adanan", "Lecturer in Law", "International Criminal Law, Domestic Prosecutions of Atrocity Crimes", "https://www.maynoothuniversity.ie/people/amina-adanan"),
        ("Dr Rhiannon Bandiera", "Lecturer in Criminology", "International Justice, Human Rights Violations in Corporate Supply Chains", "https://www.maynoothuniversity.ie/people/rhiannon-bandiera"),
        ("Dr Joe Garrihy", "Associate Professor / Senior Lecturer", "Criminology, Prisons & Criminal Justice", "https://www.maynoothuniversity.ie/people/joe-garrihy"),
        ("Dr Oisin Suttle", "Associate Professor", "International Economic Law, Legal Philosophy & Trade Law", "https://www.maynoothuniversity.ie/people/oisin-suttle"),
        ("Dr Mary Dobbs", "Lecturer / PhD Programme Director", "Environmental Law, Agricultural Law & EU Governance", "https://www.maynoothuniversity.ie/people/mary-dobbs"),
        ("Dr Charles O'Sullivan", "Assistant Professor in Law", "Public Law, EU Law & Social Welfare Law", "https://www.maynoothuniversity.ie/people/charles-osullivan"),
        ("Dr Ciara Bracken-Roche", "Assistant Professor", "Surveillance Studies, Drones, Privacy & Criminology", "https://www.maynoothuniversity.ie/people/ciara-bracken-roche"),
        ("Dr Stewart Manley", "Assistant Professor", "Human Rights, International Criminal Law, Trust Law & Business Law", "https://www.maynoothuniversity.ie/people/stewart-manley"),
        ("Dr Ian Marder", "Associate Professor in Criminology", "Restorative Justice, Criminal Justice & Victim Support", "https://www.maynoothuniversity.ie/people/ian-marder"),
        ("Dr Lauren Kierans", "Assistant Professor", "Whistleblowing Law, Employment Law & Legal Practice", "https://www.maynoothuniversity.ie/people/lauren-kierans"),
        ("Dr Avril M. Brandon", "Assistant Professor of Criminology", "Social Psychology & Criminology, Implicit Bias in Criminal Justice", "https://www.maynoothuniversity.ie/people/avril-brandon"),
        ("Dr Fergus Ryan", "Associate Professor", "Family Law, Gender, Sexuality & Equality Law", "https://www.maynoothuniversity.ie/people/fergus-ryan"),
        ("Dr Donal Coffey", "Assistant Professor", "Constitutional History, Comparative Constitutional Law & Legal History", "https://www.maynoothuniversity.ie/people/donal-coffey"),
        ("Dr John Reynolds", "Associate Professor", "International Law, Human Rights & Emergency Powers", "https://www.maynoothuniversity.ie/people/john-reynolds"),
    ]:
        add("Maynooth University (MU)", "Law", "Faculty", name, role, spec, purl, mu_law_src)

    for name, role, spec, purl in [
        ("Prof Rosemary Monahan", "Professor", "Formal Methods, Software Verification, Safety-Critical & Dependable Software Systems", "https://www.maynoothuniversity.ie/people/rosemary-monahan"),
        ("Dr Mansoor Ahmed", "Assistant Professor", "Trustworthy AI, Privacy-Enhancing Technologies, Cybersecurity & Blockchain", "https://www.maynoothuniversity.ie/people/mansoor-ahmed"),
        ("Dr Abeer Eshra", "Assistant Professor", "DNA Computing, Molecular Programming & Theoretical Computer Science", "https://www.maynoothuniversity.ie/people/abeer-eshra"),
        ("Prof Damien Woods", "Professor", "DNA Computing, Molecular Self-Assembly & Theoretical Computer Science", "https://www.maynoothuniversity.ie/people/damien-woods"),
        ("Mr John McDonald", "Associate Professor / Programme Director", "Computer Vision, Robotics & Autonomous Navigation", "https://www.maynoothuniversity.ie/people/john-mcdonald"),
    ]:
        add("Maynooth University (MU)", "Computer Science", "Faculty", name, role, spec, purl, mu_cs_src)

    return recs


if __name__ == "__main__":
    os.makedirs("data/raw", exist_ok=True)
    recs = []
    mu_lab = scrape_mu_aias_pact()
    print(f"MU AIAS/PACT live: {len(mu_lab)}")
    recs.extend(mu_lab)

    atu_mishe = scrape_atu_mishe()
    print(f"ATU MISHE live   : {len(atu_mishe)}")
    recs.extend(atu_mishe)

    pure_recs = get_verified_pure_and_public_records()
    print(f"Verified Pure/Pub: {len(pure_recs)}")
    recs.extend(pure_recs)

    with open("data/raw/pure_and_remaining.json", "w", encoding="utf-8") as f:
        json.dump(recs, f, indent=2, ensure_ascii=False)
    print(f"Total Batch 4: {len(recs)}")
