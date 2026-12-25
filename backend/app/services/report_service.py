import io
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont

from app.core.tn_documents import document_type_label
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    HRFlowable,
)

from app.core.matters import BANK, is_bank, matter_label, report_title

OPINION_PENDING = "Opinion Pending"

# One fixed wording per outcome the advocate can select (ADR-0001, source 2).
# The system never writes a conclusion the advocate did not choose.
_OPINION_CONCLUSIONS: Dict[str, str] = {
    "Clear and Marketable Title": (
        "I am of the opinion that the title to the Schedule Property is clear and marketable, "
        "and that a valid equitable mortgage can be created in favour of {bank} by deposit of the original title deeds."
    ),
    "Clear with Pre-Disbursement Conditions": (
        "Subject to strict compliance with the pre-disbursement conditions stated in this report, I am of the opinion "
        "that the title to the Schedule Property is clear and marketable, and that a valid equitable mortgage can be "
        "created in favour of {bank} by deposit of the original title deeds."
    ),
    "Defective Title - Unfit for Mortgage": (
        "For the reasons stated in this report, I am of the opinion that the title to the Schedule Property is "
        "defective, and the property is not fit for creation of a mortgage in favour of {bank}."
    ),
    "Awaiting Critical Query Resolution": (
        "My opinion on the title to the Schedule Property is withheld until the queries raised with {bank} are "
        "resolved. This report is not a title clearance."
    ),
    OPINION_PENDING: "No legal opinion has been recorded yet. This draft is not a title opinion.",
}

NOT_ENTERED = "Not entered"
NOT_WRITTEN = "[Not yet written by the advocate]"
NONE_RECORDED = "[None recorded by the advocate]"


# Individual and corporate clients (P1-23): the same outcomes the advocate chooses from, worded for a
# client instead of a bank. "{purchase}" is filled only when the client is a prospective purchaser;
# for an owner, developer or other client the opinion stops at the title.
_CLIENT_OPINION_CONCLUSIONS: Dict[str, str] = {
    "Clear and Marketable Title": (
        "I am of the opinion that the title to the Schedule Property is clear and marketable{purchase_ok}."
    ),
    "Clear with Pre-Disbursement Conditions": (
        "Subject to strict compliance with the conditions stated in this report, I am of the opinion that the "
        "title to the Schedule Property is clear and marketable{purchase_ok}."
    ),
    "Defective Title - Unfit for Mortgage": (
        "For the reasons stated in this report, I am of the opinion that the title to the Schedule Property is "
        "defective{purchase_not_ok}."
    ),
    "Awaiting Critical Query Resolution": (
        "My opinion on the title to the Schedule Property is withheld until the documents and clarifications "
        "requested from {client} are furnished. This report is not a title clearance."
    ),
    OPINION_PENDING: "No legal opinion has been recorded yet. This draft is not a title opinion.",
}

# How each stored outcome is shown for a non-bank matter. The stored value does not change.
_CLIENT_OUTCOME_LABELS: Dict[str, str] = {
    "Clear with Pre-Disbursement Conditions": "Clear Subject to Conditions",
    "Defective Title - Unfit for Mortgage": "Defective Title",
}


def outcome_label(outcome: Optional[str], matter_type: Optional[str] = BANK) -> str:
    outcome = outcome or OPINION_PENDING
    return outcome if is_bank(matter_type) else _CLIENT_OUTCOME_LABELS.get(outcome, outcome)


def opinion_conclusion(outcome: Optional[str], bank_name: Optional[str], matter_type: Optional[str] = BANK,
                       client_name: Optional[str] = None, client_role: Optional[str] = None) -> str:
    """Returns the fixed conclusion wording for the selected outcome. Unknown outcomes are treated as pending."""
    if is_bank(matter_type):
        template = _OPINION_CONCLUSIONS.get(outcome or "", _OPINION_CONCLUSIONS[OPINION_PENDING])
        return template.format(bank=(bank_name or "").strip() or "the Bank")
    template = _CLIENT_OPINION_CONCLUSIONS.get(outcome or "", _CLIENT_OPINION_CONCLUSIONS[OPINION_PENDING])
    client = (client_name or "").strip() or "the client"
    purchaser = client_role == "Prospective Purchaser"
    return template.format(
        client=client,
        purchase_ok=f", and that {client} may purchase the Schedule Property" if purchaser else "",
        purchase_not_ok=(f", and I advise {client} not to purchase the Schedule Property until the defects "
                         "stated in this report are cured") if purchaser else "",
    )


