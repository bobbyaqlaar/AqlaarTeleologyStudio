"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChevronLeft, ChevronRight, Layers3 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  ENGAGEMENT_NAV,
  resolvedLoadedStream,
  type NavItem,
} from "@/lib/constants/navigation";
import { engagementService } from "@/lib/services/engagement-service";
import { cn } from "@/lib/utils";
import { useEffect, useState } from "react";

interface AppSidebarProps {
  engagementId?: string;
}

export function AppSidebar({ engagementId }: AppSidebarProps): React.ReactNode {
  const pathname = usePathname();
  const [collapsed, setCollapsed] = useState(false);
  const [firstLoadedStream, setFirstLoadedStream] = useState<string | null>(
    null,
  );

  useEffect(() => {
    if (!engagementId) {
      return;
    }
    let cancelled = false;
    void engagementService.getProgress(engagementId).then((data) => {
      if (!cancelled) {
        setFirstLoadedStream(data.firstLoadedStream);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [engagementId]);

  const loadedStream = resolvedLoadedStream(firstLoadedStream);

  const navItems = engagementId
    ? ENGAGEMENT_NAV
    : ENGAGEMENT_NAV.filter((item) => item.id === "overview").map((item) => ({
        ...item,
        href: () => "/engagements",
        label: "Engagements",
      }));

  return (
    <aside
      className={cn(
        "flex h-full flex-col border-r border-border bg-sidebar text-sidebar-foreground transition-[width] duration-200",
        collapsed ? "w-16" : "w-60",
      )}
    >
      <div className="flex items-center justify-between border-b border-sidebar-border px-3 py-3">
        {!collapsed ? (
          <Link
            href="/engagements"
            data-slot="wordmark"
            className="flex items-center gap-2 transition-opacity duration-200 hover:opacity-80"
          >
            <div className="flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <Layers3 className="size-4" />
            </div>
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold leading-tight text-sidebar-foreground">
                Ontology-Teleology Studio
              </p>
              <p className="text-[10px] text-sidebar-foreground/70">OTS</p>
            </div>
          </Link>
        ) : (
          <Link
            href="/engagements"
            data-slot="wordmark"
            aria-label="Ontology-Teleology Studio"
            className="mx-auto flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground transition-opacity duration-200 hover:opacity-80"
          >
            <Layers3 className="size-4" />
          </Link>
        )}
      </div>

      <nav className="flex-1 space-y-3 overflow-y-auto p-2">
        {engagementId ? (
          <>
            <NavSection label="Journey" collapsed={collapsed}>
              {ENGAGEMENT_NAV.filter((item) => item.group === "journey").map(
                (item) => (
                  <SidebarNavItem
                    key={item.id}
                    item={item}
                    engagementId={engagementId}
                    loadedStream={loadedStream}
                    pathname={pathname}
                    collapsed={collapsed}
                  />
                ),
              )}
            </NavSection>
            <NavSection label="More" collapsed={collapsed}>
              {ENGAGEMENT_NAV.filter((item) => item.group === "more").map(
                (item) => (
                  <SidebarNavItem
                    key={item.id}
                    item={item}
                    engagementId={engagementId}
                    loadedStream={loadedStream}
                    pathname={pathname}
                    collapsed={collapsed}
                  />
                ),
              )}
            </NavSection>
          </>
        ) : (
          navItems.map((item) => (
            <SidebarNavItem
              key={item.id}
              item={item}
              engagementId={engagementId}
              loadedStream={loadedStream}
              pathname={pathname}
              collapsed={collapsed}
            />
          ))
        )}
      </nav>

      <div className="border-t border-sidebar-border p-2">
        <Button
          variant="ghost"
          size={collapsed ? "icon-sm" : "sm"}
          className={cn("w-full", !collapsed && "justify-start gap-2")}
          onClick={() => setCollapsed((value) => !value)}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {collapsed ? (
            <ChevronRight className="size-4" />
          ) : (
            <>
              <ChevronLeft className="size-4" />
              Collapse
            </>
          )}
        </Button>
      </div>
    </aside>
  );
}

function NavSection({
  label,
  collapsed,
  children,
}: {
  label: string;
  collapsed: boolean;
  children: React.ReactNode;
}): React.ReactNode {
  return (
    <div className="space-y-1">
      <p
        className={cn(
          "px-3 pt-1 pb-0.5 text-[10px] font-medium uppercase tracking-wide text-sidebar-foreground/60",
          collapsed && "sr-only",
        )}
      >
        {label}
      </p>
      {children}
    </div>
  );
}

function SidebarNavItem({
  item,
  engagementId,
  loadedStream,
  pathname,
  collapsed,
}: {
  item: NavItem | { id: string; label: string; href: () => string; icon: NavItem["icon"]; iteration?: number };
  engagementId?: string;
  loadedStream: string;
  pathname: string;
  collapsed: boolean;
}): React.ReactNode {
  const href = engagementId ? item.href(engagementId, loadedStream) : item.href("");
  const active = pathname === href || pathname.startsWith(`${href}/`);
  const Icon = item.icon;

  return (
    <Link href={href} aria-current={active ? "page" : undefined}>
      <div
        className={cn(
          "flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors",
          active &&
            "bg-sidebar-accent text-sidebar-accent-foreground font-medium",
          !active && "hover:bg-sidebar-accent/60",
        )}
      >
        <Icon className="size-4 shrink-0" />
        {!collapsed ? <span className="truncate">{item.label}</span> : null}
      </div>
    </Link>
  );
}
