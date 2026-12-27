"use client";

import { useEffect, useState } from "react";

import { ApiClientError, fetchImportJob, triggerPilotImport } from "@/lib/api";
import { PILOT_DISTRICTS, type ImportJob, type PilotDistrict } from "@/lib/types";

interface ImportPanelProps {
  onImportCompleted: (job: ImportJob) => void;
}

function JobStatusBadge({ status }: { status: ImportJob["status"] }) {
  const styles: Record<ImportJob["status"], string> = {
    queued: "bg-slate-100 text-slate-700 ring-slate-500/20",
    running: "bg-sky-50 text-sky-700 ring-sky-600/20",
    completed: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
    failed: "bg-rose-50 text-rose-700 ring-rose-600/20",
  };
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ring-1 ring-inset ${styles[status]}`}
    >
      {status}
    </span>
  );
}

export function ImportPanel({ onImportCompleted }: ImportPanelProps) {
  const [region, setRegion] = useState<PilotDistrict>(PILOT_DISTRICTS[0]);
  const [activeJob, setActiveJob] = useState<ImportJob | null>(null);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const isPolling =
    activeJob !== null && (activeJob.status === "queued" || activeJob.status === "running");

  useEffect(() => {
    if (!activeJob || !isPolling) {
      return;
    }

    const jobId = activeJob.id;
    const timer = setInterval(async () => {
      try {
        const latest = await fetchImportJob(jobId);
        setActiveJob(latest);
        if (latest.status === "completed") {
          onImportCompleted(latest);
        }
      } catch (err) {
        if (err instanceof ApiClientError) {
          setError(`${err.errorCode}: ${err.message}`);
        } else {
          setError("Failed to poll import job status.");
        }
      }
    }, 2000);

    return () => clearInterval(timer);
  }, [activeJob, isPolling, onImportCompleted]);

  const handleStartImport = async () => {
    setError(null);
    setStarting(true);
    try {
      const job = await triggerPilotImport(region);
      setActiveJob(job);
    } catch (err) {
      if (err instanceof ApiClientError) {
        setError(`${err.errorCode}: ${err.message}`);
      } else {
        setError("Failed to trigger pilot data import.");
      }
    } finally {
      setStarting(false);
    }
  };

  return (
    <section
      aria-label="Pilot Data Import"
      className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
    >
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Pilot Data Import</h2>
          <p className="text-xs text-slate-500">
            Queue a Celery ETL import for a pilot district. Imported records enter as Pending.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Select pilot district to import"
            value={region}
            disabled={starting || isPolling}
            onChange={(e) => setRegion(e.target.value as PilotDistrict)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 shadow-sm focus:border-sky-500 focus:outline-none disabled:opacity-50"
          >
            {PILOT_DISTRICTS.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>

          <button
            type="button"
            disabled={starting || isPolling}
            onClick={() => void handleStartImport()}
            className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {starting ? "Queuing..." : isPolling ? "Importing..." : "Start Pilot Import"}
          </button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
        >
          {error}
        </div>
      )}

      {activeJob && (
        <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="font-semibold text-slate-900">
                Job {activeJob.id.slice(0, 8)} · {activeJob.region}
              </span>
              <JobStatusBadge status={activeJob.status} />
            </div>
            {isPolling && (
              <span className="text-sky-700">Polling status every 2 seconds...</span>
            )}
          </div>

          <div className="mt-3 grid grid-cols-3 gap-3">
            <div className="rounded-md bg-white p-2.5 ring-1 ring-slate-200">
              <p className="text-slate-500">Total Records</p>
              <p className="mt-0.5 text-lg font-semibold tabular-nums text-slate-900">
                {activeJob.total_records}
              </p>
            </div>
            <div className="rounded-md bg-white p-2.5 ring-1 ring-slate-200">
              <p className="text-slate-500">Valid Records</p>
              <p className="mt-0.5 text-lg font-semibold tabular-nums text-emerald-700">
                {activeJob.valid_records}
              </p>
            </div>
            <div className="rounded-md bg-white p-2.5 ring-1 ring-slate-200">
              <p className="text-slate-500">Duplicate Flags</p>
              <p className="mt-0.5 text-lg font-semibold tabular-nums text-amber-700">
                {activeJob.duplicate_flags}
              </p>
            </div>
          </div>

          {activeJob.error_summary && (
            <details className="mt-3">
              <summary className="cursor-pointer font-medium text-slate-600 hover:text-slate-900">
                View import summary details
              </summary>
              <pre className="mt-2 max-h-40 overflow-auto rounded-md bg-slate-900 p-3 text-[11px] text-slate-100">
                {JSON.stringify(activeJob.error_summary, null, 2)}
              </pre>
            </details>
          )}
        </div>
      )}
    </section>
  );
}
