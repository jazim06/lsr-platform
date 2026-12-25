"use client";

import { isBankMatter, outcomeLabel, partyLabel, recipient } from "@/lib/matters";
import React, { useState, Suspense } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { AuthenticatedShell } from "@/components/layout/authenticated-shell";
import { WorkflowStepper } from "@/components/workflow-stepper";
import { useCases } from "@/context/case-context";
import { LegalOpinionOutcome } from "@/types";
import { downloadAuthenticatedFile, fetchCaseValues, reportPdfPath } from "@/lib/api";
import {
  IconArrowLeft,
  IconPrinter,
  IconDownload,
  IconEdit,
  IconCheckCircle,
  IconShield,
  IconCheck,
  IconScale,
} from "@/components/icons";

// Shown wherever the advocate has not written a section yet (ADR-0001: empty stays visibly empty).
const NOT_WRITTEN = "[Not yet written by the advocate]";
const NONE_RECORDED = "[None recorded by the advocate]";
const OPINION_PENDING: LegalOpinionOutcome = "Opinion Pending";

function CaseReportContent() {
  const params = useParams();
  const caseId = params.caseId as string;
  const {
    getCaseById,
    getDocumentsByCaseId,
    getReportByCaseId,
    updateReportData,
    signReport,
    amendReport,
    userProfile,
    addToast,
    loadCaseDetails,
  } = useCases();

  React.useEffect(() => {
    if (caseId) {
      loadCaseDetails(caseId);
    }
  }, [caseId, loadCaseDetails]);

  // Machine-read values not yet checked against the page (P1-16, ADR-0004).
  const [unconfirmedValues, setUnconfirmedValues] = useState<{ total: number; disagree: number } | null>(null);
  React.useEffect(() => {
    if (!caseId) return;
    let active = true;
    fetchCaseValues(caseId).then((res) => {
      if (active && res.success && res.data) {
        const open = res.data.filter((v) => v.status === "unconfirmed");
        setUnconfirmedValues({ total: open.length, disagree: open.filter((v) => v.crosscheck === "disagrees").length });
      }
    });
    return () => {
      active = false;
    };
  }, [caseId]);

  const currentCase = getCaseById(caseId);
  const documents = getDocumentsByCaseId(caseId);
  const report = getReportByCaseId(caseId);

  const [isEditing, setIsEditing] = useState(false);
  const [downloading, setDownloading] = useState(false);

  // Editable fields in state (filled from the saved report each time the editor opens)
  const [opinionOutcome, setOpinionOutcome] = useState<LegalOpinionOutcome>(OPINION_PENDING);
  const [chainNarrative, setChainNarrative] = useState("");
  const [encumbranceNotes, setEncumbranceNotes] = useState("");
  const [generalObservations, setGeneralObservations] = useState("");

  if (!currentCase || !report) {
    return (
      <AuthenticatedShell>
        <div className="p-12 text-center bg-white rounded-2xl border border-[#E3E9F2]">
          <h2 className="text-lg font-bold text-[#172B4D]">Report Not Loaded</h2>
          <p className="text-xs text-[#66758A] mt-1">
            The report for {caseId} could not be loaded from the server. Check your connection and reload.
          </p>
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

  // Sign gate mirrors the server (ADR-0002); the server is the authority.
  const signBlockers: string[] = [];
  if (report.opinionOutcome === OPINION_PENDING) signBlockers.push("choose a legal opinion");
  if (!report.chainOfTitleNarrative?.trim()) signBlockers.push("write the flow-of-title narrative");
  const canSign = signBlockers.length === 0;

  const openEditor = () => {
    setOpinionOutcome(report.opinionOutcome || OPINION_PENDING);
    setChainNarrative(report.chainOfTitleNarrative || "");
    setEncumbranceNotes(report.encumbranceVerificationNotes || "");
    setGeneralObservations(report.generalObservations || "");
    setIsEditing(true);
  };

  const handleSaveEdits = async () => {
    await updateReportData(caseId, {
      opinionOutcome,
      chainOfTitleNarrative: chainNarrative,
      encumbranceVerificationNotes: encumbranceNotes,
      generalObservations: generalObservations,
    });
    setIsEditing(false);
  };

  const handlePrint = () => {
    window.print();
  };

  const handleDownload = async () => {
    setDownloading(true);
    const res = await downloadAuthenticatedFile(reportPdfPath(caseId), `${isBankMatter(currentCase) ? "LSR" : "Title_Report"}_${currentCase.caseNumber}.pdf`);
    setDownloading(false);
    if (!res.success) {
      addToast("Download Failed", res.error || "The report PDF could not be downloaded.", "warning");
    }
  };

  const handleSignOff = () => {
    signReport(caseId);
  };

  const getOutcomeBadgeStyle = (outcome: LegalOpinionOutcome) => {
    switch (outcome) {
      case "Clear and Marketable Title":
        return "bg-[#16805D]/10 text-[#16805D] border-[#16805D]/30";
      case "Clear with Pre-Disbursement Conditions":
        return "bg-[#EEF4FF] text-[#2457C5] border-[#2457C5]/30";
      case "Defective Title - Unfit for Mortgage":
        return "bg-[#C03945]/10 text-[#C03945] border-[#C03945]/30";
      case "Awaiting Critical Query Resolution":
        return "bg-[#B7791F]/10 text-[#B7791F] border-[#B7791F]/30";
      case "Opinion Pending":
      default:
        return "bg-[#F7F9FC] text-[#66758A] border-dashed border-[#C7D2E1]";
    }
  };

  const conclusion =
    report.opinionConclusion || "No legal opinion has been recorded yet. This draft is not a title opinion.";

  return (
    <AuthenticatedShell>
      <div className="space-y-6 max-w-5xl mx-auto">
        {/* Top Header - Hidden in Print */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 no-print">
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
                {(report.isSigned ? "" : "Draft ") +
                  (isBankMatter(currentCase) ? "Legal Scrutiny Report (LSR)" : "Title Verification Report")}
              </h1>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {!report.isSigned && (
              <button
                onClick={() => (isEditing ? setIsEditing(false) : openEditor())}
                className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-white border border-[#E3E9F2] text-[#172B4D] hover:bg-[#F7F9FC] text-xs font-semibold transition-colors shadow-xs cursor-pointer"
              >
                <IconEdit className="w-4 h-4 text-[#66758A]" />
                <span>{isEditing ? "Close Editor" : "Edit Report"}</span>
              </button>
            )}

            <button
              onClick={handlePrint}
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-white border border-[#E3E9F2] text-[#172B4D] hover:bg-[#F7F9FC] text-xs font-bold transition-colors shadow-xs cursor-pointer"
            >
              <IconPrinter className="w-4 h-4 text-[#2457C5]" />
              <span>Print Preview</span>
            </button>

            <button
              onClick={handleDownload}
              disabled={downloading}
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-white border border-[#E3E9F2] text-[#172B4D] hover:bg-[#F7F9FC] text-xs font-bold transition-colors shadow-xs cursor-pointer disabled:opacity-60"
              title="Download the server-rendered report PDF"
            >
              <IconDownload className="w-4 h-4 text-[#16805D]" />
              <span>{downloading ? "Preparing…" : "Download PDF"}</span>
            </button>

            {!report.isSigned ? (
              <button
                onClick={handleSignOff}
                disabled={!canSign}
                title={canSign ? `Approve this report for issue to ${recipient(currentCase)}` : `Before approving: ${signBlockers.join(" and ")}`}
                className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-xl bg-[#16805D] hover:bg-[#126b4d] text-white text-xs font-bold shadow-md shadow-[#16805D]/20 transition-all cursor-pointer disabled:bg-[#9DB3A8] disabled:shadow-none disabled:cursor-not-allowed"
              >
                <IconCheckCircle className="w-4 h-4" />
                <span>Approve for Issue</span>
              </button>
            ) : (
              <div className="flex items-center gap-2">
                <div className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#16805D]/10 border border-[#16805D]/30 text-[#16805D] text-xs font-bold shadow-xs">
                  <IconCheck className="w-4 h-4" />
                  <span>Approved by Advocate</span>
                </div>
                <button
                  onClick={() => {
                    if (confirm("Unlock the report to make amendments? Status will return to Scrutiny Review.")) {
                      amendReport(caseId);
                    }
                  }}
                  className="px-3 py-2 rounded-xl border border-[#E3E9F2] bg-white hover:bg-[#F7F9FC] text-[#66758A] text-xs font-semibold transition-colors shadow-xs cursor-pointer"
                  title="Unlock to revise opinion"
                >
                  Amend Report
                </button>
              </div>
            )}
          </div>
        </div>

        {!report.isSigned && !canSign && (
          <div className="no-print rounded-xl border border-[#C7D2E1] bg-[#F7F9FC] px-4 py-3 text-xs text-[#172B4D]">
            <strong>Before you can approve this report:</strong> {signBlockers.join(" and ")}. Use “Edit Report”.
          </div>
        )}

        {!report.isSigned && unconfirmedValues && unconfirmedValues.total > 0 && (
          <div className="no-print rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs text-amber-950">
            <strong>{unconfirmedValues.total} machine-read value(s) are not yet checked against the page</strong>
            {unconfirmedValues.disagree > 0 && <> ({unconfirmedValues.disagree} where the OCR engines disagree)</>}. Survey
            numbers, extents and dates in this report should be confirmed first.{" "}
            <Link href={`/cases/${caseId}/values`} className="font-bold underline">
              Check values
            </Link>
          </div>
        )}

        {/* 6-Step Guided Workflow Progress - Hidden in Print */}
        <div className="no-print">
          <WorkflowStepper
            caseId={caseId}
            currentStep={6}
            nextAction={{
              label: isBankMatter(currentCase) ? "Print / Export LSR" : "Print / Export Report",
              onClick: handlePrint,
            }}
          />
        </div>

        {/* Advocate responsibility notice - Hidden in Print */}
        <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-xs text-amber-950 flex items-start gap-3 no-print shadow-xs">
          <IconShield className="w-5 h-5 text-amber-700 flex-shrink-0 mt-0.5" />
          <div className="space-y-0.5">
            <strong className="font-bold text-amber-950 uppercase tracking-wide">Advocate responsibility</strong>
            <p className="text-amber-900/80 leading-relaxed text-[11px]">
              Draft prepared with AI assistance. AI flags may be incomplete or wrong. Every statement in this report is
              the advocate&apos;s own, and the advocate is responsible for it.
            </p>
          </div>
        </div>

        {/* Interactive Editor Drawer when isEditing is true */}
        {isEditing && (
          <div className="bg-white p-6 rounded-2xl border-2 border-[#2457C5] shadow-xl space-y-4 text-xs no-print">
            <div className="flex items-center justify-between border-b border-[#E3E9F2] pb-3">
              <h3 className="font-bold text-sm text-[#16325C]">Edit Legal Scrutiny Report</h3>
              <button
                onClick={handleSaveEdits}
                className="px-4 py-2 rounded-xl bg-[#2457C5] hover:bg-[#1B449E] text-white font-bold flex items-center gap-1.5 text-xs shadow-xs cursor-pointer transition-colors"
              >
                <IconCheck className="w-3.5 h-3.5" />
                <span>Save Changes</span>
              </button>
            </div>

            <div className="space-y-3">
              <div>
                <label className="block font-semibold text-[#172B4D] mb-1">Legal Opinion</label>
                <select
                  value={opinionOutcome}
                  onChange={(e) => setOpinionOutcome(e.target.value as LegalOpinionOutcome)}
                  className="w-full p-2.5 rounded-xl border border-[#E3E9F2] text-xs font-bold bg-white text-[#172B4D] focus:outline-none focus:ring-2 focus:ring-[#2457C5]/30 focus:border-[#2457C5]"
                >
                  <option value="Opinion Pending">Opinion Pending (not yet decided)</option>
                  {(["Clear and Marketable Title", "Clear with Pre-Disbursement Conditions", "Defective Title - Unfit for Mortgage"] as LegalOpinionOutcome[]).map((o) => (
                    <option key={o} value={o}>{outcomeLabel(o, currentCase)}</option>
                  ))}
                  <option value="Awaiting Critical Query Resolution">Awaiting Critical Query Resolution</option>
                </select>
              </div>

              <div>
                <label className="block font-semibold text-[#172B4D] mb-1">Flow of Title (chronological)</label>
                <textarea
                  rows={5}
                  value={chainNarrative}
                  onChange={(e) => setChainNarrative(e.target.value)}
                  className="w-full p-3 rounded-xl border border-[#E3E9F2] font-mono text-xs leading-relaxed focus:outline-none focus:ring-2 focus:ring-[#2457C5]/30 focus:border-[#2457C5]"
                />
              </div>

              <div>
                <label className="block font-semibold text-[#172B4D] mb-1">Encumbrance Certificate Notes</label>
                <textarea
                  rows={3}
                  value={encumbranceNotes}
                  onChange={(e) => setEncumbranceNotes(e.target.value)}
                  className="w-full p-3 rounded-xl border border-[#E3E9F2] font-mono text-xs leading-relaxed focus:outline-none focus:ring-2 focus:ring-[#2457C5]/30 focus:border-[#2457C5]"
                />
              </div>

              <div>
                <label className="block font-semibold text-[#172B4D] mb-1">General Observations</label>
                <textarea
                  rows={3}
                  value={generalObservations}
                  onChange={(e) => setGeneralObservations(e.target.value)}
                  className="w-full p-3 rounded-xl border border-[#E3E9F2] font-mono text-xs leading-relaxed focus:outline-none focus:ring-2 focus:ring-[#2457C5]/30 focus:border-[#2457C5]"
                />
              </div>
            </div>
          </div>
        )}

        {/* =========================================================================
            FORMAL REPORT PAPER SHEET (Print Layout)
           ========================================================================= */}
        <div className="bg-white rounded-2xl border border-[#E3E9F2] shadow-sm p-6 sm:p-10 md:p-14 space-y-8 text-[#172B4D] report-sheet">
          {/* Chamber Letterhead Header — only from the chamber profile */}
          <div className="border-b-2 border-[#16325C] pb-6 text-center space-y-1">
            <div className="w-12 h-12 rounded-2xl bg-[#16325C] text-white flex items-center justify-center mx-auto mb-3 shadow-sm">
              <IconScale className="w-6 h-6 text-blue-200" />
            </div>
            <h2 className="text-xl sm:text-2xl font-serif font-extrabold tracking-wide text-[#16325C] uppercase">
              {userProfile.chamberName || report.advocateName}
            </h2>
            {report.barEnrollmentNumber && (
              <p className="text-xs text-[#66758A] font-medium font-sans">Enrolment No.: {report.barEnrollmentNumber}</p>
            )}
            <p className="text-[11px] text-[#66758A] font-sans">
              {[userProfile.address, userProfile.phone && `Tel: ${userProfile.phone}`].filter(Boolean).join(" • ")}
            </p>
          </div>

          {/* Reference Meta Box */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between text-xs border-b border-[#E3E9F2] pb-4 gap-2">
            <div>
              <span className="font-semibold text-[#66758A]">Report Reference:</span>{" "}
              <strong className="font-mono text-[#16325C] font-bold">{report.reportRefNumber}</strong>
            </div>
            <div>
              <span className="font-semibold text-[#66758A]">Date:</span>{" "}
              <strong className="text-[#172B4D] font-bold">{report.reportDate}</strong>
            </div>
          </div>

          {/* Addressee: the bank for a bank matter, the client otherwise (P1-23) */}
          {isBankMatter(currentCase) ? (
            <div className="text-xs space-y-1">
              <p className="font-semibold text-[#66758A]">To,</p>
              <p className="font-bold text-[#16325C]">The Branch Manager</p>
              <p className="text-[#172B4D] font-medium">{currentCase.bankName}</p>
              <p className="text-[#66758A]">{currentCase.branch}</p>
              <p className="pt-2 text-xs font-semibold text-[#16325C] leading-relaxed">
                <strong>SUBJECT:</strong> Title Search and Legal Scrutiny Report (LSR) for proposed credit facility of{" "}
                <strong className="text-[#2457C5]">{currentCase.loanAmount}</strong> favoring <strong>{currentCase.borrowerName}</strong>
                {currentCase.coBorrowerName ? ` & ${currentCase.coBorrowerName}` : ""}.
              </p>
            </div>
          ) : (
            <div className="text-xs space-y-1">
              <p className="font-semibold text-[#66758A]">To,</p>
              <p className="font-bold text-[#16325C]">
                {currentCase.borrowerName}
                {currentCase.coBorrowerName ? ` & ${currentCase.coBorrowerName}` : ""}
              </p>
              {currentCase.clientRole && <p className="text-[#66758A]">{currentCase.clientRole}</p>}
              <p className="pt-2 text-xs font-semibold text-[#16325C] leading-relaxed">
                <strong>SUBJECT:</strong> Verification of title to the Schedule Property and legal opinion.
              </p>
            </div>
          )}

          {/* Legal Opinion Outcome Highlight Box */}
          <div className={`p-4 rounded-xl border-2 text-center space-y-1 ${getOutcomeBadgeStyle(report.opinionOutcome)}`}>
            <span className="text-[10px] uppercase font-bold tracking-widest block">Legal Opinion</span>
            <h3 className="text-base font-extrabold tracking-wide uppercase">{outcomeLabel(report.opinionOutcome, currentCase)}</h3>
          </div>

          {/* Section 1: Property Description & Schedule */}
          <div className="space-y-3 text-xs">
            <h4 className="font-bold uppercase tracking-wider text-[#16325C] border-b border-[#E3E9F2] pb-1.5 flex items-center gap-1.5">
              <span>1. Description of Schedule Property</span>
            </h4>
            <p className="text-[#172B4D] leading-relaxed font-serif">{report.propertyDescription}</p>

            {/* Boundaries Table */}
            <div className="overflow-hidden rounded-xl border border-[#E3E9F2] text-xs mt-2">
              <table className="w-full text-left">
                <thead className="bg-[#F7F9FC] text-[#16325C] font-bold border-b border-[#E3E9F2]">
                  <tr>
                    <th className="py-2.5 px-3">Direction</th>
                    <th className="py-2.5 px-3">Boundary as entered for the case</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E3E9F2] font-serif">
                  <tr>
                    <td className="py-2.5 px-3 font-bold font-sans text-[#172B4D]">North by:</td>
                    <td className="py-2.5 px-3">{currentCase.boundaries.north}</td>
                  </tr>
                  <tr>
                    <td className="py-2.5 px-3 font-bold font-sans text-[#172B4D]">South by:</td>
                    <td className="py-2.5 px-3">{currentCase.boundaries.south}</td>
                  </tr>
                  <tr>
                    <td className="py-2.5 px-3 font-bold font-sans text-[#172B4D]">East by:</td>
                    <td className="py-2.5 px-3">{currentCase.boundaries.east}</td>
                  </tr>
                  <tr>
                    <td className="py-2.5 px-3 font-bold font-sans text-[#172B4D]">West by:</td>
                    <td className="py-2.5 px-3">{currentCase.boundaries.west}</td>
                  </tr>
                </tbody>
              </table>
            </div>

            {/* Scrutinized Documents List */}
            {documents.length > 0 && (
              <div className="overflow-hidden rounded-xl border border-[#E3E9F2] text-xs mt-3">
                <table className="w-full text-left">
                  <thead className="bg-[#F7F9FC] text-[#16325C] font-bold border-b border-[#E3E9F2]">
                    <tr>
                      <th className="py-2.5 px-3">No.</th>
                      <th className="py-2.5 px-3">Document Examined</th>
                      <th className="py-2.5 px-3">Doc No. &amp; Date</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E3E9F2] font-serif text-[11px]">
                    {documents.map((doc, idx) => (
                      <tr key={doc.id}>
                        <td className="py-2 px-3 font-sans font-bold text-[#66758A]">{idx + 1}</td>
                        <td className="py-2 px-3">
                          {doc.docType} ({doc.fileName})
                        </td>
                        <td className="py-2 px-3 font-mono">
                          {doc.registrationNumber || "Doc No. not detected"} | {doc.docDate}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Section 2: Chain of Title Devolution */}
          <div className="space-y-3 text-xs">
            <h4 className="font-bold uppercase tracking-wider text-[#16325C] border-b border-[#E3E9F2] pb-1.5">
              2. Flow of Title
            </h4>
            <div className="p-4 rounded-xl bg-[#F7F9FC] border border-[#E3E9F2] text-[#172B4D] whitespace-pre-wrap font-serif leading-relaxed text-justify">
              {report.chainOfTitleNarrative || <span className="italic text-[#66758A]">{NOT_WRITTEN}</span>}
            </div>
          </div>

          {/* Section 3: Encumbrance & revenue records */}
          <div className="space-y-3 text-xs">
            <h4 className="font-bold uppercase tracking-wider text-[#16325C] border-b border-[#E3E9F2] pb-1.5">
              3. Encumbrance &amp; Revenue Records
            </h4>
            <p className="text-[#172B4D] font-serif leading-relaxed text-justify">
              {report.encumbranceVerificationNotes || <span className="italic text-[#66758A]">{NOT_WRITTEN}</span>}
            </p>
            <p className="text-[#172B4D] font-serif leading-relaxed">
              <strong>Revenue Records:</strong>{" "}
              {report.revenueRecordsNotes || <span className="italic text-[#66758A]">{NOT_WRITTEN}</span>}
            </p>
          </div>

          {/* Section 4: Pre-Disbursement Requisitions / Conditions */}
          <div className="space-y-3 text-xs">
            <h4 className="font-bold uppercase tracking-wider text-[#C03945] border-b border-[#E3E9F2] pb-1.5">
              {isBankMatter(currentCase) ? "4. Pre-Disbursement Conditions" : "4. Conditions Before the Transaction"}
            </h4>
            {report.preDisbursementConditions.length === 0 ? (
              <p className="italic text-[#66758A]">{NONE_RECORDED}</p>
            ) : (
              <ul className="space-y-2 list-none font-serif">
                {report.preDisbursementConditions.map((cond, index) => (
                  <li key={index} className="flex items-start gap-2 bg-[#F7F9FC] p-3 rounded-xl border border-[#E3E9F2]">
                    <span className="font-sans font-bold text-[#2457C5]">{index + 1}.</span>
                    <span className="text-[#172B4D] leading-relaxed">{cond}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {/* Section 5: Post-Disbursement Conditions */}
          <div className="space-y-3 text-xs">
            <h4 className="font-bold uppercase tracking-wider text-[#16325C] border-b border-[#E3E9F2] pb-1.5">
              {isBankMatter(currentCase) ? "5. Post-Disbursement Conditions" : "5. Conditions After the Transaction"}
            </h4>
            {report.postDisbursementConditions.length === 0 ? (
              <p className="italic text-[#66758A]">{NONE_RECORDED}</p>
            ) : (
              <ul className="space-y-1.5 list-disc pl-5 font-serif text-[#172B4D]">
                {report.postDisbursementConditions.map((cond, index) => (
                  <li key={index} className="leading-relaxed">
                    {cond}
                  </li>
                ))}
              </ul>
            )}
          </div>

          {/* Section 6: General observations */}
          <div className="space-y-3 text-xs">
            <h4 className="font-bold uppercase tracking-wider text-[#16325C] border-b border-[#E3E9F2] pb-1.5">
              6. General Observations
            </h4>
            <p className="text-[#172B4D] font-serif leading-relaxed text-justify">
              {report.generalObservations || <span className="italic text-[#66758A]">{NOT_WRITTEN}</span>}
            </p>
          </div>

          {/* Section 7: Opinion & approval block */}
          <div className="pt-6 border-t-2 border-[#16325C] space-y-6 text-xs">
            <div className="p-4 rounded-xl bg-[#F7F9FC] border border-[#E3E9F2] text-[#172B4D] font-serif text-[11px] leading-relaxed text-justify">
              <strong>7. LEGAL OPINION:</strong> {conclusion}
            </div>

            <div className="flex flex-col sm:flex-row items-end justify-between pt-4 gap-4">
              <div className="text-[11px] text-[#66758A] space-y-1">
                <div>Place: ______________________</div>
                <div>Date: {report.reportDate}</div>
                <div className="font-mono text-[10px] text-[#66758A]/80">Prepared with LSR Platform</div>
              </div>

              <div className="text-right space-y-2">
                {report.isSigned ? (
                  <div className="inline-block p-4 rounded-2xl border-2 border-[#16805D] bg-[#16805D]/10 text-[#16805D] text-center shadow-xs">
                    <div className="font-bold uppercase tracking-wider text-[10px] flex items-center justify-center gap-1.5">
                      <IconCheck className="w-3.5 h-3.5" />
                      <span>Approved for Issue by the Advocate</span>
                    </div>
                    <div className="font-serif font-bold text-xs mt-1 text-[#172B4D]">{report.advocateName}</div>
                    <div className="font-mono text-[10px] text-[#66758A]">Enrolment: {report.barEnrollmentNumber}</div>
                    <div className="text-[9px] text-[#66758A] mt-0.5">
                      {report.signedAt ? new Date(report.signedAt).toLocaleString("en-IN") : ""}
                    </div>
                  </div>
                ) : (
                  <div className="border-2 border-dashed border-[#E3E9F2] p-4 rounded-2xl text-center space-y-1 bg-[#F7F9FC]">
                    <div className="text-[10px] text-[#66758A] uppercase tracking-widest font-bold">
                      Draft — Awaiting Advocate Approval
                    </div>
                    <div className="font-serif font-bold text-xs text-[#172B4D]">{report.advocateName}</div>
                    <div className="font-mono text-[10px] text-[#66758A]">{report.barEnrollmentNumber}</div>
                  </div>
                )}
                <div className="text-[11px] text-[#66758A] pt-3">Signature: ______________________________</div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </AuthenticatedShell>
  );
}

export default function CaseReportPage() {
  return (
    <Suspense fallback={<div className="p-8 text-center text-xs text-[#66758A]">Loading report...</div>}>
      <CaseReportContent />
    </Suspense>
  );
}
