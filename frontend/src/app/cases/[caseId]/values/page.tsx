"use client";

import React, { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { AuthenticatedShell } from "@/components/layout/authenticated-shell";
import { useCases } from "@/context/case-context";
import { ExtractedValue } from "@/types";
import { fetchAuthenticatedBlobUrl, fetchCaseValues, pageImagePath, reviewValue } from "@/lib/api";
import { IconArrowLeft, IconCheckCircle, IconEye, IconX } from "@/components/icons";

// P1-16, ADR-0004: every machine-read value stays unconfirmed until the advocate checks it against the page.

const ENGINE_LABEL: Record<string, string> = {
  text_layer: "PDF text",
  tesseract: "OCR (Tamil + English)",
  gemini: "OCR (Gemini)",
  rapidocr: "OCR (English only)",
  legacy: "Old OCR",
};

const CROSSCHECK: Record<ExtractedValue["crosscheck"], { label: string; style: string; hint: string }> = {
  exact: {
    label: "From the PDF's text",
    style: "bg-slate-50 text-slate-700 border-slate-200",
    hint: "Read from the PDF's own text layer, not by OCR.",
  },
  agrees: {
    label: "Both OCR engines agree",
    style: "bg-emerald-50 text-[#16805D] border-emerald-200",
    hint: "Gemini and Tesseract read the same value.",
  },
  disagrees: {
    label: "Engines disagree — check",
    style: "bg-rose-50 text-[#C03945] border-rose-200",
    hint: "Gemini read this value but Tesseract did not. It may be misread or invented (R-39).",
  },
  single_engine: {
    label: "One OCR engine — check",
    style: "bg-amber-50 text-amber-800 border-amber-200",
    hint: "Read by one OCR engine only; nothing to compare it with.",
  },
};

type Filter = "review" | "disagrees" | "all";

function ValuesContent() {
  const params = useParams();
  const caseId = params.caseId as string;
  const { getCaseById, addToast, loadCaseDetails } = useCases();
  const currentCase = getCaseById(caseId);

  const [values, setValues] = useState<ExtractedValue[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>("review");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editText, setEditText] = useState("");
  const [preview, setPreview] = useState<{ value: ExtractedValue; url: string | null; error?: string } | null>(null);

  const applyResult = useCallback((res: Awaited<ReturnType<typeof fetchCaseValues>>) => {
    setLoading(false);
    if (res.success && res.data) {
      setValues(res.data);
      setError(null);
    } else {
      setError(res.error || "Could not load values.");
    }
  }, []);

  const reread = async () => {
    setLoading(true);
    applyResult(await fetchCaseValues(caseId, true));
  };

  useEffect(() => {
    if (!caseId) return;
    let active = true;
    loadCaseDetails(caseId);
    fetchCaseValues(caseId).then((res) => {
      if (active) applyResult(res);
    });
    return () => {
      active = false;
    };
  }, [caseId, loadCaseDetails, applyResult]);

  const counts = useMemo(
    () => ({
      review: values.filter((v) => v.status === "unconfirmed").length,
      disagrees: values.filter((v) => v.status === "unconfirmed" && v.crosscheck === "disagrees").length,
      all: values.length,
    }),
    [values]
  );

  const shown = values.filter((v) =>
    filter === "all" ? true : filter === "review" ? v.status === "unconfirmed" : v.status === "unconfirmed" && v.crosscheck === "disagrees"
  );

  const byDocument = useMemo(() => {
    const groups = new Map<string, ExtractedValue[]>();
    shown.forEach((v) => groups.set(v.documentName || v.documentId, [...(groups.get(v.documentName || v.documentId) || []), v]));
    return Array.from(groups.entries());
  }, [shown]);

  const save = async (v: ExtractedValue, action: "confirm" | "correct" | "reset", corrected?: string) => {
    const res = await reviewValue(v.id, action, corrected);
    if (!res.success || !res.data) {
      addToast("Not Saved", res.error || "The server refused the change.", "warning");
      return;
    }
    const saved = res.data;
    setValues((prev) => prev.map((x) => (x.id === saved.id ? saved : x)));
    setEditingId(null);
  };

  const openPage = async (v: ExtractedValue) => {
    setPreview({ value: v, url: null });
    const res = await fetchAuthenticatedBlobUrl(pageImagePath(v.documentId, v.pageNumber, v.value));
    setPreview((cur) => (cur && cur.value.id === v.id ? { value: v, url: res.data || null, error: res.error } : cur));
  };

  const closePage = () => {
    if (preview?.url) URL.revokeObjectURL(preview.url);
    setPreview(null);
  };

  return (
    <AuthenticatedShell>
      <div className="space-y-6 max-w-5xl mx-auto">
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
              <h1 className="text-xl font-extrabold text-[#16325C]">Check Values</h1>
              <p className="text-xs text-[#66758A]">
                {currentCase?.caseNumber ? `${currentCase.caseNumber} · ` : ""}Dates, survey numbers, document numbers,
                patta numbers and extents read by machine. Confirm each against the page before relying on it.
              </p>
            </div>
          </div>
          <button
            onClick={reread}
            className="px-4 py-2 rounded-xl border border-[#E3E9F2] bg-white text-xs font-bold text-[#172B4D] hover:bg-[#F7F9FC]"
            title="Read the values again from the stored documents (keeps what you already confirmed)"
          >
            Re-read documents
          </button>
        </div>

        <div className="p-3 rounded-xl border border-amber-300 bg-amber-50 text-[11px] text-amber-950 leading-relaxed">
          <strong>Machine-read values can be wrong.</strong> OCR misreads faint scans, and AI reading can write a plausible
          value where the page is blurred. Nothing here is confirmed until you check it against the page.
        </div>

        <div className="flex flex-wrap gap-2 text-xs">
          {([
            ["review", `To review (${counts.review})`],
            ["disagrees", `Engines disagree (${counts.disagrees})`],
            ["all", `All (${counts.all})`],
          ] as Array<[Filter, string]>).map(([key, label]) => (
            <button
              key={key}
              onClick={() => setFilter(key)}
              className={`px-3 py-1.5 rounded-lg border font-bold ${
                filter === key ? "bg-[#16325C] text-white border-[#16325C]" : "bg-white text-[#172B4D] border-[#E3E9F2]"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {error && <div className="p-3 rounded-xl border border-rose-200 bg-rose-50 text-xs text-[#C03945]">{error}</div>}

        {loading ? (
          <div className="p-8 text-center text-xs text-[#66758A]">Loading values…</div>
        ) : byDocument.length === 0 ? (
          <div className="p-10 text-center bg-white rounded-2xl border border-[#E3E9F2] text-xs text-[#66758A]">
            {values.length === 0
              ? "No values have been read yet. Upload documents, or use “Re-read documents” for documents uploaded earlier."
              : "Nothing left in this view."}
          </div>
        ) : (
          byDocument.map(([docName, items]) => (
            <div key={docName} className="bg-white rounded-2xl border border-[#E3E9F2] shadow-xs overflow-hidden">
              <div className="px-4 py-3 border-b border-[#E3E9F2] bg-[#F7F9FC] text-sm font-extrabold text-[#16325C]">{docName}</div>
              <div className="divide-y divide-[#E3E9F2]">
                {items.map((v) => {
                  const cc = CROSSCHECK[v.crosscheck];
                  return (
                    <div key={v.id} className="p-4 flex flex-col md:flex-row md:items-center gap-3 text-xs">
                      <div className="md:w-28 text-[#66758A] font-semibold">{v.kindLabel}</div>
                      <div className="flex-1 space-y-1">
                        {editingId === v.id ? (
                          <input
                            autoFocus
                            value={editText}
                            onChange={(e) => setEditText(e.target.value)}
                            className="w-full max-w-xs px-2.5 py-1.5 rounded-lg border border-[#2457C5] font-mono text-sm"
                          />
                        ) : (
                          <div className="font-mono text-sm text-[#172B4D]">
                            {v.status === "corrected" ? (
                              <>
                                <span className="line-through text-[#66758A] mr-2">{v.value}</span>
                                <span className="font-bold">{v.correctedValue}</span>
                              </>
                            ) : (
                              v.value
                            )}
                          </div>
                        )}
                        {v.context && <div className="text-[11px] text-[#66758A] truncate max-w-xl">… {v.context} …</div>}
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="text-[10px] text-[#66758A]">
                            Page {v.pageNumber} · {ENGINE_LABEL[v.engine] || v.engine}
                          </span>
                          <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded border ${cc.style}`} title={cc.hint}>
                            {cc.label}
                          </span>
                          {v.status !== "unconfirmed" && (
                            <span className="text-[10px] font-bold px-1.5 py-0.5 rounded border bg-[#16805D]/10 text-[#16805D] border-[#16805D]/20">
                              {v.status === "confirmed" ? "Confirmed by you" : "Corrected by you"}
                            </span>
                          )}
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <button
                          onClick={() => openPage(v)}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-[#E3E9F2] bg-white font-bold text-[#172B4D] hover:border-[#2457C5]"
                        >
                          <IconEye className="w-3.5 h-3.5" /> View page
                        </button>
                        {editingId === v.id ? (
                          <>
                            <button
                              onClick={() => save(v, "correct", editText)}
                              className="px-2.5 py-1.5 rounded-lg bg-[#2457C5] text-white font-bold"
                            >
                              Save correction
                            </button>
                            <button onClick={() => setEditingId(null)} className="px-2.5 py-1.5 rounded-lg border border-[#E3E9F2] font-bold">
                              Cancel
                            </button>
                          </>
                        ) : v.status === "unconfirmed" ? (
                          <>
                            <button
                              onClick={() => save(v, "confirm")}
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-[#16805D] text-white font-bold"
                            >
                              <IconCheckCircle className="w-3.5 h-3.5" /> Confirm
                            </button>
                            <button
                              onClick={() => {
                                setEditingId(v.id);
                                setEditText(v.value);
                              }}
                              className="px-2.5 py-1.5 rounded-lg border border-[#E3E9F2] bg-white font-bold text-[#172B4D]"
                            >
                              Correct
                            </button>
                          </>
                        ) : (
                          <button onClick={() => save(v, "reset")} className="px-2.5 py-1.5 rounded-lg border border-[#E3E9F2] bg-white font-bold text-[#66758A]">
                            Undo
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          ))
        )}

        {preview && (
          <div className="fixed inset-0 bg-slate-900/60 z-50 flex items-center justify-center p-4" onClick={closePage}>
            <div className="bg-white rounded-2xl max-w-3xl w-full max-h-[90vh] flex flex-col overflow-hidden" onClick={(e) => e.stopPropagation()}>
              <div className="p-3 border-b border-[#E3E9F2] flex items-center justify-between text-xs">
                <span className="font-bold text-[#16325C]">
                  {preview.value.documentName} · page {preview.value.pageNumber} · {preview.value.kindLabel}:{" "}
                  <span className="font-mono">{preview.value.value}</span>
                </span>
                <button onClick={closePage} className="p-1.5 rounded-lg border border-[#E3E9F2]" title="Close">
                  <IconX className="w-3.5 h-3.5" />
                </button>
              </div>
              <div className="p-2 overflow-auto bg-[#F7F9FC]">
                {preview.url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={preview.url} alt={`Page ${preview.value.pageNumber}`} className="w-full h-auto" />
                ) : preview.error ? (
                  <p className="p-6 text-center text-xs text-[#C03945]">{preview.error}</p>
                ) : (
                  <p className="p-6 text-center text-xs text-[#66758A]">Loading page…</p>
                )}
              </div>
              <p className="p-2 text-[10px] text-[#66758A] border-t border-[#E3E9F2]">
                The value is outlined in orange where it could be located. If there is no outline, the OCR engine that keeps word positions did not read this value — find it by eye, and treat it with extra care.
              </p>
            </div>
          </div>
        )}
      </div>
    </AuthenticatedShell>
  );
}

export default function CaseValuesPage() {
  return (
    <Suspense fallback={<div className="p-8 text-center text-xs text-[#66758A]">Loading values…</div>}>
      <ValuesContent />
    </Suspense>
  );
}
