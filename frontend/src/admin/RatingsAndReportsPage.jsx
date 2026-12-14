import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { AlertTriangle, MessageSquareWarning, ShieldAlert, Star, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  actOnAdminReport,
  deleteAdminRating,
  fetchAdminRatings,
  fetchAdminReports,
} from "@/admin/adminApi";
import {
  ConfirmActionDialog,
  EmptyState,
  ErrorBanner,
  formatAdminTime,
  PaginationBar,
  StatusBadge,
  TableSkeleton,
} from "@/admin/AdminShared";

export default function RatingsAndReportsPage() {
  const [tab, setTab] = useState("reports"); // reports | ratings
  const [reportStatus, setReportStatus] = useState("open");
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modal, setModal] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      if (tab === "reports") {
        setData(await fetchAdminReports({ status: reportStatus, page, page_size: 15 }));
      } else {
        setData(await fetchAdminRatings({ page, page_size: 15, sort_by: "rating", sort_dir: "asc" }));
      }
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to load moderation queue");
    } finally {
      setLoading(false);
    }
  }, [tab, reportStatus, page]);

  useEffect(() => {
    load();
  }, [load]);

  const handleConfirm = async (note) => {
    if (!modal) return;
    setBusy(true);
    try {
      if (modal.kind === "delete_rating") {
        await deleteAdminRating(modal.id);
        toast.success("Rating deleted and station score recalculated");
      } else {
        await actOnAdminReport(modal.id, { action: modal.kind, note: note || undefined });
        toast.success(`Report action '${modal.kind.replace("_", " ")}' applied`);
      }
      setModal(null);
      load();
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Action failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-['Outfit'] text-2xl font-bold text-stone-900">Ratings &amp; Reports</h1>
          <p className="text-sm text-stone-500">Moderate driver safety reports, warn or suspend hosts, and remove abusive comments.</p>
        </div>

        <div className="inline-flex rounded-xl border border-stone-200 bg-white p-1">
          <button
            type="button"
            onClick={() => {
              setPage(1);
              setTab("reports");
            }}
            className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold ${
              tab === "reports" ? "bg-emerald-600 text-white" : "text-stone-600 hover:bg-stone-100"
            }`}
          >
            Driver Reports
          </button>
          <button
            type="button"
            onClick={() => {
              setPage(1);
              setTab("ratings");
            }}
            className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold ${
              tab === "ratings" ? "bg-emerald-600 text-white" : "text-stone-600 hover:bg-stone-100"
            }`}
          >
            Ratings (Lowest First)
          </button>
        </div>
      </div>

      {tab === "reports" && (
        <div className="flex items-center gap-2">
          <select
            className="h-9 rounded-md border border-stone-200 bg-white px-3 text-sm"
            value={reportStatus}
            onChange={(e) => {
              setPage(1);
              setReportStatus(e.target.value);
            }}
          >
            <option value="open">Open Reports</option>
            <option value="warned">Warned</option>
            <option value="suspended">Suspended</option>
            <option value="dismissed">Dismissed</option>
            <option value="all">All Reports</option>
          </select>
        </div>
      )}

      {error && <ErrorBanner message={error} onRetry={load} />}

      <div className="overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-sm">
        {loading ? (
          <TableSkeleton />
        ) : data.items.length === 0 ? (
          <EmptyState
            icon={tab === "reports" ? ShieldAlert : Star}
            title={tab === "reports" ? "No reports in this queue" : "No driver ratings yet"}
            description={tab === "reports" ? "Safety and conduct reports from drivers appear here." : "Ratings from completed sessions appear here."}
          />
        ) : tab === "reports" ? (
          <div className="divide-y divide-stone-100">
            {data.items.map((rp) => (
              <div key={rp.report_id} className="flex flex-col justify-between gap-3 p-4 sm:flex-row sm:items-center">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-['Outfit'] font-semibold text-stone-900">{rp.reason}</span>
                    <StatusBadge status={rp.status} />
                  </div>
                  <p className="text-xs text-stone-600">
                    Station: <strong>{rp.station_name}</strong> ({rp.station_id}) · Reported by {rp.reporter_name || "Driver"} · {formatAdminTime(rp.created_at)}
                  </p>
                  {rp.details && <p className="text-sm text-stone-700">{rp.details}</p>}
                  {rp.admin_note && <p className="text-xs text-stone-500">Note: {rp.admin_note}</p>}
                </div>

                {rp.status === "open" && (
                  <div className="flex flex-wrap gap-1.5 shrink-0">
                    <Button size="sm" variant="outline" onClick={() => setModal({ kind: "dismiss", id: rp.report_id, label: rp.station_name })}>
                      Dismiss
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      className="border-amber-300 text-amber-800 hover:bg-amber-50"
                      onClick={() => setModal({ kind: "warn", id: rp.report_id, label: rp.station_name })}
                    >
                      <AlertTriangle className="mr-1 h-3.5 w-3.5" /> Warn Host
                    </Button>
                    <Button
                      size="sm"
                      variant="destructive"
                      onClick={() => setModal({ kind: "suspend", id: rp.report_id, label: rp.station_name })}
                    >
                      Suspend Host
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => setModal({ kind: "delete_comment", id: rp.report_id, label: rp.station_name })}
                    >
                      Delete Comment
                    </Button>
                  </div>
                )}
              </div>
            ))}
          </div>
        ) : (
          <div className="divide-y divide-stone-100">
            {data.items.map((r) => (
              <div key={r.rating_id} className="flex flex-col justify-between gap-3 p-4 sm:flex-row sm:items-center">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span
                      className={`rounded-full px-2 py-0.5 text-xs font-bold ${
                        r.rating <= 2 ? "bg-red-50 text-red-700" : r.rating === 3 ? "bg-amber-50 text-amber-700" : "bg-emerald-50 text-emerald-700"
                      }`}
                    >
                      {r.rating} ★
                    </span>
                    <span className="font-semibold text-stone-900">{r.station_name}</span>
                  </div>
                  <p className="text-xs text-stone-500">
                    Driver: {r.driver_name || r.driver_token?.slice(0, 10)} · {formatAdminTime(r.created_at)}
                  </p>
                  {r.comment ? (
                    <p className="text-sm text-stone-700">“{r.comment}”</p>
                  ) : (
                    <p className="text-xs italic text-stone-400">No written comment</p>
                  )}
                </div>
                <Button
                  size="sm"
                  variant="destructive"
                  className="shrink-0"
                  onClick={() => setModal({ kind: "delete_rating", id: r.rating_id, label: r.station_name })}
                >
                  <Trash2 className="mr-1.5 h-3.5 w-3.5" /> Remove Rating
                </Button>
              </div>
            ))}
          </div>
        )}
        <PaginationBar page={data.page} totalPages={data.total_pages} total={data.total} onPageChange={setPage} />
      </div>

      <ConfirmActionDialog
        open={Boolean(modal)}
        onOpenChange={(o) => !o && setModal(null)}
        title={
          modal?.kind === "delete_rating"
            ? `Delete rating for ${modal?.label}?`
            : `${modal?.kind?.replace("_", " ").toUpperCase()} — ${modal?.label}`
        }
        description={
          modal?.kind === "suspend"
            ? "Host station will be suspended and hidden from drivers immediately."
            : modal?.kind === "delete_rating"
            ? "Removes the rating and recalculates the station's average score."
            : "Record an optional moderator note for the audit trail."
        }
        destructive={modal?.kind === "suspend" || modal?.kind === "delete_rating"}
        requireInput={modal?.kind === "warn" || modal?.kind === "suspend"}
        inputLabel="Moderator note"
        loading={busy}
        onConfirm={handleConfirm}
      />
    </div>
  );
}
