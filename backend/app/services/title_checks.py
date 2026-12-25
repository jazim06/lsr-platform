"""
Title checks on the text of the documents (P1-18). Deterministic code checks that run on every
scrutiny, with or without the AI, and draft the query (to the bank or the client) for each gap they find.

Built from the first real file the advocate shared (a Chennai UDS sale deed executed through a
power agent): the points a scrutinising advocate raises that can be found mechanically.

- cited documents not furnished (parent deeds, powers of attorney referred to by number)
- sale through a power agent (what must be verified about the power of attorney)
- consideration paid in cash
- flat purchase by undivided share of land (UDS): flat documents
- revenue records (patta / chitta, A-register, FMB) not furnished

Every finding states what was read and where; nothing is called verified (ADR-0001).
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

from app.core.tn_documents import DOCUMENT_TYPES

# "Document No. 2950/1986"; Tamil deeds write "ஆவண எண் 2950/1986" (P1-22).
_DOC_NO = re.compile(r"(?:(?:Document|Doc\.?)\s*No\.?|ஆவண\s*எண்\.?)\s*[:.]?\s*(\d{1,6})\s*/\s*((?:19|20)\d{2})(?!\d)",
                     re.IGNORECASE)
_BARE_NO = re.compile(r"(?<![\d/])(\d{2,6})\s*/\s*((?:19|20)\d{2})(?!\d)")
_POWER = re.compile(r"power\s+agent|power\s+of\s+attorney|\bG\.\s?P\.\s?A\b|\bGPA\b|power\s+holder|"
                    r"அதிகார\s*(?:முகவர்|பத்திர)", re.IGNORECASE)
_CASH = re.compile(r"\bin\s+cash\b|\bby\s+cash\b|ரொக்கம", re.IGNORECASE)
_UDS = re.compile(r"undivided\s+share|\bU\.?\s?D\.?\s?S\b|பிரிக்கப்படாத\s*பங்கு", re.IGNORECASE)
_SRO = re.compile(r"S\.?\s?R\.?\s?O\.?[,.]?\s*(?:of\s+)?([A-Z][A-Za-z]{3,})")
# Tamil: "தாம்பரம் சார்பதிவாளர் அலுவலகத்தில்" (the office name comes first).
_SRO_TA = re.compile(r"([\u0B80-\u0BFF]{3,})\s+சார்\s*-?\s*பதிவாளர்")

# Nearest kind of document named before a cited number decides what it is.
_KINDS = [
    ("Power of Attorney", re.compile(r"power\s+of\s+attorney|power\s+agent|\bG\.?\s?P\.?\s?A\b", re.IGNORECASE)),
    ("Sale Deed", re.compile(r"sale\s+deed|deed\s+of\s+sale|conveyance", re.IGNORECASE)),
    ("Settlement Deed", re.compile(r"settlement", re.IGNORECASE)),
    ("Partition Deed", re.compile(r"partition", re.IGNORECASE)),
    ("Gift Deed", re.compile(r"gift\s+deed", re.IGNORECASE)),
    ("Release Deed", re.compile(r"release\s+deed|relinquish", re.IGNORECASE)),
    ("Will", re.compile(r"\bwill\b|probate", re.IGNORECASE)),
    ("Mortgage Deed", re.compile(r"mortgage", re.IGNORECASE)),
]
# Tamil names the kind of deed after the number: "ஆவண எண் 2861/1996 ஆக பதிவு செய்யப்பட்ட கிரைய பத்திரம்".
_KINDS_TA = [
    ("Power of Attorney", re.compile(r"அதிகார")),
    ("Sale Deed", re.compile(r"கிரைய|கிரய|விற்பனை")),
    ("Settlement Deed", re.compile(r"செட்டில்மெண்ட்|செட்டில்மென்ட்")),
    ("Partition Deed", re.compile(r"பாக\s*ப்?பிரிவினை")),
    ("Gift Deed", re.compile(r"தான\s*ப்?பத்திர|தானப்பத்திர")),
    ("Release Deed", re.compile(r"விடுதலை")),
    ("Will", re.compile(r"உயில்")),
    ("Mortgage Deed", re.compile(r"அடமான")),
]
_TITLE_KINDS = {"Sale Deed", "Settlement Deed", "Partition Deed", "Gift Deed", "Release Deed", "Will"}
_REVENUE_TYPES = {str(d["value"]) for d in DOCUMENT_TYPES if d["group"] == "revenue" and d["value"] != "Property Tax Receipt"}
_FLAT_DOCS = [
    ("Construction Agreement", "the construction agreement for the flat"),
    ("Building Plan Approval", "the approved building plan / planning permit"),
    ("Completion Certificate", "the completion certificate for the building, where applicable"),
]


def _snippet(text: str, start: int, end: int, before: int = 110, after: int = 90) -> str:
    return re.sub(r"\s+", " ", text[max(0, start - before):min(len(text), end + after)]).strip()


def _pages(docs: List[Dict[str, Any]]):
    for d in docs:
        for p in d.get("pages", []):
            yield d, p.get("page_number", 1), str(p.get("raw_text") or "")


def _finding(title, category, severity, description, doc, page, evidence, query) -> Dict[str, Any]:
    return {
        "title": title, "category": category, "severity": severity, "description": description,
        "source_doc_id": doc["id"] if doc else None,
        "source_doc_name": doc["file_name"] if doc else "Not linked to a document",
        "page_number": page or 1, "evidence_snippet": evidence or "", "ai_confidence": 1.0,
        "suggested_query_text": query or "", "lawyer_decision": "pending", "lawyer_notes": "", "is_ai_generated": True,
    }


def own_document_numbers(doc: Dict[str, Any]) -> set:
    """
    A document's own registration number: stamped on most of its pages by the Sub-Registrar
    ("Document No./Year 4321/2014"), so it is the number found on many pages. Also the number
    read into the document's metadata.
    """
    pages = [str(p.get("raw_text") or "") for p in doc.get("pages", [])]
    per_page = Counter()
    for text in pages:
        per_page.update({f"{int(n)}/{y}" for n, y in _BARE_NO.findall(text)})
    threshold = max(3, int(0.4 * len(pages)))
    own = {num for num, count in per_page.items() if count >= threshold}
    reg = re.search(r"(\d{1,6})\s*/\s*((?:19|20)\d{2})", str(doc.get("registration_number") or ""))
    if reg:
        own.add(f"{int(reg.group(1))}/{reg.group(2)}")
    return own


def _kind_before(text: str, pos: int, end: Optional[int] = None) -> str:
    if end is not None:
        after = text[end:end + 90]
        first: Tuple[int, str] = (len(after) + 1, "")
        for kind, pattern in _KINDS_TA:
            m = pattern.search(after)
            if m and m.start() < first[0]:
                first = (m.start(), kind)
        if first[1]:
            return first[1]
    window = text[max(0, pos - 220):pos]
    best: Tuple[int, str] = (-1, "document")
    for kind, pattern in _KINDS:
        for m in pattern.finditer(window):
            if m.start() > best[0]:
                best = (m.start(), kind)
    return best[1]


def _office_near(text: str, start: int, end: int, known: List[str]) -> Optional[str]:
    """The SRO named just after the number (English deeds) or just before it (Tamil deeds)."""
    office = _SRO.search(text[end:end + 120])
    if office:
        return _resolve_office(office.group(1), known)
    tamil = list(_SRO_TA.finditer(text[max(0, start - 120):end + 60]))
    return tamil[-1].group(1) if tamil else None


def _office_names(docs: List[Dict[str, Any]]) -> List[str]:
    """Sub-Registrar office names read anywhere in the documents, most frequent first."""
    names = Counter(m.group(1) for _, _, text in _pages(docs) for m in _SRO.finditer(text))
    return [n for n, _ in names.most_common()]


def _resolve_office(raw: Optional[str], known: List[str]) -> Optional[str]:
    """
    OCR garbles names ("Virugamf", "Virugamfakkam"); use the most frequent office name read in the file
    that shares the first six letters. `known` is ordered most frequent first.
    """
    if not raw:
        return None
    for name in known:
        if name.lower()[:6] == raw.lower()[:6]:
            return name
    return raw


def cited_documents(docs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Documents referred to by registration number that are not among the uploaded documents."""
    furnished = set().union(*(own_document_numbers(d) for d in docs)) if docs else set()
    known_offices = _office_names(docs)
    cited: Dict[str, Dict[str, Any]] = {}
    for doc, page, text in _pages(docs):
        for m in _DOC_NO.finditer(text):
            num = f"{int(m.group(1))}/{m.group(2)}"
            if num in furnished or num in cited:
                continue
            context = _snippet(text, m.start(), m.end())
            cited[num] = {"number": num, "kind": _kind_before(text, m.start(), m.end()), "doc": doc, "page": page,
                          "evidence": context,
                          "office": _office_near(text, m.start(), m.end(), known_offices)}
    return list(cited.values())


