export const ACCESS_TOKEN_COOKIE = "ots_access_token";

export function headersFromCookieToken(
  token: string | undefined,
): Record<string, string> {
  if (!token) {
    return {};
  }
  return { Authorization: `Bearer ${token}` };
}

export const REFRESH_TOKEN_COOKIE = "ots_refresh_token";
export const REFRESHED_ACCESS_HEADER = "x-ots-refreshed-access";

export type OidcTokenJson = {
  access_token?: string;
  expires_in?: number;
  refresh_token?: string;
  refresh_expires_in?: number;
  id_token?: string;
};

