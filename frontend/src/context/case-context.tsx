"use client";

import React, { createContext, useContext, useState, useEffect, useCallback } from "react";
import {
  Case,
  CaseDocument,
  ScrutinyFinding,
  CaseQuery,
  LSRReportData,
  UserProfile,
  ScrutinyRuleTemplate,
  LawyerDecision,
  QueryStatus,
  CaseStatus,
} from "@/types";
import {
  initialCases,
  initialDocuments,
  initialFindings,
  initialQueries,
  initialReports,
  defaultUserProfile,
  defaultScrutinyTemplates,
} from "@/lib/mock-data";
import {
  checkBackendHealth,
  requestAiScrutiny,
  fetchCasesFromBackend,
  fetchCaseByIdFromBackend,
  fetchCaseFullDetailsFromBackend,
  createCaseOnBackend,
  updateCaseOnBackend,
  deleteCaseOnBackend,
  fetchCaseDocumentsFromBackend,
  fetchGlobalDocumentsFromBackend,
  deleteDocumentOnBackend,
  fetchCaseFindingsFromBackend,
  fetchGlobalFindingsFromBackend,
  addFindingOnBackend,
  updateFindingDecisionOnBackend,
  fetchCaseQueriesFromBackend,
  fetchGlobalQueriesFromBackend,
  createQueryOnBackend,
  updateQueryOnBackend,
  deleteQueryOnBackend,
  fetchCaseReportFromBackend,
  fetchGlobalReportsFromBackend,
  updateReportOnBackend,
  signReportOnBackend,
  amendReportOnBackend,
} from "@/lib/api";
import { useAuth } from "@/context/auth-context";

export interface NotificationItem {
  id: string;
  title: string;
  message: string;
  type: "info" | "success" | "warning";
  timestamp: string;
  read: boolean;
}

interface CaseContextType {
  cases: Case[];
  documents: CaseDocument[];
  findings: ScrutinyFinding[];
  queries: CaseQuery[];
  reports: Record<string, LSRReportData>;
  userProfile: UserProfile;
  templates: ScrutinyRuleTemplate[];
  notifications: NotificationItem[];
  backendOnline: boolean;
  backendCheckLoading: boolean;
  checkBackendConnection: () => Promise<void>;
  loadCaseDetails: (caseId: string) => Promise<void>;
  getCaseById: (caseId: string) => Case | undefined;
  addCase: (newCase: Omit<Case, "id" | "createdAt" | "updatedAt" | "documentCount" | "openQueriesCount" | "findingsCount">) => Promise<string>;
  deleteCase: (caseId: string) => Promise<void>;
  updateCaseStatus: (caseId: string, status: CaseStatus) => Promise<void>;
  getDocumentsByCaseId: (caseId: string) => CaseDocument[];
  addDocumentsToCase: (caseId: string, newDocs: Array<Omit<CaseDocument, "id" | "caseId" | "uploadedAt" | "status" | "confidenceScore">>) => void;
  deleteDocument: (docId: string) => Promise<void>;
  getFindingsByCaseId: (caseId: string) => ScrutinyFinding[];
  updateFindingDecision: (findingId: string, decision: LawyerDecision, lawyerNotes?: string) => Promise<void>;
  addCustomFinding: (caseId: string, finding: Omit<ScrutinyFinding, "id" | "caseId">) => Promise<void>;
  triggerScrutinyAnalysis: (caseId: string) => Promise<void>;
  getQueriesByCaseId: (caseId: string) => CaseQuery[];
  addQueryToCase: (caseId: string, queryData: { title: string; draftText: string; linkedFindingId?: string; linkedFindingTitle?: string }) => Promise<void>;
  updateQueryStatus: (queryId: string, status: QueryStatus) => Promise<void>;
  updateQueryText: (queryId: string, approvedText: string) => Promise<void>;
  deleteQuery: (queryId: string) => Promise<void>;
  getReportByCaseId: (caseId: string) => LSRReportData | undefined;
  updateReportData: (caseId: string, data: Partial<LSRReportData>) => Promise<void>;
  signReport: (caseId: string) => Promise<void>;
  amendReport: (caseId: string) => Promise<void>;
  updateUserProfile: (profile: Partial<UserProfile>) => void;
  updateTemplate: (templateId: string, updates: Partial<ScrutinyRuleTemplate>) => void;
  markNotificationRead: (id: string) => void;
  addToast: (title: string, message: string, type?: "info" | "success" | "warning") => void;
}

