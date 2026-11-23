import type { DocumentType } from "@/types";

/**
 * Tamil Nadu document types with Tamil names (P1-06). Must match
 * backend/app/core/tn_documents.py (checked by backend/tests/test_phase1_tn_vocabulary.py).
 * Tamil names are to be confirmed by the advocate.
 */
export type DocumentGroup = "title" | "succession" | "encumbrance" | "revenue" | "approval" | "identity" | "other";

export const DOCUMENT_TYPES: Array<{ value: DocumentType; tamil: string; group: DocumentGroup }> = [
  { value: "Sale Deed / Title Deed", tamil: "கிரையப் பத்திரம்", group: "title" },
  { value: "Mother Deed / Prior Deed", tamil: "மூலப் பத்திரம்", group: "title" },
  { value: "Settlement Deed", tamil: "செட்டில்மெண்ட் பத்திரம்", group: "title" },
  { value: "Partition Deed", tamil: "பாகப்பிரிவினைப் பத்திரம்", group: "title" },
  { value: "Gift Deed", tamil: "தானப் பத்திரம்", group: "title" },
  { value: "Release Deed", tamil: "விடுதலைப் பத்திரம்", group: "title" },
  { value: "Will / Probate", tamil: "உயில்", group: "title" },
  { value: "Power of Attorney", tamil: "அதிகாரப் பத்திரம்", group: "title" },
  { value: "Construction Agreement", tamil: "கட்டுமான ஒப்பந்தம்", group: "title" },
  { value: "Legal Heir Certificate", tamil: "வாரிசுச் சான்றிதழ்", group: "succession" },
  { value: "Death Certificate", tamil: "இறப்புச் சான்றிதழ்", group: "succession" },
  { value: "Encumbrance Certificate (EC)", tamil: "வில்லங்கச் சான்று", group: "encumbrance" },
  { value: "Patta / Chitta", tamil: "பட்டா / சிட்டா", group: "revenue" },
  { value: "A-Register Extract", tamil: "அ-பதிவேடு", group: "revenue" },
  { value: "Adangal", tamil: "அடங்கல்", group: "revenue" },
  { value: "FMB Sketch", tamil: "புல வரைபடம்", group: "revenue" },
  { value: "TSLR Extract", tamil: "நகர நில அளவைப் பதிவேடு", group: "revenue" },
  { value: "Property Tax Receipt", tamil: "சொத்து வரி ரசீது", group: "revenue" },
  { value: "Layout Approval (DTCP / CMDA)", tamil: "மனைப்பிரிவு அங்கீகாரம்", group: "approval" },
  { value: "Building Plan Approval", tamil: "கட்டட வரைபட அனுமதி", group: "approval" },
  { value: "Completion Certificate", tamil: "பணி நிறைவுச் சான்றிதழ்", group: "approval" },
  { value: "Identity Proof (Aadhaar/PAN)", tamil: "அடையாளச் சான்று", group: "identity" },
  { value: "Other Ancillary Document", tamil: "பிற ஆவணம்", group: "other" },
];

export const DOCUMENT_GROUP_LABEL: Record<DocumentGroup, string> = {
  title: "Title deeds",
  succession: "Succession",
  encumbrance: "Encumbrance",
  revenue: "Revenue records",
  approval: "Approvals",
  identity: "Identity",
  other: "Other",
};

/** "Patta / Chitta · பட்டா / சிட்டா"; older type names are shown as stored. */
export function documentTypeLabel(value: string): string {
  const t = DOCUMENT_TYPES.find((d) => d.value === value);
  return t ? `${t.value} · ${t.tamil}` : value;
}
