import type {
  AdminStats,
  ApiErrorPayload,
  ReviewQueueResponse,
  VerificationStatus,
} from "@/lib/types";

export class ApiClientError extends Error {
  readonly status: number;
  readonly errorCode: string;

  constructor(status: number, errorCode: string, message: string) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.errorCode = errorCode;
  }
}

async function parseJsonOrThrow<T>(response: Response): Promise<T> {
  let payload: unknown = null;
  try {
    payload = await response.json();
  } catch {
    if (!response.ok) {
      throw new ApiClientError(
        response.status,
        `HTTP_${response.status}`,
        `Request failed with status ${response.status}.`,
      );
    }
  }

  if (!response.ok) {
    const err = payload as Partial<ApiErrorPayload> | null;
    throw new ApiClientError(
      response.status,
      err?.error_code || `HTTP_${response.status}`,
      err?.message || `Request failed with status ${response.status}.`,
    );
  }

  return payload as T;
}

export async function fetchAdminStats(): Promise<AdminStats> {
  const response = await fetch("/api/admin/stats", { cache: "no-store" });
  return parseJsonOrThrow<AdminStats>(response);
}

export interface ReviewQueueQuery {
  status?: VerificationStatus | "all";
  district?: string;
  limit?: number;
  offset?: number;
}

export async function fetchReviewQueue(
  query: ReviewQueueQuery = {},
): Promise<ReviewQueueResponse> {
  const params = new URLSearchParams();
  if (query.status && query.status !== "all") {
    params.set("status", query.status);
  }
  if (query.district && query.district !== "all") {
    params.set("district", query.district);
  }
  if (typeof query.limit === "number") {
    params.set("limit", String(query.limit));
  }
  if (typeof query.offset === "number") {
    params.set("offset", String(query.offset));
  }

  const qs = params.toString();
  const response = await fetch(`/api/admin/review-queue${qs ? `?${qs}` : ""}`, {
    cache: "no-store",
  });
  return parseJsonOrThrow<ReviewQueueResponse>(response);
}
