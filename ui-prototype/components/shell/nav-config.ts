import {
  Activity,
  Briefcase,
  FileSearch,
  FileText,
  LayoutDashboard,
  MessageSquareQuote,
  ScrollText,
  Settings,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  match?: string[];
}

export const primaryNav: NavItem[] = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/cases", label: "Cases", icon: Briefcase },
  { href: "/documents", label: "Documents", icon: FileText },
  { href: "/scrutiny", label: "Scrutiny review", icon: FileSearch },
  { href: "/queries", label: "Queries", icon: MessageSquareQuote },
  { href: "/reports", label: "Reports", icon: ScrollText },
  { href: "/activity", label: "Activity", icon: Activity },
];

export const secondaryNav: NavItem[] = [{ href: "/settings/profile", label: "Settings", icon: Settings, match: ["/settings"] }];

export function isActive(pathname: string, item: NavItem) {
  const prefixes = item.match ?? [item.href];
  return prefixes.some((p) => pathname === p || pathname.startsWith(`${p}/`));
}
