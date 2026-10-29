"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Scale } from "lucide-react";
import { firm } from "@/lib/fixtures/team";
import { usePrototype } from "@/lib/store";
import { cn } from "@/lib/utils";
import { isActive, primaryNav, secondaryNav, type NavItem } from "./nav-config";

export function BrandMark({ className }: { className?: string }) {
  return (
    <Link href="/dashboard" className={cn("flex items-center gap-2.5 rounded-lg outline-none focus-visible:ring-3 focus-visible:ring-sidebar-ring", className)}>
      <span className="flex size-8 items-center justify-center rounded-lg bg-sidebar-primary text-sidebar-primary-foreground">
        <Scale className="size-4" aria-hidden />
      </span>
      <span className="flex flex-col leading-tight">
        <span className="text-sm font-semibold text-sidebar-foreground">LSR Platform</span>
        <span className="text-[11px] text-sidebar-muted">Legal scrutiny workspace</span>
      </span>
    </Link>
  );
}

function NavLink({ item, onNavigate, badge }: { item: NavItem; onNavigate?: () => void; badge?: number }) {
  const pathname = usePathname();
  const active = isActive(pathname, item);
  const Icon = item.icon;
  return (
    <Link
      href={item.href}
      onClick={onNavigate}
      aria-current={active ? "page" : undefined}
      className={cn(
        "group flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium outline-none transition-colors focus-visible:ring-3 focus-visible:ring-sidebar-ring",
        active
          ? "bg-sidebar-accent text-sidebar-accent-foreground"
          : "text-sidebar-muted hover:bg-sidebar-accent/60 hover:text-sidebar-foreground",
      )}
    >
      <Icon className={cn("size-4 shrink-0", active ? "text-sidebar-primary" : "")} aria-hidden />
      <span className="flex-1 truncate">{item.label}</span>
      {badge ? (
        <span className="rounded-full bg-sidebar-primary/20 px-1.5 text-[11px] font-semibold text-sidebar-primary tabular-nums">
          {badge}
          <span className="sr-only"> pending</span>
        </span>
      ) : null}
    </Link>
  );
}

export function SidebarNav({ onNavigate }: { onNavigate?: () => void }) {
  const { findings, queries, emptyWorkspace } = usePrototype();
  const pendingFindings = emptyWorkspace ? 0 : findings.filter((f) => f.decision === "pending" || f.decision === "needs_review").length;
  const openQueries = emptyWorkspace ? 0 : queries.filter((q) => q.status === "ai_suggested" || q.status === "draft").length;
  const badges: Record<string, number> = { "/scrutiny": pendingFindings, "/queries": openQueries };

  return (
    <div className="flex h-full flex-col gap-6 bg-sidebar px-3 py-4">
      <BrandMark className="px-2" />
      <nav aria-label="Primary" className="flex flex-1 flex-col gap-6">
        <div className="flex flex-col gap-1">
          {primaryNav.map((item) => (
            <NavLink key={item.href} item={item} onNavigate={onNavigate} badge={badges[item.href]} />
          ))}
        </div>
        <div className="mt-auto flex flex-col gap-1">
          {secondaryNav.map((item) => (
            <NavLink key={item.href} item={item} onNavigate={onNavigate} />
          ))}
        </div>
      </nav>
      <div className="rounded-lg border border-sidebar-border px-3 py-2.5">
        <p className="truncate text-xs font-medium text-sidebar-foreground">{firm.name}</p>
        <p className="text-[11px] text-sidebar-muted">Demo workspace · {firm.workspaceId}</p>
      </div>
    </div>
  );
}

export function AppSidebar() {
  return (
    <aside className="sticky top-0 hidden h-dvh w-64 shrink-0 border-r border-sidebar-border lg:block">
      <SidebarNav />
    </aside>
  );
}
