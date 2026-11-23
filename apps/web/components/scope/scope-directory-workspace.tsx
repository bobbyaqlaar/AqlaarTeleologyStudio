"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Loader2, Save } from "lucide-react";
import { AuthRequiredState } from "@/components/engagements/auth-required-state";
import { LoadFailedState } from "@/components/engagements/load-failed-state";
import { EnterpriseFunctionsDirectory } from "@/components/scope/enterprise-functions-directory";
import { VerticalProcessMatrix } from "@/components/scope/vertical-process-matrix";
import {
  StatusBanner,
  type StatusBannerVariant,
} from "@/components/shared/status-banner";
import { WizardFooter } from "@/components/shell/wizard-footer";
import { Button } from "@/components/ui/button";
import { engagementConfigService } from "@/lib/api/engagement-config-service";
import { ontologyService } from "@/lib/api/ontology-service";
import { profilesService } from "@/lib/api/profiles-service";
import {
  runWorkspaceLoad,
  type WorkspaceLoadKind,
} from "@/lib/api/workspace-load";
import { resolveEnterpriseFunctions } from "@/lib/constants/function-units";
import { industryLabel } from "@/lib/constants/industries";
import { notifyWizardProgressChanged } from "@/lib/constants/navigation";
import { VALUE_STREAM_ORDER } from "@/lib/constants/value-streams";
import { useRole } from "@/lib/context/role-context";
import {
  activeProcessCount,
  buildCustomFunctionId,
  buildInitialScopeRows,
  buildStep1ConfigPayload,
  createBlankCustomProcess,
  nextPaletteToken,
  selectMatrixCell,
  switchCustomerVertical,
  toggleMatrixRowEnabled,
  type CustomProcessRow,
  type MatrixProcessRow,
} from "@/lib/scope/step1-model";
import type {
  Engagement,
  EnterpriseFunction,
  Industry,
  IndustryProfile,
  ValueStreamType,
} from "@/lib/types";

interface ScopeDirectoryWorkspaceProps {
  engagement: Engagement;
}

interface BannerState {
  variant: StatusBannerVariant;
  title?: string;
  message: string;
}