# Fonts (P1-08). Helvetica has no Tamil glyphs, so Tamil names, addresses and advocate text printed
# as empty boxes. Hind Madurai covers Tamil and Latin in one font; one font matters because
# ReportLab mis-shapes words that mix fonts. Tamil is shaped with HarfBuzz (uharfbuzz).
FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
BODY_FONT, BODY_BOLD = "HindMadurai", "HindMadurai-Bold"
_TAMIL = re.compile(r"[\u0B80-\u0BFF]")


class TamilPrintingUnavailable(RuntimeError):
    """Tamil cannot be printed correctly (HarfBuzz shaping missing)."""


def _register_fonts() -> None:
    registered = set(pdfmetrics.getRegisteredFontNames())
    for name, file in ((BODY_FONT, "HindMadurai-Regular.ttf"), (BODY_BOLD, "HindMadurai-Bold.ttf")):
        if name not in registered:
            # shapable: ReportLab shapes a paragraph only when its style's font is shapable.
            pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / file), shapable=True))
    # No italic files: italic maps to regular, so <i> never falls back to a font without Tamil.
    registerFontFamily(BODY_FONT, normal=BODY_FONT, bold=BODY_BOLD, italic=BODY_FONT, boldItalic=BODY_BOLD)


def _use_modern_tamil_letters() -> None:
    """
    ReportLab shapes with features kern+liga+dlig by default. In Hind Madurai, 'dlig'
    (discretionary ligatures) selects the pre-1978 Tamil letter forms for ணை, லை, ளை, னை;
    current documents use the reformed script, so dlig is switched off. ReportLab exposes no
    setting for this, so the default features dict of shapeFragWord is adjusted in place.
    """
    from reportlab.pdfbase import ttfonts
    defaults = getattr(ttfonts.shapeFragWord, "__defaults__", None) or ()
    if defaults and isinstance(defaults[0], dict):
        defaults[0]["dlig"] = False


_register_fonts()
_use_modern_tamil_letters()


def tamil_shaping_available() -> bool:
    return bool(pdfmetrics.getFont(BODY_FONT).shapable)


def _p(text: Optional[str]) -> str:
    """
    Escapes advocate/user text for ReportLab's mini-markup and keeps line breaks. Unshaped Tamil
    prints vowel signs in the wrong order, so a document with Tamil text is refused rather than
    printed wrongly (ADR-0001).
    """
    s = escape(text or "")
    if _TAMIL.search(s) and not tamil_shaping_available():
        raise TamilPrintingUnavailable(
            "This document contains Tamil text, but Tamil shaping is not available on the server "
            "(install uharfbuzz). It was not generated, to avoid printing Tamil incorrectly.")
    return s.replace("\n", "<br/>")


