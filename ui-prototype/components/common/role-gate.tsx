"use client";

import { Lock } from "lucide-react";
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { can, roleLabels, type Permission } from "@/lib/permissions";
import { usePrototype } from "@/lib/store";

export function useCan() {
  const { role } = usePrototype();
  return (p: Permission) => can(role, p);
}

/** Renders a restricted state when the demo role lacks permission. Not real access control. */
export function RoleGate({ permission, children }: { permission: Permission; children: React.ReactNode }) {
  const { role } = usePrototype();
  if (can(role, permission)) return <>{children}</>;
  return (
    <Empty className="border border-dashed bg-card">
      <EmptyHeader>
        <EmptyMedia variant="icon">
          <Lock />
        </EmptyMedia>
        <EmptyTitle>Not available for {roleLabels[role]}</EmptyTitle>
        <EmptyDescription>
          Switch the demo role from the account menu to preview this area. In production, access is enforced on the server.
        </EmptyDescription>
      </EmptyHeader>
    </Empty>
  );
}

/** Wraps a disabled control with a tooltip explaining why it is unavailable. */
export function PermissionHint({ allowed, reason, children }: { allowed: boolean; reason: string; children: React.ReactElement }) {
  if (allowed) return children;
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span tabIndex={0} className="inline-flex rounded-lg outline-none focus-visible:ring-3 focus-visible:ring-ring/50">
          {children}
        </span>
      </TooltipTrigger>
      <TooltipContent>{reason}</TooltipContent>
    </Tooltip>
  );
}
