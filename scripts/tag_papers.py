#!/usr/bin/env python3
"""Read all collected paper titles & abstracts from data/papers_raw.json,
generate 3 broad tags and 7 VERY specific tags per paper, and export:
  - ireland_papers_tagged.csv
  - ireland_law_cs_enriched.csv
  - web/data.js (for the BrainMatcher web app)
"""
import csv
import json
import math
import os
import re
from collections import Counter, defaultdict

# ---------------------------------------------------------------------------
# 1. Broad Tag Taxonomy (36 curated Law & CS categories)
# ---------------------------------------------------------------------------
BROAD_TAXONOMY = {
    # Computer Science
    "Artificial Intelligence": [
        "artificial intelligence", "autonomous agent", "agentic", "knowledge representation",
        "reasoning", "explainable ai", "xai", "symbolic ai", "generative ai", "ai system",
        "intelligent system", "multi-agent", "expert system", "cognitive",
    ],
    "Machine Learning": [
        "machine learning", "deep learning", "neural network", "reinforcement learning",
        "supervised learning", "unsupervised", "federated learning", "classification",
        "regression", "gradient", "transformer", "training data", "bayesian", "random forest",
        "clustering", "prediction model", "transfer learning", "self-supervised",
    ],
    "Natural Language Processing": [
        "natural language", "nlp", "large language model", "llm", "text mining",
        "sentiment analysis", "machine translation", "named entity", "corpus", "parsing",
        "speech recognition", "language model", "question answering", "summarization",
        "computational linguistics", "semantic", "lexical", "discourse", "token",
    ],
    "Computer Vision & Graphics": [
        "computer vision", "image processing", "object detection", "image segmentation",
        "3d", "rendering", "virtual reality", "augmented reality", "vr", "ar", "xr",
        "animation", "visualisation", "visualization", "convolutional neural", "video analysis",
        "pose estimation", "facial", "graphics", "ray tracing", "point cloud",
    ],
    "Cybersecurity & Cryptography": [
        "cybersecurity", "cyber security", "cryptography", "encryption", "malware",
        "intrusion detection", "vulnerability", "cybercrime", "digital forensics",
        "authentication", "zero-knowledge", "ddos", "ransomware", "attack detection",
        "network security", "threat detection", "privacy-preserving", "differential privacy",
        "adversarial attack", "access control", "security protocol",
    ],
    "Software Engineering": [
        "software engineering", "software development", "source code", "program verification",
        "software testing", "code generation", "refactoring", "agile", "devops",
        "requirements engineering", "software architecture", "bug", "debugging",
        "static analysis", "model-driven", "empirical software", "open source software",
        "maintainability", "continuous integration", "software quality",
    ],
    "Distributed Systems & Cloud": [
        "distributed system", "cloud computing", "microservices", "serverless",
        "consensus", "fault tolerance", "parallel computing", "high-performance computing",
        "hpc", "scalability", "container", "kubernetes", "edge computing", "fog computing",
        "load balancing", "replication", "scheduling", "cluster",
    ],
    "Networks & Telecommunications": [
        "wireless", "5g", "6g", "network", "routing", "tcp", "sdn", "optical network",
        "telecommunications", "latency", "bandwidth", "quality of service", "qos",
        "quality of experience", "qoe", "vehicular", "spectrum", "antenna", "cellular",
        "protocol", "packet", "congestion",
    ],
    "Internet of Things & Sensing": [
        "internet of things", "iot", "sensor", "wearable", "smart city", "smart home",
        "smart grid", "embedded system", "cyber-physical", "rfid", "wsn", "telemetry",
        "raspberry pi", "microcontroller", "smart device", "activity recognition",
    ],
    "Human-Computer Interaction": [
        "human-computer interaction", "hci", "user experience", "ux", "usability",
        "user interface", "accessibility", "co-design", "participatory design",
        "user study", "human-centered", "human-centred", "interaction design",
        "assistive technology", "gamification", "eye tracking", "ergonomics",
    ],
    "Data Science & Analytics": [
        "data science", "data analytics", "big data", "data mining", "time series",
        "anomaly detection", "recommender system", "recommendation", "information retrieval",
        "feature selection", "dimensionality reduction", "statistical", "forecasting",
        "graph mining", "social network analysis", "data visualization",
    ],
    "Robotics & Autonomous Systems": [
        "robot", "robotics", "autonomous vehicle", "drone", "uav", "navigation",
        "slam", "trajectory", "path planning", "kinematics", "actuator", "lidar",
        "self-driving", "swarm", "manipulation",
    ],
    "Algorithms & Formal Methods": [
        "algorithm", "formal methods", "formal verification", "hoare logic", "complexity",
        "graph theory", "combinatorial", "optimization", "optimisation", "heuristic",
        "evolutionary computation", "genetic programming", "constraint satisfaction",
        "automata", "theorem proving", "type theory", "logic", "semantics",
    ],
    "Quantum & Molecular Computing": [
        "quantum", "qubit", "dna computing", "molecular computing", "molecular programming",
        "tile assembly", "chemical reaction network", "quantum machine learning",
        "quantum optimization", "quantum cryptography",
    ],
    "Health Informatics & Digital Health": [
        "health", "clinical", "patient", "medical", "healthcare", "hospital",
        "biomedical", "disease", "diagnosis", "telehealth", "mental health",
        "electronic health record", "ehr", "cancer", "covid", "eeg", "ecg", "mri",
    ],
    "Databases & Knowledge Graphs": [
        "database", "knowledge graph", "ontology", "linked data", "rdf", "sparql",
        "semantic web", "sql", "nosql", "data integration", "data provenance",
        "query processing", "metadata", "data warehouse",
    ],
    "Computer Science Education": [
        "education", "pedagogy", "teaching", "student", "curriculum", "computational thinking",
        "e-learning", "learning analytics", "classroom", "higher education", "programming education",
    ],
    "Multimedia & Signal Processing": [
        "audio", "speech", "music", "signal processing", "multimedia", "video streaming",
        "acoustic", "compression", "codec", "spatial audio", "haptic",
    ],
    "Blockchain & Distributed Ledgers": [
        "blockchain", "smart contract", "distributed ledger", "ethereum", "hyperledger",
        "cryptocurrency", "decentralized", "decentralised", "web3", "tokenization",
    ],
    # Law
    "AI Governance & Technology Law": [
        "ai act", "trustworthy ai", "algorithmic", "technology law", "digital regulation",
        "platform regulation", "digital services act", "dsa", "dma", "online harm",
        "content moderation", "internet regulation", "cyber law", "legal tech",
        "automated decision", "surveillance", "artificial intelligence",
    ],
    "Data Protection & Privacy Law": [
        "gdpr", "data protection", "privacy", "personal data", "data subject",
        "data governance", "consent", "right to be forgotten", "edpb", "data retention",
        "surveillance", "biometric", "information privacy",
    ],
    "Constitutional & Public Law": [
        "constitutional", "constitution", "judicial review", "separation of powers",
        "administrative law", "public law", "rule of law", "parliament", "legislation",
        "statutory", "sovereignty", "referendum", "democracy", "executive power",
        "irish constitution", "supreme court", "tribunal",
    ],
    "EU & European Law": [
        "european union", "eu law", "cjeu", "ecj", "european commission", "directive",
        "regulation (eu)", "internal market", "brexit", "member state", "treaty",
        "european court", "single market", "eurozone", "schengen",
    ],
    "International & Humanitarian Law": [
        "international law", "united nations", "treaty", "humanitarian law", "armed conflict",
        "icj", "icc", "international criminal", "genocide", "war crime", "peacekeeping",
        "state responsibility", "public international", "sovereignty", "diplomatic",
    ],
    "Human Rights & Equality Law": [
        "human rights", "echr", "fundamental rights", "equality", "discrimination",
        "anti-discrimination", "disability", "crpd", "children's rights", "gender",
        "freedom of expression", "free speech", "dignity", "minority", "civil liberties",
        "lgbt", "feminist", "social justice",
    ],
    "Criminal Law & Criminology": [
        "criminal", "criminology", "crime", "policing", "police", "prison", "sentencing",
        "penology", "victim", "restorative justice", "offender", "prosecution",
        "evidence", "bail", "terrorism", "counter-terrorism", "hate crime",
        "sexual offence", "domestic violence", "forensic", "youth justice", "desistance",
    ],
    "Corporate & Commercial Law": [
        "company law", "corporate", "governance", "director", "shareholder", "insolvency",
        "bankruptcy", "commercial law", "contract law", "consumer", "competition law",
        "antitrust", "mergers", "fiduciary", "sme", "partnership", "business law",
    ],
    "Intellectual Property Law": [
        "intellectual property", "copyright", "patent", "trademark", "trade mark",
        "trade secret", "licensing", "royalty", "creative", "open access", "infringement",
        "wipo", "fair use", "moral rights",
    ],
    "Environmental & Climate Law": [
        "environmental", "climate", "sustainability", "sustainable", "biodiversity",
        "pollution", "energy law", "natural resource", "carbon", "emissions",
        "aarhus", "ecological", "just transition", "paris agreement", "agriculture",
    ],
    "Employment & Labour Law": [
        "employment", "labour law", "labor law", "worker", "workplace", "union",
        "collective bargaining", "whistleblowing", "dismissal", "gig economy",
        "minimum wage", "migrant worker", "industrial relations",
    ],
    "Family, Health & Medical Law": [
        "family law", "medical law", "bioethics", "negligence", "consent", "mental health",
        "capacity", "assisted dying", "reproductive", "surrogacy", "child law",
        "custody", "divorce", "marriage", "patient rights", "healthcare law",
    ],
    "Property, Land & Tort Law": [
        "property law", "property rights", "land law", "housing", "tenancy", "tort",
        "negligence", "defamation", "nuisance", "trusts", "equity", "succession",
        "real estate", "planning law", "compulsory purchase",
    ],
    "Financial & Tax Law": [
        "financial regulation", "banking", "tax", "taxation", "fiscal", "investor",
        "securities", "aifmd", "mifid", "fintech", "anti-money laundering", "aml",
        "central bank", "capital market", "cryptocurrency", "insurance",
    ],
    "Migration & Refugee Law": [
        "refugee", "asylum", "migration", "migrant", "immigration", "border",
        "stateless", "deportation", "international protection", "non-refoulement",
    ],
    "Legal Theory & Legal History": [
        "jurisprudence", "legal theory", "legal philosophy", "legal history",
        "comparative law", "socio-legal", "common law", "natural law", "positivism",
        "morality", "ethics", "hermeneutics", "empirical legal",
    ],
    "Dispute Resolution & Courts": [
        "arbitration", "mediation", "litigation", "court", "judiciary", "judge",
        "judicial", "access to justice", "civil procedure", "adr", "settlement",
        "legal profession", "barrister", "solicitor", "tribunal",
    ],
}

