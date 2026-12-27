export type VerificationStatus = "pending" | "verified" | "rejected";
export type FeeStatus = "free" | "paid" | "unknown";
export type ImportJobStatus = "queued" | "running" | "completed" | "failed";

export const PILOT_DISTRICTS = ["Kandy", "Nuwara Eliya", "Galle"] as const;
export type PilotDistrict = (typeof PILOT_DISTRICTS)[number];

export const P0_CATEGORY_OPTIONS = [
  { slug: "nature-waterfalls", label: "Nature & Waterfalls" },
  { slug: "beaches", label: "Beaches" },
  { slug: "historical-cultural", label: "Historical & Cultural" },
  { slug: "religious-sites", label: "Religious Sites" },
  { slug: "parks-recreation", label: "Parks & Recreation" },
  { slug: "adventure", label: "Adventure" },
  { slug: "restaurants-cafes", label: "Restaurants & Cafes" },
  { slug: "museums-galleries", label: "Museums & Galleries" },
] as const;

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

export interface AdminDestinationCreatePayload {
  name: string;
  district: string;
  description: string | null;
  latitude: number;
  longitude: number;
  categories: string[];
  fee_status: FeeStatus;
  fee_amount_lkr: number | null;
  opening_hours: Record<string, unknown> | null;
  seasonal_info: string | null;
  contact_info: string | null;
  verification_status?: VerificationStatus;
}

export interface AdminDestinationUpdatePayload {
  name?: string;
  district?: string;
  description?: string | null;
  latitude?: number;
  longitude?: number;
  categories?: string[];
  fee_status?: FeeStatus;
  fee_amount_lkr?: number | null;
  opening_hours?: Record<string, unknown> | null;
  seasonal_info?: string | null;
  contact_info?: string | null;
  verification_status?: VerificationStatus;
}

export interface ReviewQueueResponse {
  total: number;
  limit: number;
  offset: number;
  items: AdminDestination[];
}

export interface ImportJob {
  id: string;
  region: string;
  status: ImportJobStatus;
  total_records: number;
  valid_records: number;
  duplicate_flags: number;
  error_summary: Record<string, unknown> | null;
  created_at: string;
  completed_at: string | null;
}

export interface AuditLogItem {
  id: string;
  actor: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  before_state: Record<string, unknown> | null;
  after_state: Record<string, unknown> | null;
  created_at: string;
}

export interface AuditLogListResponse {
  total: number;
  limit: number;
  offset: number;
  items: AuditLogItem[];
}

export interface ApiErrorPayload {
  error_code: string;
  message: string;
  request_id?: string;
}
