export interface PrimaryThenDraft<T> {
  primary: T;
  /** Null when the draft finished. A string is the failure message. */
  draftSettled: Promise<string | null>;
}

function draftFailure(error: unknown): string {
  if (error instanceof Error && error.message.trim() !== "") {
    return error.message;
  }
  return "The draft failed.";
}

/** Return the primary read, then start the draft without waiting for it. */
export async function primaryBeforeDraft<T>(
  loadPrimary: () => Promise<T>,
  draftFrom: (primary: T) => Promise<void>,
): Promise<PrimaryThenDraft<T>> {
  const primary = await loadPrimary();
  const draftSettled = draftFrom(primary).then(
    () => null,
    (error: unknown) => draftFailure(error),
  );
  return { primary, draftSettled };
}
