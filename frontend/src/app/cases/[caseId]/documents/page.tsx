"use client";

import { partyLabel } from "@/lib/matters";
import React, { useState, useRef, Suspense } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { AuthenticatedShell } from "@/components/layout/authenticated-shell";
import { useCases } from "@/context/case-context";
import { DocumentType, CaseDocument } from "@/types";
import { uploadDocumentToBackend, fetchAuthenticatedBlobUrl } from "@/lib/api";
import { WorkflowStepper } from "@/components/workflow-stepper";
import { DOCUMENT_TYPES, DOCUMENT_GROUP_LABEL, DocumentGroup, documentTypeLabel } from "@/lib/document-types";
import {
  IconFileText,
  IconUploadCloud,
  IconEye,
  IconArrowLeft,
  IconArrowRight,
  IconShield,
  IconX,
  IconCheckCircle,
  IconExternalLink,
} from "@/components/icons";

// How the server read each document (P1-04). OCR text is machine-read and unconfirmed (ADR-0004).
const READ_METHOD_LABEL: Record<string, string> = {
  text_layer: "PDF text",
  tesseract: "OCR · Tamil + English",
  gemini: "OCR · Gemini · check values",
  rapidocr: "OCR · English only",
  mixed: "PDF text + OCR",
  none: "Not read",
  legacy: "Read by the old OCR",
  pending: "Reading…",
};

