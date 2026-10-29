import { AlertOctagon, AlertTriangle, Bot, Info, ListChecks, Sparkles, UserPen } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import {
  caseStatusMeta,
  checklistStatusMeta,
  decisionMeta,
  documentStatusMeta,
  queryStatusMeta,
  reportStatusMeta,
  severityMeta,
  toneClasses,
  type Tone,
} from "@/lib/status";
import type {
  CaseStatus,
  ChecklistStatus,
  DocumentStatus,
  FindingDecision,
  FindingOrigin,
  QueryStatus,
  ReportStatus,
  Severity,
} from "@/lib/types";

export function ToneBadge({ tone, children, className }: { tone: Tone; children: React.ReactNode; className?: string }) {
  return (
    <Badge variant="outline" className={cn(toneClasses[tone], className)}>
      {children}
    </Badge>
  );
}

function Dot() {
  return <span aria-hidden className="size-1.5 rounded-full bg-current" />;
}

export function CaseStatusBadge({ status }: { status: CaseStatus }) {
  const m = caseStatusMeta[status];
  return (
    <ToneBadge tone={m.tone}>
      <Dot />
      {m.label}
    </ToneBadge>
  );
}

export function DocumentStatusBadge({ status }: { status: DocumentStatus }) {
  const m = documentStatusMeta[status];
  return (
    <ToneBadge tone={m.tone}>
      <Dot />
      {m.label}
    </ToneBadge>
  );
}

const severityIcon = { critical: AlertOctagon, warning: AlertTriangle, info: Info } as const;

export function SeverityBadge({ severity }: { severity: Severity }) {
  const m = severityMeta[severity];
  const Icon = severityIcon[severity];
  return (
    <ToneBadge tone={m.tone}>
      <Icon data-icon="inline-start" aria-hidden />
      {m.label}
    </ToneBadge>
  );
}

export function DecisionBadge({ decision }: { decision: FindingDecision }) {
  const m = decisionMeta[decision];
  return <ToneBadge tone={m.tone}>{m.label}</ToneBadge>;
}

export function QueryStatusBadge({ status }: { status: QueryStatus }) {
  const m = queryStatusMeta[status];
  return (
    <ToneBadge tone={m.tone}>
      <Dot />
      {m.label}
    </ToneBadge>
  );
}

export function ReportStatusBadge({ status }: { status: ReportStatus }) {
  const m = reportStatusMeta[status];
  return (
    <ToneBadge tone={m.tone}>
      <Dot />
      {m.label}
    </ToneBadge>
  );
}

export function ChecklistStatusBadge({ status }: { status: ChecklistStatus }) {
  const m = checklistStatusMeta[status];
  return <ToneBadge tone={m.tone}>{m.label}</ToneBadge>;
}

/** Distinguishes AI output, deterministic rule checks and advocate-authored content. */
export function OriginTag({ origin }: { origin: FindingOrigin | "advocate" | "extracted" }) {
  const config = {
    ai_suggestion: { label: "AI suggestion", icon: Sparkles, tone: "info" as Tone },
    rule_check: { label: "Rule check", icon: ListChecks, tone: "neutral" as Tone },
    advocate: { label: "Advocate", icon: UserPen, tone: "brand" as Tone },
    extracted: { label: "Extracted text", icon: Bot, tone: "muted" as Tone },
  }[origin];
  const Icon = config.icon;
  return (
    <ToneBadge tone={config.tone}>
      <Icon data-icon="inline-start" aria-hidden />
      {config.label}
    </ToneBadge>
  );
}
