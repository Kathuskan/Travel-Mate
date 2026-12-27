"use client";

import { useCallback, useEffect, useState } from "react";

import { DestinationDrawer } from "@/components/DestinationDrawer";
import { ImportPanel } from "@/components/ImportPanel";
import { ApiClientError, fetchAdminStats, fetchReviewQueue } from "@/lib/api";
import {
  PILOT_DISTRICTS,
  type AdminDestination,
  type AdminStats,
  type FeeStatus,
  type ImportJob,
  type ReviewQueueResponse,
  type VerificationStatus,
} from "@/lib/types";

type StatusFilter = "all" | VerificationStatus;

const PAGE_SIZE = 20;

const STATUS_TABS: { value: StatusFilter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "pending", label: "Pending" },
  { value: "verified", label: "Verified" },
  { value: "rejected", label: "Rejected" },
];

function formatCategorySlug(slug: string): string {
  return slug
    .split("-")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

function formatVerifiedDate(verifiedAt: string | null): string {
  if (!verifiedAt) {
    return "Not verified";
  }
  const date = new Date(verifiedAt);
  if (Number.isNaN(date.getTime())) {
    return "Not verified";
  }
  return new Intl.DateTimeFormat("en-GB", {
    year: "numeric",
    month: "short",
    day: "2-digit",
    timeZone: "UTC",
  }).format(date);
}

function FeeBadge({
  feeStatus,
  feeAmountLkr,
}: {
  feeStatus: FeeStatus;
  feeAmountLkr: string | number | null;
}) {
  if (feeStatus === "free") {
    return (
      <span className="inline-flex items-center rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700 ring-1 ring-inset ring-emerald-600/20">
        Free
      </span>
    );
  }
  if (feeStatus === "paid") {
    const amountLabel =
      feeAmountLkr !== null && feeAmountLkr !== ""
        ? `Paid · LKR ${Number(feeAmountLkr).toLocaleString()}`
        : "Paid";
    return (
      <span className="inline-flex items-center rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700 ring-1 ring-inset ring-indigo-600/20">
        {amountLabel}
      </span>
    );
  }
  return (
    <span className="inline-flex items-center rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700 ring-1 ring-inset ring-slate-500/20">
      Unknown
    </span>
  );
}

function VerificationBadge({ status }: { status: VerificationStatus }) {
  if (status === "verified") {
    return (
      <span className="inline-flex items-center rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700 ring-1 ring-inset ring-emerald-600/20">
        Verified
      </span>
    );
  }
  if (status === "rejected") {
    return (
      <span className="inline-flex items-center rounded-full bg-rose-50 px-2.5 py-0.5 text-xs font-medium text-rose-700 ring-1 ring-inset ring-rose-600/20">
        Rejected
      </span>
    );
  }
  return (
    <span className="inline-flex items-center rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800 ring-1 ring-inset ring-amber-600/20">
      Pending
    </span>
  );
}

export function AdminDashboard() {
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [queue, setQueue] = useState<ReviewQueueResponse | null>(null);
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [districtFilter, setDistrictFilter] = useState<string>("all");
  const [offset, setOffset] = useState<number>(0);

  const [loadingStats, setLoadingStats] = useState<boolean>(true);
  const [loadingQueue, setLoadingQueue] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const [drawerOpen, setDrawerOpen] = useState<boolean>(false);
  const [selectedDestination, setSelectedDestination] = useState<AdminDestination | null>(null);

  const loadStats = useCallback(async () => {
    setLoadingStats(true);
    try {
      const data = await fetchAdminStats();
      setStats(data);
      setErrorMessage(null);
    } catch (err) {
      setStats(null);
      if (err instanceof ApiClientError) {
        setErrorMessage(`${err.errorCode}: ${err.message}`);
      } else {
        setErrorMessage("Unable to load dashboard statistics from the backend.");
      }
    } finally {
      setLoadingStats(false);
    }
  }, []);

  const loadQueue = useCallback(async () => {
    setLoadingQueue(true);
    try {
      const data = await fetchReviewQueue({
        status: statusFilter,
        district: districtFilter,
        limit: PAGE_SIZE,
        offset,
      });
      setQueue(data);
      setErrorMessage(null);
    } catch (err) {
      setQueue(null);
      if (err instanceof ApiClientError) {
        setErrorMessage(`${err.errorCode}: ${err.message}`);
      } else {
        setErrorMessage("Unable to load the verification queue from the backend.");
      }
    } finally {
      setLoadingQueue(false);
    }
  }, [statusFilter, districtFilter, offset]);

  useEffect(() => {
    void loadStats();
  }, [loadStats]);

  useEffect(() => {
    void loadQueue();
  }, [loadQueue]);

  const handleStatusChange = (nextStatus: StatusFilter) => {
    setStatusFilter(nextStatus);
    setOffset(0);
  };

  const handleDistrictChange = (nextDistrict: string) => {
    setDistrictFilter(nextDistrict);
    setOffset(0);
  };

  const handleRefresh = useCallback(() => {
    void loadStats();
    void loadQueue();
  }, [loadStats, loadQueue]);

  const handleOpenCreate = () => {
    setSelectedDestination(null);
    setDrawerOpen(true);
  };

  const handleOpenEdit = (item: AdminDestination) => {
    setSelectedDestination(item);
    setDrawerOpen(true);
  };

  const handleDrawerSaved = (_saved: AdminDestination, message: string) => {
    setDrawerOpen(false);
    setSelectedDestination(null);
    setSuccessMessage(message);
    handleRefresh();
  };

  const handleImportCompleted = useCallback(
    (job: ImportJob) => {
      setSuccessMessage(
        `Import for ${job.region} completed (${job.valid_records}/${job.total_records} valid, ${job.duplicate_flags} duplicate flags).`,
      );
      handleRefresh();
    },
    [handleRefresh],
  );

  const totalItems = queue?.total ?? 0;
  const rangeStart = totalItems === 0 ? 0 : offset + 1;
  const rangeEnd = Math.min(offset + PAGE_SIZE, totalItems);

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-col gap-4 px-6 py-5 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-xl font-semibold tracking-tight text-slate-900">
                Travel Mate Admin
              </h1>
              <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
                P0 Pilot
              </span>
            </div>
            <p className="mt-1 text-sm text-slate-500">
              Destination data verification & moderation for Sri Lanka pilot districts
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {PILOT_DISTRICTS.map((district) => (
              <span
                key={district}
                className="inline-flex items-center rounded-full bg-sky-50 px-3 py-1 text-xs font-medium text-sky-800 ring-1 ring-inset ring-sky-600/20"
              >
                {district}
              </span>
            ))}
            <button
              type="button"
              onClick={handleOpenCreate}
              className="ml-1 inline-flex items-center rounded-lg bg-sky-600 px-3 py-1.5 text-xs font-semibold text-white shadow-sm transition hover:bg-sky-700"
            >
              + New Destination
            </button>
            <button
              type="button"
              onClick={handleRefresh}
              className="inline-flex items-center rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 shadow-sm transition hover:bg-slate-50"
            >
              Refresh
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-6 px-6 py-8">
        {successMessage && (
          <div
            role="status"
            className="flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
          >
            <span>{successMessage}</span>
            <button
              type="button"
              onClick={() => setSuccessMessage(null)}
              className="ml-4 text-xs font-medium text-emerald-700 hover:underline"
            >
              Dismiss
            </button>
          </div>
        )}

        {errorMessage && (
          <div
            role="alert"
            className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
          >
            <p className="font-medium">Backend connection issue</p>
            <p className="mt-0.5 text-rose-700">{errorMessage}</p>
          </div>
        )}

        {/* KPI Summary Cards */}
        <section aria-label="Destination statistics" className="space-y-2">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              {
                label: "Total Destinations",
                value: stats?.total,
                accent: "text-slate-900",
                helper: "All imported & curated records",
              },
              {
                label: "Verified",
                value: stats?.verified,
                accent: "text-emerald-700",
                helper: "Visible in public search",
              },
              {
                label: "Pending Review",
                value: stats?.pending,
                accent: "text-amber-700",
                helper: "Awaiting human verification",
              },
              {
                label: "Needs Updating",
                value: stats?.needs_updating,
                accent: "text-sky-700",
                helper: "Verified over 30 days ago",
              },
            ].map((card) => (
              <div
                key={card.label}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                  {card.label}
                </p>
                {loadingStats ? (
                  <div className="mt-3 h-8 w-20 animate-pulse rounded-md bg-slate-200" />
                ) : (
                  <p className={`mt-2 text-3xl font-semibold tabular-nums ${card.accent}`}>
                    {typeof card.value === "number" ? card.value.toLocaleString() : "—"}
                  </p>
                )}
                <p className="mt-1.5 text-xs text-slate-500">{card.helper}</p>
              </div>
            ))}
          </div>

          {stats && stats.rejected > 0 && (
            <p className="text-right text-xs text-slate-500">
              Rejected records excluded from public discovery:{" "}
              <span className="font-medium text-rose-700">{stats.rejected}</span>
            </p>
          )}
        </section>

        {/* Pilot Import Trigger Panel */}
        <ImportPanel onImportCompleted={handleImportCompleted} />

        {/* Verification Queue Table */}
        <section
          aria-label="Verification Queue"
          className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm"
        >
          <div className="flex flex-col gap-4 border-b border-slate-200 px-6 py-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Verification Queue</h2>
              <p className="text-xs text-slate-500">
                Click any row to inspect, edit, approve, or reject a destination.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <div
                role="tablist"
                aria-label="Filter by verification status"
                className="inline-flex rounded-lg bg-slate-100 p-1"
              >
                {STATUS_TABS.map((tab) => {
                  const active = statusFilter === tab.value;
                  return (
                    <button
                      key={tab.value}
                      type="button"
                      role="tab"
                      aria-selected={active}
                      onClick={() => handleStatusChange(tab.value)}
                      className={`rounded-md px-3 py-1 text-xs font-medium transition ${
                        active
                          ? "bg-white text-slate-900 shadow-sm"
                          : "text-slate-600 hover:text-slate-900"
                      }`}
                    >
                      {tab.label}
                    </button>
                  );
                })}
              </div>

              <label className="flex items-center gap-2 text-xs text-slate-600">
                <span className="sr-only">Filter by district</span>
                <select
                  aria-label="Filter by district"
                  value={districtFilter}
                  onChange={(e) => handleDistrictChange(e.target.value)}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 shadow-sm focus:border-sky-500 focus:outline-none"
                >
                  <option value="all">All Districts</option>
                  {PILOT_DISTRICTS.map((district) => (
                    <option key={district} value={district}>
                      {district}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50 text-xs font-medium uppercase tracking-wide text-slate-500">
                <tr>
                  <th scope="col" className="px-6 py-3">
                    Name
                  </th>
                  <th scope="col" className="px-6 py-3">
                    District
                  </th>
                  <th scope="col" className="px-6 py-3">
                    Categories
                  </th>
                  <th scope="col" className="px-6 py-3">
                    Fee Status
                  </th>
                  <th scope="col" className="px-6 py-3">
                    Verification
                  </th>
                  <th scope="col" className="px-6 py-3">
                    Last Verified
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 bg-white">
                {loadingQueue ? (
                  Array.from({ length: 5 }).map((_, idx) => (
                    <tr key={idx}>
                      {Array.from({ length: 6 }).map((__, colIdx) => (
                        <td key={colIdx} className="px-6 py-4">
                          <div className="h-4 w-24 animate-pulse rounded bg-slate-200" />
                        </td>
                      ))}
                    </tr>
                  ))
                ) : !queue || queue.items.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-6 py-12 text-center text-sm text-slate-500">
                      {errorMessage
                        ? "Queue data is unavailable while the backend is unreachable."
                        : "No destinations match the selected filters."}
                    </td>
                  </tr>
                ) : (
                  queue.items.map((item) => (
                    <tr
                      key={item.id}
                      onClick={() => handleOpenEdit(item)}
                      className="cursor-pointer transition hover:bg-sky-50/50"
                    >
                      <td className="px-6 py-4">
                        <div className="font-medium text-slate-900">{item.name}</div>
                        <div className="mt-0.5 text-xs text-slate-500">
                          Quality score: {Math.round(item.data_quality_score * 100)}%
                        </div>
                      </td>
                      <td className="whitespace-nowrap px-6 py-4 text-slate-700">
                        {item.district}
                      </td>
                      <td className="px-6 py-4">
                        <div className="flex flex-wrap gap-1">
                          {item.categories.length > 0 ? (
                            item.categories.map((slug) => (
                              <span
                                key={slug}
                                className="rounded-md bg-slate-100 px-2 py-0.5 text-xs text-slate-700"
                              >
                                {formatCategorySlug(slug)}
                              </span>
                            ))
                          ) : (
                            <span className="text-xs italic text-slate-400">Uncategorized</span>
                          )}
                        </div>
                      </td>
                      <td className="whitespace-nowrap px-6 py-4">
                        <FeeBadge
                          feeStatus={item.fee_status}
                          feeAmountLkr={item.fee_amount_lkr}
                        />
                      </td>
                      <td className="whitespace-nowrap px-6 py-4">
                        <VerificationBadge status={item.verification_status} />
                      </td>
                      <td className="whitespace-nowrap px-6 py-4 text-xs text-slate-600">
                        {item.verified_at ? (
                          formatVerifiedDate(item.verified_at)
                        ) : (
                          <span className="italic text-slate-400">Not verified</span>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {queue && queue.total > 0 && (
            <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50 px-6 py-3 text-xs text-slate-600">
              <span>
                Showing {rangeStart}–{rangeEnd} of {totalItems}
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={offset === 0}
                  onClick={() => setOffset((prev) => Math.max(0, prev - PAGE_SIZE))}
                  className="rounded-md border border-slate-300 bg-white px-3 py-1 font-medium text-slate-700 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  Previous
                </button>
                <button
                  type="button"
                  disabled={offset + PAGE_SIZE >= totalItems}
                  onClick={() => setOffset((prev) => prev + PAGE_SIZE)}
                  className="rounded-md border border-slate-300 bg-white px-3 py-1 font-medium text-slate-700 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </section>
      </main>

      <DestinationDrawer
        isOpen={drawerOpen}
        destination={selectedDestination}
        onClose={() => setDrawerOpen(false)}
        onSaved={handleDrawerSaved}
      />
    </div>
  );
}
