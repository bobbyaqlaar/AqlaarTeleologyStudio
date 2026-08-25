import { NextResponse } from "next/server";
import { clearTokenCookies } from "@/lib/auth/token-cookies";

export async function POST(): Promise<NextResponse> {
  const next = new NextResponse(null, { status: 204 });
  clearTokenCookies(next);
  return next;
}