def check_cited_documents(docs, cited) -> List[Dict[str, Any]]:
    out = []
    for c in cited:
        if c["kind"] == "Power of Attorney":
            continue  # reported, with what to verify, by check_power_of_attorney
        kind = c["kind"] if c["kind"] != "document" else "document"
        office = f" on the file of SRO {c['office']}" if c["office"] else ""
        out.append(_finding(
            f"Cited {kind.title() if kind == 'document' else kind} Not Furnished: Doc. No. {c['number']}",
            "Missing Mandatory Document", "critical" if c["kind"] in _TITLE_KINDS else "warning",
            (f"{c['doc']['file_name']} (page {c['page']}) refers to {kind.lower() if kind == 'document' else 'a ' + kind.lower()} "
             f"registered as Document No. {c['number']}{office}, which is not among the uploaded documents. "
             + ("It is part of the flow of title, so it is needed to trace title back 30 years."
                if c["kind"] in _TITLE_KINDS else "Check whether it affects the title.")),
            c["doc"], c["page"], c["evidence"],
            f"Please furnish a certified copy of the {kind.lower() if kind == 'document' else kind} registered as "
            f"Document No. {c['number']}{office}, referred to in {c['doc']['file_name']}."))
    return out


def check_power_of_attorney(docs, cited) -> List[Dict[str, Any]]:
    """A transaction in the title through a power agent: what must be verified about each power of attorney."""
    out = []
    poa_furnished = any(d.get("doc_type") == "Power of Attorney" for d in docs)
    poa_cited = [c for c in cited if c["kind"] == "Power of Attorney"]
    for d in docs:
        hits = [(p.get("page_number", 1), m, str(p.get("raw_text") or "")) for p in d.get("pages", [])
                for m in _POWER.finditer(str(p.get("raw_text") or ""))]
        if not hits or d.get("doc_type") == "Power of Attorney":
            continue
        pages = sorted({h[0] for h in hits})
        first_page, first_match, first_text = hits[0]
        numbers = [c["number"] for c in poa_cited if c["doc"] is d]
        numbers_txt = f" (registered as Document No. {', '.join(numbers)})" if numbers else ""
        out.append(_finding(
            "Executed Through a Power Agent — Verify the Power of Attorney",
            "Missing Mandatory Document" if not poa_furnished else "Other Observation", "warning",
            (f"{d['file_name']} refers to a power agent / power of attorney{numbers_txt} on page(s) "
             f"{', '.join(map(str, pages))}. A transfer by a power agent passes title only if the power of attorney is "
             "registered, authorises sale and receipt of the consideration, and was in force on the date of the transfer "
             "(not revoked, and the principal alive). Check each power of attorney used in the flow of title, "
             "including earlier transfers recited in the deed."),
            d, first_page, _snippet(first_text, first_match.start(), first_match.end()),
            "Please furnish certified copies of the power(s) of attorney under which the property was transferred"
            f"{numbers_txt}, with evidence that each was in force (not revoked, and the principal alive) on the date "
            "of the transfer made under it."))
    return out


