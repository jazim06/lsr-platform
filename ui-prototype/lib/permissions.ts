import type { Role } from "@/lib/types";

/**
 * UI-level permission map for the prototype. In production these checks must be
 * enforced by the backend; hiding a control here is not access control.
 */
export type Permission =
  | "case.create"
  | "case.edit"
  | "case.archive"
  | "document.upload"
  | "document.delete"
  | "finding.decide"
  | "finding.flag"
  | "query.draft"
  | "query.approve"
  | "report.edit"
  | "report.finalize"
  | "report.amend"
  | "firm.manage"
  | "team.manage"
  | "team.view";

const matrix: Record<Permission, Role[]> = {
  "case.create": ["firm_admin", "advocate", "legal_assistant"],
  "case.edit": ["firm_admin", "advocate", "legal_assistant"],
  "case.archive": ["firm_admin", "advocate"],
  "document.upload": ["firm_admin", "advocate", "legal_assistant"],
  "document.delete": ["firm_admin", "advocate"],
  "finding.decide": ["firm_admin", "advocate"],
  "finding.flag": ["firm_admin", "advocate", "legal_assistant"],
  "query.draft": ["firm_admin", "advocate", "legal_assistant"],
  "query.approve": ["firm_admin", "advocate"],
  "report.edit": ["firm_admin", "advocate"],
  "report.finalize": ["firm_admin", "advocate"],
  "report.amend": ["firm_admin", "advocate"],
  "firm.manage": ["firm_admin"],
  "team.manage": ["firm_admin"],
  "team.view": ["firm_admin", "advocate"],
};

export function can(role: Role, permission: Permission) {
  return matrix[permission].includes(role);
}

export const roleLabels: Record<Role, string> = {
  firm_admin: "Firm Admin",
  advocate: "Advocate",
  legal_assistant: "Legal Assistant",
};

export const permissionMatrix = matrix;

export const permissionLabels: Record<Permission, string> = {
  "case.create": "Create cases",
  "case.edit": "Edit case details",
  "case.archive": "Archive cases",
  "document.upload": "Upload documents",
  "document.delete": "Remove documents",
  "finding.decide": "Accept / dismiss / modify findings",
  "finding.flag": "Add notes & flag for review",
  "query.draft": "Draft queries",
  "query.approve": "Approve queries",
  "report.edit": "Edit draft reports",
  "report.finalize": "Finalize reports",
  "report.amend": "Create amendments",
  "firm.manage": "Manage firm settings",
  "team.manage": "Manage team & roles",
  "team.view": "View team",
};