# Stopwords + academic boilerplate words that should NEVER be specific tags
STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for", "of", "with",
    "by", "from", "up", "about", "into", "over", "after", "beneath", "under", "above",
    "is", "are", "was", "were", "be", "been", "being", "have", "has", "had", "do",
    "does", "did", "will", "would", "shall", "should", "can", "could", "may", "might",
    "must", "that", "this", "these", "those", "it", "its", "they", "them", "their",
    "we", "our", "us", "he", "him", "his", "she", "her", "i", "my", "you", "your",
    "which", "who", "whom", "whose", "what", "where", "when", "why", "how", "all",
    "each", "every", "both", "few", "more", "most", "other", "some", "such", "no",
    "nor", "not", "only", "own", "same", "so", "than", "too", "very", "just", "also",
    "as", "if", "then", "else", "while", "during", "before", "between", "through",
    "against", "within", "without", "among", "across", "beyond", "towards", "toward",
    "however", "therefore", "thus", "hence", "moreover", "furthermore", "although",
    "though", "because", "since", "unless", "until", "whether", "whereas", "while",
    "per", "via", "etc", "eg", "ie", "al", "et", "one", "two", "three", "four", "five",
    "first", "second", "third", "new", "novel", "recent", "current", "existing",
    "many", "much", "several", "various", "different", "certain", "particular",
    "specific", "general", "common", "main", "major", "key", "important", "significant",
    "high", "low", "large", "small", "well", "good", "better", "best", "using", "used",
    "use", "based", "show", "shows", "shown", "present", "presents", "presented",
    "propose", "proposes", "proposed", "provide", "provides", "provided", "paper",
    "study", "article", "chapter", "book", "work", "research", "results", "result",
    "findings", "finding", "conclusion", "conclusions", "abstract", "introduction",
    "background", "objective", "objectives", "purpose", "aim", "aims", "method",
    "methods", "methodology", "approach", "approaches", "analysis", "analyses",
    "discussion", "review", "overview", "case", "cases", "example", "examples",
    "issue", "issues", "problem", "problems", "challenge", "challenges", "question",
    "questions", "role", "impact", "effect", "effects", "level", "levels", "number",
    "time", "year", "years", "way", "ways", "part", "parts", "type", "types", "form",
    "forms", "set", "order", "process", "processes", "context", "perspective",
    "view", "focus", "focuses", "focused", "examine", "examines", "examined",
    "explore", "explores", "explored", "investigate", "investigates", "investigated",
    "evaluate", "evaluates", "evaluated", "demonstrate", "demonstrates", "demonstrated",
    "develop", "develops", "developed", "design", "designed", "implement", "implemented",
    "compare", "compared", "achieve", "achieved", "improve", "improved", "increase",
    "increased", "reduce", "reduced", "enable", "enables", "allow", "allows", "support",
    "supports", "require", "requires", "include", "includes", "including", "involved",
    "involving", "related", "associated", "given", "found", "made", "make", "take",
    "taken", "need", "needs", "potential", "possible", "available", "effective",
    "efficient", "further", "often", "well", "still", "even", "now", "already",
    "finally", "addition", "particular", "especially", "typically", "generally",
    "author", "authors", "copyright", "rights", "reserved", "published", "publisher",
    "springer", "elsevier", "ieee", "acm", "wiley", "taylor", "francis", "oxford",
    "cambridge", "press", "journal", "proceedings", "conference", "international",
    "university", "ireland", "irish", "europe", "european", "national", "global",
    "public", "social", "data", "model", "models", "system", "systems", "framework",
    "performance", "evaluation", "application", "applications", "information",
    "state", "states", "law", "legal", "court", "policy", "practice", "human",
}

