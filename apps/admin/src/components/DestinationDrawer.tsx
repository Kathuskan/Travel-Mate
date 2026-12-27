"use client";

import { useEffect, useState } from "react";

import {
  ApiClientError,
  createAdminDestination,
  fetchAuditLogs,
  updateAdminDestination,
} from "@/lib/api";
import {
  P0_CATEGORY_OPTIONS,
  PILOT_DISTRICTS,
  type AdminDestination,
  type AuditLogItem,
  type FeeStatus,
  type VerificationStatus,
} from "@/lib/types";

interface DestinationDrawerProps {
  isOpen: boolean;
  destination: AdminDestination | null; // null => create mode
  onClose: () => void;
  onSaved: (saved: AdminDestination, message: string) => void;
}

function formatUtcTimestamp(iso: string | null): string {
  if (!iso) {
    return "Not verified";
  }
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return iso;
  }
  return new Intl.DateTimeFormat("en-GB", {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "UTC",
    timeZoneName: "short",
  }).format(date);
}

function extractOpeningHoursNote(openingHours: Record<string, unknown> | null): string {
  if (!openingHours) {
    return "";
  }
  if (typeof openingHours.notes === "string") {
    return openingHours.notes;
  }
  return JSON.stringify(openingHours);
}

export function DestinationDrawer({
  isOpen,
  destination,
  onClose,
  onSaved,
}: DestinationDrawerProps) {
  const isEditMode = destination !== null;

  const [name, setName] = useState("");
  const [district, setDistrict] = useState<string>(PILOT_DISTRICTS[0]);
  const [description, setDescription] = useState("");
  const [latitude, setLatitude] = useState("");
  const [longitude, setLongitude] = useState("");
  const [categories, setCategories] = useState<string[]>([]);
  const [feeStatus, setFeeStatus] = useState<FeeStatus>("unknown");
  const [feeAmountLkr, setFeeAmountLkr] = useState("");
  const [openingHoursNote, setOpeningHoursNote] = useState("");
  const [seasonalInfo, setSeasonalInfo] = useState("");
  const [contactInfo, setContactInfo] = useState("");

  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);
  const [loadingAudit, setLoadingAudit] = useState(false);

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    setFormError(null);
    if (destination) {
      setName(destination.name);
      setDistrict(destination.district);
      setDescription(destination.description ?? "");
      setLatitude(destination.latitude !== null ? String(destination.latitude) : "");
      setLongitude(destination.longitude !== null ? String(destination.longitude) : "");
      setCategories(destination.categories);
      setFeeStatus(destination.fee_status);
      setFeeAmountLkr(
        destination.fee_status === "paid" && destination.fee_amount_lkr !== null
          ? String(destination.fee_amount_lkr)
          : "",
      );
      setOpeningHoursNote(extractOpeningHoursNote(destination.opening_hours));
      setSeasonalInfo(destination.seasonal_info ?? "");
      setContactInfo(destination.contact_info ?? "");
    } else {
      setName("");
      setDistrict(PILOT_DISTRICTS[0]);
      setDescription("");
      setLatitude("7.2936");
      setLongitude("80.6413");
      setCategories(["historical-cultural"]);
      setFeeStatus("unknown");
      setFeeAmountLkr("");
      setOpeningHoursNote("");
      setSeasonalInfo("");
      setContactInfo("");
      setAuditLogs([]);
    }
  }, [isOpen, destination]);

  useEffect(() => {
    if (!isOpen || !destination) {
      return;
    }
    let cancelled = false;
    setLoadingAudit(true);
    fetchAuditLogs(destination.id, 5)
      .then((res) => {
        if (!cancelled) {
          setAuditLogs(res.items);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setAuditLogs([]);
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoadingAudit(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [isOpen, destination]);

  if (!isOpen) {
    return null;
  }

  const handleFeeStatusChange = (nextStatus: FeeStatus) => {
    setFeeStatus(nextStatus);
    if (nextStatus !== "paid") {
      setFeeAmountLkr("");
    }
  };

  const toggleCategory = (slug: string) => {
    setCategories((prev) =>
      prev.includes(slug) ? prev.filter((item) => item !== slug) : [...prev, slug],
    );
  };

  const parseFeeAmount = (): number | null => {
    if (feeStatus !== "paid") {
      return null;
    }
    const trimmed = feeAmountLkr.trim();
    if (!trimmed) {
      return null;
    }
    const parsed = Number(trimmed);
    if (Number.isNaN(parsed) || parsed < 0) {
      throw new Error("Entrance fee must be a non-negative number.");
    }
    return parsed;
  };

  const buildOpeningHours = (): Record<string, unknown> | null => {
    const trimmed = openingHoursNote.trim();
    return trimmed ? { notes: trimmed } : null;
  };

  const handleSubmit = async (targetStatus?: VerificationStatus) => {
    setFormError(null);
    const trimmedName = name.trim();
    if (!trimmedName) {
      setFormError("Destination name is required.");
      return;
    }

    let parsedFee: number | null;
    try {
      parsedFee = parseFeeAmount();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Invalid entrance fee.");
      return;
    }

    const latNum = Number(latitude);
    const lngNum = Number(longitude);
    if (
      !isEditMode &&
      (latitude.trim() === "" ||
        longitude.trim() === "" ||
        Number.isNaN(latNum) ||
        Number.isNaN(lngNum))
    ) {
      setFormError("Valid latitude and longitude are required.");
      return;
    }

    setSubmitting(true);
    try {
      if (isEditMode && destination) {
        const updated = await updateAdminDestination(destination.id, {
          name: trimmedName,
          district,
          description: description.trim() || null,
          ...(latitude.trim() !== "" && !Number.isNaN(latNum) ? { latitude: latNum } : {}),
          ...(longitude.trim() !== "" && !Number.isNaN(lngNum) ? { longitude: lngNum } : {}),
          categories,
          fee_status: feeStatus,
          fee_amount_lkr: parsedFee,
          opening_hours: buildOpeningHours(),
          seasonal_info: seasonalInfo.trim() || null,
          contact_info: contactInfo.trim() || null,
          ...(targetStatus ? { verification_status: targetStatus } : {}),
        });
        const actionLabel =
          targetStatus === "verified"
            ? `Approved and verified "${updated.name}".`
            : targetStatus === "rejected"
              ? `Rejected "${updated.name}".`
              : `Saved changes to "${updated.name}".`;
        onSaved(updated, actionLabel);
      } else {
        const created = await createAdminDestination({
          name: trimmedName,
          district,
          description: description.trim() || null,
          latitude: latNum,
          longitude: lngNum,
          categories,
          fee_status: feeStatus,
          fee_amount_lkr: parsedFee,
          opening_hours: buildOpeningHours(),
          seasonal_info: seasonalInfo.trim() || null,
          contact_info: contactInfo.trim() || null,
          verification_status: "pending",
        });
        onSaved(created, `Created pending destination "${created.name}".`);
      }
    } catch (err) {
      if (err instanceof ApiClientError) {
        setFormError(`${err.errorCode}: ${err.message}`);
      } else {
        setFormError("Failed to save destination.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-[1px]"
      role="dialog"
      aria-modal="true"
      aria-label={isEditMode ? "Edit and Verify Destination" : "New Destination"}
    >
      <div className="flex h-full w-full max-w-xl flex-col bg-white shadow-2xl">
        {/* Drawer Header */}
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              {isEditMode ? "Review & Edit Destination" : "New Destination"}
            </h2>
            <p className="text-xs text-slate-500">
              {isEditMode
                ? "Changes are logged in audit_logs with before/after snapshots."
                : "New records start as Pending until explicitly verified."}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
          >
            Close
          </button>
        </div>

        {/* Drawer Body */}
        <div className="flex-1 space-y-5 overflow-y-auto px-6 py-5">
          {formError && (
            <div
              role="alert"
              className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
            >
              {formError}
            </div>
          )}

          {/* Verification Separation Timestamps */}
          {isEditMode && destination && (
            <div className="grid grid-cols-2 gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
              <div>
                <p className="font-medium text-slate-500">Imported At (UTC)</p>
                <p className="mt-0.5 text-slate-800">
                  {formatUtcTimestamp(destination.imported_at)}
                </p>
              </div>
              <div>
                <p className="font-medium text-slate-500">Last Verified At (UTC)</p>
                <p className="mt-0.5 text-slate-800">
                  {destination.verified_at ? (
                    formatUtcTimestamp(destination.verified_at)
                  ) : (
                    <span className="italic text-amber-700">Not verified yet</span>
                  )}
                </p>
              </div>
            </div>
          )}

          {/* Basic Info */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <label className="block sm:col-span-2">
              <span className="text-xs font-medium text-slate-700">Name</span>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-sky-500 focus:outline-none"
                placeholder="e.g. Temple of the Sacred Tooth Relic"
              />
            </label>

            <label className="block">
              <span className="text-xs font-medium text-slate-700">District</span>
              <select
                value={district}
                onChange={(e) => setDistrict(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-sky-500 focus:outline-none"
              >
                {PILOT_DISTRICTS.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </label>

            <div className="grid grid-cols-2 gap-2">
              <label className="block">
                <span className="text-xs font-medium text-slate-700">Latitude</span>
                <input
                  type="number"
                  step="any"
                  value={latitude}
                  onChange={(e) => setLatitude(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm text-slate-900 focus:border-sky-500 focus:outline-none"
                />
              </label>
              <label className="block">
                <span className="text-xs font-medium text-slate-700">Longitude</span>
                <input
                  type="number"
                  step="any"
                  value={longitude}
                  onChange={(e) => setLongitude(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm text-slate-900 focus:border-sky-500 focus:outline-none"
                />
              </label>
            </div>
          </div>

          <label className="block">
            <span className="text-xs font-medium text-slate-700">Description</span>
            <textarea
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-sky-500 focus:outline-none"
              placeholder="Factual, reviewed description..."
            />
          </label>

          {/* Categories */}
          <div>
            <span className="text-xs font-medium text-slate-700">Categories</span>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {P0_CATEGORY_OPTIONS.map((cat) => {
                const selected = categories.includes(cat.slug);
                return (
                  <button
                    key={cat.slug}
                    type="button"
                    onClick={() => toggleCategory(cat.slug)}
                    className={`rounded-full px-2.5 py-1 text-xs font-medium transition ${
                      selected
                        ? "bg-sky-600 text-white"
                        : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                    }`}
                  >
                    {cat.label}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Fee Status (Honest Unknowns) */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <label className="block">
              <span className="text-xs font-medium text-slate-700">Fee Status</span>
              <select
                value={feeStatus}
                onChange={(e) => handleFeeStatusChange(e.target.value as FeeStatus)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-sky-500 focus:outline-none"
              >
                <option value="unknown">Unknown (unconfirmed)</option>
                <option value="free">Free</option>
                <option value="paid">Paid</option>
              </select>
            </label>

            <label className="block">
              <span className="text-xs font-medium text-slate-700">Fee Amount (LKR)</span>
              <input
                type="number"
                min="0"
                step="0.01"
                disabled={feeStatus !== "paid"}
                value={feeStatus === "paid" ? feeAmountLkr : ""}
                onChange={(e) => setFeeAmountLkr(e.target.value)}
                placeholder={feeStatus === "paid" ? "Leave blank if unconfirmed" : "N/A (null)"}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 disabled:cursor-not-allowed disabled:bg-slate-100 disabled:text-slate-400 focus:border-sky-500 focus:outline-none"
              />
            </label>
          </div>

          {/* Opening Hours, Seasonal Info, Contact */}
          <label className="block">
            <span className="text-xs font-medium text-slate-700">Opening Hours Notes</span>
            <input
              type="text"
              value={openingHoursNote}
              onChange={(e) => setOpeningHoursNote(e.target.value)}
              placeholder="Leave blank if unconfirmed (stored as null)"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-sky-500 focus:outline-none"
            />
          </label>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <label className="block">
              <span className="text-xs font-medium text-slate-700">Seasonal Info</span>
              <input
                type="text"
                value={seasonalInfo}
                onChange={(e) => setSeasonalInfo(e.target.value)}
                placeholder="Optional seasonal notice"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-sky-500 focus:outline-none"
              />
            </label>

            <label className="block">
              <span className="text-xs font-medium text-slate-700">Contact Info</span>
              <input
                type="text"
                value={contactInfo}
                onChange={(e) => setContactInfo(e.target.value)}
                placeholder="Official phone or website"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-sky-500 focus:outline-none"
              />
            </label>
          </div>

          {/* Inline Audit Log Preview */}
          {isEditMode && (
            <div className="border-t border-slate-200 pt-4">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Recent Audit Trail
              </h3>
              {loadingAudit ? (
                <p className="mt-2 text-xs text-slate-400">Loading audit history...</p>
              ) : auditLogs.length === 0 ? (
                <p className="mt-2 text-xs text-slate-400">No audit entries recorded yet.</p>
              ) : (
                <ul className="mt-2 space-y-2">
                  {auditLogs.map((entry) => (
                    <li
                      key={entry.id}
                      className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-medium text-slate-800">{entry.action}</span>
                        <span className="text-slate-500">
                          {formatUtcTimestamp(entry.created_at)}
                        </span>
                      </div>
                      <p className="mt-0.5 text-slate-500">Actor: {entry.actor}</p>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>

        {/* Drawer Footer Actions */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 bg-slate-50 px-6 py-4">
          {isEditMode ? (
            <>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => void handleSubmit("verified")}
                  className="rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-emerald-700 disabled:opacity-50"
                >
                  Approve (Verify)
                </button>
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => void handleSubmit("rejected")}
                  className="rounded-lg bg-rose-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-rose-700 disabled:opacity-50"
                >
                  Reject
                </button>
              </div>
              <button
                type="button"
                disabled={submitting}
                onClick={() => void handleSubmit()}
                className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-sm transition hover:bg-slate-100 disabled:opacity-50"
              >
                {submitting ? "Saving..." : "Save Changes"}
              </button>
            </>
          ) : (
            <div className="flex w-full justify-end gap-2">
              <button
                type="button"
                onClick={onClose}
                className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={() => void handleSubmit()}
                className="rounded-lg bg-sky-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-sky-700 disabled:opacity-50"
              >
                {submitting ? "Creating..." : "Create Pending Destination"}
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
