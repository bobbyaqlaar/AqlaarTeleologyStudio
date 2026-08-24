import {
  ACCESS_TOKEN_COOKIE,
  headersFromCookieToken,
} from "@/lib/auth/auth-headers";

export async function serverAuthHeaders(): Promise<Record<string, string>> {
  const { cookies } = await import("next/headers");
  const token = (await cookies()).get(ACCESS_TOKEN_COOKIE)?.value;
  return headersFromCookieToken(token);
}