class ReportService:
    @staticmethod
    def _styles() -> Dict[str, ParagraphStyle]:
        styles = getSampleStyleSheet()
        return {
            "title": ParagraphStyle("DocTitle", parent=styles["Normal"], shaping=1, fontName=BODY_BOLD, fontSize=15,
                                    leading=19, textColor=colors.HexColor("#10233F"), alignment=1),
            "subtitle": ParagraphStyle("DocSubtitle", parent=styles["Normal"], shaping=1, fontName=BODY_FONT, fontSize=9.5,
                                       leading=13, textColor=colors.HexColor("#475569"), alignment=1),
            "h1": ParagraphStyle("Heading1", parent=styles["Normal"], shaping=1, fontName=BODY_BOLD, fontSize=10.5,
                                 leading=14, textColor=colors.HexColor("#10233F"), spaceBefore=10, spaceAfter=4),
            "body": ParagraphStyle("Body", parent=styles["Normal"], shaping=1, fontName=BODY_FONT, fontSize=9, leading=13,
                                   textColor=colors.HexColor("#1E293B")),
            "muted": ParagraphStyle("Muted", parent=styles["Normal"], shaping=1, fontName=BODY_FONT, fontSize=9,
                                    leading=13, textColor=colors.HexColor("#64748B")),
            "label": ParagraphStyle("BoldLabel", parent=styles["Normal"], shaping=1, fontName=BODY_BOLD, fontSize=9,
                                    leading=13, textColor=colors.HexColor("#10233F")),
        }

    @staticmethod
    def _letterhead(elements: list, st: Dict[str, ParagraphStyle], chamber_name: str, advocate_name: str,
                    enrollment: str, chamber_address: str) -> None:
        # Letterhead comes only from the chamber profile; nothing is hardcoded (R-01).
        heading = (chamber_name or advocate_name or "").strip()
        if heading:
            elements.append(Paragraph(_p(heading.upper()), st["title"]))
        lines = [f"<b>{_p(advocate_name)}</b>" if advocate_name else ""]
        if enrollment:
            lines.append(f"Enrolment No.: {_p(enrollment)}")
        if chamber_address:
            lines.append(_p(chamber_address))
        text = "<br/>".join(line for line in lines if line)
        if text:
            elements.append(Paragraph(text, st["subtitle"]))
        elements.append(Spacer(1, 8))
        elements.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#10233F"),
                                   spaceBefore=4, spaceAfter=10))

    @staticmethod
    def _section_text(elements: list, st: Dict[str, ParagraphStyle], text: Optional[str]) -> None:
        if text and text.strip():
            elements.append(Paragraph(_p(text.strip()), st["body"]))
        else:
            elements.append(Paragraph(NOT_WRITTEN, st["muted"]))

    @staticmethod
    def _section_list(elements: list, st: Dict[str, ParagraphStyle], items: Optional[List[str]]) -> None:
        clean = [i for i in (items or []) if i and str(i).strip()]
        if not clean:
            elements.append(Paragraph(NONE_RECORDED, st["muted"]))
            return
        for idx, item in enumerate(clean):
            elements.append(Paragraph(f"{idx + 1}. {_p(str(item).strip())}", st["body"]))
            elements.append(Spacer(1, 3))

    @staticmethod
    def generate_lsr_pdf_bytes(
        report_data: Dict[str, Any],
        case_data: Dict[str, Any],
        documents: List[Dict[str, Any]],
    ) -> bytes:
        """Renders the Legal Scrutiny Report exactly as the advocate wrote and chose it (ADR-0001)."""
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40)
        st = ReportService._styles()
        elements: list = []

        advocate_name = report_data.get("advocateName") or ""
        ReportService._letterhead(
            elements, st,
            chamber_name=report_data.get("chamberName") or "",
            advocate_name=advocate_name,
            enrollment=report_data.get("barEnrollmentNumber") or "",
            chamber_address=report_data.get("chamberAddress") or "",
        )

        matter_type = case_data.get("matter_type") or BANK
        bank_matter = is_bank(matter_type)
        elements.append(Paragraph(report_title(matter_type), st["title"]))
        if not report_data.get("isSigned"):
            recipient = "the bank" if bank_matter else "the client"
            elements.append(Paragraph(f"DRAFT — not approved by the advocate. Not for submission to {recipient}.",
                                      st["subtitle"]))
        elements.append(Spacer(1, 8))

        borrower = case_data.get("borrower_name") or ""
        if case_data.get("co_borrower_name"):
            borrower = f"{borrower} & {case_data.get('co_borrower_name')}"
        outcome = report_data.get("opinionOutcome") or OPINION_PENDING
        if bank_matter:
            party_rows = [
                [Paragraph("Borrower:", st["label"]), Paragraph(_p(borrower), st["body"]),
                 Paragraph("Bank:", st["label"]),
                 Paragraph(_p(f"{case_data.get('bank_name') or ''} - {case_data.get('branch') or ''}"), st["body"])],
                [Paragraph("Loan Amount:", st["label"]), Paragraph(_p(case_data.get("loan_amount")), st["body"]),
                 Paragraph("Opinion:", st["label"]), Paragraph(f"<b>{_p(outcome)}</b>", st["body"])],
            ]
        else:
            party_rows = [
                [Paragraph("Client:", st["label"]), Paragraph(_p(borrower), st["body"]),
                 Paragraph("Case type:", st["label"]), Paragraph(_p(matter_label(matter_type)), st["body"])],
                [Paragraph("Client role:", st["label"]),
                 Paragraph(_p(case_data.get("client_role") or NOT_ENTERED), st["body"]),
                 Paragraph("Opinion:", st["label"]),
                 Paragraph(f"<b>{_p(outcome_label(outcome, matter_type))}</b>", st["body"])],
            ]
        meta_data = [
            [Paragraph("Report Ref:", st["label"]), Paragraph(_p(report_data.get("reportRefNumber")), st["body"]),
             Paragraph("Date:", st["label"]), Paragraph(_p(str(report_data.get("reportDate") or "")), st["body"])],
            *party_rows,
        ]
        meta_table = Table(meta_data, colWidths=[75, 185, 60, 195])
        meta_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elements.append(meta_table)
        elements.append(Spacer(1, 10))

        # 1. Schedule property — facts entered at intake.
        elements.append(Paragraph("1. SCHEDULE PROPERTY PARTICULARS", st["h1"]))
        elements.append(Paragraph(
            f"<b>Address:</b> {_p(case_data.get('property_address'))}<br/>"
            f"<b>Survey No.:</b> {_p(case_data.get('survey_number') or NOT_ENTERED)} | "
            f"<b>Patta No.:</b> {_p(case_data.get('khata_number') or NOT_ENTERED)}<br/>"
            # Blank boundaries print as "Not entered", never as an invented value (R-46).
            f"<b>Boundaries:</b> North: {_p(case_data.get('boundary_north') or NOT_ENTERED)} | "
            f"South: {_p(case_data.get('boundary_south') or NOT_ENTERED)} | "
            f"East: {_p(case_data.get('boundary_east') or NOT_ENTERED)} | "
            f"West: {_p(case_data.get('boundary_west') or NOT_ENTERED)}",
            st["body"],
        ))

        # 2. Documents examined — values as read; unknowns say so instead of guessing.
        elements.append(Paragraph("2. DOCUMENTS EXAMINED", st["h1"]))
        doc_rows = [[Paragraph("Sl", st["label"]), Paragraph("Document", st["label"]),
                     Paragraph("Type", st["label"]), Paragraph("Date / Doc No.", st["label"])]]
        for idx, d in enumerate(documents):
            doc_rows.append([
                Paragraph(str(idx + 1), st["body"]),
                Paragraph(_p(d.get("file_name")), st["body"]),
                Paragraph(_p(document_type_label(d.get("doc_type") or "")), st["body"]),
                Paragraph(f"{_p(d.get('doc_date') or 'Date not detected')}<br/>"
                          f"{_p(d.get('registration_number') or 'Doc No. not detected')}", st["body"]),
            ])
        if len(doc_rows) == 1:
            doc_rows.append([Paragraph("-", st["body"]), Paragraph("No documents uploaded", st["muted"]),
                             Paragraph("", st["body"]), Paragraph("", st["body"])])
        doc_table = Table(doc_rows, colWidths=[25, 225, 135, 130])
        doc_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EDF2F7")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elements.append(doc_table)

        # 3–7. Everything the advocate writes, printed as written.
        elements.append(Paragraph("3. FLOW OF TITLE", st["h1"]))
        ReportService._section_text(elements, st, report_data.get("chainOfTitleNarrative"))

        elements.append(Paragraph("4. ENCUMBRANCE AND REVENUE RECORDS", st["h1"]))
        elements.append(Paragraph("<b>Encumbrance:</b>", st["body"]))
        ReportService._section_text(elements, st, report_data.get("encumbranceVerificationNotes"))
        elements.append(Spacer(1, 4))
        elements.append(Paragraph("<b>Revenue records:</b>", st["body"]))
        ReportService._section_text(elements, st, report_data.get("revenueRecordsNotes"))

        elements.append(Paragraph("5. PRE-DISBURSEMENT CONDITIONS" if bank_matter
                                  else "5. CONDITIONS BEFORE THE TRANSACTION", st["h1"]))
        ReportService._section_list(elements, st, report_data.get("preDisbursementConditions"))

        elements.append(Paragraph("6. POST-DISBURSEMENT CONDITIONS" if bank_matter
                                  else "6. CONDITIONS AFTER THE TRANSACTION", st["h1"]))
        ReportService._section_list(elements, st, report_data.get("postDisbursementConditions"))

        elements.append(Paragraph("7. GENERAL OBSERVATIONS", st["h1"]))
        ReportService._section_text(elements, st, report_data.get("generalObservations"))

        # 8. Opinion — the fixed wording for the outcome the advocate selected.
        elements.append(Paragraph("8. LEGAL OPINION", st["h1"]))
        elements.append(Paragraph(_p(opinion_conclusion(
            outcome, case_data.get("bank_name"), matter_type,
            client_name=borrower, client_role=case_data.get("client_role"))), st["body"]))
        elements.append(Spacer(1, 18))

        ReportService._signature_block(elements, st, report_data, advocate_name)

        doc.build(elements)
        buffer.seek(0)
        return buffer.getvalue()

    @staticmethod
    def _signature_block(elements: list, st: Dict[str, ParagraphStyle], report_data: Dict[str, Any],
                         advocate_name: str) -> None:
        # Approval is an advocate action recorded in the system; it is not a digital signature (R-10).
        if report_data.get("isSigned"):
            signed_at = report_data.get("signedAt") or ""
            elements.append(Paragraph(f"<b>Approved for issue by the advocate on {_p(signed_at[:10])}.</b>",
                                      st["label"]))
        else:
            elements.append(Paragraph("<b>Status:</b> Draft — awaiting the advocate's approval.", st["label"]))
        elements.append(Spacer(1, 22))
        elements.append(Paragraph("Signature: ______________________________", st["body"]))
        if advocate_name:
            elements.append(Paragraph(_p(advocate_name), st["body"]))
        if report_data.get("barEnrollmentNumber"):
            elements.append(Paragraph(f"Enrolment No.: {_p(report_data.get('barEnrollmentNumber'))}", st["body"]))
        # The chamber's place from the profile; blank stays blank for the advocate to fill in.
        place = (report_data.get("place") or "").strip()
        elements.append(Paragraph(f"Place: {_p(place)}" if place else "Place: ______________________", st["body"]))

    @staticmethod
    def generate_query_letter_pdf_bytes(
        letter_data: Dict[str, Any],
        case_data: Dict[str, Any],
        queries: List[Dict[str, Any]],
    ) -> bytes:
        """
        Renders the requisition letter to the bank. Callers must pass only queries the advocate
        approved; each query is printed with its approved wording (ADR-0002).
        """
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=45, leftMargin=45, topMargin=40, bottomMargin=40)
        st = ReportService._styles()
        elements: list = []

        advocate_name = letter_data.get("advocateName") or ""
        ReportService._letterhead(
            elements, st,
            chamber_name=letter_data.get("chamberName") or "",
            advocate_name=advocate_name,
            enrollment=letter_data.get("barEnrollmentNumber") or "",
            chamber_address=letter_data.get("chamberAddress") or "",
        )

        today = datetime.now(timezone.utc).strftime("%d-%m-%Y")
        place = (letter_data.get("place") or "").strip()
        elements.append(Paragraph(f"Place: {_p(place)}<br/>Date: {today}" if place else f"Date: {today}", st["body"]))
        elements.append(Spacer(1, 8))
        bank_matter = is_bank(case_data.get("matter_type"))
        borrower = case_data.get("borrower_name") or ""
        if case_data.get("co_borrower_name"):
            borrower = f"{borrower} & {case_data.get('co_borrower_name')}"
        survey = (case_data.get("survey_number") or "").strip()
        property_ref = f"Property: {_p(case_data.get('property_address'))}" + (f", Survey No. {_p(survey)}" if survey else "")
        if bank_matter:
            elements.append(Paragraph(
                f"To<br/>The Branch Manager<br/>{_p(case_data.get('bank_name'))}<br/>{_p(case_data.get('branch'))}",
                st["body"],
            ))
            subject = (f"<b>Sub:</b> Legal scrutiny of title documents — requirements — Borrower: {_p(borrower)} — "
                       f"{property_ref} — Our ref: {_p(case_data.get('case_number'))}")
        else:
            # Individual / corporate client (P1-23): the letter goes to the client, not a bank.
            elements.append(Paragraph(f"To<br/>{_p(borrower)}", st["body"]))
            subject = (f"<b>Sub:</b> Verification of title documents — documents and clarifications required — "
                       f"{property_ref} — Our ref: {_p(case_data.get('case_number'))}")
        elements.append(Spacer(1, 10))
        elements.append(Paragraph(subject, st["body"]))
        elements.append(Spacer(1, 10))
        elements.append(Paragraph("Sir / Madam,", st["body"]))
        elements.append(Spacer(1, 6))
        elements.append(Paragraph(
            "On scrutiny of the documents furnished in the above matter, the following documents / "
            "clarifications are required to proceed further:", st["body"]))
        elements.append(Spacer(1, 8))

        for idx, q in enumerate(queries):
            elements.append(Paragraph(
                f"<b>{idx + 1}. {_p(q.get('title'))}</b> <font color='#64748B'>[{_p(q.get('query_code'))}]</font>",
                st["body"]))
            elements.append(Paragraph(_p(q.get("approved_text")), st["body"]))
            elements.append(Spacer(1, 6))

        elements.append(Spacer(1, 6))
        elements.append(Paragraph(
            "Kindly obtain the above from the borrower and forward the same to us to enable us to complete "
            "the scrutiny." if bank_matter else
            "Kindly furnish the above to enable us to complete the verification of title.", st["body"]))
        elements.append(Spacer(1, 22))
        elements.append(Paragraph("Yours faithfully,", st["body"]))
        elements.append(Spacer(1, 22))
        elements.append(Paragraph("Signature: ______________________________", st["body"]))
        if advocate_name:
            elements.append(Paragraph(_p(advocate_name), st["body"]))
        if letter_data.get("barEnrollmentNumber"):
            elements.append(Paragraph(f"Enrolment No.: {_p(letter_data.get('barEnrollmentNumber'))}", st["body"]))

        doc.build(elements)
        buffer.seek(0)
        return buffer.getvalue()


report_service = ReportService()
