"use client";

import React from "react";
import Link from "next/link";
import { AuthenticatedShell } from "@/components/layout/authenticated-shell";
import { useCases } from "@/context/case-context";
import {
  IconUser,
  IconUsers,
  IconSettings,
  IconPlus,
  IconShield,
  IconCheck,
  IconSliders,
} from "@/components/icons";

/**
 * Chamber team page.
 * Multi-user chambers (roles, invites) are not built yet (Phase 3). Until then this page shows only
 * the signed-in advocate; it used to show hardcoded sample members stored in the browser (P0-11).
 */
export default function SettingsTeamPage() {
  const { userProfile } = useCases();

  return (
    <AuthenticatedShell>
      <div className="max-w-4xl mx-auto space-y-6">
        {/* Page Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight text-[#16325C]">
              Chamber &amp; Advocate Settings
            </h1>
            <p className="text-xs text-[#66758A] mt-1">Your chamber team and roles.</p>
          </div>
          <button
            disabled
            title="Inviting juniors and clerks is coming soon"
            className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#9FB4DE] text-white text-xs font-bold cursor-not-allowed self-start sm:self-auto"
          >
            <IconPlus className="w-4 h-4" />
            <span>Invite Team Member (coming soon)</span>
          </button>
        </div>

        {/* Settings Navigation Tabs */}
        <div className="flex border-b border-[#E3E9F2] text-xs font-semibold space-x-6 overflow-x-auto pb-px">
          <Link
            href="/settings/profile"
            className="pb-3 text-[#66758A] hover:text-[#172B4D] flex items-center gap-2 transition-colors whitespace-nowrap"
          >
            <IconUser className="w-4 h-4" />
            <span>Advocate Profile</span>
          </Link>
          <Link
            href="/settings/team"
            className="pb-3 border-b-2 border-[#2457C5] text-[#2457C5] flex items-center gap-2 whitespace-nowrap"
          >
            <IconUsers className="w-4 h-4" />
            <span>Chamber Team &amp; Roles</span>
          </Link>
          <Link
            href="/settings/templates"
            className="pb-3 text-[#66758A] hover:text-[#172B4D] flex items-center gap-2 transition-colors whitespace-nowrap"
          >
            <IconSettings className="w-4 h-4" />
            <span>Bank Scrutiny Checklists</span>
          </Link>
          <Link
            href="/settings/preferences"
            className="pb-3 text-[#66758A] hover:text-[#172B4D] flex items-center gap-2 transition-colors whitespace-nowrap"
          >
            <IconSliders className="w-4 h-4" />
            <span>Preferences</span>
          </Link>
        </div>

        <div className="rounded-xl border border-[#C7D2E1] bg-[#F7F9FC] px-4 py-3 text-xs text-[#172B4D]">
          <strong>Multi-user chambers are coming soon.</strong> You will be able to invite juniors, clerks and field
          staff with their own roles. Today, each advocate account sees only its own cases.
        </div>

        {/* Team Members List */}
        <div className="bg-white rounded-2xl border border-[#E3E9F2] shadow-xs overflow-hidden">
          <div className="p-4.5 border-b border-[#E3E9F2] bg-[#F7F9FC]">
            <h3 className="font-bold text-xs uppercase tracking-wider text-[#16325C]">Chamber Members (1)</h3>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-[#F7F9FC] border-b border-[#E3E9F2] text-[11px] font-semibold text-[#66758A] uppercase tracking-wider">
                  <th className="py-3 px-4">Member Name</th>
                  <th className="py-3 px-4">Chamber Role</th>
                  <th className="py-3 px-4">Report Approval</th>
                  <th className="py-3 px-4">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E3E9F2]">
                <tr className="hover:bg-[#F7F9FC] transition-colors">
                  <td className="py-3.5 px-4">
                    <span className="font-bold text-[#16325C] block">{userProfile.name || "You"}</span>
                    <span className="text-[10px] text-[#66758A] font-mono">{userProfile.email}</span>
                  </td>
                  <td className="py-3.5 px-4 text-[#172B4D] font-medium">{userProfile.role}</td>
                  <td className="py-3.5 px-4">
                    <span className="inline-flex items-center gap-1 text-[10px] font-bold text-[#16805D] bg-[#16805D]/10 px-2 py-0.5 rounded border border-[#16805D]/20">
                      <IconCheck className="w-3 h-3" />
                      <span>Approves reports</span>
                    </span>
                  </td>
                  <td className="py-3.5 px-4">
                    <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#16805D]/10 text-[#16805D] border border-[#16805D]/20">
                      Active
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        {/* Roles & Permissions Explanation Card */}
        <div className="bg-white rounded-2xl border border-[#E3E9F2] p-6 space-y-3 text-xs text-[#66758A] shadow-xs">
          <div className="flex items-center gap-2">
            <IconShield className="w-4 h-4 text-[#2457C5]" />
            <h4 className="font-bold text-[#16325C]">How roles will work</h4>
          </div>
          <p className="text-[11px] leading-relaxed text-[#66758A]">
            Only the empanelled advocate will approve Legal Scrutiny Reports and bank queries. Juniors and clerks will
            be able to upload documents, review flags and prepare drafts for the advocate&apos;s approval.
          </p>
        </div>
      </div>
    </AuthenticatedShell>
  );
}
