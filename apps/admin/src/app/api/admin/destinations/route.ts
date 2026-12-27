import { NextRequest, NextResponse } from "next/server";

import { proxyAdminRequest } from "@/lib/server-proxy";

export const dynamic = "force-dynamic";

export async function POST(request: NextRequest): Promise<NextResponse> {
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json(
      { error_code: "INVALID_JSON", message: "Request body must be valid JSON." },
      { status: 400 },
    );
  }
  return proxyAdminRequest("POST", "/api/v1/admin/destinations", { body });
}