export function ScopeDirectoryWorkspace({
  engagement,
}: ScopeDirectoryWorkspaceProps): React.ReactNode {
  const router = useRouter();
  const { canEditAll } = useRole();

  const initialRows = useMemo(
    () => buildInitialScopeRows(engagement),
    [engagement],
  );
  const initialFunctions = useMemo(
    () =>
      resolveEnterpriseFunctions(
        engagement.enterpriseFunctions,
        engagement.functionUnits,
      ),
    [engagement],
  );

  const [customerVertical, setCustomerVertical] = useState<Industry>(
    engagement.industry,
  );
  const [matrixRows, setMatrixRows] = useState<MatrixProcessRow[]>(
    initialRows.matrixRows,
  );
  const [customRows, setCustomRows] = useState<CustomProcessRow[]>(
    initialRows.customRows,
  );
  const [functions, setFunctions] =
    useState<EnterpriseFunction[]>(initialFunctions);

  const [profiles, setProfiles] = useState<Record<Industry, IndustryProfile>>(
    {},
  );
  const [baselinesByVertical, setBaselinesByVertical] = useState<
    Record<Industry, ValueStreamType[]>
  >({});
  const [catalogLoading, setCatalogLoading] = useState(true);
  const [catalogKind, setCatalogKind] = useState<WorkspaceLoadKind>("ok");
  const [catalogTick, setCatalogTick] = useState(0);

  const [saving, setSaving] = useState(false);
  const [banner, setBanner] = useState<BannerState | null>(null);
  const [savedSnapshot, setSavedSnapshot] = useState<string>(() =>
    JSON.stringify(
      buildStep1ConfigPayload(
        engagement.industry,
        initialRows.matrixRows,
        initialRows.customRows,
        initialFunctions,
      ),
    ),
  );

  useEffect(() => {
    let cancelled = false;
    void runWorkspaceLoad(
      async () => {
        const [profileMap, catalog] = await Promise.all([
          profilesService.list(),
          ontologyService.listBaselines(),
        ]);
        if (!cancelled) {
          setProfiles(profileMap);
          setBaselinesByVertical(catalog.industries);
        }
      },
      (nextKind) => {
        if (!cancelled) {
          setCatalogKind(nextKind);
        }
      },
    ).finally(() => {
      if (!cancelled) {
        setCatalogLoading(false);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [catalogTick]);

  const availableVerticals = useMemo<Industry[]>(() => {
    const keys = new Set<Industry>([
      customerVertical,
      ...Object.keys(profiles),
      ...Object.keys(baselinesByVertical),
    ]);
    return Array.from(keys);
  }, [customerVertical, profiles, baselinesByVertical]);

  const availableByVertical = useMemo<
    Record<Industry, ValueStreamType[]>
  >(() => {
    const map: Record<Industry, ValueStreamType[]> = {};
    for (const vertical of availableVerticals) {
      const fromBaselines = baselinesByVertical[vertical];
      if (fromBaselines && fromBaselines.length > 0) {
        map[vertical] = fromBaselines;
      } else {
        const fromProfile = profiles[vertical]?.valueStreams
          .map((item) => item.type)
          .filter((type): type is ValueStreamType =>
            VALUE_STREAM_ORDER.includes(type as ValueStreamType),
          );
        map[vertical] =
          fromProfile && fromProfile.length > 0
            ? fromProfile
            : VALUE_STREAM_ORDER;
      }
    }
    return map;
  }, [availableVerticals, baselinesByVertical, profiles]);

  const verticalLabel = useCallback(
    (vertical: Industry): string =>
      profiles[vertical]?.label ?? industryLabel(vertical),
    [profiles],
  );

  const currentPayload = useMemo(
    () =>
      buildStep1ConfigPayload(
        customerVertical,
        matrixRows,
        customRows,
        functions,
      ),
    [customerVertical, matrixRows, customRows, functions],
  );

  const currentSnapshot = useMemo(
    () => JSON.stringify(currentPayload),
    [currentPayload],
  );
  const dirty = currentSnapshot !== savedSnapshot;

  const validationError = useMemo<string | null>(() => {
    if (activeProcessCount(matrixRows, customRows) < 1) {
      return "Select at least one process template or create a custom process.";
    }
    if (customRows.some((row) => row.label.trim().length === 0)) {
      return "Every custom process needs a name.";
    }
    if (functions.length < 1) {
      return "Keep at least one enterprise function in the directory.";
    }
    if (functions.some((fn) => fn.label.trim().length === 0)) {
      return "Every enterprise function needs a label.";
    }
    return null;
  }, [matrixRows, customRows, functions]);

  const firstActiveStreamType = useMemo<string | null>(() => {
    const firstMatrix = matrixRows.find((row) => row.enabled);
    if (firstMatrix) {
      return firstMatrix.familyType;
    }
    return customRows[0]?.type ?? null;
  }, [matrixRows, customRows]);

  const persistScope = useCallback(
    async (
      payloadToSave = currentPayload,
      successMessage = "Scope and enterprise directory saved.",
    ): Promise<Engagement | null> => {
      if (!canEditAll) {
        return engagement;
      }
      setSaving(true);
      setBanner(null);
      try {
        const updated = await engagementConfigService.update(
          engagement.id,
          payloadToSave,
        );
        if (!updated) {
          setBanner({
            variant: "error",
            title: "Save failed",
            message: "Engagement could not be found.",
          });
          return null;
        }
        const refreshedRows = buildInitialScopeRows(updated);
        const refreshedFns = resolveEnterpriseFunctions(
          updated.enterpriseFunctions,
          updated.functionUnits,
        );
        setCustomerVertical(updated.industry);
        setMatrixRows(refreshedRows.matrixRows);
        setCustomRows(refreshedRows.customRows);
        setFunctions(refreshedFns);
        setSavedSnapshot(
          JSON.stringify(
            buildStep1ConfigPayload(
              updated.industry,
              refreshedRows.matrixRows,
              refreshedRows.customRows,
              refreshedFns,
            ),
          ),
        );
        notifyWizardProgressChanged();
        setBanner({ variant: "success", message: successMessage });
        router.refresh();
        return updated;
      } catch (error: unknown) {
        setBanner({
          variant: "error",
          title: "Could not save Step 1 scope",
          message:
            error instanceof Error
              ? error.message
              : "Unexpected error while saving scope.",
        });
        return null;
      } finally {
        setSaving(false);
      }
    },
    [canEditAll, currentPayload, engagement, router],
  );

  const handleSwitchVertical = useCallback(
    (nextVertical: Industry, mode: "replace-all" | "keep-copied"): void => {
      const nextRows = switchCustomerVertical(matrixRows, nextVertical, mode);
      setCustomerVertical(nextVertical);
      setMatrixRows(nextRows);
      // Auto-load native templates for the newly selected vertical immediately.
      const nextPayload = buildStep1ConfigPayload(
        nextVertical,
        nextRows,
        customRows,
        functions,
      );
      void persistScope(
        nextPayload,
        `Loaded native templates for ${verticalLabel(nextVertical)}.`,
      );
    },
    [customRows, functions, matrixRows, persistScope, verticalLabel],
  );

  const handleContinue = async (): Promise<void> => {
    if (validationError) {
      setBanner({ variant: "error", message: validationError });
      return;
    }
    let nextStream = firstActiveStreamType;
    if (canEditAll && dirty) {
      const updated = await persistScope();
      if (!updated) {
        return;
      }
      const firstEnabled = updated.valueStreams.find(
        (stream) => (stream.enabled ?? true) && stream.baselineLoaded,
      );
      nextStream = firstEnabled?.type ?? nextStream;
    }
    if (nextStream) {
      router.push(`/engagements/${engagement.id}/streams/${nextStream}/process`);
    }
  };

  return (
    <div className="flex min-h-[calc(100vh-11rem)] flex-col justify-between gap-6">
      <div className="mx-auto w-full max-w-7xl space-y-6">
        {banner ? (
          <StatusBanner
            variant={banner.variant}
            title={banner.title}
            message={banner.message}
            onDismiss={() => setBanner(null)}
          />
        ) : null}

        {!canEditAll ? (
          <StatusBanner
            variant="info"
            message="Read-only view for stakeholders. Consultants configure process scope and enterprise functions."
          />
        ) : null}

        {catalogKind === "auth" ? (
          <AuthRequiredState nested title="Sign in required" />
        ) : catalogKind === "error" ? (
          <LoadFailedState
            nested
            title="Couldn't load vertical template catalog"
            onRetry={() => {
              setCatalogKind("ok");
              setCatalogLoading(true);
              setCatalogTick((value) => value + 1);
            }}
          />
        ) : catalogLoading ? (
          <div className="flex items-center gap-2 rounded-lg border border-border bg-card px-4 py-6 text-sm text-muted-foreground">
            <Loader2 className="size-4 animate-spin" aria-hidden />
            Loading vertical template catalog…
          </div>
        ) : (
          <VerticalProcessMatrix
            customerVertical={customerVertical}
            availableVerticals={availableVerticals}
            availableByVertical={availableByVertical}
            verticalLabel={verticalLabel}
            matrixRows={matrixRows}
            customRows={customRows}
            canEdit={canEditAll}
            busy={saving}
            onSwitchVertical={handleSwitchVertical}
            onSelectCell={(familyType, vertical) =>
              setMatrixRows((current) =>
                selectMatrixCell(current, familyType, vertical, customerVertical),
              )
            }
            onToggleRow={(familyType) =>
              setMatrixRows((current) =>
                toggleMatrixRowEnabled(current, customRows, familyType),
              )
            }
            onAddCustomProcess={(name) =>
              setCustomRows((current) => [
                ...current,
                createBlankCustomProcess(name, [
                  ...matrixRows.map((row) => row.familyType),
                  ...current.map((row) => row.type),
                ]),
              ])
            }
            onRenameCustomProcess={(type, label) =>
              setCustomRows((current) =>
                current.map((row) =>
                  row.type === type ? { ...row, label } : row,
                ),
              )
            }
            onRemoveCustomProcess={(type) =>
              setCustomRows((current) =>
                current.filter((row) => row.type !== type),
              )
            }
          />
        )}

        <EnterpriseFunctionsDirectory
          functions={functions}
          canEdit={canEditAll}
          busy={saving}
          onRename={(id, nextLabel) =>
            setFunctions((current) =>
              current.map((fn) =>
                fn.id === id ? { ...fn, label: nextLabel } : fn,
              ),
            )
          }
          onAddCustom={(label) =>
            setFunctions((current) => [
              ...current,
              {
                id: buildCustomFunctionId(
                  label,
                  current.map((fn) => fn.id),
                ),
                label: label.trim(),
                standardId: null,
                isCustom: true,
                token: nextPaletteToken(current),
                usageCount: 0,
              },
            ])
          }
          onDelete={(id) =>
            setFunctions((current) => current.filter((fn) => fn.id !== id))
          }
        />

        {canEditAll && dirty ? (
          <div className="flex items-center justify-end gap-3">
            <span className="text-xs text-muted-foreground">
              Unsaved changes will also save automatically on Continue.
            </span>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="gap-2"
              disabled={saving || Boolean(validationError)}
              onClick={() => void persistScope()}
            >
              {saving ? (
                <Loader2 className="size-4 animate-spin" aria-hidden />
              ) : (
                <Save className="size-4" aria-hidden />
              )}
              Save Step 1
            </Button>
          </div>
        ) : null}
      </div>

      <WizardFooter
        engagementId={engagement.id}
        currentStep="scope"
        loadedStream={(firstActiveStreamType as ValueStreamType | null) ?? null}
        backHref={null}
        continueLabel={
          dirty && canEditAll
            ? "Save & Continue to Current Flow"
            : "Continue to Current Flow"
        }
        onContinue={handleContinue}
        continueDisabled={Boolean(validationError) || !firstActiveStreamType}
        continueBusy={saving}
        continueHint={validationError}
      />
    </div>
  );
}
