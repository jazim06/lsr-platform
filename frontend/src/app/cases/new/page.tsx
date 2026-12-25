"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { AuthenticatedShell } from "@/components/layout/authenticated-shell";
import { useCases } from "@/context/case-context";
import { PropertyType } from "@/types";
import { CLIENT_ROLES, ClientRole, MATTER_TYPES, MatterType } from "@/lib/matters";
import {
  IconBuilding,
  IconUser,
  IconFileText,
  IconArrowLeft,
  IconCheck,
} from "@/components/icons";

export default function NewCasePage() {
  const router = useRouter();
  const { addCase, userProfile } = useCases();

  // Form State. The matter type decides which parties are asked for (P1-23).
  const [matterType, setMatterType] = useState<MatterType>("bank");
  const [clientRole, setClientRole] = useState<ClientRole>("Prospective Purchaser");
  const isBank = matterType === "bank";

  const [bankName, setBankName] = useState("State Bank of India");
  const [branch, setBranch] = useState("");
  const [caseNumber, setCaseNumber] = useState("");
  const [loanAmount, setLoanAmount] = useState("");
  const [loanType, setLoanType] = useState("Housing Loan (Home Purchase)");

  const [borrowerName, setBorrowerName] = useState("");
  const [coBorrowerName, setCoBorrowerName] = useState("");

  const [propertyType, setPropertyType] = useState<PropertyType>("Independent House / Villa");
  const [surveyNumber, setSurveyNumber] = useState("");
  const [khataNumber, setKhataNumber] = useState("");
  const [propertyAddress, setPropertyAddress] = useState("");

  const [boundaryNorth, setBoundaryNorth] = useState("");
  const [boundarySouth, setBoundarySouth] = useState("");
  const [boundaryEast, setBoundaryEast] = useState("");
  const [boundaryWest, setBoundaryWest] = useState("");

  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!borrowerName.trim()) {
      setError(isBank ? "Please provide the Primary Borrower / Title Holder name." : "Please provide the client's name.");
      return;
    }
    // A bank file always names the survey number; for a client matter it can be read from the documents.
    if (isBank && !surveyNumber.trim()) {
      setError("Please enter the Revenue Survey / CTS / Plot Number.");
      return;
    }
    if (!propertyAddress.trim()) {
      setError("Please enter the complete physical schedule property address.");
      return;
    }

    setSubmitting(true);

    try {
      const newCaseId = await addCase({
        // Blank fields stay blank (R-46); the server numbers the case when no number is given.
        caseNumber: caseNumber.trim() || undefined,
        matterType,
        clientRole: isBank ? undefined : clientRole,
        borrowerName: borrowerName.trim(),
        coBorrowerName: coBorrowerName.trim() || undefined,
        // A client matter has no bank, branch or loan; the server stores them empty.
        bankName: isBank ? bankName.trim() : "",
        branch: isBank ? branch.trim() : "",
        propertyAddress: propertyAddress.trim(),
        propertyType,
        surveyNumber: surveyNumber.trim(),
        khataNumber: khataNumber.trim() || undefined,
        boundaries: {
          north: boundaryNorth.trim(),
          south: boundarySouth.trim(),
          east: boundaryEast.trim(),
          west: boundaryWest.trim(),
        },
        loanAmount: isBank ? loanAmount.trim() : "",
        loanType: isBank ? loanType.trim() : "",
        status: "Intake",
        assignedLawyer: userProfile.name,
      });

      router.push(`/cases/${newCaseId}/documents`);
    } catch (err: unknown) {
      setSubmitting(false);
      setError(err instanceof Error ? err.message : "The case was not created. Please try again.");
    }
  };

  return (
    <AuthenticatedShell>
      <div className="max-w-4xl mx-auto space-y-6">
        {/* Top Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Link
              href="/cases"
              className="p-2 rounded-xl border border-[#E3E9F2] bg-white text-[#66758A] hover:text-[#172B4D] transition-colors shadow-xs"
            >
              <IconArrowLeft className="w-4 h-4" />
            </Link>
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-[#172B4D]">
                New Case Intake
              </h1>
              <p className="text-xs text-[#66758A] mt-0.5">
                {isBank
                  ? "Register a new borrower property file for bank title verification and 30-year chain scrutiny."
                  : "Register a property for title verification for your client. No bank or loan details are needed."}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-[11px] font-medium text-[#66758A]">Assigned Advocate:</span>
            <span className="px-2.5 py-1 rounded-xl bg-[#EEF4FF] text-[#2457C5] font-bold text-xs border border-[#2457C5]/20">
              {userProfile.name || "Advocate"}
            </span>
          </div>
        </div>

        {error && (
          <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-xs text-[#C03945] font-semibold">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-6">
          {/* Case type (P1-23, stored as matterType): bank file, or a direct individual / corporate client */}
          <fieldset className="bg-white rounded-2xl border border-[#E3E9F2] shadow-xs p-6 space-y-3">
            <legend className="sr-only">Case Type</legend>
            <div>
              <h2 className="text-sm font-bold text-[#172B4D]">Case Type <span className="text-[#C03945]">*</span></h2>
              <p className="text-[11px] text-[#66758A] mt-0.5">Who instructed you on this case.</p>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              {MATTER_TYPES.map((m) => {
                const selected = matterType === m.value;
                return (
                  <label
                    key={m.value}
                    className={`cursor-pointer rounded-xl border-2 p-3.5 transition-colors focus-within:ring-2 focus-within:ring-[#2457C5]/30 ${
                      selected ? "border-[#2457C5] bg-[#EEF4FF]" : "border-[#E3E9F2] bg-[#F7F9FC] hover:border-[#2457C5]/40"
                    }`}
                  >
                    <input
                      type="radio"
                      name="matterType"
                      value={m.value}
                      checked={selected}
                      onChange={() => setMatterType(m.value)}
                      className="sr-only"
                    />
                    <span className={`block text-sm font-bold ${selected ? "text-[#2457C5]" : "text-[#172B4D]"}`}>{m.label}</span>
                    <span className="block text-[11px] text-[#66758A] mt-1 leading-snug">{m.hint}</span>
                  </label>
                );
              })}
            </div>
          </fieldset>

          {!isBank && (
            <div className="bg-white rounded-2xl border border-[#E3E9F2] shadow-xs p-6 space-y-4">
              <div className="flex items-center gap-2 pb-2 border-b border-[#E3E9F2]">
                <IconUser className="w-4 h-4 text-[#2457C5]" />
                <h2 className="text-sm font-bold text-[#172B4D]">1. Client Particulars</h2>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                <div>
                  <label htmlFor="clientName" className="block text-xs font-semibold text-[#172B4D] mb-1">
                    {matterType === "corporate" ? "Company / Client Name" : "Client Name"} <span className="text-[#C03945]">*</span>
                  </label>
                  <input
                    id="clientName"
                    type="text"
                    required
                    placeholder={matterType === "corporate" ? "e.g. Sri Lakshmi Builders Pvt. Ltd." : "e.g. S. Kavitha"}
                    value={borrowerName}
                    onChange={(e) => setBorrowerName(e.target.value)}
                    className="w-full px-3.5 py-2 rounded-xl border border-[#E3E9F2] bg-[#F7F9FC] placeholder-[#66758A] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#2457C5]/20 focus:border-[#2457C5]"
                  />
                </div>

                <div>
                  <label htmlFor="clientRole" className="block text-xs font-semibold text-[#172B4D] mb-1">
                    Client&apos;s Role <span className="text-[#C03945]">*</span>
                  </label>
                  <select
                    id="clientRole"
                    value={clientRole}
                    onChange={(e) => setClientRole(e.target.value as ClientRole)}
                    className="w-full px-3.5 py-2 rounded-xl border border-[#E3E9F2] bg-[#F7F9FC] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#2457C5]/20 focus:border-[#2457C5]"
                  >
                    {CLIENT_ROLES.map((r) => (
                      <option key={r} value={r}>{r}</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="jointClient" className="block text-xs font-semibold text-[#172B4D] mb-1">
                    Joint Client (if any)
                  </label>
                  <input
                    id="jointClient"
                    type="text"
                    placeholder="e.g. R. Senthil"
                    value={coBorrowerName}
                    onChange={(e) => setCoBorrowerName(e.target.value)}
                    className="w-full px-3.5 py-2 rounded-xl border border-[#E3E9F2] bg-[#F7F9FC] placeholder-[#66758A] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#2457C5]/20 focus:border-[#2457C5]"
                  />
                </div>

                <div>
                  <label htmlFor="clientRef" className="block text-xs font-semibold text-[#172B4D] mb-1">
                    Chamber Matter Ref #
                  </label>
                  <input
                    id="clientRef"
                    type="text"
                    placeholder="Auto-generated if blank"
                    value={caseNumber}
                    onChange={(e) => setCaseNumber(e.target.value)}
                    className="w-full px-3.5 py-2 rounded-xl border border-[#E3E9F2] bg-[#F7F9FC] placeholder-[#66758A] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#2457C5]/20 focus:border-[#2457C5] font-mono"
                  />
                </div>
              </div>
            </div>
          )}

          {isBank && (<>
          {/* Section 1: Bank & Loan Details */}
          <div className="bg-white rounded-2xl border border-[#E3E9F2] shadow-xs p-6 space-y-4">
            <div className="flex items-center gap-2 pb-2 border-b border-[#E3E9F2]">
              <IconBuilding className="w-4 h-4 text-[#2457C5]" />
              <h2 className="text-sm font-bold text-[#172B4D]">
                1. Lending Bank &amp; Loan Particulars
              </h2>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4 text-xs">
              <div>
                <label className="block text-xs font-semibold text-[#172B4D] mb-1">
                  Empaneled Bank <span className="text-[#C03945]">*</span>
                </label>
                <select
                  value={bankName}
                  onChange={(e) => setBankName(e.target.value)}
                  className="w-full px-3.5 py-2 rounded-xl border border-[#E3E9F2] bg-[#F7F9FC] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#2457C5]/20 focus:border-[#2457C5]"
                >
                  <option value="State Bank of India">State Bank of India</option>
                  <option value="Indian Bank">Indian Bank</option>
                  <option value="Indian Overseas Bank">Indian Overseas Bank</option>
                  <option value="Canara Bank">Canara Bank</option>
                  <option value="Tamilnad Mercantile Bank">Tamilnad Mercantile Bank</option>
                  <option value="Karur Vysya Bank">Karur Vysya Bank</option>
                  <option value="City Union Bank">City Union Bank</option>
                  <option value="HDFC Bank">HDFC Bank</option>
                  <option value="ICICI Bank">ICICI Bank</option>
                  <option value="Axis Bank">Axis Bank</option>
                  <option value="Bank of Baroda">Bank of Baroda</option>
                  <option value="Punjab National Bank">Punjab National Bank</option>
                  <option value="Other Bank / Housing Finance">Other Financial Institution</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#172B4D] mb-1">
                  Branch Name
                </label>
                <input
                  type="text"
                  placeholder="e.g. Indiranagar Branch"
                  value={branch}
                  onChange={(e) => setBranch(e.target.value)}
                  className="w-full px-3.5 py-2 rounded-xl border border-[#E3E9F2] bg-[#F7F9FC] placeholder-[#66758A] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#2457C5]/20 focus:border-[#2457C5]"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#172B4D] mb-1">
                  Chamber Matter Ref #
                </label>
                <input
                  type="text"
                  placeholder="Auto-generated if blank"
                  value={caseNumber}
                  onChange={(e) => setCaseNumber(e.target.value)}
                  className="w-full px-3.5 py-2 rounded-xl border border-[#E3E9F2] bg-[#F7F9FC] placeholder-[#66758A] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#2457C5]/20 focus:border-[#2457C5] font-mono"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#172B4D] mb-1">
                  Sanction / Loan Amount
                </label>
                <input
                  type="text"
                  placeholder="e.g. ₹ 85,00,000"
                  value={loanAmount}
                  onChange={(e) => setLoanAmount(e.target.value)}
                  className="w-full px-3.5 py-2 rounded-xl border border-[#E3E9F2] bg-[#F7F9FC] placeholder-[#66758A] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#2457C5]/20 focus:border-[#2457C5]"
                />
              </div>

              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-[#172B4D] mb-1">
                  Facility / Loan Product
                </label>
                <input
                  type="text"
                  value={loanType}
                  onChange={(e) => setLoanType(e.target.value)}
                  placeholder="Housing Loan / Mortgage Scrutiny"
                  className="w-full px-3.5 py-2 rounded-xl border border-[#E3E9F2] bg-[#F7F9FC] placeholder-[#66758A] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#2457C5]/20 focus:border-[#2457C5]"
                />
              </div>
            </div>
          </div>

          {/* Section 2: Borrower Particulars */}
          <div className="bg-white rounded-2xl border border-[#E3E9F2] shadow-xs p-6 space-y-4">
            <div className="flex items-center gap-2 pb-2 border-b border-[#E3E9F2]">
              <IconUser className="w-4 h-4 text-[#2457C5]" />
              <h2 className="text-sm font-bold text-[#172B4D]">
                2. Borrower &amp; Title Holder Particulars
              </h2>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
              <div>
                <label className="block text-xs font-semibold text-[#172B4D] mb-1">
                  Primary Borrower / Title Holder <span className="text-[#C03945]">*</span>
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Vikramaditya Reddy"
                  value={borrowerName}
                  onChange={(e) => setBorrowerName(e.target.value)}
                  className="w-full px-3.5 py-2 rounded-xl border border-[#E3E9F2] bg-[#F7F9FC] placeholder-[#66758A] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#2457C5]/20 focus:border-[#2457C5]"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#172B4D] mb-1">
                  Co-Borrower / Joint Title Holder (if any)
                </label>
                <input
                  type="text"
                  placeholder="e.g. Ananya Reddy"
                  value={coBorrowerName}
                  onChange={(e) => setCoBorrowerName(e.target.value)}
                  className="w-full px-3.5 py-2 rounded-xl border border-[#E3E9F2] bg-[#F7F9FC] placeholder-[#66758A] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#2457C5]/20 focus:border-[#2457C5]"
                />
              </div>
            </div>
          </div>

          </>)}

          {/* Section 3 (2 for a client matter): Schedule Property Particulars */}
          <div className="bg-white rounded-2xl border border-[#E3E9F2] shadow-xs p-6 space-y-4">
            <div className="flex items-center gap-2 pb-2 border-b border-[#E3E9F2]">
              <IconFileText className="w-4 h-4 text-[#2457C5]" />
              <h2 className="text-sm font-bold text-[#172B4D]">
                {isBank ? "3." : "2."} Schedule Property Particulars
              </h2>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
              <div>
                <label className="block text-xs font-semibold text-[#172B4D] mb-1">
                  Property Classification <span className="text-[#C03945]">*</span>
                </label>
                <select
                  value={propertyType}
                  onChange={(e) => setPropertyType(e.target.value as PropertyType)}
                  className="w-full px-3.5 py-2 rounded-xl border border-[#E3E9F2] bg-[#F7F9FC] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#2457C5]/20 focus:border-[#2457C5]"
                >
                  <option value="Residential Plot">Residential Plot</option>
                  <option value="Apartment / Flat">Apartment / Flat</option>
                  <option value="Independent House / Villa">Independent House / Villa</option>
                  <option value="Commercial Property">Commercial Property</option>
                  <option value="Agricultural / Non-Agricultural Land">Agricultural / Converted Land</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#172B4D] mb-1">
                  Survey / Sub-division / Plot No. {isBank && <span className="text-[#C03945]">*</span>}
                </label>
                <input
                  type="text"
                  required={isBank}
                  placeholder="e.g. 142/3A"
                  value={surveyNumber}
                  onChange={(e) => setSurveyNumber(e.target.value)}
                  className="w-full px-3.5 py-2 rounded-xl border border-[#E3E9F2] bg-[#F7F9FC] placeholder-[#66758A] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#2457C5]/20 focus:border-[#2457C5] font-mono"
                />
                {!isBank && (
                  <p className="text-[10px] text-[#66758A] mt-1">Optional: you can confirm it from the documents in Check Values.</p>
                )}
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#172B4D] mb-1">
                  Patta No.
                </label>
                <input
                  type="text"
                  placeholder="e.g. 1234"
                  value={khataNumber}
                  onChange={(e) => setKhataNumber(e.target.value)}
                  className="w-full px-3.5 py-2 rounded-xl border border-[#E3E9F2] bg-[#F7F9FC] placeholder-[#66758A] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#2457C5]/20 focus:border-[#2457C5] font-mono"
                />
              </div>

              <div className="sm:col-span-3">
                <label className="block text-xs font-semibold text-[#172B4D] mb-1">
                  Complete Schedule Property Address <span className="text-[#C03945]">*</span>
                </label>
                <textarea
                  required
                  rows={2}
                  placeholder="e.g. Plot No. 12, 2nd Street, Velachery Village, Velachery Taluk, Chennai District - 600042"
                  value={propertyAddress}
                  onChange={(e) => setPropertyAddress(e.target.value)}
                  className="w-full px-3.5 py-2 rounded-xl border border-[#E3E9F2] bg-[#F7F9FC] placeholder-[#66758A] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#2457C5]/20 focus:border-[#2457C5] resize-none"
                />
              </div>
            </div>

            {/* Boundary Schedule */}
            <div className="pt-2">
              <label className="block text-xs font-semibold text-[#172B4D] mb-2">
                Property Boundaries (Schedule &lsquo;A&rsquo; / &lsquo;B&rsquo;)
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                <div>
                  <span className="text-[10px] uppercase font-bold text-[#66758A] block mb-1">North</span>
                  <input
                    type="text"
                    placeholder="Adjacent Site No. 41"
                    value={boundaryNorth}
                    onChange={(e) => setBoundaryNorth(e.target.value)}
                    className="w-full px-3 py-1.5 rounded-xl border border-[#E3E9F2] bg-[#F7F9FC] focus:bg-white text-xs"
                  />
                </div>
                <div>
                  <span className="text-[10px] uppercase font-bold text-[#66758A] block mb-1">South</span>
                  <input
                    type="text"
                    placeholder="30-ft Road"
                    value={boundarySouth}
                    onChange={(e) => setBoundarySouth(e.target.value)}
                    className="w-full px-3 py-1.5 rounded-xl border border-[#E3E9F2] bg-[#F7F9FC] focus:bg-white text-xs"
                  />
                </div>
                <div>
                  <span className="text-[10px] uppercase font-bold text-[#66758A] block mb-1">East</span>
                  <input
                    type="text"
                    placeholder="Private Property"
                    value={boundaryEast}
                    onChange={(e) => setBoundaryEast(e.target.value)}
                    className="w-full px-3 py-1.5 rounded-xl border border-[#E3E9F2] bg-[#F7F9FC] focus:bg-white text-xs"
                  />
                </div>
                <div>
                  <span className="text-[10px] uppercase font-bold text-[#66758A] block mb-1">West</span>
                  <input
                    type="text"
                    placeholder="Drainage / Open Space"
                    value={boundaryWest}
                    onChange={(e) => setBoundaryWest(e.target.value)}
                    className="w-full px-3 py-1.5 rounded-xl border border-[#E3E9F2] bg-[#F7F9FC] focus:bg-white text-xs"
                  />
                </div>
              </div>
            </div>
          </div>

          {/* Form Actions */}
          <div className="flex items-center justify-between pt-2">
            <Link
              href="/cases"
              className="px-4 py-2 text-xs font-semibold text-[#66758A] hover:text-[#172B4D]"
            >
              Cancel
            </Link>

            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 px-6 py-2.5 rounded-xl bg-[#2457C5] hover:bg-[#1B449E] text-white text-xs font-bold shadow-xs transition-all disabled:opacity-60"
            >
              {submitting ? (
                <>
                  <span className="w-3.5 h-3.5 border-2 border-white/20 border-t-white rounded-full animate-spin" />
                  <span>Creating Case...</span>
                </>
              ) : (
                <>
                  <IconCheck className="w-4 h-4" />
                  <span>Create Case &amp; Proceed to Deed Upload</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </AuthenticatedShell>
  );
}
