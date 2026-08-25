import {
  ACCESS_TOKEN_COOKIE,
  REFRESHED_ACCESS_HEADER,
  headersFromCookieToken,
} from "@/lib/auth/auth-headers";

export async function serverAuthHeaders(): Promise<Record<string, string>> {
  const { cookies, headers } = await import("next/headers");
  const token =
    (await cookies()).get(ACCESS_TOKEN_COOKIE)?.value ||
    (await headers()).get(REFRESHED_ACCESS_HEADER) ||
    undefined;
  return headersFromCookieToken(token);
}