PRESERVE_ACRONYMS = {
    "ai", "xai", "ml", "dl", "nlp", "llm", "llms", "cnn", "cnns", "rnn", "gnn",
    "iot", "iiot", "5g", "6g", "sdn", "nfv", "qos", "qoe", "vr", "ar", "xr", "hci",
    "ux", "ui", "sql", "nosql", "rdf", "sparql", "owl", "api", "cpu", "gpu", "fpga",
    "hpc", "uav", "slam", "lidar", "eeg", "ecg", "mri", "ehr", "dna", "rna", "ddos",
    "ids", "tls", "ssl", "vpn", "zkp", "mpc", "fhe", "dp", "fl", "rag", "gan", "vae",
    "gdpr", "eu", "uk", "us", "un", "echr", "cjeu", "ecj", "icj", "icc", "wto", "wipo",
    "dsa", "dma", "nis2", "dora", "aml", "aifmd", "mifid", "crpd", "cedaw", "adr",
    "sme", "smes", "esg", "ngo", "ngos", "ict", "ip", "ipr", "tcd", "ucd", "ucc", "dcu",
}


def smart_title(phrase: str) -> str:
    words = phrase.split()
    out = []
    minor = {"of", "in", "on", "for", "and", "or", "to", "with", "by", "at", "from", "the", "a", "an", "via"}
    for i, w in enumerate(words):
        wl = w.lower()
        if wl in PRESERVE_ACRONYMS:
            out.append(w.upper() if wl != "llms" and wl != "smes" and wl != "ngos" and wl != "cnns" else w[:-1].upper() + "s")
        elif i > 0 and wl in minor:
            out.append(wl)
        elif "-" in w:
            out.append("-".join(p.upper() if p.lower() in PRESERVE_ACRONYMS else p.capitalize() for p in w.split("-")))
        else:
            out.append(w.capitalize())
    return " ".join(out)


