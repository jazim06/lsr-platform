"""
Tamil Nadu document types (P1-06, R-01). One list for the backend; the frontend copy in
frontend/src/lib/document-types.ts must match it (checked by tests/test_phase1_tn_vocabulary.py).

`value` is what is stored in documents.doc_type. Values that were not Karnataka-specific keep
their old spelling so existing documents and the EC / prior-deed rules keep working.
Tamil names are to be confirmed by the advocate.
"""
from typing import Dict, List

# group: title, succession, encumbrance, revenue, approval, identity, other
DOCUMENT_TYPES: List[Dict[str, object]] = [
    {"value": "Sale Deed / Title Deed", "tamil": "கிரையப் பத்திரம்", "group": "title",
     "keywords": ["sale deed", "conveyance", "கிரைய", "விற்பனை"]},
    {"value": "Mother Deed / Prior Deed", "tamil": "மூலப் பத்திரம்", "group": "title",
     "keywords": ["mother deed", "prior deed", "link deed", "parent document", "மூல"]},
    {"value": "Settlement Deed", "tamil": "செட்டில்மெண்ட் பத்திரம்", "group": "title",
     "keywords": ["settlement deed", "செட்டில்மெண்ட்"]},
    {"value": "Partition Deed", "tamil": "பாகப்பிரிவினைப் பத்திரம்", "group": "title",
     "keywords": ["partition deed", "பாகப்பிரிவினை"]},
    {"value": "Gift Deed", "tamil": "தானப் பத்திரம்", "group": "title",
     "keywords": ["gift deed", "தான"]},
    {"value": "Release Deed", "tamil": "விடுதலைப் பத்திரம்", "group": "title",
     "keywords": ["release deed", "relinquishment", "விடுதலை"]},
    {"value": "Will / Probate", "tamil": "உயில்", "group": "title",
     "keywords": ["will", "probate", "testament", "உயில்"]},
    {"value": "Power of Attorney", "tamil": "அதிகாரப் பத்திரம்", "group": "title",
     "keywords": ["power of attorney", "general power", "அதிகார"]},
    {"value": "Construction Agreement", "tamil": "கட்டுமான ஒப்பந்தம்", "group": "title",
     "keywords": ["construction agreement", "கட்டுமான ஒப்பந்த"]},
    {"value": "Legal Heir Certificate", "tamil": "வாரிசுச் சான்றிதழ்", "group": "succession",
     "keywords": ["legal heir", "legal-heir", "வாரிசு"]},
    {"value": "Death Certificate", "tamil": "இறப்புச் சான்றிதழ்", "group": "succession",
     "keywords": ["death certificate", "இறப்பு"]},
    {"value": "Encumbrance Certificate (EC)", "tamil": "வில்லங்கச் சான்று", "group": "encumbrance",
     "keywords": ["encumbrance", "form 15", "form 16", "வில்லங்க"]},
    {"value": "Patta / Chitta", "tamil": "பட்டா / சிட்டா", "group": "revenue",
     "keywords": ["patta", "chitta", "பட்டா", "சிட்டா"]},
    {"value": "A-Register Extract", "tamil": "அ-பதிவேடு", "group": "revenue",
     "keywords": ["a-register", "a register", "அ-பதிவேடு"]},
    {"value": "Adangal", "tamil": "அடங்கல்", "group": "revenue",
     "keywords": ["adangal", "அடங்கல்"]},
    {"value": "FMB Sketch", "tamil": "புல வரைபடம்", "group": "revenue",
     "keywords": ["fmb", "field measurement", "புல வரைபட"]},
    {"value": "TSLR Extract", "tamil": "நகர நில அளவைப் பதிவேடு", "group": "revenue",
     "keywords": ["tslr", "town survey"]},
    {"value": "Property Tax Receipt", "tamil": "சொத்து வரி ரசீது", "group": "revenue",
     "keywords": ["property tax", "சொத்து வரி"]},
    {"value": "Layout Approval (DTCP / CMDA)", "tamil": "மனைப்பிரிவு அங்கீகாரம்", "group": "approval",
     "keywords": ["dtcp", "cmda", "layout approval", "மனைப்பிரிவு"]},
    {"value": "Building Plan Approval", "tamil": "கட்டட வரைபட அனுமதி", "group": "approval",
     "keywords": ["building plan", "planning permit", "கட்டட வரைபட"]},
    {"value": "Completion Certificate", "tamil": "பணி நிறைவுச் சான்றிதழ்", "group": "approval",
     "keywords": ["completion certificate", "occupancy", "பணி நிறைவு"]},
    {"value": "Identity Proof (Aadhaar/PAN)", "tamil": "அடையாளச் சான்று", "group": "identity",
     "keywords": ["aadhaar", "pan card", "identity"]},
    {"value": "Other Ancillary Document", "tamil": "பிற ஆவணம்", "group": "other", "keywords": []},
]

DOCUMENT_TYPE_VALUES = [str(d["value"]) for d in DOCUMENT_TYPES]


def document_type_label(value: str) -> str:
    """"Patta / Chitta (பட்டா / சிட்டா)"; older type names are returned as stored."""
    for d in DOCUMENT_TYPES:
        if d["value"] == value:
            return f"{d['value']} ({d['tamil']})"
    return value


def prompt_glossary() -> str:
    """Document types with Tamil names, for the AI prompt."""
    return "; ".join(f"{d['value']} ({d['tamil']})" for d in DOCUMENT_TYPES if d["group"] != "other")