const CaseContext = createContext<CaseContextType | undefined>(undefined);

function purgeLegacyMockStorageOnce() {
  if (typeof window === "undefined") return;
  try {
    const initialized = localStorage.getItem("lsr_clean_initial_v3");
    if (!initialized) {
      localStorage.removeItem("lsr_cases");
      localStorage.removeItem("lsr_documents");
      localStorage.removeItem("lsr_findings");
      localStorage.removeItem("lsr_queries");
      localStorage.removeItem("lsr_reports");
      localStorage.setItem("lsr_clean_initial_v3", "true");
    }
  } catch {
    // Ignore localStorage access errors
  }
}

function getInitialStorage<T>(key: string, fallback: T): T {
  if (typeof window === "undefined") return fallback;
  try {
    purgeLegacyMockStorageOnce();
    const item = localStorage.getItem(key);
    return item ? (JSON.parse(item) as T) : fallback;
  } catch {
    return fallback;
  }
}

export function CaseProvider({ children }: { children: React.ReactNode }) {
  const [cases, setCases] = useState<Case[]>(() => getInitialStorage("lsr_cases", initialCases));
  const [documents, setDocuments] = useState<CaseDocument[]>(() => getInitialStorage("lsr_documents", initialDocuments));
  const [findings, setFindings] = useState<ScrutinyFinding[]>(() => getInitialStorage("lsr_findings", initialFindings));
  const [queries, setQueries] = useState<CaseQuery[]>(() => getInitialStorage("lsr_queries", initialQueries));
  const [reports, setReports] = useState<Record<string, LSRReportData>>(() => getInitialStorage("lsr_reports", initialReports));
  const [userProfile, setUserProfile] = useState<UserProfile>(defaultUserProfile);
  const [templates, setTemplates] = useState<ScrutinyRuleTemplate[]>(defaultScrutinyTemplates);

  const { profile: authProfile, session } = useAuth();

  useEffect(() => {
    if (authProfile) {
      setUserProfile(authProfile);
    } else {
      setUserProfile(defaultUserProfile);
      setCases([]);
      setDocuments([]);
      setFindings([]);
      setQueries([]);
      setReports({});
    }
  }, [authProfile]);

  const [backendOnline, setBackendOnline] = useState<boolean>(false);
  const [backendCheckLoading, setBackendCheckLoading] = useState<boolean>(false);

  const [notifications, setNotifications] = useState<NotificationItem[]>([]);

  const saveState = (key: string, val: unknown) => {
    try {
      localStorage.setItem(key, JSON.stringify(val));
    } catch {
      // Ignore local storage errors
    }
  };

  const addToast = (title: string, message: string, type: "info" | "success" | "warning" = "info") => {
    const newItem: NotificationItem = {
      id: `notif-${Date.now()}`,
      title,
      message,
      type,
      timestamp: "Just now",
      read: false,
    };
    setNotifications((prev) => [newItem, ...prev]);
  };

  const checkBackendConnection = useCallback(async () => {
    setBackendCheckLoading(true);
    const result = await checkBackendHealth();
    setBackendOnline(result.online);
    if (result.online && session) {
      const remote = await fetchCasesFromBackend();
      if (remote.success && Array.isArray(remote.data)) {
        setCases(remote.data);
      }
    }
    setBackendCheckLoading(false);
  }, [session]);

  useEffect(() => {
    let active = true;

    if (!session) {
      setCases([]);
      setDocuments([]);
      setFindings([]);
      setQueries([]);
      setReports({});
      return;
    }

    checkBackendHealth().then(async (result) => {
      if (active && result.online) {
        setBackendOnline(true);
        // Concurrent hydration of advocate's active workspace across all matters
        const [casesRes, docsRes, findingsRes, queriesRes, reportsRes] = await Promise.all([
          fetchCasesFromBackend(),
          fetchGlobalDocumentsFromBackend(),
          fetchGlobalFindingsFromBackend(),
          fetchGlobalQueriesFromBackend(),
          fetchGlobalReportsFromBackend(),
        ]);

        if (active) {
          if (casesRes.success && Array.isArray(casesRes.data)) {
            setCases(casesRes.data);
          }
          if (docsRes.success && Array.isArray(docsRes.data)) {
            setDocuments(docsRes.data);
          }
          if (findingsRes.success && Array.isArray(findingsRes.data)) {
            setFindings(findingsRes.data);
          }
          if (queriesRes.success && Array.isArray(queriesRes.data)) {
            setQueries(queriesRes.data);
          }
          if (reportsRes.success && Array.isArray(reportsRes.data)) {
            const reportMap: Record<string, LSRReportData> = {};
            reportsRes.data.forEach((r) => {
              if (r.caseId) {
                reportMap[r.caseId] = r;
              }
            });
            setReports(reportMap);
          }
        }
      }
    });

    return () => {
      active = false;
    };
  }, [session]);

  const getCaseById = (caseId: string) => {
    return cases.find((c) => c.id === caseId || c.caseNumber === caseId);
  };

  // Rehydrate complete case details from PostgreSQL using single atomic round-trip
  const loadCaseDetails = useCallback(async (caseId: string) => {
    if (!caseId) return;

    if (backendOnline) {
      // 1. Attempt high-performance single-roundtrip full fetch
      const fullRes = await fetchCaseFullDetailsFromBackend(caseId);
      if (fullRes.success && fullRes.data) {
        const {
          case: fetchedCase,
          documents: fetchedDocs,
          findings: fetchedFindings,
          queries: fetchedQueries,
          report: fetchedReport,
        } = fullRes.data;
        const resolvedId = fetchedCase.id;

        // Atomically update cases
        setCases((prev) => [
          fetchedCase,
          ...prev.filter(
            (c) => c.id !== fetchedCase.id && c.caseNumber !== fetchedCase.caseNumber
          ),
        ]);

        // Atomically update documents
        setDocuments((prev) => [
          ...fetchedDocs,
          ...prev.filter((d) => d.caseId !== resolvedId && d.caseId !== caseId),
        ]);

        // Atomically update findings
        setFindings((prev) => [
          ...fetchedFindings,
          ...prev.filter((f) => f.caseId !== resolvedId && f.caseId !== caseId),
        ]);

        // Atomically update queries
        setQueries((prev) => [
          ...fetchedQueries,
          ...prev.filter((q) => q.caseId !== resolvedId && q.caseId !== caseId),
        ]);

        // Atomically update reports
        if (fetchedReport) {
          setReports((prev) => ({
            ...prev,
            [resolvedId]: fetchedReport,
            [caseId]: fetchedReport,
          }));
        }
        return;
      }

      // 2. Fallback to parallel individual endpoints if full endpoint fails
      let targetCase = cases.find((c) => c.id === caseId || c.caseNumber === caseId);
      if (!targetCase) {
        const caseRes = await fetchCaseByIdFromBackend(caseId);
        if (caseRes.success && caseRes.data) {
          targetCase = caseRes.data;
          setCases((prev) => [caseRes.data!, ...prev.filter((c) => c.id !== caseRes.data!.id)]);
        }
      }

      const resolvedId = targetCase?.id || caseId;

      // Parallel fetch documents, findings, queries, and report
      const [docsRes, findingsRes, queriesRes, reportRes] = await Promise.all([
        fetchCaseDocumentsFromBackend(resolvedId),
        fetchCaseFindingsFromBackend(resolvedId),
        fetchCaseQueriesFromBackend(resolvedId),
        fetchCaseReportFromBackend(resolvedId),
      ]);

      if (docsRes.success && Array.isArray(docsRes.data)) {
        setDocuments((prev) => [
          ...docsRes.data!,
          ...prev.filter((d) => d.caseId !== resolvedId && d.caseId !== caseId),
        ]);
      }

      if (findingsRes.success && Array.isArray(findingsRes.data)) {
        setFindings((prev) => [
          ...findingsRes.data!,
          ...prev.filter((f) => f.caseId !== resolvedId && f.caseId !== caseId),
        ]);
      }

      if (queriesRes.success && Array.isArray(queriesRes.data)) {
        setQueries((prev) => [
          ...queriesRes.data!,
          ...prev.filter((q) => q.caseId !== resolvedId && q.caseId !== caseId),
        ]);
      }

      if (reportRes.success && reportRes.data) {
        setReports((prev) => ({
          ...prev,
          [resolvedId]: reportRes.data!,
          [caseId]: reportRes.data!,
        }));
      }
    }
  }, [backendOnline, cases]);

  const addCase = async (
    newCaseData: Omit<Case, "id" | "createdAt" | "updatedAt" | "documentCount" | "openQueriesCount" | "findingsCount">
  ): Promise<string> => {
    const nextNum = cases.length + 1;
    const fallbackNum = `LSR-2026-${String(nextNum).padStart(3, "0")}`;
    const now = new Date().toISOString();

    if (backendOnline) {
      const res = await createCaseOnBackend({ ...newCaseData, caseNumber: newCaseData.caseNumber || fallbackNum });
      if (res.success && res.data) {
        const serverCase = res.data;
        const updated = [serverCase, ...cases.filter((c) => c.id !== serverCase.id)];
        setCases(updated);
        saveState("lsr_cases", updated);
        addToast("Case Created", `New scrutiny matter ${serverCase.caseNumber} initialized on Supabase.`, "success");
        return serverCase.id;
      }
    }

    const createdCase: Case = {
      ...newCaseData,
      id: fallbackNum,
      caseNumber: newCaseData.caseNumber || fallbackNum,
      createdAt: now,
      updatedAt: now,
      documentCount: 0,
      openQueriesCount: 0,
      findingsCount: { critical: 0, warning: 0, info: 0 },
    };

    const updated = [createdCase, ...cases];
    setCases(updated);
    saveState("lsr_cases", updated);
    addToast("Case Created", `New scrutiny matter ${fallbackNum} initialized.`, "success");
    return fallbackNum;
  };

  const deleteCase = async (caseId: string) => {
    const targetCase = getCaseById(caseId);
    const resolvedId = targetCase?.id || caseId;

    if (backendOnline) {
      await deleteCaseOnBackend(resolvedId).catch(() => {});
    }

    const updated = cases.filter((c) => c.id !== resolvedId && c.caseNumber !== resolvedId);
    setCases(updated);
    saveState("lsr_cases", updated);
    addToast("Case Archived", `Matter ${targetCase?.caseNumber || caseId} archived.`, "info");
  };

  const updateCaseStatus = async (caseId: string, status: CaseStatus) => {
    const targetCase = getCaseById(caseId);
    const resolvedId = targetCase?.id || caseId;

    if (backendOnline) {
      await updateCaseOnBackend(resolvedId, { status }).catch(() => {});
    }

    const updated = cases.map((c) =>
      c.id === resolvedId || c.caseNumber === resolvedId ? { ...c, status, updatedAt: new Date().toISOString() } : c
    );
    setCases(updated);
    saveState("lsr_cases", updated);
    addToast("Status Updated", `Case stage moved to ${status}.`, "info");
  };

  const getDocumentsByCaseId = (caseId: string) => {
    const targetCase = getCaseById(caseId);
    const resolvedId = targetCase?.id || caseId;
    return documents.filter((d) => d.caseId === resolvedId || d.caseId === caseId);
  };

  const addDocumentsToCase = (
    caseId: string,
    newDocs: Array<Omit<CaseDocument, "id" | "caseId" | "uploadedAt" | "status" | "confidenceScore">>
  ) => {
    const targetCase = getCaseById(caseId);
    const resolvedId = targetCase?.id || caseId;
    const now = new Date().toISOString();

    const createdDocs: CaseDocument[] = newDocs.map((d, index) => ({
      ...d,
      id: `doc-${Date.now()}-${index}`,
      caseId: resolvedId,
      uploadedAt: now,
      status: "Review Ready",
      confidenceScore: 0.95,
      isSupplementary: false,
    }));

    const updatedDocs = [...createdDocs, ...documents];
    setDocuments(updatedDocs);
    saveState("lsr_documents", updatedDocs);

    const updatedCases = cases.map((c) =>
      c.id === resolvedId || c.caseNumber === resolvedId
        ? {
            ...c,
            documentCount: c.documentCount + createdDocs.length,
            status: c.status === "Intake" ? ("Document Processing" as CaseStatus) : c.status,
            updatedAt: now,
          }
        : c
    );
    setCases(updatedCases);
    saveState("lsr_cases", updatedCases);
    addToast("Documents Ingested", `${createdDocs.length} deed document(s) uploaded and indexed.`, "success");
  };

  const deleteDocument = async (docId: string) => {
    const target = documents.find((d) => d.id === docId);

    if (backendOnline) {
      await deleteDocumentOnBackend(docId).catch(() => {});
    }

    const updated = documents.filter((d) => d.id !== docId);
    setDocuments(updated);
    saveState("lsr_documents", updated);

    if (target) {
      setCases((prev) =>
        prev.map((c) =>
          c.id === target.caseId ? { ...c, documentCount: Math.max(0, c.documentCount - 1) } : c
        )
      );
    }
    addToast("Document Removed", "Document removed from case dossier.", "info");
  };

  const getFindingsByCaseId = (caseId: string) => {
    const targetCase = getCaseById(caseId);
    const resolvedId = targetCase?.id || caseId;
    return findings.filter((f) => f.caseId === resolvedId || f.caseId === caseId);
  };

  const updateFindingDecision = async (findingId: string, decision: LawyerDecision, lawyerNotes?: string) => {
    const targetFinding = findings.find((f) => f.id === findingId);
    if (!backendOnline) {
      addToast("Decision Not Saved", "The server is not reachable.", "warning");
      return;
    }
    const res = await updateFindingDecisionOnBackend(findingId, decision, lawyerNotes);
    if (!res.success || !res.data) {
      addToast("Decision Not Saved", res.error || "The server refused the change.", "warning");
      return;
    }
    const saved = res.data;
    const updated = findings.map((f) => (f.id === findingId ? saved : f));
    setFindings(updated);
    saveState("lsr_findings", updated);

    // The server adds the report condition for accepted findings. Reload instead of writing the
    // report from the browser, which could overwrite it with stale or invented content.
    if (decision === "accepted" && targetFinding) {
      await loadCaseDetails(targetFinding.caseId);
    }

    addToast("Decision Saved", `Flag marked as ${decision.toUpperCase()}.`, "info");
  };

  const addCustomFinding = async (caseId: string, finding: Omit<ScrutinyFinding, "id" | "caseId">) => {
    const targetCase = getCaseById(caseId);
    const resolvedId = targetCase?.id || caseId;

    if (backendOnline) {
      const res = await addFindingOnBackend(resolvedId, finding);
      if (res.success && res.data) {
        const updated = [res.data, ...findings];
        setFindings(updated);
        saveState("lsr_findings", updated);
        addToast("Finding Recorded", "Advocate scrutiny observation saved to database.", "success");
        return;
      }
    }

    // No local-only findings: they looked saved but were lost on reload.
    addToast("Finding Not Saved", "The server is not reachable or refused the finding.", "warning");
  };

  const triggerScrutinyAnalysis = async (caseId: string) => {
    const targetCase = getCaseById(caseId);
    const resolvedId = targetCase?.id || caseId;
    const caseDocs = getDocumentsByCaseId(resolvedId);

    if (caseDocs.length === 0) {
      addToast("No Deeds Ingested", "Please upload at least one deed PDF before triggering AI scrutiny.", "warning");
      return;
    }

    if (backendOnline) {
      const res = await requestAiScrutiny(resolvedId);
      if (res.success && Array.isArray(res.findings) && res.findings.length > 0) {
        const serverFindings = res.findings;
        const otherFindings = findings.filter((f) => f.caseId !== resolvedId && f.caseId !== caseId);
        const merged = [...serverFindings, ...otherFindings];
        setFindings(merged);
        saveState("lsr_findings", merged);
        updateCaseStatus(resolvedId, "Scrutiny Review");
        // Say which engine actually ran (P0-04): rule checks must never be presented as AI review.
        const pending = serverFindings.filter((f) => f.lawyerDecision === "pending");
        const fromAi = pending.filter((f) => f.detectionSource === "gemini").length;
        const fromRules = pending.filter((f) => f.detectionSource === "rule_engine").length;
        if (fromAi === 0 && fromRules > 0) {
          addToast(
            "AI Unavailable — Rule Checks Only",
            "The AI engine did not respond, so only basic rule checks ran. Review the documents yourself before relying on these results.",
            "warning"
          );
        } else {
          addToast("Scrutiny Complete", `${fromAi} AI flag(s) to review. Every flag is a draft until you accept it.`, "success");
        }
        return;
      } else if (res.error) {
        addToast("Scrutiny Service Error", res.error, "warning");
        return;
      }
    }

    addToast(
      "Backend Authentication Required",
      "AI Title Scrutiny requires active connection to FastAPI with valid chamber credentials.",
      "warning"
    );
  };

  const getQueriesByCaseId = (caseId: string) => {
    const targetCase = getCaseById(caseId);
    const resolvedId = targetCase?.id || caseId;
    return queries.filter((q) => q.caseId === resolvedId || q.caseId === caseId);
  };

  const addQueryToCase = async (
    caseId: string,
    queryData: { title: string; draftText: string; linkedFindingId?: string; linkedFindingTitle?: string }
  ) => {
    const targetCase = getCaseById(caseId);
    const resolvedId = targetCase?.id || caseId;

    // Queries exist only on the server, as drafts; no local copy with pre-approved text (ADR-0002).
    if (!backendOnline) {
      addToast("Query Not Created", "The server is not reachable, so the query was not created.", "warning");
      return;
    }
    const res = await createQueryOnBackend(resolvedId, queryData);
    if (res.success && res.data) {
      const updated = [res.data, ...queries];
      setQueries(updated);
      saveState("lsr_queries", updated);
      addToast("Query Drafted", `${res.data.queryCode} saved as a draft. Approve it before it can go to the bank.`, "success");
      return;
    }
    addToast("Query Not Created", res.error || "The query could not be created.", "warning");
  };

  /** Applies a server-confirmed query; the UI never shows a status the server refused. */
  const replaceQuery = (saved: CaseQuery) => {
    const updated = queries.map((q) => (q.id === saved.id ? saved : q));
    setQueries(updated);
    saveState("lsr_queries", updated);
  };

  const updateQueryStatus = async (queryId: string, status: QueryStatus) => {
    if (!backendOnline) {
      addToast("Status Not Changed", "The server is not reachable.", "warning");
      return;
    }
    const res = await updateQueryOnBackend(queryId, { status });
    if (res.success && res.data) {
      replaceQuery(res.data);
      addToast("Query Updated", `Marked as ${res.data.status}.`, "info");
      return;
    }
    addToast("Status Not Changed", res.error || "The server refused the change.", "warning");
  };

  /** Approves a query with this exact wording; the approved wording is what the bank letter prints. */
  const updateQueryText = async (queryId: string, approvedText: string) => {
    if (!backendOnline) {
      addToast("Not Approved", "The server is not reachable.", "warning");
      return;
    }
    const res = await updateQueryOnBackend(queryId, { lawyerApprovedText: approvedText, status: "Approved" });
    if (res.success && res.data) {
      replaceQuery(res.data);
      addToast("Query Approved", "This wording is approved and will appear in the bank letter.", "success");
      return;
    }
    addToast("Not Approved", res.error || "The server refused the approval.", "warning");
  };

  const deleteQuery = async (queryId: string) => {
    if (backendOnline) {
      await deleteQueryOnBackend(queryId).catch(() => {});
    }
    const updated = queries.filter((q) => q.id !== queryId);
    setQueries(updated);
    saveState("lsr_queries", updated);
    addToast("Query Deleted", "Requisition removed.", "info");
  };

  const getReportByCaseId = (caseId: string): LSRReportData | undefined => {
    const targetCase = getCaseById(caseId);
    const resolvedId = targetCase?.id || caseId;

    // Only reports loaded from the server. Never a locally invented draft (ADR-0001).
    return reports[resolvedId] || reports[caseId];
  };

  const storeReport = (resolvedId: string, caseId: string, saved: LSRReportData) => {
    const newReports = { ...reports, [resolvedId]: saved, [caseId]: saved };
    setReports(newReports);
    saveState("lsr_reports", newReports);
  };

  const updateReportData = async (caseId: string, data: Partial<LSRReportData>) => {
    const targetCase = getCaseById(caseId);
    const resolvedId = targetCase?.id || caseId;
    const existing = getReportByCaseId(resolvedId);
    if (!existing) {
      addToast("Report Not Loaded", "Reload the case before editing the report.", "warning");
      return;
    }

    if (existing.isSigned) {
      addToast("Report Locked", "This report is approved. Click 'Amend Report' to make changes.", "warning");
      return;
    }

    if (!backendOnline) {
      addToast("Report Not Saved", "The server is not reachable, so your changes were not saved.", "warning");
      return;
    }
    // Show only what the server saved (it also returns the conclusion for the chosen opinion).
    const res = await updateReportOnBackend(resolvedId, data);
    if (!res.success || !res.data) {
      addToast("Report Not Saved", res.error || "The server refused the change.", "warning");
      return;
    }
    storeReport(resolvedId, caseId, res.data);
    addToast("Report Saved", "Legal Scrutiny Report saved.", "success");
  };

  const signReport = async (caseId: string) => {
    const targetCase = getCaseById(caseId);
    const resolvedId = targetCase?.id || caseId;

    // Approval happens only on the server, which enforces the sign gate (ADR-0002). No local fallback.
    if (!backendOnline) {
      addToast("Report Not Approved", "The server is not reachable.", "warning");
      return;
    }
    const res = await signReportOnBackend(resolvedId);
    if (res.success && res.data) {
      storeReport(resolvedId, caseId, res.data);
      updateCaseStatus(resolvedId, "Completed");
      addToast("Report Approved", "The report is approved for issue and locked. Use 'Amend Report' to change it.", "success");
      return;
    }
    addToast("Report Not Approved", res.error || "The server refused to approve the report.", "warning");
  };

  const amendReport = async (caseId: string) => {
    const targetCase = getCaseById(caseId);
    const resolvedId = targetCase?.id || caseId;

    if (!backendOnline) {
      addToast("Report Not Unlocked", "The server is not reachable.", "warning");
      return;
    }
    const res = await amendReportOnBackend(resolvedId);
    if (res.success && res.data) {
      storeReport(resolvedId, caseId, res.data);
      updateCaseStatus(resolvedId, "Scrutiny Review");
      addToast("Report Unlocked", "Report unlocked for advocate revision.", "info");
      return;
    }
    addToast("Report Not Unlocked", res.error || "The server refused to unlock the report.", "warning");
  };

  const updateUserProfile = (profile: Partial<UserProfile>) => {
    setUserProfile((prev) => ({ ...prev, ...profile }));
    addToast("Profile Saved", "Advocate chamber profile updated.", "success");
  };

  const updateTemplate = (templateId: string, updates: Partial<ScrutinyRuleTemplate>) => {
    setTemplates((prev) => prev.map((t) => (t.id === templateId ? { ...t, ...updates } : t)));
    addToast("Preview Updated", "Template changed for this session only. It is not saved and not used by scrutiny yet.", "info");
  };

  const markNotificationRead = (id: string) => {
    setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, read: true } : n)));
  };

  return (
    <CaseContext.Provider
      value={{
        cases,
        documents,
        findings,
        queries,
        reports,
        userProfile,
        templates,
        notifications,
        backendOnline,
        backendCheckLoading,
        checkBackendConnection,
        loadCaseDetails,
        getCaseById,
        addCase,
        deleteCase,
        updateCaseStatus,
        getDocumentsByCaseId,
        addDocumentsToCase,
        deleteDocument,
        getFindingsByCaseId,
        updateFindingDecision,
        addCustomFinding,
        triggerScrutinyAnalysis,
        getQueriesByCaseId,
        addQueryToCase,
        updateQueryStatus,
        updateQueryText,
        deleteQuery,
        getReportByCaseId,
        updateReportData,
        signReport,
        amendReport,
        updateUserProfile,
        updateTemplate,
        markNotificationRead,
        addToast,
      }}
    >
      {children}
    </CaseContext.Provider>
  );
}

export function useCases() {
  const context = useContext(CaseContext);
  if (!context) {
    throw new Error("useCases must be used within a CaseProvider");
  }
  return context;
}