def kw_in_text(kw: str, text: str) -> bool:
    if len(kw) <= 5 or " " not in kw:
        return bool(re.search(rf"\b{re.escape(kw)}\b", text))
    return kw in text


def assign_broad_tags(title: str, abstract: str, venue: str, subjects: list, field: str, specialty: str) -> list:
    text_title = (title or "").lower()
    text_body = f"{abstract or ''} {venue or ''} {' '.join(subjects or [])}".lower()
    text_spec = (specialty or "").lower()

    scores = {}
    for cat, kws in BROAD_TAXONOMY.items():
        s = 0.0
        for kw in kws:
            if kw_in_text(kw, text_title):
                s += 3.5
            if kw_in_text(kw, text_body):
                s += 1.5
            if kw_in_text(kw, text_spec):
                s += 0.5
        if s > 0:
            scores[cat] = s

    ranked = sorted(scores.items(), key=lambda x: (-x[1], x[0]))
    tags = [c for c, _ in ranked[:3]]

    # Fill to exactly 3 broad tags using field-appropriate defaults if needed
    defaults = (
        ["Constitutional & Public Law", "EU & European Law", "Legal Theory & Legal History"]
        if field == "Law"
        else ["Artificial Intelligence", "Software Engineering", "Data Science & Analytics"]
    )
    for d in defaults:
        if len(tags) >= 3:
            break
        if d not in tags:
            tags.append(d)
    return tags[:3]