def check_cash_consideration(docs) -> List[Dict[str, Any]]:
    out = []
    for d in docs:
        hits = [(p.get("page_number", 1), m, str(p.get("raw_text") or "")) for p in d.get("pages", [])
                for m in _CASH.finditer(str(p.get("raw_text") or ""))]
        if not hits:
            continue
        pages = sorted({h[0] for h in hits})
        via_agent = any(_POWER.search(str(p.get("raw_text") or "")) for p in d.get("pages", []))
        out.append(_finding(
            "Consideration Recorded as Paid in Cash", "Other Observation", "warning" if via_agent else "info",
            (f"{d['file_name']} records payment of consideration in cash (page(s) {', '.join(map(str, pages))})."
             + (" The deed is executed through a power agent: confirm the power of attorney authorises the agent to "
                "receive the consideration on the owner's behalf." if via_agent else "")),
            d, hits[0][0], _snippet(hits[0][2], hits[0][1].start(), hits[0][1].end()), ""))
    return out


def check_flat_documents(docs, survey: Optional[str]) -> List[Dict[str, Any]]:
    """Sale of an undivided share of land (a flat): the flat documents the bank must also furnish."""
    hit = next(((d, p, m, t) for d, p, t in _pages(docs) for m in [_UDS.search(t)] if m), None)
    if not hit:
        return []
    d, page, m, text = hit
    types = {doc.get("doc_type") for doc in docs}
    missing = [label for doc_type, label in _FLAT_DOCS if doc_type not in types]
    if not missing:
        return []
    survey_txt = f" (Survey No. {survey})" if survey else ""
    return [_finding(
        "Flat Purchase (Undivided Share of Land) — Flat Documents Not Furnished",
        "Missing Mandatory Document", "warning",
        (f"{d['file_name']} conveys an undivided share of land (page {page}), so this is a flat. Besides the land "
         f"title, the file must also show the flat: {'; '.join(missing)}; and a statement of the undivided share allotted "
         "to each flat, to confirm the shares sold do not exceed the land. The EC should cover the whole plot and "
         "list every undivided share sold out of it."),
        d, page, _snippet(text, m.start(), m.end()),
        f"Please furnish {', '.join(missing)}, and a statement of the undivided share of land allotted to each flat "
        f"in the building{survey_txt}.")]


