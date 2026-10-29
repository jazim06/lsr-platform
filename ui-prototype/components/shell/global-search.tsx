"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { Briefcase, FileText, ScrollText, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import { Kbd } from "@/components/ui/kbd";
import { usePrototype } from "@/lib/store";
import { primaryNav } from "./nav-config";

export function GlobalSearch() {
  const [open, setOpen] = React.useState(false);
  const router = useRouter();
  const { cases, documents, reports } = usePrototype();

  React.useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() === "k" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        setOpen((o) => !o);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const go = (href: string) => {
    setOpen(false);
    router.push(href);
  };

  return (
    <>
      <Button
        variant="outline"
        onClick={() => setOpen(true)}
        className="h-9 w-full max-w-sm justify-start gap-2 bg-card text-muted-foreground shadow-none"
      >
        <Search data-icon="inline-start" />
        <span className="hidden truncate sm:inline">Search cases, documents, reports…</span>
        <span className="truncate sm:hidden">Search</span>
        <Kbd className="ml-auto hidden md:inline-flex">⌘K</Kbd>
      </Button>
      <CommandDialog open={open} onOpenChange={setOpen} title="Search workspace" description="Search demo cases, documents and reports">
        <CommandInput placeholder="Search by reference, borrower, file name…" />
        <CommandList>
          <CommandEmpty>No matches in demo data.</CommandEmpty>
          <CommandGroup heading="Cases">
            {cases.map((c) => (
              <CommandItem key={c.id} value={`${c.ref} ${c.borrower} ${c.bank}`} onSelect={() => go(`/cases/${c.id}`)}>
                <Briefcase />
                <span className="font-mono text-xs">{c.ref}</span>
                <span className="truncate">{c.borrower}</span>
              </CommandItem>
            ))}
          </CommandGroup>
          <CommandGroup heading="Documents">
            {documents.slice(0, 12).map((d) => (
              <CommandItem key={d.id} value={`${d.fileName} ${d.docType}`} onSelect={() => go(`/documents/${d.id}`)}>
                <FileText />
                <span className="truncate">{d.fileName}</span>
              </CommandItem>
            ))}
          </CommandGroup>
          <CommandGroup heading="Reports">
            {reports.map((r) => (
              <CommandItem key={r.id} value={`${r.ref} report`} onSelect={() => go(`/reports/${r.id}`)}>
                <ScrollText />
                <span className="font-mono text-xs">{r.ref}</span>
              </CommandItem>
            ))}
          </CommandGroup>
          <CommandGroup heading="Go to">
            {primaryNav.map((n) => (
              <CommandItem key={n.href} value={`go ${n.label}`} onSelect={() => go(n.href)}>
                <n.icon />
                {n.label}
              </CommandItem>
            ))}
          </CommandGroup>
        </CommandList>
      </CommandDialog>
    </>
  );
}
