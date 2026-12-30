"use client";

import { useState } from "react";
import { FileText, Loader2, Table2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { engagementExportService } from "@/lib/api/engagement-export-service";
import type { SignOff } from "@/lib/review/sign-off";

interface HandoffCardProps {
  engagementId: string;
  signOff: SignOff;
  counts: { targets: number; initiatives: number };
}

const FILES = [
  { file: "handoff.pdf", label: "Download document pack", icon: FileText },
  { file: "initiatives.csv", label: "Download initiatives", icon: Table2 },
] as const;

type HandoffFile = (typeof FILES)[number]["file"];

const plural = (count: number, one: string): string =>
  `${count} ${one}${count === 1 ? "" : "s"}`;

/** The handoff half of step 7: whether it is signed off, and the two files. */
export function HandoffCard({
  engagementId,
  signOff,
  counts,
}: HandoffCardProps): React.ReactNode {
  const [busy, setBusy] = useState<HandoffFile | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const download = async (file: HandoffFile): Promise<void> => {
    setBusy(file);
    setMessage(null);
    try {
      await engagementExportService.downloadHandoff(engagementId, file);
      setMessage(
        file === "handoff.pdf"
          ? "Document pack downloaded."
          : "Initiatives downloaded.",
      );
    } catch (error: unknown) {
      setMessage(error instanceof Error ? error.message : "Download failed.");
    } finally {
      setBusy(null);
    }
  };

  return (
    <Card role="region" aria-label="Handoff">
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          Handoff
          <Badge variant={signOff.signedOff ? "default" : "outline"}>
            {signOff.signedOff ? "Signed off" : "Not signed off"}
          </Badge>
        </CardTitle>
        <CardDescription>{signOff.message}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <p className="text-sm text-muted-foreground">
          The document pack holds {plural(counts.targets, "approved target")}{" "}
          with its gaps, {plural(counts.initiatives, "accepted initiative")} and
          who approved each process. The spreadsheet (CSV) has one line for each
          accepted initiative.
          {signOff.signedOff
            ? null
            : " Until sign-off, every page of the pack is marked as a draft."}
        </p>
        <div className="flex flex-wrap items-center gap-2">
          {FILES.map(({ file, label, icon: Icon }) => (
            <Button
              key={file}
              size="sm"
              variant="outline"
              className="gap-2"
              disabled={busy !== null}
              onClick={() => void download(file)}
            >
              {busy === file ? (
                <Loader2 className="size-4 animate-spin" aria-hidden />
              ) : (
                <Icon className="size-4" aria-hidden />
              )}
              {label}
            </Button>
          ))}
          <p role="status" className="text-xs text-muted-foreground">
            {message}
          </p>
        </div>
      </CardContent>
    </Card>
  );
}
