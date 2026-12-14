import { useCallback, useEffect, useState } from "react";
import { ClipboardList, Search } from "lucide-react";
import { Input } from "@/components/ui/input";
import { fetchAdminAuditLogs } from "@/admin/adminApi";
import { EmptyState, ErrorBanner, formatAdminTime, PaginationBar, TableSkeleton } from "@/admin/AdminShared";

export default function AuditLogPage() {
  const [targetType, setTargetType] = useState("all");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [expanded, setExpanded] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setData(
        await fetchAdminAuditLogs({
          target_type: targetType,
          search: search || undefined,
          page,
          page_size: 25,
        })
      );
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to load audit log");
    } finally {
      setLoading(false);
    }
  }, [targetType, search, page]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-['Outfit'] text-2xl font-bold text-stone-900">Audit Log</h1>
        <p className="text-sm text-stone-500">Immutable record of administrative approvals, suspensions, cancellations, and setting changes.</p>
      </div>

      <div className="flex flex-wrap gap-2.5">
        <div className="relative min-w-[200px] flex-1">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-stone-400" />
          <Input
            placeholder="Search admin email, action, target ID..."
            className="bg-white pl-9"
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
          />
        </div>
        <select
          className="h-9 rounded-md border border-stone-200 bg-white px-3 text-sm"
          value={targetType}
          onChange={(e) => {
            setPage(1);
            setTargetType(e.target.value);
          }}
        >
          <option value="all">All Targets</option>
          <option value="host">Hosts</option>
          <option value="public_station">Public Stations</option>
          <option value="booking">Bookings</option>
          <option value="session">Sessions</option>
          <option value="report">Reports</option>
          <option value="rating">Ratings</option>
          <option value="user">Users</option>
          <option value="settings">Settings</option>
          <option value="admin">Admins</option>
        </select>
      </div>

      {error && <ErrorBanner message={error} onRetry={load} />}

      <div className="overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-sm">
        {loading ? (
          <TableSkeleton />
        ) : data.items.length === 0 ? (
          <EmptyState icon={ClipboardList} title="No audit events yet" description="Admin actions are recorded automatically." />
        ) : (
          <div className="divide-y divide-stone-100">
            {data.items.map((log) => {
              const isOpen = expanded === log.log_id;
              return (
                <div key={log.log_id} className="p-4 text-sm">
                  <div
                    role="button"
                    tabIndex={0}
                    onClick={() => setExpanded(isOpen ? null : log.log_id)}
                    onKeyDown={(e) => e.key === "Enter" && setExpanded(isOpen ? null : log.log_id)}
                    className="flex flex-wrap items-center justify-between gap-2 cursor-pointer"
                  >
                    <div>
                      <span className="font-['Outfit'] font-semibold text-stone-900">
                        {log.action.replace(/_/g, " ")}
                      </span>
                      <span className="ml-2 rounded bg-stone-100 px-2 py-0.5 text-xs font-mono text-stone-600">
                        {log.target_type}:{log.target_id}
                      </span>
                      <div className="mt-0.5 text-xs text-stone-500">
                        by <strong>{log.admin_email}</strong> · {formatAdminTime(log.created_at)}
                      </div>
                    </div>
                    <span className="text-xs font-semibold text-emerald-700">
                      {isOpen ? "Hide diff" : "Inspect"}
                    </span>
                  </div>
                  {isOpen && (
                    <div className="mt-3 grid gap-2 rounded-xl bg-stone-50 p-3 text-xs sm:grid-cols-2">
                      <div>
                        <div className="mb-1 font-semibold text-stone-500">Before</div>
                        <pre className="overflow-x-auto whitespace-pre-wrap break-all font-mono text-stone-700">
                          {log.before_json || "—"}
                        </pre>
                      </div>
                      <div>
                        <div className="mb-1 font-semibold text-stone-500">After</div>
                        <pre className="overflow-x-auto whitespace-pre-wrap break-all font-mono text-emerald-800">
                          {log.after_json || "—"}
                        </pre>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
        <PaginationBar page={data.page} totalPages={data.total_pages} total={data.total} onPageChange={setPage} />
      </div>
    </div>
  );
}
