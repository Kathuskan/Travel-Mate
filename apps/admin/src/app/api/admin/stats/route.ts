import { NextResponse } from "next/server";

import { proxyAdminGet } from "@/lib/server-proxy";

export const dynamic = "force-dynamic";

export async function GET(): Promise<NextResponse> {
  return proxyAdminGet("/api/v1/admin/stats");
}
