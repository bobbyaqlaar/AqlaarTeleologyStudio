/** The URL already stored for a connector. A missing value stays empty. */
export function connectorInstanceUrl(stored: string | null | undefined): string {
  return stored?.trim() ?? "";
}
