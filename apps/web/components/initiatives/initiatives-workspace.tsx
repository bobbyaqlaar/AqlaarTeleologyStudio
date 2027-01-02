"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Loader2, Plus, Sparkles } from "lucide-react";
import { describeInitiativeDraft } from "@/lib/ai/model-source";
import { agentService } from "@/lib/api/agent-service";
import { solutionsService } from "@/lib/api/solutions-service";
import {
  runWorkspaceLoad,
  type WorkspaceLoadKind,
} from "@/lib/api/workspace-load";
import { WorkspaceLoadSwitch } from "@/components/engagements/workspace-load-switch";
import { useRole } from "@/lib/context/role-context";
import { notifyWizardProgressChanged } from "@/lib/constants/navigation";
import { streamShortLabel } from "@/lib/constants/value-streams";
import {
  blankFields,
  changedFields,
  fieldsFromInitiative,
  fieldsToSave,
  missingFrom,
  type InitiativeFields,
} from "@/lib/initiatives/initiative-form";
import { applicationName, NOTHING_KNOWN } from "@/lib/inventory/inventory";
import { useInventory } from "@/lib/inventory/use-inventory";
import { useSaveOnLeave } from "@/lib/navigation/use-save-on-leave";
import { writeFailure } from "@/lib/people/write-failure";
import { inventoryService } from "@/lib/services/inventory-service";
import { resolveEnterpriseFunctions } from "@/lib/constants/function-units";
import { resolveFunctionDisplay } from "@/lib/process/current-flow-model";
import type { StreamDisplayInfo } from "@/lib/process/current-flow-model";
import type {
  EnterpriseFunction,
  FunctionalUnit,
  Initiative,
  InitiativeHorizon,
  SolutionStatus,
} from "@/lib/types";
import { InitiativeApplications } from "@/components/initiatives/initiative-applications";
import { InitiativeCard } from "@/components/initiatives/initiative-card";
import { InitiativeForm } from "@/components/initiatives/initiative-form";
import { InitiativeLinkage } from "@/components/initiatives/initiative-linkage";
import { StreamChipBar } from "@/components/streams/stream-chip-bar";
import { StatusBanner } from "@/components/shared/status-banner";
import type { StatusBannerVariant } from "@/components/shared/status-banner";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

const HORIZON_RANK: Record<InitiativeHorizon, number> = {
  now: 0,
  next: 1,
  later: 2,
};

/** Under the form's buttons, on the card with this id, or at the top. */
type BannerPlace = "top" | "form" | { card: string };

interface BannerState {
  variant: StatusBannerVariant;
  message: string;
  place: BannerPlace;
}

/** The one open form. `initiative` is the version it was opened on. */
interface OpenForm {
  initiative: Initiative | null;
  opened: InitiativeFields;
  fields: InitiativeFields;
}

/**
 * What a status write reports when it succeeds. Keyed on `SolutionStatus`
 * rather than branched on `status === "accepted"`, so a restore cannot report
 * itself as a dismissal and a fourth status cannot inherit a third's wording
 * (`ambiguous-signals`).
 */
const STATUS_BANNER: Record<
  SolutionStatus,
  { variant: StatusBannerVariant; message: (name: string) => string }
> = {
  draft: {
    variant: "info",
    message: (name) => `Restored “${name}” to draft.`,
  },
  accepted: {
    variant: "success",
    message: (name) => `Accepted “${name}”.`,
  },
  dismissed: {
    variant: "info",
    message: (name) => `Dismissed “${name}”.`,
  },
};

interface InitiativesWorkspaceProps {
  engagementId: string;
  streamDisplays?: StreamDisplayInfo[];
  enterpriseFunctions?: EnterpriseFunction[];
  functionUnits?: FunctionalUnit[];
  loadedStreamIds?: string[];
}

