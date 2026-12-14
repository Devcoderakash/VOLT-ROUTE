import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Ban, CalendarClock, CheckCircle2, Download, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import {
  downloadAdminCsv,
  fetchAdminBookings,
  fetchAdminSessions,
  forceCancelBooking,
  forceCompleteSession,
  forceStopSession,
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

export default function BookingsAndSessionsPage() {
  const [tab, setTab] = useState("bookings"); // bookings | sessions
  const [statusFilter, setStatusFilter] = useState("all");
  const [typeFilter, setTypeFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);

  const [data, setData] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [cancelModal, setCancelModal] = useState(null);
  const [completeModal, setCompleteModal] = useState(null);
  const [kwhInput, setKwhInput] = useState("10");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = {
        status: statusFilter,
        booking_type: typeFilter || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        page,
        page_size: 15,
      };
      if (tab === "bookings") {
        const res = await fetchAdminBookings({ ...params, search: search || undefined });
        setData(res);
      } else {
        const res = await fetchAdminSessions(params);
        setData(res);
      }
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to load records");
    } finally {
      setLoading(false);
    }
  }, [tab, statusFilter, typeFilter, dateFrom, dateTo, search, page]);

  useEffect(() => {
    load();
  }, [load]);

  const handleForceCancel = async (reason) => {
    if (!cancelModal) return;
    setBusy(true);
    try {
      await forceCancelBooking(cancelModal.booking_id, reason || "Force cancelled by admin");
      toast.success("Booking cancelled and slot released");
      setCancelModal(null);
      load();
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Cancel failed");
    } finally {
      setBusy(false);
    }
  };

  const handleForceComplete = async (e) => {
    e.preventDefault();
    if (!completeModal) return;
    setBusy(true);
    try {
      const res = await forceCompleteSession(completeModal.session_id, Number(kwhInput));
      toast.success(`Session completed (₹${res.amount})`);
      setCompleteModal(null);
      load();
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Failed to complete session");
    } finally {
      setBusy(false);
    }
  };

  const handleForceStop = async (session) => {
    setBusy(true);
    try {
      const res = await forceStopSession(session.session_id, "Force-stopped & settled by admin");
      toast.success(`Session settled (${res.stop_reason || "admin_force_stop"})`);
      load();
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Failed to force-stop session");
    } finally {
      setBusy(false);
    }
  };

  const handleExport = async (resource) => {
    try {
      await downloadAdminCsv(resource);
      toast.success(`Exported ${resource}.csv`);
    } catch {
      toast.error(`Failed to export ${resource}.csv`);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-['Outfit'] text-2xl font-bold text-stone-900">Bookings &amp; Sessions</h1>
          <p className="text-sm text-stone-500">Monitor reservations, walk-ins, stuck charging sessions, UPI totals &amp; CSV exports.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant="outline" onClick={() => handleExport("bookings")}>
            <Download className="mr-1.5 h-3.5 w-3.5" /> Bookings CSV
          </Button>
          <Button size="sm" variant="outline" onClick={() => handleExport("sessions")}>
            <Download className="mr-1.5 h-3.5 w-3.5" /> Sessions CSV
          </Button>
          <Button size="sm" variant="outline" onClick={() => handleExport("hosts")}>
            <Download className="mr-1.5 h-3.5 w-3.5" /> Hosts CSV
          </Button>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex rounded-xl border border-stone-200 bg-white p-1">
          {["bookings", "sessions"].map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => {
                setPage(1);
                setStatusFilter("all");
                setTab(t);
              }}
              className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold capitalize transition-colors ${
                tab === t ? "bg-emerald-600 text-white" : "text-stone-600 hover:bg-stone-100"
              }`}
            >
              {t}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {tab === "bookings" && (
            <div className="relative">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-stone-400" />
              <Input
                placeholder="Search driver or station..."
                className="w-48 bg-white pl-9"
                value={search}
                onChange={(e) => {
                  setPage(1);
                  setSearch(e.target.value);
                }}
              />
            </div>
          )}
          <select
            className="h-9 rounded-md border border-stone-200 bg-white px-2.5 text-sm"
            value={typeFilter}
            onChange={(e) => {
              setPage(1);
              setTypeFilter(e.target.value);
            }}
          >
            <option value="">Booked &amp; Walk-in</option>
            <option value="booked">Booked</option>
            <option value="walk_in">Walk-in</option>
          </select>
          <select
            className="h-9 rounded-md border border-stone-200 bg-white px-2.5 text-sm"
            value={statusFilter}
            onChange={(e) => {
              setPage(1);
              setStatusFilter(e.target.value);
            }}
          >
            <option value="all">All Statuses</option>
            {tab === "bookings" ? (
              <>
                <option value="PENDING">Pending</option>
                <option value="ACCEPTED">Accepted</option>
                <option value="CONFIRMED">Confirmed</option>
                <option value="CHARGING">Charging</option>
                <option value="COMPLETED">Completed</option>
                <option value="DECLINED">Declined</option>
                <option value="EXPIRED">Expired</option>
                <option value="CANCELLED">Cancelled</option>
              </>
            ) : (
              <>
                <option value="READY">Ready</option>
                <option value="CHARGING">Charging</option>
                <option value="COMPLETED">Completed</option>
                <option value="CANCELLED">Cancelled</option>
              </>
            )}
          </select>
          <Input
            type="date"
            className="w-36 bg-white text-xs"
            value={dateFrom}
            onChange={(e) => {
              setPage(1);
              setDateFrom(e.target.value);
            }}
          />
          <Input
            type="date"
            className="w-36 bg-white text-xs"
            value={dateTo}
            onChange={(e) => {
              setPage(1);
              setDateTo(e.target.value);
            }}
          />
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={load} />}

      <div className="overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-sm">
        {loading ? (
          <TableSkeleton />
        ) : data.items.length === 0 ? (
          <EmptyState icon={CalendarClock} title={`No ${tab} found`} description="Try adjusting your filters or date range." />
        ) : tab === "bookings" ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-stone-200 bg-stone-50 text-xs uppercase text-stone-500">
                <tr>
                  <th className="px-4 py-3">Driver &amp; Station</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Bay / Arrival</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Amount / kWh</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {data.items.map((b) => (
                  <tr key={b.booking_id} className="hover:bg-stone-50/70">
                    <td className="px-4 py-3">
                      <div className="font-semibold text-stone-900">{b.name} ({b.phone})</div>
                      <div className="text-xs text-stone-500">
                        {b.station_name} · {formatAdminTime(b.created_at)}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1">
                        <span
                          className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                            b.booking_type === "walk_in"
                              ? "bg-purple-50 text-purple-700"
                              : "bg-stone-100 text-stone-700"
                          }`}
                        >
                          {b.booking_type === "walk_in" ? "Walk-in" : "Booked"}
                        </span>
                        {b.is_rescue === 1 && (
                          <span className="rounded-full bg-orange-50 px-2 py-0.5 text-[11px] font-semibold text-orange-700">
                            Rescue
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs text-stone-700">
                      Bay #{b.slot_number} · {b.expected_arrival}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={b.status} />
                    </td>
                    <td className="px-4 py-3 text-xs text-stone-700">
                      {b.amount ? `₹${b.amount} (${b.kwh_delivered} kWh)` : "—"}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex gap-1.5">
                        {["CONFIRMED", "PENDING", "ACCEPTED", "CHARGING"].includes(b.status) && (
                          <Button
                            size="sm"
                            variant="destructive"
                            className="h-8 px-2.5 text-xs"
                            onClick={() => setCancelModal(b)}
                          >
                            <Ban className="mr-1 h-3.5 w-3.5" /> Force Cancel
                          </Button>
                        )}
                        {b.session_id && ["READY", "CHARGING"].includes(b.session_status) && (
                          <Button
                            size="sm"
                            variant="outline"
                            className="h-8 px-2.5 text-xs"
                            onClick={() => {
                              setKwhInput(String(b.kwh_delivered || 10));
                              setCompleteModal({ session_id: b.session_id, driver_name: b.name, station_name: b.station_name });
                            }}
                          >
                            <CheckCircle2 className="mr-1 h-3.5 w-3.5 text-emerald-600" /> Complete
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-stone-200 bg-stone-50 text-xs uppercase text-stone-500">
                <tr>
                  <th className="px-4 py-3">Session &amp; Driver</th>
                  <th className="px-4 py-3">Energy &amp; Amount</th>
                  <th className="px-4 py-3">Platform Fee</th>
                  <th className="px-4 py-3">UPI Payment</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {data.items.map((s) => (
                  <tr key={s.session_id} className="hover:bg-stone-50/70">
                    <td className="px-4 py-3">
                      <div className="font-semibold text-stone-900">{s.driver_name} → {s.station_name}</div>
                      <div className="text-xs text-stone-500">
                        {s.session_id} · {formatAdminTime(s.created_at)}
                        {s.booking_type === "walk_in" && (
                          <span className="ml-2 rounded bg-purple-50 px-1.5 py-0.5 text-[10px] font-semibold text-purple-700">
                            Walk-in
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-stone-800">
                      {s.kwh_delivered || 0} kWh · <strong>₹{s.amount || 0}</strong>
                    </td>
                    <td className="px-4 py-3 text-xs text-stone-600">₹{s.platform_fee || 0}</td>
                    <td className="px-4 py-3"><StatusBadge status={s.payment_status} /></td>
                    <td className="px-4 py-3"><StatusBadge status={s.status} /></td>
                    <td className="px-4 py-3 text-right">
                      {["READY", "CHARGING"].includes(s.status) && (
                        <div className="inline-flex gap-1.5">
                          {s.status === "CHARGING" && (
                            <Button
                              size="sm"
                              variant="destructive"
                              className="h-8 px-2.5 text-xs"
                              disabled={busy}
                              onClick={() => handleForceStop(s)}
                            >
                              Force Stop &amp; Settle
                            </Button>
                          )}
                          <Button
                            size="sm"
                            variant="outline"
                            className="h-8 px-2.5 text-xs"
                            onClick={() => {
                              setKwhInput(String(s.kwh_delivered || 10));
                              setCompleteModal(s);
                            }}
                          >
                            Force Complete
                          </Button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <PaginationBar page={data.page} totalPages={data.total_pages} total={data.total} onPageChange={setPage} />
      </div>

      <ConfirmActionDialog
        open={Boolean(cancelModal)}
        onOpenChange={(o) => !o && setCancelModal(null)}
        title={`Force cancel booking for ${cancelModal?.name}?`}
        description="This immediately releases the reserved bay slot so other drivers can book."
        confirmLabel="Force Cancel Booking"
        destructive
        requireInput
        inputLabel="Reason"
        inputPlaceholder="e.g. Stuck pending slot / driver no-show"
        loading={busy}
        onConfirm={handleForceCancel}
      />

      <Dialog open={Boolean(completeModal)} onOpenChange={(o) => !o && setCompleteModal(null)}>
        <DialogContent className="sm:max-w-sm">
          <DialogHeader>
            <DialogTitle className="font-['Outfit']">Force Complete Session</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleForceComplete} className="space-y-4">
            <div className="text-xs text-stone-500">
              {completeModal?.driver_name} @ {completeModal?.station_name}
            </div>
            <div className="space-y-1.5">
              <Label>kWh Delivered</Label>
              <Input
                type="number"
                step="0.1"
                min="0.1"
                max="200"
                required
                value={kwhInput}
                onChange={(e) => setKwhInput(e.target.value)}
              />
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setCompleteModal(null)}>Cancel</Button>
              <Button type="submit" disabled={busy} className="bg-emerald-600 hover:bg-emerald-700">
                {busy ? "Completing..." : "Complete & Compute Bill"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
