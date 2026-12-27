import { NextRequest, NextResponse } from "next/server";

import { proxyAdminRequest } from "@/lib/server-proxy";

export const dynamic = "force-dynamic";

export async function PATCH(
  request: NextRequest,
  context: { params: Promise<{ id: string }> },
): Promise<NextResponse> {
  const { id } = await context.params;
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json(
      { error_code: "INVALID_JSON", message: "Request body must be valid JSON." },
      { status: 400 },
    );
  }
  return proxyAdminRequest("PATCH", `/api/v1/admin/destinations/${encodeURIComponent(id)}`, {
    body,
  });
}