function sortInitiatives(items: Initiative[]): Initiative[] {
  return [...items].sort((a, b) => {
    const horizon = HORIZON_RANK[a.horizon] - HORIZON_RANK[b.horizon];
    if (horizon !== 0) {
      return horizon;
    }
    if (a.source === "heuristic" && b.source !== "heuristic") {
      return -1;
    }
    if (b.source === "heuristic" && a.source !== "heuristic") {
      return 1;
    }
    return a.name.localeCompare(b.name);
  });
}

export function InitiativesWorkspace({
  engagementId,
  streamDisplays,
  enterpriseFunctions,
  functionUnits,
  loadedStreamIds = [],
}: InitiativesWorkspaceProps): React.ReactNode {
  const { canEdit } = useRole();
  const { inventory, reloadInventory } = useInventory(engagementId);
  const [initiatives, setInitiatives] = useState<Initiative[]>([]);
  const [selected, setSelected] = useState<Initiative | null>(null);
  const [activeStream, setActiveStream] = useState(loadedStreamIds[0] ?? "");
  const [loading, setLoading] = useState(true);
  const [loadKind, setLoadKind] = useState<WorkspaceLoadKind>("ok");
  const [drafting, setDrafting] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [banner, setBanner] = useState<BannerState | null>(null);
  const [pendingDismiss, setPendingDismiss] = useState<Initiative | null>(null);
  const [form, setForm] = useState<OpenForm | null>(null);
  const [saving, setSaving] = useState(false);
  // A save was refused, so the list may be older than what is stored.
  const [listIsOld, setListIsOld] = useState(false);

  const showBanner = (
    variant: StatusBannerVariant,
    message: string,
    place: BannerPlace = "top",
  ): void => setBanner({ variant, message, place });

  const load = useCallback(async (): Promise<void> => {
    setLoading(true);
    await runWorkspaceLoad(async () => {
      const data = await solutionsService.listInitiatives(engagementId);
      const sorted = sortInitiatives(data);
      setInitiatives(sorted);
      setSelected((current) =>
        current
          ? (sorted.find((item) => item.id === current.id) ?? sorted[0] ?? null)
          : (sorted[0] ?? null),
      );
    }, setLoadKind);
    setLoading(false);
  }, [engagementId]);

  useEffect(() => {
    void load();
  }, [load]);

  const locked = saving || drafting;
  const canDraft = canEdit && loadedStreamIds.length >= 2 && !locked;
  const unsaved = form && changedFields(form.opened, form.fields);

  const visible = useMemo(() => {
    if (!activeStream) {
      return initiatives;
    }
    return initiatives.filter((item) => item.streams.includes(activeStream));
  }, [activeStream, initiatives]);

  useEffect(() => {
    if (visible.length === 0) {
      return;
    }
    if (!selected || !visible.some((item) => item.id === selected.id)) {
      setSelected(visible[0]);
    }
  }, [visible, selected]);

  const activeLabel =
    streamDisplays?.find((item) => item.id === activeStream)?.label ??
    activeStream;

  /** Saves the open form and closes it. Throws, with the form open, if not. */
  const saveForm = async (): Promise<Initiative | null> => {
    if (!form || !unsaved) {
      setForm(null);
      return null;
    }
    const missing = missingFrom(form.fields);
    if (missing) {
      throw new Error(missing);
    }
    let saved: Initiative;
    try {
      saved = form.initiative
        ? await solutionsService.editInitiative(
            engagementId,
            form.initiative,
            unsaved,
          )
        : await solutionsService.createInitiative(
            engagementId,
            fieldsToSave(form.fields),
          );
    } catch (error: unknown) {
      setListIsOld(true);
      // Perhaps because an application it names was removed: show that.
      void reloadInventory();
      throw error;
    }
    setInitiatives((current) =>
      sortInitiatives([
        ...current.filter((item) => item.id !== saved.id),
        saved,
      ]),
    );
    setSelected(saved);
    setForm(null);
    notifyWizardProgressChanged();
    return saved;
  };

  /**
   * Runs `action` with the open form saved first and closed. If the save fails
   * the form stays, the action does not run, and the page says what is `undone`.
   */
  const saveThen = async (
    undone: string,
    action: (saved: string) => Promise<void> | void,
  ): Promise<void> => {
    setSaving(true);
    setBanner(null);
    let saved = "";
    try {
      saved = (await saveForm()) ? "Your changes were saved. " : "";
    } catch (error: unknown) {
      showBanner(
        "error",
        `Your changes could not be saved, so ${undone}` +
          (error instanceof Error ? `: ${error.message}` : "."),
      );
      setSaving(false);
      return;
    }
    // Awaited only when there is something to wait for: a form that opens must
    // not be drawn locked first, or it cannot take the focus.
    const running = action(saved);
    if (running) {
      await running;
    }
    setSaving(false);
  };

  useSaveOnLeave({
    unsaved: unsaved != null,
    busy: locked,
    saveThen: (open) => saveThen("this page stays open", open),
    save: saveForm,
  });

  // The answer can be off the screen: under the buttons, on a card that moved
  // in the list, or at the top.
  const bannerRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (banner && (banner.place !== "top" || banner.variant === "error")) {
      bannerRef.current?.scrollIntoView({ block: "nearest" });
    }
  }, [banner]);

  const openForm = (initiative: Initiative | null): Promise<void> =>
    saveThen("nothing else was opened", (saved) => {
      const opened = initiative
        ? fieldsFromInitiative(initiative)
        : blankFields(activeStream);
      setForm({ initiative, opened, fields: opened });
      if (initiative) {
        setSelected(initiative);
      }
      if (saved) {
        showBanner("success", saved.trim());
      }
    });

  const handleStream = async (streamType: string): Promise<void> => {
    if (locked) {
      return;
    }
    await saveThen("the process was not changed", (saved) => {
      setActiveStream(streamType);
      if (saved) {
        showBanner("success", saved.trim());
      }
    });
  };

  const handleSave = async (): Promise<void> => {
    // Also when nothing is typed yet, which `saveForm` just closes.
    const missing = form && missingFrom(form.fields);
    if (missing) {
      showBanner("error", missing, "form");
      return;
    }
    setSaving(true);
    setBanner(null);
    try {
      const saved = await saveForm();
      if (saved) {
        // Show the card, also when it no longer touches the picked process.
        if (activeStream && !saved.streams.includes(activeStream)) {
          setActiveStream(
            loadedStreamIds.find((id) => saved.streams.includes(id)) ??
              activeStream,
          );
        }
        showBanner("success", `Saved “${saved.name}”.`, { card: saved.id });
      }
    } catch (error: unknown) {
      showBanner(
        "error",
        error instanceof Error ? error.message : "Could not save.",
        "form",
      );
    }
    setSaving(false);
  };

  /** Puts a new one in the client's list and in the form, or says why not. */
  const addApplication = async (name: string): Promise<string | null> => {
    // Locked like a save, so the form that asked is still the open one.
    setSaving(true);
    let reason: string | null = null;
    try {
      const { id } = await inventoryService.add(engagementId, "applications", {
        ...NOTHING_KNOWN,
        name,
        platformIds: [],
      });
      await reloadInventory();
      setForm(
        (current) =>
          current && {
            ...current,
            fields: {
              ...current.fields,
              applications: [
                ...current.fields.applications,
                { applicationId: id, effect: null, note: "" },
              ],
            },
          },
      );
    } catch (error: unknown) {
      reason = writeFailure(
        error,
        "you no longer have access to this engagement",
      ).message;
      await reloadInventory();
    }
    setSaving(false);
    return reason;
  };

  const handleDiscard = (): void => {
    setForm(null);
    setBanner(null);
    if (listIsOld) {
      setListIsOld(false);
      void load();
    }
  };

  const handleDraft = async (): Promise<void> => {
    if (!canDraft) {
      return;
    }
    await saveThen("nothing was drafted", async (saved) => {
      setDrafting(true);
      try {
        const result = await agentService.draftInitiatives(engagementId);
        await load();
        notifyWizardProgressChanged();
        const outcome = describeInitiativeDraft(result);
        showBanner(outcome.variant, saved + outcome.message);
      } catch (error) {
        showBanner(
          "error",
          saved +
            (error instanceof Error
              ? `Drafting failed: ${error.message}`
              : "Drafting failed."),
        );
      }
      setDrafting(false);
    });
  };

  const handleStatus = async (
    initiative: Initiative,
    status: SolutionStatus,
  ): Promise<void> => {
    setBusyId(initiative.id);
    setBanner(null);
    try {
      const updated = await solutionsService.setInitiativeStatus(
        engagementId,
        initiative.id,
        status,
      );
      setInitiatives((current) =>
        sortInitiatives(
          current.map((item) => (item.id === updated.id ? updated : item)),
        ),
      );
      setSelected((current) =>
        current?.id === updated.id ? updated : current,
      );
      notifyWizardProgressChanged();
      showBanner(
        STATUS_BANNER[status].variant,
        STATUS_BANNER[status].message(updated.name),
      );
    } catch (error) {
      showBanner(
        "error",
        error instanceof Error ? error.message : "Status change failed.",
      );
    }
    setBusyId(null);
  };

  if (loading || loadKind !== "ok") {
    return (
      <WorkspaceLoadSwitch
        loading={loading}
        kind={loadKind}
        onRetry={() => void load()}
        loadingMessage="Loading initiatives…"
      />
    );
  }

  const message = banner ? (
    <div ref={bannerRef}>
      <StatusBanner
        variant={banner.variant}
        message={banner.message}
        onDismiss={() => setBanner(null)}
      />
    </div>
  ) : null;
  const messageAt = (place: BannerPlace): React.ReactNode =>
    JSON.stringify(banner?.place) === JSON.stringify(place) ? message : null;

  // What the initiative already names stays offered, though it is not loaded.
  const processChoices = [
    ...new Set([...loadedStreamIds, ...(form?.opened.streams ?? [])]),
  ].map((id) => ({
    id,
    label:
      streamDisplays?.find((item) => item.id === id)?.label ??
      streamShortLabel(id),
  }));
  const functionChoices = [
    ...new Set([
      ...resolveEnterpriseFunctions(enterpriseFunctions, functionUnits).map(
        (item) => item.id,
      ),
      ...(form?.opened.functionUnits ?? []),
    ]),
  ].map((id) => ({
    id,
    label:
      resolveFunctionDisplay(id, enterpriseFunctions, functionUnits)?.label ??
      id,
  }));
  // The stored name is still right when the list cannot be read.
  const nameOf = (id: string): string =>
    (inventory.kind === "ok"
      ? undefined
      : form?.initiative?.applications.find((item) => item.applicationId === id)
          ?.name) ?? applicationName(inventory, id);
  const formElement = form ? (
    <InitiativeForm
      title={form.initiative ? "Edit initiative" : "New initiative"}
      fields={form.fields}
      processes={processChoices}
      functions={functionChoices}
      applications={
        <InitiativeApplications
          key={form.initiative?.id ?? "new"}
          picked={form.fields.applications}
          inventory={inventory}
          nameOf={nameOf}
          locked={locked}
          onChange={(applications) =>
            setForm({ ...form, fields: { ...form.fields, applications } })
          }
          onAdd={addApplication}
          onRetry={() => void reloadInventory()}
        />
      }
      unsaved={unsaved != null}
      locked={locked}
      message={messageAt("form")}
      onChange={(fields) => setForm({ ...form, fields })}
      onSave={() => void handleSave()}
      onDiscard={handleDiscard}
    />
  ) : null;

  return (
    <div className="mx-auto flex max-w-[1600px] flex-col gap-4">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="space-y-2">
          <p className="text-sm text-muted-foreground">
            Moves that change your processes. Write one by hand, or draft:
            alignment scores give the first candidates and AI adds more when it
            is available.
          </p>
          {loadedStreamIds.length > 0 ? (
            <StreamChipBar
              streams={loadedStreamIds}
              active={activeStream || loadedStreamIds[0]}
              streamDisplays={streamDisplays}
              onSelect={(streamType) => void handleStream(streamType)}
            />
          ) : null}
        </div>
        {canEdit ? (
          <div className="flex shrink-0 flex-wrap gap-2">
            <Button
              size="sm"
              variant="outline"
              className="gap-1.5"
              disabled={locked || loadedStreamIds.length === 0}
              onClick={() => void openForm(null)}
            >
              <Plus className="size-4" />
              New initiative
            </Button>
            <Button
              size="sm"
              className="gap-1.5"
              disabled={!canDraft}
              onClick={() => void handleDraft()}
            >
              {drafting ? (
                <Loader2 className="size-4 animate-spin" />
              ) : (
                <Sparkles className="size-4" />
              )}
              Draft initiatives with AI
            </Button>
          </div>
        ) : null}
      </div>

      {loadedStreamIds.length < 2 ? (
        <StatusBanner
          variant="warning"
          message={
            loadedStreamIds.length === 0
              ? "No process is loaded yet. Load one in Scope to write an initiative, or two to draft with AI."
              : "Drafting with AI needs at least two loaded processes. You can write an initiative for one process by hand."
          }
        />
      ) : null}

      {messageAt("top")}

      {form && !form.initiative ? (
        <div className="w-full max-w-3xl">{formElement}</div>
      ) : null}

      {initiatives.length === 0 ? (
        <div className="mx-auto max-w-2xl space-y-3 rounded-xl border border-dashed border-border bg-card p-6 text-center">
          <p className="font-medium">No initiative candidates yet</p>
          <p className="text-sm text-muted-foreground">
            Draft reads alignment scores first, then asks AI. Shared low scores
            across two or more processes become candidates. You can also write
            one by hand with New initiative.
          </p>
        </div>
      ) : visible.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border bg-card p-6 text-sm text-muted-foreground">
          No initiatives touch {activeLabel}. Other processes still have
          candidates.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-[420px_minmax(0,1fr)]">
          <div className="space-y-3">
            {visible.map((initiative) =>
              form?.initiative?.id === initiative.id ? (
                <div key={initiative.id}>{formElement}</div>
              ) : (
                <InitiativeCard
                  key={initiative.id}
                  initiative={initiative}
                  selected={selected?.id === initiative.id}
                  canEdit={canEdit}
                  busy={locked || busyId === initiative.id}
                  message={messageAt({ card: initiative.id })}
                  streamDisplays={streamDisplays}
                  enterpriseFunctions={enterpriseFunctions}
                  functionUnits={functionUnits}
                  onSelect={setSelected}
                  onEdit={(item) => void openForm(item)}
                  onAccept={(item) => void handleStatus(item, "accepted")}
                  onDismiss={(item) => setPendingDismiss(item)}
                  onRestore={(item) => void handleStatus(item, "draft")}
                />
              ),
            )}
          </div>
          <InitiativeLinkage
            initiative={
              selected && visible.some((item) => item.id === selected.id)
                ? selected
                : (visible[0] ?? null)
            }
            streamDisplays={streamDisplays}
            streamOrder={loadedStreamIds}
          />
        </div>
      )}

      <Dialog
        open={pendingDismiss !== null}
        onOpenChange={(open) => {
          if (!open) {
            setPendingDismiss(null);
          }
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Dismiss this initiative?</DialogTitle>
            <DialogDescription>
              Dismiss{" "}
              <span className="font-medium text-foreground">
                {pendingDismiss?.name}
              </span>
              ? It leaves the active portfolio. You can restore it to draft
              afterwards and edit it then.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => setPendingDismiss(null)}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="destructive"
              disabled={busyId !== null}
              onClick={() => {
                const target = pendingDismiss;
                setPendingDismiss(null);
                if (target) {
                  void handleStatus(target, "dismissed");
                }
              }}
            >
              Dismiss initiative
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
