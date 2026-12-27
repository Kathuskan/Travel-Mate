import { NextRequest, NextResponse } from "next/server";

import { proxyAdminGet } from "@/lib/server-proxy";

export const dynamic = "force-dynamic";

export async function GET(
  _request: NextRequest,
  context: { params: Promise<{ jobId: string }> },
): Promise<NextResponse> {
  const { jobId } = await context.params;
  return proxyAdminGet(`/api/v1/admin/imports/${encodeURIComponent(jobId)}`);
}
