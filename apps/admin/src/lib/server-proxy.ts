import { NextResponse } from "next/server";

const DEFAULT_BACKEND_URL = "http://localhost:8000";

export async function proxyAdminGet(
  backendPath: string,
  searchParams?: URLSearchParams,
): Promise<NextResponse> {
  const adminApiKey = process.env.ADMIN_API_KEY?.trim();
  if (!adminApiKey) {
    return NextResponse.json(
      {
        error_code: "ADMIN_PROXY_UNCONFIGURED",
        message: "ADMIN_API_KEY is not configured on the admin server.",
      },
      { status: 503 },
    );
  }

  const baseUrl = (process.env.BACKEND_API_URL || DEFAULT_BACKEND_URL).replace(/\/+$/, "");
  const query = searchParams?.toString();
  const targetUrl = `${baseUrl}${backendPath}${query ? `?${query}` : ""}`;

  try {
    const upstream = await fetch(targetUrl, {
      method: "GET",
      headers: {
        "X-Admin-API-Key": adminApiKey,
        Accept: "application/json",
      },
      cache: "no-store",
    });

    const contentType = upstream.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      const data = await upstream.json();
      return NextResponse.json(data, { status: upstream.status });
    }

    const text = await upstream.text();
    return NextResponse.json(
      {
        error_code: `UPSTREAM_HTTP_${upstream.status}`,
        message: text || `Backend returned HTTP ${upstream.status}.`,
      },
      { status: upstream.status },
    );
  } catch {
    return NextResponse.json(
      {
        error_code: "BACKEND_UNREACHABLE",
        message: `Unable to reach the Travel Mate backend at ${baseUrl}.`,
      },
      { status: 503 },
    );
  }
}
