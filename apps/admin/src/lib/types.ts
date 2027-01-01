export type VerificationStatus = "pending" | "verified" | "rejected";
export type FeeStatus = "free" | "paid" | "unknown";

export const PILOT_DISTRICTS = ["Kandy", "Nuwara Eliya", "Galle"] as const;
export type PilotDistrict = (typeof PILOT_DISTRICTS)[number];

export interface AdminStats {
  total: number;
  verified: number;
  pending: number;
  rejected: number;
  needs_updating: number;
}

export interface AdminDestination {
  id: string;
  name: string;
  district: string;
  description: string | null;
  latitude: number | null;
  longitude: number | null;
  categories: string[];
  fee_status: FeeStatus;
  fee_amount_lkr: string | number | null;
  opening_hours: Record<string, unknown> | null;
  facilities: string[] | null;
  accessibility: Record<string, unknown> | null;
  seasonal_info: string | null;
  contact_info: string | null;
  verification_status: VerificationStatus;
  data_quality_score: number;
  imported_at: string;
  verified_at: string | null;
}

export interface ReviewQueueResponse {
  total: number;
  limit: number;
  offset: number;
  items: AdminDestination[];
}

export interface ApiErrorPayload {
  error_code: string;
  message: string;
  request_id?: string;
}
