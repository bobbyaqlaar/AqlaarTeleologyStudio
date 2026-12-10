"use client";

import { useEffect, useState } from "react";
import { BookOpen, Link2, Loader2, Search, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { AuthRequiredState } from "@/components/engagements/auth-required-state";
import { isAuthRequiredError } from "@/lib/api/auth-required-error";
import { OntologyApiError, ontologyService } from "@/lib/api/ontology-service";
import { THESAURUS_FRAMEWORKS } from "@/lib/constants/thesauri";
import {
  type OntologyActionKind,
  describePendingAction,
} from "@/lib/ontology/action-outcome";
import {
  conceptSeedState,
  describeUnknownSeedBadge,
  describeUnknownSeedState,
} from "@/lib/ontology/seed-promotion";
import type {
  OwlClass,
  ThesaurusConcept,
  ThesaurusFramework,
} from "@/lib/types";

function isPromotableConcept(conceptUri: string): boolean {
  return (
    conceptUri.includes("/thesaurus/schema/") ||
    conceptUri.includes("/thesaurus/dc/")
  );
}

interface ThesaurusPanelProps {
  selectedClass: OwlClass | null;
  canEdit: boolean;
  canPromote: boolean;
  onMap: (conceptUri: string) => void;
  onUnmap: (conceptUri: string) => void;
  onPromote: (conceptUri: string) => void;
  onDemote: (conceptUri: string) => void;
  mapping: boolean;
  /**
   * PB-125: which concept's control is in flight. `mapping` only says that
   * SOMETHING is running, which is why a two-minute promote rendered as a
   * dead button.
   */
  pending: { kind: OntologyActionKind; conceptUri: string } | null;
}

export function ThesaurusPanel({
  selectedClass,
  canEdit,
  canPromote,
  onMap,
  onUnmap,
  onPromote,
  onDemote,
  mapping,
  pending,
}: ThesaurusPanelProps): React.ReactNode {
  const [framework, setFramework] = useState<ThesaurusFramework>("apqc");
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<ThesaurusConcept[]>([]);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [authRequired, setAuthRequired] = useState(false);

  useEffect(() => {
    if (query.trim().length < 2) {
      const clear = setTimeout(() => {
        setResults([]);
        setAuthRequired(false);
      }, 0);
      return () => clearTimeout(clear);
    }
    const timer = setTimeout(() => {
      setSearching(true);
      setError(null);
      setAuthRequired(false);
      ontologyService
        .searchThesaurus(framework, query.trim())
        .then(setResults)
        .catch((err) => {
          if (isAuthRequiredError(err)) {
            setAuthRequired(true);
            setError(null);
          } else {
            setError(
              err instanceof OntologyApiError
                ? err.message
                : "Thesaurus search failed.",
            );
          }
          setResults([]);
        })
        .finally(() => setSearching(false));
    }, 400);
    return () => clearTimeout(timer);
  }, [framework, query]);

  const isWorking = (
    kind: OntologyActionKind,
    conceptUri: string,
  ): boolean => pending?.kind === kind && pending.conceptUri === conceptUri;

  // Said once for the list. One sentence per row repeated it as many times as
  // the class had promotable concepts.
  const anyUnknownSeed = (selectedClass?.mappedConcepts ?? []).some(
    (conceptUri) =>
      isPromotableConcept(conceptUri) &&
      conceptSeedState(selectedClass, conceptUri) === "unknown",
  );

  return (
    <div className="space-y-3 rounded-lg border border-border bg-card p-4">
      <div className="flex items-center gap-2">
        <BookOpen className="size-4 text-muted-foreground" />
        <p className="text-sm font-medium">Thesaurus</p>
      </div>

      {selectedClass ? (
        <p className="text-xs text-muted-foreground">
          Map <span className="font-medium">{selectedClass.label}</span> to a
          standard concept.
        </p>
      ) : (
        <p className="text-xs text-muted-foreground">
          Select a class to map it to a standard concept.
        </p>
      )}

      {selectedClass && selectedClass.mappedConcepts.length > 0 ? (
        <div className="space-y-1">
          {selectedClass.mappedConcepts.map((conceptUri) => {
            const promotable = isPromotableConcept(conceptUri);
            // PB-127: asked per concept, not inferred from the class's seed
            // list. `unknown` is a real answer — see `seed-promotion.ts`.
            const seedState = conceptSeedState(selectedClass, conceptUri);
            const showDemote = promotable && seedState === "promoted";
            const showPromote =
              promotable && canPromote && seedState === "not-promoted";
            const showUnknownSeed = promotable && seedState === "unknown";

            return (
              <div
                key={conceptUri}
                className="flex flex-col gap-1 rounded-md bg-muted/40 px-2 py-1"
              >
                <div className="flex items-center justify-between gap-2">
                  <span
                    className="truncate font-mono text-xs"
                    title={conceptUri}
                  >
                    {conceptUri.split("/thesaurus/")[1] ?? conceptUri}
                  </span>
                  {canEdit ? (
                    <Button
                      variant="ghost"
                      size="sm"
                      className="size-6 p-0"
                      disabled={mapping}
                      onClick={() => onUnmap(conceptUri)}
                      aria-label={
                        isWorking("unmap", conceptUri)
                          ? describePendingAction("unmap")
                          : "Remove concept mapping"
                      }
                    >
                      {isWorking("unmap", conceptUri) ? (
                        <Loader2 className="size-3.5 animate-spin" />
                      ) : (
                        <X className="size-3.5" />
                      )}
                    </Button>
                  ) : null}
                </div>
                {showPromote ? (
                  <Button
                    variant="outline"
                    size="sm"
                    className="h-7 w-full text-xs"
                    disabled={mapping}
                    onClick={() => onPromote(conceptUri)}
                  >
                    {isWorking("promote", conceptUri) ? (
                      <>
                        <Loader2 className="mr-1 size-3 animate-spin" />
                        {describePendingAction("promote")}
                      </>
                    ) : (
                      "Promote to engagement seeds"
                    )}
                  </Button>
                ) : null}
                {showDemote && canPromote ? (
                  <Button
                    variant="outline"
                    size="sm"
                    className="h-7 w-full text-xs"
                    disabled={mapping}
                    onClick={() => onDemote(conceptUri)}
                  >
                    {isWorking("demote", conceptUri) ? (
                      <>
                        <Loader2 className="mr-1 size-3 animate-spin" />
                        {describePendingAction("demote")}
                      </>
                    ) : (
                      "Demote"
                    )}
                  </Button>
                ) : null}
                {showDemote && !canPromote ? (
                  <Badge variant="secondary" className="w-fit text-[10px]">
                    Engagement seed
                  </Badge>
                ) : null}
                {showUnknownSeed ? (
                  <Badge variant="outline" className="w-fit text-[10px]">
                    {describeUnknownSeedBadge()}
                  </Badge>
                ) : null}
              </div>
            );
          })}
        </div>
      ) : null}

      {anyUnknownSeed ? (
        <p className="text-[11px] text-muted-foreground">
          {describeUnknownSeedState()}
        </p>
      ) : null}

      <div className="flex gap-2">
        <Select
          value={framework}
          onValueChange={(value) => setFramework(value as ThesaurusFramework)}
        >
          <SelectTrigger className="w-[140px] shrink-0">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {THESAURUS_FRAMEWORKS.map((item) => (
              <SelectItem key={item.id} value={item.id}>
                {item.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <div className="relative flex-1">
          <Search className="absolute left-2 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search concepts…"
            className="pl-8"
          />
        </div>
      </div>

      {authRequired ? (
        <AuthRequiredState nested title="Sign in required" />
      ) : null}
      {error ? (
        <p className="text-xs text-status-warning-foreground">{error}</p>
      ) : null}
      {searching ? (
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <Loader2 className="size-3.5 animate-spin" /> Searching…
        </div>
      ) : null}

      <div className="max-h-[280px] space-y-2 overflow-y-auto">
        {results.map((concept) => (
          <div
            key={concept.uri}
            className="space-y-1 rounded-md border border-border/60 p-2"
          >
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate text-sm font-medium">{concept.label}</p>
                {concept.notation ? (
                  <Badge
                    variant="secondary"
                    className="mt-0.5 font-mono text-[10px]"
                  >
                    {concept.notation}
                  </Badge>
                ) : null}
              </div>
              {canEdit && selectedClass ? (
                <Button
                  variant="outline"
                  size="sm"
                  className="shrink-0 gap-1"
                  disabled={
                    mapping ||
                    selectedClass.mappedConcepts.includes(concept.uri)
                  }
                  onClick={() => onMap(concept.uri)}
                >
                  {isWorking("map", concept.uri) ? (
                    <>
                      <Loader2 className="size-3.5 animate-spin" />
                      {describePendingAction("map")}
                    </>
                  ) : (
                    <>
                      <Link2 className="size-3.5" />
                      Map
                    </>
                  )}
                </Button>
              ) : null}
            </div>
            {concept.definition ? (
              <p className="line-clamp-3 text-xs text-muted-foreground">
                {concept.definition}
              </p>
            ) : null}
          </div>
        ))}
        {!searching &&
        query.trim().length >= 2 &&
        results.length === 0 &&
        !error &&
        !authRequired ? (
          <p className="text-xs text-muted-foreground">No concepts found.</p>
        ) : null}
      </div>
    </div>
  );
}