def tokenize_chunks(text: str) -> list:
    """Split text into clean token sequences bounded by punctuation/clauses."""
    if not text:
        return []
    clauses = re.split(r"[.,;:!?()\[\]\"“”/\\|\n]+", text)
    chunks = []
    for cl in clauses:
        tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9'-]*[A-Za-z0-9]|[A-Za-z0-9]{2,}", cl)
        if tokens:
            chunks.append(tokens)
    return chunks


GERUND_STOP = {
    "exploring", "examining", "investigating", "evaluating", "measuring", "increasing",
    "decreasing", "implementing", "developing", "designing", "comparing", "understanding",
    "analyzing", "analysing", "assessing", "identifying", "improving", "promoting",
    "supporting", "enabling", "addressing", "tackling", "bridging", "towards", "beyond",
    "rethinking", "reconciling", "theorising", "theorizing", "mapping", "modelling",
    "modeling", "detecting", "predicting", "classifying", "optimizing", "optimising",
    "leveraging", "utilizing", "utilising", "applying", "building", "creating", "making",
}


def extract_candidate_phrases(text: str) -> list:
    """Extract clean 2-3 word technical/legal noun phrases from text."""
    phrases = []
    for tokens in tokenize_chunks(text):
        n = len(tokens)
        for length in (3, 2):
            for i in range(n - length + 1):
                span = tokens[i : i + length]
                low = [w.lower() for w in span]
                if low[0] in STOPWORDS or low[-1] in STOPWORDS:
                    continue
                if low[0] in GERUND_STOP or low[-1] in GERUND_STOP:
                    continue
                if low[0].isdigit() or low[-1].isdigit():
                    continue
                if any(len(w) < 2 for w in low):
                    continue
                # For 3-grams, only allow 'of' as a connector (e.g. 'range of motion', 'rule of law'), or all content words
                if length == 3 and low[1] in STOPWORDS and low[1] != "of":
                    continue
                content = [w for w in low if w not in STOPWORDS]
                if len(content) < 2:
                    continue
                if any(re.match(r"^(19|20)\d{2}$", w) for w in low):
                    continue
                phrases.append(" ".join(low))
    return phrases


def build_idf(all_papers: list) -> dict:
    df = Counter()
    total_docs = max(len(all_papers), 1)
    for p in all_papers:
        words = set(re.findall(r"[a-z0-9][a-z0-9'-]{1,}", f"{p['title']} {p['abstract']}".lower()))
        for w in words:
            df[w] += 1
    return {w: math.log((total_docs + 1) / (c + 1)) + 1.0 for w, c in df.items()}


