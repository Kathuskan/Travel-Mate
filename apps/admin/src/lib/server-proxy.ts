import { NextResponse } from "next/server";

const DEFAULT_BACKEND_URL = "http://localhost:8000";

export interface ProxyRequestOptions {
  searchParams?: URLSearchParams;
  body?: unknown;
}

export async function proxyAdminRequest(
  method: "GET" | "POST" | "PATCH",
  backendPath: string,
  options: ProxyRequestOptions = {},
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
  const query = options.searchParams?.toString();
  const targetUrl = `${baseUrl}${backendPath}${query ? `?${query}` : ""}`;

  const headers: Record<string, string> = {
    "X-Admin-API-Key": adminApiKey,
    Accept: "application/json",
  };
  const init: RequestInit = {
    method,
    headers,
    cache: "no-store",
  };

  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(options.body);
  }

  try {
    const upstream = await fetch(targetUrl, init);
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

export async function proxyAdminGet(
  backendPath: string,
  searchParams?: URLSearchParams,
): Promise<NextResponse> {
  return proxyAdminRequest("GET", backendPath, { searchParams });
}