def check_revenue_records(docs, survey: Optional[str]) -> List[Dict[str, Any]]:
    if not docs or any(d.get("doc_type") in _REVENUE_TYPES or re.search(r"patta|chitta|பட்டா", d.get("file_name", ""), re.I)
                       for d in docs):
        return []
    survey_txt = f" for Survey No. {survey}" if survey else ""
    return [_finding(
        "Revenue Records Not Furnished (Patta / Chitta, A-Register, FMB)", "Missing Mandatory Document", "warning",
        ("No revenue record is among the uploaded documents. The patta / chitta, A-register extract and FMB sketch "
         "show who the revenue records name as owner and the survey number, sub-division and extent, which must match "
         "the title deeds."),
        None, 1, "",
        f"Please furnish the current patta / chitta, A-register extract and FMB sketch{survey_txt}, and the latest "
        "property tax receipt.")]


def title_check_findings(docs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not docs:
        return []
    from app.services.value_extraction import extract_from_pages
    surveys = [v["value"] for d in docs for v in extract_from_pages(d.get("pages", [])) if v["kind"] == "survey_number"]
    survey = surveys[0] if surveys else None
    cited = cited_documents(docs)
    return (check_cited_documents(docs, cited) + check_power_of_attorney(docs, cited) + check_cash_consideration(docs)
            + check_flat_documents(docs, survey) + check_revenue_records(docs, survey))
