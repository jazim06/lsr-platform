import type { ActivityEvent, AppNotification } from "@/lib/types";

/** Illustrative events. These are not a persisted or tamper-evident audit log. */
export const activity: ActivityEvent[] = [
  { id: "a1", caseId: "c1", kind: "document", actor: "Rohan Shetty", event: "Uploaded Building_Plan_Sanction.pdf", reference: "LSR-2026-0142", at: "2026-10-29T09:40:00+05:30" },
  { id: "a2", caseId: "c2", kind: "document", actor: "Adv. Kavya Iyer", event: "Uploaded 4 documents", reference: "LSR-2026-0151", at: "2026-10-29T08:51:00+05:30" },
  { id: "a3", caseId: "c2", kind: "document", actor: "System", event: "Extraction failed for Tax_Paid_Receipt_Site88.pdf", reference: "LSR-2026-0151", at: "2026-10-29T08:52:00+05:30" },
  { id: "a4", caseId: "c5", kind: "case", actor: "Adv. Kavya Iyer", event: "Created case", reference: "LSR-2026-0155", at: "2026-10-28T16:45:00+05:30" },
  { id: "a5", caseId: "c1", kind: "query", actor: "Adv. Arjun Deshpande", event: "Edited draft query", reference: "QRY-0142-02", at: "2026-10-28T16:40:00+05:30" },
  { id: "a6", caseId: "c3", kind: "query", actor: "Adv. Arjun Deshpande", event: "Approved query", reference: "QRY-0137-02", at: "2026-10-28T17:20:00+05:30" },
  { id: "a7", caseId: "c1", kind: "finding", actor: "Rohan Shetty", event: "Marked finding for further review", reference: "Extent in Khata differs", at: "2026-10-28T15:10:00+05:30" },
  { id: "a8", caseId: "c1", kind: "report", actor: "Adv. Arjun Deshpande", event: "Updated draft report", reference: "RPT-0142-v1", at: "2026-10-28T18:00:00+05:30" },
  { id: "a9", caseId: "c1", kind: "finding", actor: "Adv. Arjun Deshpande", event: "Accepted finding", reference: "Vendor name spelling varies", at: "2026-10-27T11:30:00+05:30" },
  { id: "a10", caseId: "c4", kind: "report", actor: "Adv. Meera Raghunathan", event: "Finalized amended report", reference: "RPT-0129-v2", at: "2026-10-24T16:10:00+05:30" },
  { id: "a11", caseId: "c4", kind: "report", actor: "Adv. Meera Raghunathan", event: "Created amendment from v1", reference: "RPT-0129-v2", at: "2026-10-22T11:00:00+05:30" },
  { id: "a12", caseId: "c8", kind: "report", actor: "Adv. Kavya Iyer", event: "Finalized report", reference: "RPT-0133-v1", at: "2026-10-21T14:40:00+05:30" },
  { id: "a13", caseId: "c3", kind: "query", actor: "Adv. Arjun Deshpande", event: "Recorded query as sent", reference: "QRY-0137-01", at: "2026-10-21T11:00:00+05:30" },
  { id: "a14", caseId: "c6", kind: "finding", actor: "System", event: "Scrutiny generated 2 findings", reference: "LSR-2026-0148", at: "2026-10-21T10:01:00+05:30" },
  { id: "a15", caseId: "c1", kind: "finding", actor: "System", event: "Scrutiny generated 8 findings", reference: "LSR-2026-0142", at: "2026-10-16T12:49:00+05:30" },
  { id: "a16", caseId: "c1", kind: "case", actor: "Adv. Arjun Deshpande", event: "Created case", reference: "LSR-2026-0142", at: "2026-10-14T11:20:00+05:30" },
];

/** Demonstration notifications only — nothing is delivered. */
export const notifications: AppNotification[] = [
  { id: "n1", title: "Processing failed", body: "Tax_Paid_Receipt_Site88.pdf could not be read (password-protected).", at: "2026-10-29T08:52:00+05:30", read: false, href: "/documents/d12" },
  { id: "n2", title: "3 critical findings awaiting review", body: "LSR-2026-0142 · Prakash Venkatesh", at: "2026-10-29T08:00:00+05:30", read: false, href: "/cases/c1/scrutiny" },
  { id: "n3", title: "Query approved", body: "QRY-0137-02 was approved by Adv. Arjun Deshpande.", at: "2026-10-28T17:20:00+05:30", read: false, href: "/cases/c3/queries" },
  { id: "n4", title: "Report due in 2 days", body: "LSR-2026-0137 report due 31 Oct.", at: "2026-10-28T09:00:00+05:30", read: true, href: "/reports/r2" },
  { id: "n5", title: "Amended report finalized", body: "RPT-0129-v2 for Sunita Hegde.", at: "2026-10-24T16:10:00+05:30", read: true, href: "/reports/r4" },
];
