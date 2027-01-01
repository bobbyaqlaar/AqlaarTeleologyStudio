"use client";

import { useState } from "react";
import { StatusBanner } from "@/components/shared/status-banner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectLabel,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  applicationName,
  NAME_LENGTH,
  type InventoryView,
} from "@/lib/inventory/inventory";
import type { ApplicationTagChange } from "@/lib/types";

const NONE = ":none"; // no id starts with a colon
const ANOTHER = ":another";

/** Sends one change to a step. Resolves to why it failed, or null. */
export type TagApplications = (
  change: ApplicationTagChange,
) => Promise<string | null>;

/** One change at a time, with the answer beside the control that asked. */
export function useTagging(onTag: TagApplications): {
  saving: boolean;
  failure: string | null;
  tag: (change: ApplicationTagChange) => Promise<boolean>;
} {
  const [saving, setSaving] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const tag = async (change: ApplicationTagChange): Promise<boolean> => {
    setSaving(true);
    setFailure(null);
    const reason = await onTag(change);
    setFailure(reason);
    setSaving(false);
    return reason === null;
  };
  return { saving, failure, tag };
}

interface ApplicationPickerProps {
  inventory: InventoryView;
  /** What the closed control shows: an application that is named, or nothing. */
  value: string | null;
  placeholder: string;
  /** Named already, so not offered. */
  exclude: string[];
  /** The text of the choice that means "none of these". Left out, there is none. */
  noneLabel?: string;
  disabled: boolean;
  onPick: (id: string | null) => void;
  /** Resolves to true once the application is added. */
  onAdd: (name: string) => Promise<boolean>;
  onRetry: () => void;
}

/** The client's applications, then a name typed by hand, then suggestions. */
export function ApplicationPicker({
  inventory,
  value,
  placeholder,
  exclude,
  noneLabel,
  disabled,
  onPick,
  onAdd,
  onRetry,
}: ApplicationPickerProps): React.ReactNode {
  const [name, setName] = useState<string | null>(null);

  if (inventory.kind === "loading") {
    return (
      <p className="text-sm text-muted-foreground" role="status">
        Loading applications…
      </p>
    );
  }
  if (inventory.kind !== "ok") {
    return (
      <div className="space-y-2">
        <StatusBanner
          variant="error"
          message="The list of applications is unavailable, so none can be chosen now."
        />
        <Button size="sm" variant="outline" onClick={onRetry}>
          Try again
        </Button>
      </div>
    );
  }

  if (name !== null) {
    const close = (): void => setName(null);
    const add = async (): Promise<void> => {
      if (name.trim() && (await onAdd(name.trim()))) {
        close();
      }
    };
    return (
      // Not a form: the picker can stand in one.
      <div className="flex flex-wrap items-center gap-2">
        <Input
          autoFocus
          // A form around the picker is not sent without the name typed here.
          ref={(input) => input?.setCustomValidity("Choose Add or Cancel first.")}
          className="min-w-40 flex-1"
          aria-label="Name of the application"
          placeholder="Name of the application"
          value={name}
          maxLength={NAME_LENGTH}
          disabled={disabled}
          onChange={(event) => setName(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Escape") {
              event.stopPropagation();
              close();
            } else if (event.key === "Enter") {
              event.preventDefault();
              void add();
            }
          }}
        />
        <Button
          size="sm"
          type="button"
          disabled={disabled || !name.trim()}
          onClick={() => void add()}
        >
          Add
        </Button>
        <Button
          size="sm"
          type="button"
          variant="outline"
          disabled={disabled}
          onClick={close}
        >
          Cancel
        </Button>
      </div>
    );
  }

  const offered = (id: string): boolean => id === value || !exclude.includes(id);
  const own = inventory.applications.filter((item) => offered(item.id));
  const suggested = inventory.suggestions.filter((item) => offered(item.id));

  return (
    <Select
      value={value ?? (noneLabel === undefined ? "" : NONE)}
      disabled={disabled}
      onValueChange={(next) => {
        if (next === ANOTHER) {
          setName("");
        } else if (next) {
          onPick(next === NONE ? null : next);
        }
      }}
    >
      <SelectTrigger className="w-full min-w-0" aria-label={placeholder}>
        <SelectValue>
          {value === null ? placeholder : applicationName(inventory, value)}
        </SelectValue>
      </SelectTrigger>
      <SelectContent>
        {noneLabel === undefined ? null : (
          <SelectItem value={NONE}>{noneLabel}</SelectItem>
        )}
        {own.length > 0 ? (
          <SelectGroup>
            <SelectLabel>This client&apos;s applications</SelectLabel>
            {own.map((item) => (
              <SelectItem key={item.id} value={item.id}>
                {item.name}
              </SelectItem>
            ))}
          </SelectGroup>
        ) : null}
        <SelectGroup>
          <SelectItem value={ANOTHER}>Another application…</SelectItem>
        </SelectGroup>
        {suggested.length > 0 ? (
          <SelectGroup>
            <SelectLabel>Suggestions</SelectLabel>
            {suggested.map((item) => (
              <SelectItem key={item.id} value={item.id}>
                {item.name}
                <span className="ml-1 text-xs text-muted-foreground">
                  · {item.category}
                </span>
              </SelectItem>
            ))}
          </SelectGroup>
        ) : null}
      </SelectContent>
    </Select>
  );
}
