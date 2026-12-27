import { NextRequest, NextResponse } from "next/server";

import { proxyAdminGet } from "@/lib/server-proxy";

export const dynamic = "force-dynamic";

const ALLOWED_PARAMS = ["status", "district", "limit", "offset"] as const;

export async function GET(request: NextRequest): Promise<NextResponse> {
  const incoming = request.nextUrl.searchParams;
  const forwarded = new URLSearchParams();

  for (const key of ALLOWED_PARAMS) {
    const value = incoming.get(key);
    if (value !== null && value.trim() !== "") {
      forwarded.set(key, value.trim());
    }
  }

  return proxyAdminGet("/api/v1/admin/review-queue", forwarded);
}
