"use client";

import { useState } from "react";
import { AuthRequiredState } from "@/components/engagements/auth-required-state";
import { LoadFailedState } from "@/components/engagements/load-failed-state";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { isAuthRequiredError } from "@/lib/api/auth-required-error";
import { ontologyService } from "@/lib/api/ontology-service";
import { THESAURUS_FRAMEWORKS } from "@/lib/constants/thesauri";
import type { ThesaurusConcept, ThesaurusFramework } from "@/lib/types";

interface ConceptPickerProps {
  onPick: (concept: { uri: string; label: string }) => void;
  placeholder?: string;
  value?: string;
}

/** Search an ontology thesaurus and pick a concept (its URI = a parameter/global type). */
export function ConceptPicker({
  onPick,
  placeholder,
  value,
}: ConceptPickerProps): React.ReactNode {
  const [framework, setFramework] = useState<ThesaurusFramework>("apqc");
  const [query, setQuery] = useState(value ?? "");
  const [results, setResults] = useState<ThesaurusConcept[]>([]);
  const [open, setOpen] = useState(false);
  const [authRequired, setAuthRequired] = useState(false);
  const [loadError, setLoadError] = useState(false);

  const search = async (text: string): Promise<void> => {
    setQuery(text);
    if (text.trim().length < 2) {
      setResults([]);
      setOpen(false);
      setAuthRequired(false);
      setLoadError(false);
      return;
    }
    try {
      const found = await ontologyService.searchThesaurus(framework, text, 8);
      setAuthRequired(false);
      setLoadError(false);
      setResults(found);
      setOpen(found.length > 0);
    } catch (error: unknown) {
      setResults([]);
      setOpen(false);
      setAuthRequired(isAuthRequiredError(error));
      setLoadError(!isAuthRequiredError(error));
    }
  };

  return (
    <div className="space-y-1">
    <div className="relative flex gap-2">
      <Select
        value={framework}
        onValueChange={(v) => setFramework(v as ThesaurusFramework)}
      >
        <SelectTrigger className="w-24 shrink-0">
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
        <Input
          value={query}
          onChange={(event) => void search(event.target.value)}
          onFocus={() => results.length > 0 && setOpen(true)}
          placeholder={placeholder ?? "Search ontology concept…"}
        />
        {open && results.length > 0 ? (
          <div className="absolute z-20 mt-1 max-h-60 w-full overflow-auto rounded-md border border-border bg-popover shadow-md">
            {results.map((concept) => (
              <button
                key={concept.uri}
                type="button"
                className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-sm hover:bg-accent"
                onClick={() => {
                  onPick({ uri: concept.uri, label: concept.label });
                  setQuery(concept.label);
                  setOpen(false);
                }}
              >
                <span className="truncate">{concept.label}</span>
                {concept.notation ? (
                  <span className="shrink-0 font-mono text-xs text-muted-foreground">
                    {concept.notation}
                  </span>
                ) : null}
              </button>
            ))}
          </div>
        ) : null}
      </div>
    </div>
      {authRequired ? (
        <AuthRequiredState nested title="Sign in required" />
      ) : null}
      {loadError ? (
        <LoadFailedState
          nested
          title="Couldn't load concepts"
          onRetry={() => {
            void search(query);
          }}
        />
      ) : null}
    </div>
  );
}