def extract_7_specific_tags(paper: dict, idf: dict, specialty: str, field: str) -> list:
    title = paper.get("title", "")
    abstract = paper.get("abstract", "")
    subjects = paper.get("subjects") or []

    title_phrases = extract_candidate_phrases(title)
    abs_phrases = extract_candidate_phrases(abstract)
    spec_phrases = extract_candidate_phrases(specialty)

    tf_title = Counter(title_phrases)
    tf_abs = Counter(abs_phrases)
    tf_spec = Counter(spec_phrases)

    all_cands = set(tf_title.keys()) | set(tf_abs.keys())
    scored = []
    for ph in all_cands:
        words = ph.split()
        content_words = [w for w in words if w not in STOPWORDS]
        if not content_words:
            continue
        avg_idf = sum(idf.get(w, 3.0) for w in content_words) / len(content_words)
        tf_score = tf_title[ph] * 3.0 + math.log1p(tf_abs[ph]) * 2.2
        len_bonus = 1.25 if len(words) == 3 else 1.0
        # Specificity boost for acronyms, hyphenated compounds, legal articles/directives
        spec_bonus = 1.0
        if any(w in PRESERVE_ACRONYMS for w in words):
            spec_bonus += 0.35
        if any("-" in w for w in words):
            spec_bonus += 0.2
        if any(w in ("article", "directive", "regulation", "act", "protocol", "algorithm", "network", "theorem", "verification", "privacy", "security", "detection", "classification", "optimization", "liability", "jurisdiction", "constitutional", "enforcement") for w in words):
            spec_bonus += 0.15
        score = tf_score * avg_idf * len_bonus * spec_bonus
        scored.append((score, ph))

    scored.sort(key=lambda x: (-x[0], x[1]))

    selected = []
    selected_word_sets = []

    def try_add(ph: str):
        wset = {w for w in ph.split() if w not in STOPWORDS}
        if not wset:
            return False
        # Avoid near-duplicate / subset phrases
        for prev in selected_word_sets:
            if wset <= prev or prev <= wset:
                return False
            if len(wset & prev) >= 2 and len(wset | prev) <= 3:
                return False
        selected.append(smart_title(ph))
        selected_word_sets.append(wset)
        return True

    for _, ph in scored:
        if len(selected) >= 7:
            break
        try_add(ph)

    # Supplement from specialty phrases or Crossref subjects if < 7
    if len(selected) < 7:
        for ph, _ in tf_spec.most_common(10):
            if len(selected) >= 7:
                break
            try_add(ph)

    if len(selected) < 7:
        for subj in subjects:
            if len(selected) >= 7:
                break
            clean_s = re.sub(r"\s+", " ", subj).strip().lower()
            if clean_s and len(clean_s) > 3:
                try_add(clean_s)

    # Final fallback: top high-IDF unigrams from title+abstract so we ALWAYS have 7 specific tags
    if len(selected) < 7:
        uni_counts = Counter(
            w for w in re.findall(r"[a-z][a-z0-9-]{3,}", f"{title} {abstract}".lower())
            if w not in STOPWORDS
        )
        uni_scored = sorted(
            [(c * idf.get(w, 3.0), w) for w, c in uni_counts.items()],
            key=lambda x: (-x[0], x[1]),
        )
        for _, w in uni_scored:
            if len(selected) >= 7:
                break
            if not any(w in prev for prev in selected_word_sets):
                selected.append(smart_title(w))
                selected_word_sets.append({w})

    # Pad if still < 7 (e.g. very short title-only paper)
    fallback_pool = (
        ["Legal Analysis", "Statutory Interpretation", "Comparative Jurisprudence", "Regulatory Compliance", "Policy Reform", "Judicial Reasoning", "Institutional Governance"]
        if field == "Law"
        else ["Computational Modeling", "Algorithmic Optimization", "System Architecture", "Empirical Evaluation", "Software Implementation", "Data Processing", "Performance Benchmarking"]
    )
    for fb in fallback_pool:
        if len(selected) >= 7:
            break
        if fb not in selected:
            selected.append(fb)

    return selected[:7]


