"use client";

import Link from "next/link";
import { Bell } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Separator } from "@/components/ui/separator";
import { formatRelative } from "@/lib/format";
import { usePrototype } from "@/lib/store";
import { cn } from "@/lib/utils";

export function NotificationsMenu() {
  const { notifications, markNotificationRead, markAllNotificationsRead } = usePrototype();
  const unread = notifications.filter((n) => !n.read).length;

  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button variant="ghost" size="icon" className="relative" aria-label={`Notifications, ${unread} unread`}>
          <Bell />
          {unread > 0 ? (
            <span aria-hidden className="absolute top-1.5 right-1.5 size-2 rounded-full bg-destructive ring-2 ring-background" />
          ) : null}
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-[min(22rem,calc(100vw-2rem))] p-0">
        <div className="flex items-center justify-between px-4 py-3">
          <div>
            <p className="text-sm font-semibold">Notifications</p>
            <p className="text-xs text-muted-foreground">Demonstration only — nothing is delivered.</p>
          </div>
          <Button variant="ghost" size="sm" onClick={markAllNotificationsRead} disabled={unread === 0}>
            Mark all read
          </Button>
        </div>
        <Separator />
        <ul className="max-h-80 overflow-y-auto py-1">
          {notifications.map((n) => (
            <li key={n.id}>
              <Link
                href={n.href}
                onClick={() => markNotificationRead(n.id)}
                className="flex gap-3 px-4 py-2.5 outline-none hover:bg-accent focus-visible:bg-accent"
              >
                <span
                  aria-hidden
                  className={cn("mt-1.5 size-2 shrink-0 rounded-full", n.read ? "bg-transparent" : "bg-brand")}
                />
                <span className="flex min-w-0 flex-col gap-0.5">
                  <span className={cn("text-sm", n.read ? "text-muted-foreground" : "font-medium text-foreground")}>
                    {n.title}
                    {!n.read ? <span className="sr-only"> (unread)</span> : null}
                  </span>
                  <span className="text-xs text-muted-foreground">{n.body}</span>
                  <span className="text-[11px] text-muted-foreground">{formatRelative(n.at)}</span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </PopoverContent>
    </Popover>
  );
}
