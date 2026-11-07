import {
  Case,
  CaseDocument,
  ScrutinyFinding,
  CaseQuery,
  LSRReportData,
  UserProfile,
  ScrutinyRuleTemplate,
} from "@/types";

/**
 * Clean Initial Product State - Zero Mock Data
 * For a brand new advocate starting with an empty dossier.
 * All lists start empty; cases and documents are created only via genuine advocate intake.
 */
export const initialCases: Case[] = [];

export const initialDocuments: CaseDocument[] = [];

export const initialFindings: ScrutinyFinding[] = [];

export const initialQueries: CaseQuery[] = [];

export const initialReports: Record<string, LSRReportData> = {};

export const initialUserProfile: UserProfile = {
  id: "",
  name: "",
  email: "",
  role: "Senior Empaneled Advocate",
  barEnrollmentNumber: "",
  chamberName: "",
  phone: "",
  address: "",
};

export const defaultUserProfile = initialUserProfile;

// Examples only (preview page, not used by scrutiny). They name no bank: each bank's real list
// replaces them in P1-07. Earlier versions presented invented "State Bank of India" policy and
// Karnataka documents.
export const defaultScrutinyTemplates: ScrutinyRuleTemplate[] = [
  {
    id: "tmpl-example-tn-house",
    title: "Example — Tamil Nadu house site / independent house",
    category: "Example (replace with the bank's own list)",
    description: "Illustrative 30-year title search for a house site or house in Tamil Nadu.",
    minChainYears: 30,
    minEcYears: 30,
    mandatoryDocuments: [
      "Sale Deed (கிரையப் பத்திரம்)",
      "Prior / link deeds covering 30 years (மூலப் பத்திரங்கள்)",
      "Encumbrance Certificate, Form 15 / 16, 30 years (வில்லங்கச் சான்று)",
      "Patta / Chitta (பட்டா / சிட்டா)",
      "A-Register extract and FMB sketch",
      "Latest property tax receipt",
      "DTCP / CMDA layout approval, where applicable",
      "Legal heir certificate, where title came by succession",
    ],
    stateJurisdiction: "Tamil Nadu",
    isActive: true,
  },
  {
    id: "tmpl-example-tn-flat",
    title: "Example — Flat in an approved building (Tamil Nadu)",
    category: "Example (replace with the bank's own list)",
    description: "Illustrative document list for a flat, including the undivided share of land.",
    minChainYears: 30,
    minEcYears: 30,
    mandatoryDocuments: [
      "Sale deed for the undivided share of land (UDS)",
      "Construction agreement, if any",
      "Prior / link deeds of the land covering 30 years",
      "Encumbrance Certificate, 30 years",
      "Patta for the land",
      "CMDA / DTCP building plan approval and completion certificate",
      "Latest property tax receipt",
    ],
    stateJurisdiction: "Tamil Nadu",
    isActive: true,
  },
];