def main():
    with open("data/papers_raw.json", encoding="utf-8") as f:
        raw = json.load(f)

    # Flatten all papers to build corpus IDF
    all_papers = []
    for entry in raw:
        for p in entry.get("papers") or []:
            all_papers.append(p)
    print(f"Loaded {len(raw)} authors and {len(all_papers)} papers. Building IDF...", flush=True)
    idf = build_idf(all_papers)

    paper_rows = []
    author_summary = {}

    for entry in raw:
        person = entry["person"]
        orcid = entry.get("orcid", "")
        uni = person["University"]
        field = person["Field"]
        cat = person["Category"]
        name = person["Name"]
        spec = person.get("Specialty", "")

        author_broad = Counter()
        author_specific = Counter()
        author_papers_compact = []

        for p in entry.get("papers") or []:
            b_tags = assign_broad_tags(p["title"], p["abstract"], p.get("venue", ""), p.get("subjects", []), field, spec)
            s_tags = extract_7_specific_tags(p, idf, spec, field)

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
                "Abstract": p.get("abstract", ""),
                "Broad_Tags_3": "; ".join(b_tags),
                "Specific_Tags_7": "; ".join(s_tags),
            })

            author_papers_compact.append({
                "t": p["title"],
                "y": p.get("year", ""),
                "v": p.get("venue", ""),
                "u": p.get("url", ""),
                "a": (p.get("abstract", "")[:650] + ("..." if len(p.get("abstract", "")) > 650 else "")) if p.get("abstract") else "",
                "b": b_tags,
                "s": s_tags,
            })

        # Even if an author has 0 papers, infer broad tags from their specialty so filtering works for everyone!
        if not author_broad:
            inferred_b = assign_broad_tags(spec, "", "", [], field, spec)
            for bt in inferred_b:
                author_broad[bt] += 1

        author_summary[(uni, field, name)] = {
            "orcid": orcid,
            "paper_count": len(author_papers_compact),
            "broad_tags": [t for t, _ in author_broad.most_common(5)],
            "specific_tags": [t for t, _ in author_specific.most_common(12)],
            "papers": author_papers_compact[:6],
        }

    # 1. Write ireland_papers_tagged.csv
    paper_cols = [
        "University", "Field", "Category", "Author_Name", "ORCID",
        "Paper_Title", "Year", "Venue", "DOI", "Paper_URL",
        "Abstract", "Broad_Tags_3", "Specific_Tags_7",
    ]
    with open("ireland_papers_tagged.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=paper_cols)
        w.writeheader()
        w.writerows(paper_rows)

    # 2. Write ireland_law_cs_enriched.csv
    with open("ireland_law_cs_directory.csv", encoding="utf-8") as f:
        people = list(csv.DictReader(f))

    enriched_rows = []
    web_people = []
    for p in people:
        key = (p["University"], p["Field"], p["Name"])
        info = author_summary.get(key, {"orcid": "", "paper_count": 0, "broad_tags": [], "specific_tags": [], "papers": []})
        enriched = dict(p)
        enriched["ORCID"] = info["orcid"]
        enriched["Paper_Count"] = info["paper_count"]
        enriched["Top_Broad_Tags"] = "; ".join(info["broad_tags"][:3])
        enriched["Top_Specific_Tags"] = "; ".join(info["specific_tags"][:7])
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
        "Profile_URL", "Source_URL", "ORCID", "Paper_Count", "Top_Broad_Tags", "Top_Specific_Tags",
    ]
    with open("ireland_law_cs_enriched.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=enr_cols)
        w.writeheader()
        w.writerows(enriched_rows)

    # 3. Write web/data.js for the BrainMatcher web app
    os.makedirs("web", exist_ok=True)
    with open("web/data.js", "w", encoding="utf-8") as f:
        f.write("window.BRAINMATCHER_DATA = ")
        json.dump(web_people, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")

    with_abs = sum(1 for r in paper_rows if r["Abstract"])
    print(f"Done! Exported {len(paper_rows)} tagged papers ({with_abs} with abstracts) and {len(enriched_rows)} enriched profiles.")
    print(f"web/data.js size: {os.path.getsize('web/data.js') / 1024:.1f} KB")


if __name__ == "__main__":
    main()
