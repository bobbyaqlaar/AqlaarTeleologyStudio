"use client";

import Link from "next/link";
import { Building2, ChevronDown } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  FUNCTION_UNIT_MAP,
  dotClassForToken,
  resolveEnterpriseFunctions,
} from "@/lib/constants/function-units";
import type { EnterpriseFunction, FunctionalUnit } from "@/lib/types";
import { cn } from "@/lib/utils";

interface FunctionDirectoryPopoverProps {
  engagementId?: string;
  enterpriseFunctions?: EnterpriseFunction[];
  functionUnits?: FunctionalUnit[];
}

/** Single header popover replacing all 6 inline FunctionUnitLegend cards. */
export function FunctionDirectoryPopover({
  engagementId,
  enterpriseFunctions,
  functionUnits,
}: FunctionDirectoryPopoverProps): React.ReactNode {
  const functions = resolveEnterpriseFunctions(enterpriseFunctions, functionUnits);

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        data-slot="function-directory-trigger"
        aria-label={`Enterprise functions directory (${functions.length})`}
        className={cn(
          buttonVariants({ variant: "outline", size: "sm" }),
          "gap-2",
        )}
      >
        <Building2 className="size-4 text-primary" aria-hidden />
        <span className="hidden md:inline">Functions</span>
        <span className="rounded-full bg-muted px-1.5 py-0.5 font-mono text-[11px] text-muted-foreground">
          {functions.length}
        </span>
        <ChevronDown className="size-3 opacity-60" aria-hidden />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-72 p-2">
        {/* Base UI's GroupLabel needs a Group ancestor; without one it throws
            "MenuGroupContext is missing" the moment the menu opens, and the
            error boundary takes the whole screen (PB-122). */}
        <DropdownMenuGroup>
          <DropdownMenuLabel className="flex items-center justify-between px-2 py-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">
            <span>Enterprise functions</span>
            <span className="font-mono">{functions.length}</span>
          </DropdownMenuLabel>
        </DropdownMenuGroup>
        <DropdownMenuSeparator />
        <ul className="max-h-72 space-y-1 overflow-y-auto py-1">
          {functions.map((fn) => {
            const standardMeta = fn.standardId
              ? FUNCTION_UNIT_MAP[fn.standardId]
              : undefined;
            const renamed =
              Boolean(standardMeta) && standardMeta?.label !== fn.label;
            return (
              <li
                key={fn.id}
                className="flex items-center justify-between gap-2 rounded-md px-2 py-1.5 text-xs"
              >
                <div className="flex min-w-0 items-center gap-2">
                  <span
                    className={cn(
                      "size-2.5 shrink-0 rounded-full",
                      dotClassForToken(fn.token),
                    )}
                    aria-hidden
                  />
                  <div className="min-w-0">
                    <p className="truncate font-medium text-foreground">
                      {fn.label}
                    </p>
                    {renamed && standardMeta ? (
                      <p className="truncate text-[11px] text-muted-foreground">
                        Standard: {standardMeta.label}
                      </p>
                    ) : null}
                  </div>
                </div>
                {fn.isCustom ? (
                  <span className="shrink-0 rounded bg-muted px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground">
                    Custom
                  </span>
                ) : null}
              </li>
            );
          })}
        </ul>
        {engagementId ? (
          <>
            <DropdownMenuSeparator />
            <div className="px-2 pt-1">
              <Link
                href={`/engagements/${engagementId}/streams#enterprise-functions`}
                className="block text-xs font-medium text-primary underline-offset-4 hover:underline"
              >
                Manage directory in Step 1 →
              </Link>
            </div>
          </>
        ) : null}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
