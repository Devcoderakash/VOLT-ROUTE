import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Ban, CheckCircle2, Eye, Search, Users, Wallet as WalletIcon, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import {
  adjustAdminUserWallet,
  blockAdminUser,
  fetchAdminUserBookings,
  fetchAdminUsers,
  getAdminSession,
  unblockAdminUser,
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

export default function UsersPage() {
  const [search, setSearch] = useState("");
  const [blockedFilter, setBlockedFilter] = useState("all");
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [drawer, setDrawer] = useState(null);
  const isSuper = getAdminSession()?.admin?.role === "super_admin";
  const [confirmDlg, setConfirmDlg] = useState(null);
  const [walletDlg, setWalletDlg] = useState(null);
  const [walletDeltaRupees, setWalletDeltaRupees] = useState("100");
  const [walletReason, setWalletReason] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetchAdminUsers({
        search: search || undefined,
        blocked: blockedFilter === "all" ? undefined : blockedFilter === "blocked",
        page,
        page_size: 15,
      });
      setData(res);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to load users");
    } finally {
      setLoading(false);
    }
  }, [search, blockedFilter, page]);

  useEffect(() => {
    load();
  }, [load]);

  const openBookings = async (driverToken) => {
    try {
      setDrawer(await fetchAdminUserBookings(driverToken));
    } catch {
      toast.error("Failed to load user bookings");
    }
  };

  const handleConfirm = async (reason) => {
    if (!confirmDlg) return;
    setBusy(true);
    try {
      if (confirmDlg.kind === "block") {
        await blockAdminUser(confirmDlg.user.driver_token, reason || "Blocked by admin");
        toast.success(`${confirmDlg.user.name} blocked`);
      } else {
        await unblockAdminUser(confirmDlg.user.driver_token);
        toast.success(`${confirmDlg.user.name} unblocked`);
      }
      setConfirmDlg(null);
      load();
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Failed to update user");
    } finally {
      setBusy(false);
    }
  };

  const handleWalletAdjust = async (e) => {
    e.preventDefault();
    if (!walletDlg) return;
    const paise = Math.round(Number(walletDeltaRupees) * 100);
    if (!paise || walletReason.trim().length < 3) {
      toast.error("Enter non-zero amount (₹) and reason (>= 3 chars)");
      return;
    }
    setBusy(true);
    try {
      await adjustAdminUserWallet(walletDlg.id || walletDlg.driver_token, paise, walletReason.trim());
      toast.success(`Adjusted wallet for ${walletDlg.name}`);
      setWalletDlg(null);
      setWalletReason("");
      load();
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Wallet adjustment failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-['Outfit'] text-2xl font-bold text-stone-900">Drivers &amp; Users</h1>
        <p className="text-sm text-stone-500">Inspect driver booking history and block/unblock abusive accounts.</p>
      </div>

      <div className="flex flex-wrap gap-2.5">
        <div className="relative min-w-[200px] flex-1">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-stone-400" />
          <Input
            placeholder="Search name, phone, token..."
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
          value={blockedFilter}
          onChange={(e) => {
            setPage(1);
            setBlockedFilter(e.target.value);
          }}
        >
          <option value="all">All Drivers</option>
          <option value="active">Active Only</option>
          <option value="blocked">Blocked Only</option>
        </select>
      </div>

      {error && <ErrorBanner message={error} onRetry={load} />}

      <div className="overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-sm">
        {loading ? (
          <TableSkeleton />
        ) : data.items.length === 0 ? (
          <EmptyState icon={Users} title="No driver profiles yet" description="Drivers appear here automatically after their first booking." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-stone-200 bg-stone-50 text-xs uppercase text-stone-500">
                <tr>
                  <th className="px-4 py-3">Driver</th>
                  <th className="px-4 py-3">Bookings</th>
                  <th className="px-4 py-3">Wallet &amp; Credits</th>
                  <th className="px-4 py-3">Last Active</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {data.items.map((u) => (
                  <tr key={u.driver_token} className="hover:bg-stone-50/70">
                    <td className="px-4 py-3">
                      <div className="font-semibold text-stone-900">{u.name}</div>
                      <div className="text-xs text-stone-500">{u.phone || "—"} · {u.driver_token.slice(0, 10)}</div>
                    </td>
                    <td className="px-4 py-3 text-stone-700">{u.bookings_count}</td>
                    <td className="px-4 py-3 text-xs text-stone-700">
                      <div>Bal: <strong>₹{((u.wallet_balance_paise || 0) / 100).toFixed(2)}</strong></div>
                      {u.session_due_paise > 0 && (
                        <div className="text-red-600 font-semibold">Due: ₹{(u.session_due_paise / 100).toFixed(2)}</div>
                      )}
                      <div className="text-emerald-700">Credits: {u.green_credits || 0} · Spent ₹{Number(u.total_spent || 0).toFixed(0)}</div>
                    </td>
                    <td className="px-4 py-3 text-xs text-stone-500">{formatAdminTime(u.last_seen_at)}</td>
                    <td className="px-4 py-3">
                      <StatusBadge status={u.blocked ? "blocked" : "active"} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex gap-1.5">
                        <Button size="sm" variant="outline" className="h-8 px-2.5" onClick={() => openBookings(u.driver_token)}>
                          <Eye className="mr-1 h-3.5 w-3.5" /> Bookings
                        </Button>
                        {isSuper && (
                          <Button
                            size="sm"
                            variant="outline"
                            className="h-8 px-2.5"
                            onClick={() => {
                              setWalletDeltaRupees("100");
                              setWalletReason("");
                              setWalletDlg(u);
                            }}
                          >
                            <WalletIcon className="mr-1 h-3.5 w-3.5 text-emerald-600" /> Adjust
                          </Button>
                        )}
                        {u.blocked ? (
                          <Button
                            size="sm"
                            variant="outline"
                            className="h-8 px-2.5"
                            onClick={() => setConfirmDlg({ kind: "unblock", user: u })}
                          >
                            <CheckCircle2 className="mr-1 h-3.5 w-3.5 text-emerald-600" /> Unblock
                          </Button>
                        ) : (
                          <Button
                            size="sm"
                            variant="destructive"
                            className="h-8 px-2.5"
                            onClick={() => setConfirmDlg({ kind: "block", user: u })}
                          >
                            <Ban className="mr-1 h-3.5 w-3.5" /> Block
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <PaginationBar page={data.page} totalPages={data.total_pages} total={data.total} onPageChange={setPage} />
      </div>

      {drawer && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <div className="fixed inset-0 bg-black/40" onClick={() => setDrawer(null)} />
          <div className="relative z-10 h-full w-full max-w-md overflow-y-auto bg-white p-5 shadow-2xl">
            <div className="flex items-start justify-between border-b border-stone-200 pb-3">
              <div>
                <h2 className="font-['Outfit'] text-lg font-bold text-stone-900">{drawer.user.name}</h2>
                <p className="text-xs text-stone-500">{drawer.user.phone || drawer.user.driver_token}</p>
              </div>
              <button type="button" onClick={() => setDrawer(null)} className="rounded-lg p-1.5 text-stone-500 hover:bg-stone-100">
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="mt-4 space-y-2.5">
              {drawer.bookings.length === 0 ? (
                <p className="text-sm text-stone-500">No bookings recorded.</p>
              ) : (
                drawer.bookings.map((b) => (
                  <div key={b.booking_id} className="rounded-xl border border-stone-200 p-3 text-xs">
                    <div className="flex items-center justify-between">
                      <strong className="text-sm text-stone-900">{b.station_name}</strong>
                      <StatusBadge status={b.status} />
                    </div>
                    <div className="mt-1 text-stone-500">
                      Bay #{b.slot_number} · {formatAdminTime(b.created_at)}
                    </div>
                    {b.amount > 0 && <div className="mt-1 font-semibold text-emerald-700">₹{b.amount} ({b.kwh_delivered} kWh)</div>}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      <ConfirmActionDialog
        open={Boolean(confirmDlg)}
        onOpenChange={(o) => !o && setConfirmDlg(null)}
        title={confirmDlg?.kind === "block" ? `Block ${confirmDlg?.user?.name}?` : `Unblock ${confirmDlg?.user?.name}?`}
        description={
          confirmDlg?.kind === "block"
            ? "Blocked drivers receive 403 when attempting new bookings."
            : "Restores full booking privileges for this driver."
        }
        destructive={confirmDlg?.kind === "block"}
        requireInput={confirmDlg?.kind === "block"}
        inputLabel="Reason for blocking"
        loading={busy}
        onConfirm={handleConfirm}
      />

      <Dialog open={Boolean(walletDlg)} onOpenChange={(o) => !o && setWalletDlg(null)}>
        <DialogContent className="sm:max-w-sm">
          <DialogHeader>
            <DialogTitle className="font-['Outfit']">Adjust Wallet: {walletDlg?.name}</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleWalletAdjust} className="space-y-4">
            <div className="space-y-1">
              <Label>Delta Amount in ₹ (use negative to deduct)</Label>
              <Input
                type="number"
                step="1"
                value={walletDeltaRupees}
                onChange={(e) => setWalletDeltaRupees(e.target.value)}
                required
              />
            </div>
            <div className="space-y-1">
              <Label>Audit Reason (required)</Label>
              <Input
                placeholder="e.g. Refund for charger fault"
                value={walletReason}
                onChange={(e) => setWalletReason(e.target.value)}
                required
              />
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setWalletDlg(null)}>Cancel</Button>
              <Button type="submit" disabled={busy} className="bg-emerald-600 text-white hover:bg-emerald-700">
                {busy ? "Saving..." : "Apply & Audit"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