function ReadStatus({ doc }: { doc: CaseDocument }) {
  if (doc.status === "Extracting Text") {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-blue-50 text-[#2457C5] border border-blue-200 animate-pulse">
        READING…
      </span>
    );
  }
  if (doc.status === "Failed") {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-rose-50 text-[#C03945] border border-rose-200">
        NOT READABLE
      </span>
    );
  }
  if (doc.status === "Review Ready") {
    return (
      <span className="inline-flex items-center gap-1.5">
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-[#16805D]/10 text-[#16805D] border border-[#16805D]/20">
          <IconCheckCircle className="w-3 h-3" />
          <span>READ</span>
        </span>
        <span className="text-[10px] text-[#66758A]">{READ_METHOD_LABEL[doc.readMethod || "legacy"] || doc.readMethod}</span>
        {doc.hardToReadPages && doc.hardToReadPages.length > 0 && (
          <span
            className="text-[10px] font-bold text-amber-800 bg-amber-50 border border-amber-200 px-1.5 py-0.5 rounded"
            title="Blurred, faint or low-resolution scan: the machine reading may be wrong. Check the original."
          >
            {doc.hardToReadPages.length === 1 ? "Page" : "Pages"} {doc.hardToReadPages.join(", ")} hard to read
          </span>
        )}
      </span>
    );
  }
  return <span className="text-[10px] text-[#66758A]">{doc.status}</span>;
}

function CaseDocumentsContent() {
  const params = useParams();
  const caseId = params.caseId as string;
  const {
    getCaseById,
    getDocumentsByCaseId,
    deleteDocument,
    backendOnline,
    loadCaseDetails,
    addToast,
  } = useCases();

  React.useEffect(() => {
    if (caseId) {
      loadCaseDetails(caseId);
    }
  }, [caseId, loadCaseDetails]);

  const currentCase = getCaseById(caseId);
  const documents = getDocumentsByCaseId(caseId);
  const readingCount = documents.filter((d) => d.status === "Extracting Text").length;
  const readCount = documents.filter((d) => d.status === "Review Ready").length;

  // Scanned documents are read on the server after upload (P1-04). Refresh until they are done.
  React.useEffect(() => {
    if (!caseId || readingCount === 0) return;
    const timer = setInterval(() => loadCaseDetails(caseId), 4000);
    return () => clearInterval(timer);
  }, [caseId, readingCount, loadCaseDetails]);

  // Upload state
  const [selectedDocType, setSelectedDocType] = useState<DocumentType>("Sale Deed / Title Deed");
  const [uploading, setUploading] = useState(false);
  const [uploadLabel, setUploadLabel] = useState("");
  const [dragActive, setDragActive] = useState(false);
  const [previewDoc, setPreviewDoc] = useState<CaseDocument | null>(null);
  const [previewBlobUrl, setPreviewBlobUrl] = useState<string | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const previewRequest = useRef(0);

  // Documents are fetched with the Authorization header and shown via blob: URLs (ADR-0003).
  const openPreview = async (doc: CaseDocument) => {
    const requestId = ++previewRequest.current;
    setPreviewDoc(doc);
    setPreviewBlobUrl(null);
    setPreviewError(null);
    if (!doc.fileUrl) return;
    if (doc.fileUrl.startsWith("blob:")) {
      setPreviewBlobUrl(doc.fileUrl); // a file just selected in this browser
      return;
    }
    const res = await fetchAuthenticatedBlobUrl(doc.fileUrl);
    if (requestId !== previewRequest.current) {
      if (res.data) URL.revokeObjectURL(res.data); // a newer preview was opened meanwhile
      return;
    }
    if (res.success && res.data) setPreviewBlobUrl(res.data);
    else setPreviewError(res.error || "Could not load the document.");
  };

  const closePreview = () => {
    previewRequest.current++;
    if (previewBlobUrl && !previewDoc?.fileUrl?.startsWith("blob:")) URL.revokeObjectURL(previewBlobUrl);
    setPreviewDoc(null);
    setPreviewBlobUrl(null);
    setPreviewError(null);
  };

  const fileInputRef = useRef<HTMLInputElement>(null);

  // Tamil Nadu document types, grouped (P1-06).
  const documentTypeGroups = (Object.keys(DOCUMENT_GROUP_LABEL) as DocumentGroup[])
    .map((group) => ({ group, types: DOCUMENT_TYPES.filter((t) => t.group === group) }))
    .filter((g) => g.types.length > 0);

  // Files go to the server only. Nothing is shown as uploaded unless the server stored it
  // (R-40: the page used to invent a registration number, page count and "Review Ready" status).
  const handleFiles = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    if (!backendOnline) {
      addToast("Not Uploaded", "The server is not reachable. Nothing was uploaded.", "warning");
      return;
    }

    setUploading(true);
    const failed: string[] = [];
    let stored = 0;
    let scanned = 0;
    for (let i = 0; i < files.length; i++) {
      const file = files[i];
      setUploadLabel(`Uploading ${i + 1} of ${files.length}: ${file.name}`);
      const res = await uploadDocumentToBackend(caseId, file, selectedDocType);
      if (res.success && res.data) {
        stored++;
        if (res.data.status === "Extracting Text") scanned++;
      } else {
        failed.push(`${file.name}: ${res.error || "upload failed"}`);
      }
    }

    await loadCaseDetails(caseId);
    setUploading(false);
    setUploadLabel("");

    if (stored > 0) {
      addToast(
        "Uploaded",
        scanned > 0
          ? `${stored} file(s) stored. ${scanned} scanned file(s) are being read; this takes a few seconds per page.`
          : `${stored} file(s) stored and read.`,
        "success"
      );
    }
    if (failed.length > 0) {
      addToast("Not Uploaded", failed.join(" · "), "warning");
    }
  };

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFiles(e.dataTransfer.files);
    }
  };

  if (!currentCase) {
    return (
      <AuthenticatedShell>
        <div className="p-12 text-center bg-white rounded-2xl border border-[#E3E9F2]">
          <h2 className="text-lg font-bold text-[#172B4D]">Case Dossier Not Found</h2>
          <p className="text-xs text-[#66758A] mt-1">Reference {caseId} does not exist in local workspace.</p>
          <Link
            href="/cases"
            className="mt-4 inline-flex items-center gap-2 px-4 py-2 bg-[#16325C] text-white text-xs font-bold rounded-xl hover:bg-[#112442] transition-colors"
          >
            <IconArrowLeft className="w-4 h-4" />
            <span>Return to All Matters</span>
          </Link>
        </div>
      </AuthenticatedShell>
    );
  }

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024 * 1024) {
      return `${Math.round(bytes / 1024)} KB`;
    }
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  // Determine stage step (Step 2 if empty, Step 3 if docs uploaded)
  const currentStepperStep = documents.length > 0 ? 3 : 2;

  return (
    <AuthenticatedShell>
      <div className="space-y-6 max-w-6xl mx-auto">
        {/* =========================================================================
            1. GUIDED PROGRESS STEPPER (Always Obvious Next Action)
           ========================================================================= */}
        <WorkflowStepper
          currentStep={currentStepperStep}
          caseId={caseId}
          nextAction={{
            label: "Proceed to Step 4: Run AI Scrutiny",
            href: `/cases/${caseId}/scrutiny`,
          }}
        />

        {/* Case Meta Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Link
              href={`/cases/${caseId}`}
              className="p-2.5 rounded-xl border border-[#E3E9F2] bg-white text-[#66758A] hover:text-[#172B4D] hover:bg-[#F7F9FC] transition-colors shadow-xs"
              title="Return to Case Overview"
            >
              <IconArrowLeft className="w-4 h-4" />
            </Link>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-xs font-bold text-[#2457C5] bg-[#EEF4FF] px-2 py-0.5 rounded border border-[#2457C5]/20">
                  {currentCase.id}
                </span>
                <span className="text-[#E3E9F2]">|</span>
                <span className="text-xs font-bold text-[#172B4D]">{currentCase.borrowerName}</span>
                <span className="text-[#E3E9F2]">|</span>
                <span className="text-xs text-[#66758A] font-medium">{partyLabel(currentCase)}</span>
              </div>
              <h1 className="text-2xl font-extrabold tracking-tight text-[#16325C] mt-1">
                Upload &amp; Organize Title Deeds
              </h1>
            </div>
          </div>
          <div className="flex items-center gap-2.5">
            <Link
              href={`/cases/${caseId}/scrutiny`}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#2457C5] hover:bg-[#1B449E] text-white text-xs font-bold shadow-md shadow-[#2457C5]/20 transition-all"
            >
              <span>Launch AI Scrutiny</span>
              <IconArrowRight className="w-4 h-4" />
            </Link>
          </div>
        </div>

        {/* =========================================================================
            2. WHAT DOCUMENTS SHOULD A LAWYER UPLOAD? (Educational Guidance Cards)
           ========================================================================= */}
        <div className="bg-white rounded-2xl border border-[#E3E9F2] shadow-xs p-5 space-y-3">
          <div className="flex items-center justify-between border-b border-[#E3E9F2]/60 pb-2">
            <div className="flex items-center gap-2">
              <IconShield className="w-4 h-4 text-[#2457C5]" />
              <h3 className="text-xs font-bold uppercase tracking-wider text-[#16325C]">
                Typical Title Documents — Tamil Nadu
              </h3>
            </div>
            <span className="text-[11px] text-[#66758A]">
              Typical documents · each bank&apos;s or client&apos;s own list may differ
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-[#F7F9FC] border border-[#E3E9F2] space-y-1">
              <span className="font-bold text-[#172B4D] block text-[11px]">1. Primary Title Deed</span>
              <p className="text-[10px] text-[#66758A] leading-relaxed">
                Registered Absolute Sale Deed conveying title to the present owner.
              </p>
            </div>

            <div className="p-3 rounded-xl bg-[#F7F9FC] border border-[#E3E9F2] space-y-1">
              <span className="font-bold text-[#172B4D] block text-[11px]">2. Prior / Link Deeds</span>
              <p className="text-[10px] text-[#66758A] leading-relaxed">
                Earlier sale, settlement or partition deeds, wills and legal-heir certificates for the title flow.
              </p>
            </div>

            <div className="p-3 rounded-xl bg-[#F7F9FC] border border-[#E3E9F2] space-y-1">
              <span className="font-bold text-[#172B4D] block text-[11px]">3. Encumbrance Cert (EC)</span>
              <p className="text-[10px] text-[#66758A] leading-relaxed">
                EC (Form 15 / 16) from TNREGINET or the Sub-Registrar Office, listing registered transactions.
              </p>
            </div>

            <div className="p-3 rounded-xl bg-[#F7F9FC] border border-[#E3E9F2] space-y-1">
              <span className="font-bold text-[#172B4D] block text-[11px]">4. Revenue Records</span>
              <p className="text-[10px] text-[#66758A] leading-relaxed">
                Patta / Chitta, A-Register, Adangal, FMB sketch (TSLR in towns) and the latest property tax receipt.
              </p>
            </div>

            <div className="p-3 rounded-xl bg-[#F7F9FC] border border-[#E3E9F2] space-y-1">
              <span className="font-bold text-[#172B4D] block text-[11px]">5. Sanctioned Plan</span>
              <p className="text-[10px] text-[#66758A] leading-relaxed">
                DTCP / CMDA layout approval, building plan approval and completion certificate where applicable.
              </p>
            </div>
          </div>
        </div>

        {/* =========================================================================
            3. LARGE DRAG-AND-DROP UPLOAD ZONE WITH "BROWSE FILES" BUTTON
           ========================================================================= */}
        <div className="bg-white rounded-2xl border border-[#E3E9F2] shadow-xs p-6 space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#E3E9F2]/60 pb-4">
            <div>
              <h2 className="text-base font-extrabold text-[#16325C]">
                Drag and Drop Legal Documents
              </h2>
              <p className="text-xs text-[#66758A]">
                Support for multi-page registered PDF deeds, Form 15 extracts, and revenue records.
              </p>
            </div>

            <div className="flex items-center gap-2">
              <span className="text-[11px] font-bold text-[#66758A]">Deed Category:</span>
              <select
                value={selectedDocType}
                onChange={(e) => setSelectedDocType(e.target.value as DocumentType)}
                className="py-1.5 px-3 rounded-xl border border-[#E3E9F2] bg-white text-xs font-bold text-[#172B4D] focus:outline-none focus:ring-2 focus:ring-[#2457C5]"
              >
                {documentTypeGroups.map(({ group, types }) => (
                  <optgroup key={group} label={DOCUMENT_GROUP_LABEL[group]}>
                    {types.map((t) => (
                      <option key={t.value} value={t.value}>
                        {t.value} · {t.tamil}
                      </option>
                    ))}
                  </optgroup>
                ))}
              </select>
            </div>
          </div>

          {/* High-Visibility Drag & Drop Zone */}
          <div
            onDragEnter={handleDrag}
            onDragLeave={handleDrag}
            onDragOver={handleDrag}
            onDrop={handleDrop}
            className={`border-2 border-dashed rounded-2xl p-8 sm:p-10 text-center transition-all ${
              dragActive
                ? "border-[#2457C5] bg-[#EEF4FF] scale-[0.99]"
                : "border-[#E3E9F2] hover:border-[#2457C5] hover:bg-[#F7F9FC]"
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept=".pdf,.png,.jpg,.jpeg,.tif,.tiff"
              onChange={(e) => handleFiles(e.target.files)}
              className="hidden"
            />

            <div className="max-w-md mx-auto space-y-4">
              <div className="w-14 h-14 rounded-2xl bg-[#EEF4FF] text-[#2457C5] flex items-center justify-center mx-auto shadow-inner">
                <IconUploadCloud className="w-7 h-7" />
              </div>

              <div className="space-y-1">
                <h3 className="text-base font-extrabold text-[#16325C]">
                  Drag and drop deed PDF files here
                </h3>
                <p className="text-xs text-[#66758A]">
                  PDF, JPEG, PNG or TIFF, several at once. Digital PDFs are read at once; scans are read by OCR (Tamil + English) in the background.
                </p>
              </div>

              {/* Prominent Browse Files Button */}
              <div>
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="inline-flex items-center gap-2 px-6 py-2.5 rounded-xl bg-[#16325C] hover:bg-[#112442] text-white text-xs font-bold shadow-xs transition-all cursor-pointer"
                >
                  <IconFileText className="w-4 h-4 text-[#2457C5]" />
                  <span>Browse Files on Computer</span>
                </button>
              </div>

              {uploading && (
                <div className="pt-2 max-w-sm mx-auto">
                  <span className="text-[11px] font-mono text-[#2457C5] font-bold animate-pulse">{uploadLabel}</span>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* =========================================================================
            4. DOSSIER TABLE & MOBILE CARDS
           ========================================================================= */}
        <div className="bg-white rounded-2xl border border-[#E3E9F2] shadow-xs overflow-hidden">
          <div className="p-4.5 border-b border-[#E3E9F2] bg-[#F7F9FC] flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <h2 className="text-sm font-extrabold text-[#16325C]">Ingested Case Dossier</h2>
              <span className="px-2.5 py-0.5 rounded-full bg-[#EEF4FF] text-[#2457C5] text-xs font-bold border border-[#2457C5]/20">
                {readCount} of {documents.length} read
              </span>
            </div>
            <span className="text-xs text-[#66758A] font-medium">
              {readingCount > 0 ? `${readingCount} being read…` : "Newest upload first"}
            </span>
          </div>

          {documents.length === 0 ? (
            <div className="p-12 text-center space-y-3">
              <div className="w-12 h-12 rounded-2xl bg-[#EEF4FF] text-[#2457C5] flex items-center justify-center mx-auto">
                <IconFileText className="w-6 h-6" />
              </div>
              <h3 className="text-sm font-bold text-[#172B4D]">No Deeds Uploaded Yet</h3>
              <p className="text-xs text-[#66758A] max-w-sm mx-auto">
                Drag and drop title deeds (PDF) above or browse from your computer to begin document parsing.
              </p>
            </div>
          ) : (
            <div>
              {/* Desktop Table View */}
              <div className="hidden md:block overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-[#F7F9FC] text-[#66758A] font-semibold border-b border-[#E3E9F2]">
                    <tr>
                      <th className="py-3 px-4">Deed / Instrument</th>
                      <th className="py-3 px-4">Classification</th>
                      <th className="py-3 px-4">Registration Reference</th>
                      <th className="py-3 px-4">Extraction &amp; Pages</th>
                      <th className="py-3 px-4">Lifecycle Status</th>
                      <th className="py-3 px-4 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E3E9F2]">
                    {documents.map((doc, idx) => (
                      <tr key={doc.id} className="hover:bg-[#F7F9FC] transition-colors">
                        <td className="py-3.5 px-4">
                          <div className="flex items-center gap-3">
                            <div className="w-8 h-8 rounded-lg bg-[#EEF4FF] text-[#2457C5] flex items-center justify-center font-bold text-xs flex-shrink-0">
                              {idx + 1}
                            </div>
                            <div>
                              <span className="font-bold text-[#16325C] block truncate max-w-xs">
                                {doc.fileName}
                              </span>
                              <span className="text-[10px] text-[#66758A]">
                                Executed: {doc.docDate}
                              </span>
                            </div>
                          </div>
                        </td>

                        <td className="py-3.5 px-4">
                          <span className="inline-block px-2.5 py-0.5 rounded-lg bg-[#F7F9FC] border border-[#E3E9F2] text-[#172B4D] text-[11px] font-semibold">
                            {documentTypeLabel(doc.docType)}
                          </span>
                        </td>

                        <td className="py-3.5 px-4 font-mono text-[11px] text-[#66758A]">
                          {doc.registrationNumber || "Doc No. not detected"}
                        </td>

                        <td className="py-3.5 px-4 font-mono text-[11px] text-[#66758A]">
                          {doc.pageCount} pgs ({formatFileSize(doc.fileSizeBytes)})
                        </td>

                        <td className="py-3.5 px-4">
                          <ReadStatus doc={doc} />
                        </td>

                        <td className="py-3.5 px-4 text-right">
                          <div className="flex items-center justify-end gap-2">
                            <button
                              onClick={() => openPreview(doc)}
                              className="p-1.5 rounded-lg border border-[#E3E9F2] bg-white text-[#66758A] hover:text-[#2457C5] hover:border-[#2457C5] transition-colors"
                              title="Preview Deed"
                            >
                              <IconEye className="w-3.5 h-3.5" />
                            </button>
                            <button
                              onClick={() => deleteDocument(doc.id)}
                              className="p-1.5 rounded-lg border border-[#E3E9F2] bg-white text-[#66758A] hover:text-[#C03945] hover:border-[#C03945]/30 transition-colors"
                              title="Remove Document"
                            >
                              <IconX className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Mobile Card View */}
              <div className="md:hidden divide-y divide-[#E3E9F2]">
                {documents.map((doc, idx) => (
                  <div key={doc.id} className="p-4 space-y-3">
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-center gap-2.5">
                        <div className="w-7 h-7 rounded-lg bg-[#EEF4FF] text-[#2457C5] flex items-center justify-center font-bold text-xs flex-shrink-0">
                          {idx + 1}
                        </div>
                        <div>
                          <span className="font-bold text-xs text-[#16325C] block">
                            {doc.fileName}
                          </span>
                          <span className="text-[10px] text-[#66758A]">
                            {documentTypeLabel(doc.docType)} &bull; {doc.docDate}
                          </span>
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <button
                          onClick={() => openPreview(doc)}
                          className="p-1.5 rounded-lg border border-[#E3E9F2] bg-white text-[#66758A] hover:text-[#2457C5]"
                          title="Preview"
                        >
                          <IconEye className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={() => deleteDocument(doc.id)}
                          className="p-1.5 rounded-lg border border-[#E3E9F2] bg-white text-[#66758A] hover:text-[#C03945]"
                          title="Remove"
                        >
                          <IconX className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center justify-between text-[11px] text-[#66758A] bg-[#F7F9FC] p-2 rounded-xl">
                      <span className="font-mono">{doc.registrationNumber || "Doc No. not detected"}</span>
                      <span>{doc.pageCount} pgs ({formatFileSize(doc.fileSizeBytes)})</span>
                      <ReadStatus doc={doc} />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* =========================================================================
            5. OBVIOUS NEXT-STEP ACTION CARD
           ========================================================================= */}
        {documents.length > 0 && readingCount === 0 && (
          <div className="p-5 rounded-2xl bg-gradient-to-r from-[#16325C] to-[#1E437C] text-white flex flex-col sm:flex-row sm:items-center justify-between gap-4 shadow-md">
            <div className="space-y-0.5">
              <span className="text-[10px] font-bold uppercase tracking-wider text-blue-200">
                Step 3 Complete &bull; Documents Read
              </span>
              <h3 className="font-extrabold text-sm sm:text-base">
                Ready for Scrutiny
              </h3>
              <p className="text-xs text-blue-100/80">
                {readCount} of {documents.length} document(s) read. Run scrutiny to draft flags for the advocate to review. Machine-read values are unconfirmed until checked against the page.
              </p>
            </div>
            <Link
              href={`/cases/${caseId}/values`}
              className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-white/10 hover:bg-white/20 border border-white/30 text-white text-xs font-bold whitespace-nowrap self-start sm:self-auto"
            >
              <span>Check Values</span>
            </Link>
            <Link
              href={`/cases/${caseId}/scrutiny`}
              className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-[#2457C5] hover:bg-[#1B449E] text-white text-xs font-bold shadow-md shadow-[#16325C]/30 transition-all whitespace-nowrap self-start sm:self-auto transform hover:-translate-y-0.5"
            >
              <span>Launch Step 4: AI Scrutiny</span>
              <IconArrowRight className="w-4 h-4" />
            </Link>
          </div>
        )}

        {/* Preview Modal */}
        {previewDoc && (
          <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-xs z-50 flex items-center justify-center p-4">
            <div className="bg-white rounded-2xl max-w-2xl w-full max-h-[85vh] flex flex-col overflow-hidden shadow-2xl border border-[#E3E9F2]">
              <div className="p-4 border-b border-[#E3E9F2] flex items-center justify-between bg-[#F7F9FC]">
                <div>
                  <h3 className="font-bold text-sm text-[#16325C]">{previewDoc.fileName}</h3>
                  <p className="text-xs text-[#66758A]">
                    {documentTypeLabel(previewDoc.docType)} &bull; Doc No.: {previewDoc.registrationNumber || "not detected"} &bull;{" "}
                    Read as: {READ_METHOD_LABEL[previewDoc.readMethod || "legacy"] || previewDoc.readMethod}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {previewBlobUrl && (
                    <a
                      href={previewBlobUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="px-3 py-1 rounded-lg border border-[#E3E9F2] bg-white text-[#16325C] hover:bg-[#F7F9FC] text-xs font-semibold flex items-center gap-1.5 transition-colors shadow-2xs"
                    >
                      <IconExternalLink className="w-3.5 h-3.5" />
                      Open Original PDF
                    </a>
                  )}
                  <button
                    onClick={closePreview}
                    className="p-1.5 rounded-lg hover:bg-[#E3E9F2] text-[#66758A] transition-colors"
                  >
                    <IconX className="w-4 h-4" />
                  </button>
                </div>
              </div>

              <div className="flex-1 p-6 overflow-y-auto space-y-4 bg-[#F7F9FC]/50">
                {previewDoc.fileUrl && previewBlobUrl ? (
                  <iframe
                    src={previewBlobUrl}
                    className="w-full h-96 rounded-xl border border-[#E3E9F2] bg-white shadow-xs"
                    title={previewDoc.fileName}
                  />
                ) : previewDoc.fileUrl && !previewError ? (
                  <div className="h-96 flex items-center justify-center text-xs text-[#66758A]">Loading document…</div>
                ) : previewError ? (
                  <div className="p-4 rounded-xl bg-white border border-rose-200 text-xs text-[#172B4D]">
                    <strong>Document could not be loaded.</strong> {previewError}
                  </div>
                ) : (
                  <div className="space-y-3">
                    <div className="p-4 rounded-xl bg-white border border-[#E3E9F2] shadow-xs space-y-2">
                      <span className="text-[10px] uppercase font-bold text-[#66758A] tracking-wider">
                        Extracted Index Snippet
                      </span>
                      <p className="text-xs text-[#172B4D] leading-relaxed font-serif">
                        {previewDoc.sampleSnippets?.[0]?.text || "No text was extracted from this document."}
                      </p>
                    </div>

                    <div className="grid grid-cols-2 gap-3 text-xs">
                      <div className="p-3 rounded-lg bg-white border border-[#E3E9F2]">
                        <span className="text-[10px] text-[#66758A] block font-semibold">Sub-Registrar Office</span>
                        <span className="font-medium text-[#172B4D]">{previewDoc.subRegistrarOffice || "Not detected"}</span>
                      </div>
                      <div className="p-3 rounded-lg bg-white border border-[#E3E9F2]">
                        <span className="text-[10px] text-[#66758A] block font-semibold">Execution Date</span>
                        <span className="font-medium text-[#172B4D]">{previewDoc.docDate}</span>
                      </div>
                    </div>
                  </div>
                )}
              </div>

              <div className="p-3.5 border-t border-[#E3E9F2] bg-white flex justify-end">
                <button
                  onClick={closePreview}
                  className="px-4 py-2 rounded-xl bg-[#16325C] hover:bg-[#112442] text-white text-xs font-semibold transition-colors cursor-pointer"
                >
                  Close Preview
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </AuthenticatedShell>
  );
}

export default function CaseDocumentsPage() {
  return (
    <Suspense fallback={<div className="p-8 text-center text-xs text-[#66758A]">Loading document dossier...</div>}>
      <CaseDocumentsContent />
    </Suspense>
  );
}
