"use client";

import * as React from "react";
import { activity as seedActivity, notifications as seedNotifications } from "@/lib/fixtures/activity";
import { cases as seedCases } from "@/lib/fixtures/cases";
import { documents as seedDocuments } from "@/lib/fixtures/documents";
import { queries as seedQueries } from "@/lib/fixtures/queries";
import { reports as seedReports } from "@/lib/fixtures/reports";
import { checklist as seedChecklist, findings as seedFindings } from "@/lib/fixtures/scrutiny";
import { demoUserByRole, team } from "@/lib/fixtures/team";
import { nowIso } from "@/lib/format";
import type {
  ActivityEvent,
  AppNotification,
  Case,
  CaseDocument,
  ChecklistItem,
  Finding,
  FindingDecision,
  Query,
  Report,
  Role,
  TeamMember,
} from "@/lib/types";

/**
 * In-memory prototype state. Everything resets on reload — nothing is persisted.
 * Each action maps to a future API call (see docs/integration-notes.md).
 */
interface PrototypeState {
  role: Role;
  currentUser: TeamMember;
  cases: Case[];
  documents: CaseDocument[];
  findings: Finding[];
  checklist: ChecklistItem[];
  queries: Query[];
  reports: Report[];
  activity: ActivityEvent[];
  notifications: AppNotification[];
  team: TeamMember[];
  emptyWorkspace: boolean;
}

interface PrototypeActions {
  setRole: (role: Role) => void;
  setEmptyWorkspace: (value: boolean) => void;
  addCase: (c: Case) => void;
  updateCase: (id: string, patch: Partial<Case>) => void;
  addDocument: (doc: CaseDocument) => void;
  updateDocument: (id: string, patch: Partial<CaseDocument>) => void;
  removeDocument: (id: string) => void;
  decideFinding: (id: string, decision: FindingDecision | "note", note?: string, conclusion?: string) => void;
  saveQuery: (q: Query) => void;
  updateReport: (id: string, patch: Partial<Report>, auditEvent?: string) => void;
  addReport: (r: Report) => void;
  markNotificationRead: (id: string) => void;
  markAllNotificationsRead: () => void;
  updateTeamMember: (id: string, patch: Partial<TeamMember>) => void;
  addTeamMember: (m: TeamMember) => void;
  log: (e: Omit<ActivityEvent, "id" | "at" | "actor" | "sessionOnly">) => void;
}

const Ctx = React.createContext<(PrototypeState & PrototypeActions) | null>(null);

let seq = 0;
const uid = (prefix: string) => `${prefix}-s${Date.now().toString(36)}${(seq++).toString(36)}`;

export function PrototypeProvider({ children }: { children: React.ReactNode }) {
  const [role, setRole] = React.useState<Role>("advocate");
  const [emptyWorkspace, setEmptyWorkspace] = React.useState(false);
  const [cases, setCases] = React.useState(seedCases);
  const [documents, setDocuments] = React.useState(seedDocuments);
  const [findings, setFindings] = React.useState(seedFindings);
  const [checklist] = React.useState(seedChecklist);
  const [queries, setQueries] = React.useState(seedQueries);
  const [reports, setReports] = React.useState(seedReports);
  const [activity, setActivity] = React.useState(seedActivity);
  const [notifications, setNotifications] = React.useState(seedNotifications);
  const [members, setMembers] = React.useState(team);

  const currentUser = members.find((m) => m.id === demoUserByRole[role]) ?? members[0];
  const actorName = currentUser.name;

  const log = React.useCallback<PrototypeActions["log"]>(
    (e) => {
      setActivity((prev) => [{ ...e, id: uid("a"), at: nowIso(), actor: actorName, sessionOnly: true }, ...prev]);
    },
    [actorName],
  );

  const touchCase = React.useCallback((caseId: string) => {
    setCases((prev) => prev.map((c) => (c.id === caseId ? { ...c, updatedAt: nowIso() } : c)));
  }, []);

  const value = React.useMemo<PrototypeState & PrototypeActions>(
    () => ({
      role,
      currentUser,
      cases,
      documents,
      findings,
      checklist,
      queries,
      reports,
      activity,
      notifications,
      team: members,
      emptyWorkspace,
      setRole,
      setEmptyWorkspace,
      log,
      addCase: (c) => setCases((prev) => [c, ...prev]),
      updateCase: (id, patch) =>
        setCases((prev) => prev.map((c) => (c.id === id ? { ...c, ...patch, updatedAt: nowIso() } : c))),
      addDocument: (doc) => {
        setDocuments((prev) => [doc, ...prev]);
        touchCase(doc.caseId);
      },
      updateDocument: (id, patch) => setDocuments((prev) => prev.map((d) => (d.id === id ? { ...d, ...patch } : d))),
      removeDocument: (id) => setDocuments((prev) => prev.filter((d) => d.id !== id)),
      decideFinding: (id, decision, note, conclusion) => {
        setFindings((prev) =>
          prev.map((f) => {
            if (f.id !== id) return f;
            const entry = { at: nowIso(), by: actorName, decision, note };
            return {
              ...f,
              decision: decision === "note" ? f.decision : decision,
              advocateConclusion: conclusion ?? f.advocateConclusion,
              reviewLog: [...f.reviewLog, entry],
            };
          }),
        );
      },
      saveQuery: (q) =>
        setQueries((prev) => {
          const exists = prev.some((p) => p.id === q.id);
          const next = { ...q, updatedAt: nowIso() };
          return exists ? prev.map((p) => (p.id === q.id ? next : p)) : [next, ...prev];
        }),
      updateReport: (id, patch, auditEvent) =>
        setReports((prev) =>
          prev.map((r) =>
            r.id === id
              ? {
                  ...r,
                  ...patch,
                  updatedAt: nowIso(),
                  audit: auditEvent ? [...r.audit, { at: nowIso(), by: actorName, event: auditEvent }] : r.audit,
                }
              : r,
          ),
        ),
      addReport: (r) => setReports((prev) => [r, ...prev]),
      markNotificationRead: (id) =>
        setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, read: true } : n))),
      markAllNotificationsRead: () => setNotifications((prev) => prev.map((n) => ({ ...n, read: true }))),
      updateTeamMember: (id, patch) => setMembers((prev) => prev.map((m) => (m.id === id ? { ...m, ...patch } : m))),
      addTeamMember: (m) => setMembers((prev) => [...prev, m]),
    }),
    [role, currentUser, cases, documents, findings, checklist, queries, reports, activity, notifications, members, emptyWorkspace, log, touchCase, actorName],
  );

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function usePrototype() {
  const ctx = React.useContext(Ctx);
  if (!ctx) throw new Error("usePrototype must be used inside PrototypeProvider");
  return ctx;
}

export function useMemberName() {
  const { team: members } = usePrototype();
  return React.useCallback((id: string) => members.find((m) => m.id === id)?.name ?? "Unassigned", [members]);
}

export { uid };
