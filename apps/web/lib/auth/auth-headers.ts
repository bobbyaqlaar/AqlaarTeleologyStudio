export const ACCESS_TOKEN_COOKIE = "ots_access_token";

export function headersFromCookieToken(
  token: string | undefined,
): Record<string, string> {
  if (!token) {
    return {};
  }
  return { Authorization: `Bearer ${token}` };
}

