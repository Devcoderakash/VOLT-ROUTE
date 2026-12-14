import { useCallback, useEffect, useState } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";
import {
  AlertTriangle,
  ArrowDownLeft,
  ArrowUpRight,
  BatteryCharging,
  ChevronRight,
  Clock,
  Info,
  Leaf,
  Lock,
  Plus,
  RefreshCw,
  ShieldAlert,
  Wallet as WalletIcon,
  Zap,
} from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useAuth } from "@/context/AuthContext";
import { fetchWallet, topupWallet } from "@/lib/api";

const formatINR = (paise) => `₹${(Number(paise || 0) / 100).toFixed(2)}`;

const TX_BADGE = {
  topup: { label: "Top-up", cls: "bg-emerald-50 text-emerald-700" },
  charge: { label: "Charging", cls: "bg-stone-100 text-stone-800" },
  hold: { label: "Pre-auth Hold", cls: "bg-amber-50 text-amber-800" },
  hold_release: { label: "Hold Released", cls: "bg-blue-50 text-blue-700" },
  refund: { label: "Refund", cls: "bg-emerald-50 text-emerald-700" },
  due_settlement: { label: "Shortfall Cleared", cls: "bg-orange-50 text-orange-800" },
  host_payout: { label: "Host Payout", cls: "bg-purple-50 text-purple-700" },
  admin_adjustment: { label: "Adjustment", cls: "bg-stone-100 text-stone-700" },
};

export default function Wallet() {
  const { user, loading: authLoading, openLoginModal } = useAuth();
  const location = useLocation();
  const [wallet, setWallet] = useState(null);
  const [loading, setLoading] = useState(true);
  const [topupAmount, setTopupAmount] = useState("100");
  const [adding, setAdding] = useState(false);
  const [selectedTx, setSelectedTx] = useState(null);

  const load = useCallback(async (silent = false) => {
    if (!user) return;
    if (!silent) setLoading(true);
    try {
      const res = await fetchWallet();
      setWallet(res);
    } catch {
      if (!silent) toast.error("Failed to load wallet");
    } finally {
      if (!silent) setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    if (!authLoading && user) {
      load();
    } else if (!authLoading && !user) {
      setLoading(false);
    }
  }, [authLoading, user, load]);

  useEffect(() => {
    const hasInProgress = wallet?.transactions?.some((t) => t.in_progress);
    if (!hasInProgress) return undefined;
    const id = setInterval(() => load(true), 5000);
    return () => clearInterval(id);
  }, [wallet?.transactions, load]);

  if (!authLoading && !user) {
    return (
      <main data-testid="wallet-guest" className="mx-auto max-w-4xl px-4 py-12">
        <div className="rounded-3xl border border-stone-200 bg-white p-10 text-center shadow-xs">
          <WalletIcon size={32} className="mx-auto text-emerald-600" />
          <h1 className="mt-3 font-['Outfit'] text-2xl font-bold text-stone-900">Sign in to open your VoltRoute Wallet</h1>
          <p className="mx-auto mt-1.5 max-w-md text-sm text-stone-500">
            Add simulated balance for live pay-per-kWh charging, pre-auth holds, and green credits.
          </p>
          <Button
            onClick={() => openLoginModal("Sign in to manage your VoltRoute wallet")}
            className="mt-5 rounded-full bg-emerald-600 px-6 text-white hover:bg-emerald-700"
          >
            Sign in
          </Button>
        </div>
      </main>
    );
  }

  const handleTopup = async (rupeesVal) => {
    const num = Number(rupeesVal);
    if (!Number.isFinite(num) || num < 1 || num > 20000) {
      toast.error("Enter an amount between ₹1 and ₹20,000");
      return;
    }
    const paise = Math.round(num * 100);
    setAdding(true);
    try {
      const updated = await topupWallet(paise);
      setWallet(updated);
      toast.success(
        updated.cleared_due_paise > 0
          ? `Added ${formatINR(paise)} (cleared ${formatINR(updated.cleared_due_paise)} shortfall)`
          : `Added ${formatINR(paise)} (Simulated, no real charge)`
      );
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Top-up failed");
    } finally {
      setAdding(false);
    }
  };

  if (authLoading || (loading && !wallet)) {
    return (
      <main className="mx-auto max-w-4xl px-4 py-8 space-y-4">
        <div className="h-36 animate-pulse rounded-3xl border border-stone-200 bg-white" />
        <div className="h-52 animate-pulse rounded-3xl border border-stone-200 bg-white" />
      </main>
    );
  }

  return (
    <main data-testid="wallet-page" className="mx-auto max-w-4xl px-4 py-8 sm:px-6 space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-stone-200/80 pb-5">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-800 ring-1 ring-emerald-600/20">
            <WalletIcon size={12} /> Wallet ({wallet?.simulated ? "Simulated" : wallet?.wallet_mode})
          </span>
          <h1 className="mt-2 font-['Outfit'] text-3xl font-bold tracking-tight text-stone-900">
            VoltRoute Charging Wallet
          </h1>
          <p className="mt-1 text-sm text-stone-600">
            Simulated wallet balance deducted live per kWh while you charge. No real bank charge.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => load()} className="rounded-full text-xs">
            <RefreshCw size={13} className="mr-1.5" /> Refresh
          </Button>
          <Link
            to="/session"
            data-testid="wallet-open-session"
            className="inline-flex items-center gap-1.5 rounded-full bg-stone-900 px-4 py-2 text-xs font-semibold text-white hover:bg-stone-800"
          >
            <Zap size={13} className="text-emerald-400" /> Live Session
          </Link>
        </div>
      </div>

      {/* Simulated warning banner */}
      <div className="flex items-start gap-3 rounded-2xl border border-blue-200 bg-blue-50/70 p-4 text-xs text-blue-900">
        <Info size={16} className="mt-0.5 shrink-0 text-blue-600" />
        <div>
          <p className="font-semibold">Simulated Wallet Mode (WALLET_MODE=simulated)</p>
          <p className="mt-0.5 text-blue-800">
            Top-ups and payouts are simulated demo funds for testing live per-kWh billing. Real money payments require Razorpay with server-verified webhooks (not active in this build).
          </p>
        </div>
      </div>

      {wallet?.session_due_paise > 0 && (
        <div
          data-testid="wallet-shortfall-banner"
          className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-900"
        >
          <div className="flex items-start gap-2.5">
            <ShieldAlert size={18} className="mt-0.5 shrink-0 text-red-600" />
            <div>
              <p className="font-bold">Unpaid Shortfall: {formatINR(wallet.session_due_paise)}</p>
              <p className="text-xs text-red-700">
                Your last session exceeded your wallet balance at settlement. Top up to clear this due before starting your next charging session.
              </p>
            </div>
          </div>
          <Button
            size="sm"
            onClick={() => handleTopup(Math.ceil((wallet.session_due_paise + 2000) / 100))}
            disabled={adding}
            className="rounded-xl bg-red-600 text-white hover:bg-red-700"
          >
            Clear &amp; Add ₹20
          </Button>
        </div>
      )}

      {/* Balance Cards */}
      <div className="grid gap-4 sm:grid-cols-4">
        <div className="rounded-2xl border border-stone-200 bg-stone-900 p-5 text-white shadow-xs sm:col-span-2">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-stone-400">Available Wallet Balance</p>
          <p data-testid="wallet-available" className="mt-1 font-['Outfit'] text-3xl font-bold text-white">
            {formatINR(wallet?.available_balance_paise)}
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-stone-300">
            <span>Total Balance: <strong className="text-white">{formatINR(wallet?.balance_paise)}</strong></span>
            <span>·</span>
            <span className="inline-flex items-center gap-1 text-amber-300">
              <Lock size={11} /> Active Hold: {formatINR(wallet?.active_hold_paise)}
            </span>
          </div>
        </div>

        <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-xs">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-stone-500">Min Start Required</p>
          <p className="mt-1 font-['Outfit'] text-2xl font-bold text-stone-900">
            {formatINR(wallet?.min_start_balance_paise)}
          </p>
          <p className="mt-1 text-[11px] text-stone-500">Max Pre-auth Hold: {formatINR(wallet?.preauth_hold_paise)}</p>
        </div>

        <div className="rounded-2xl border border-emerald-200 bg-emerald-50/60 p-5 shadow-xs">
          <p className="flex items-center gap-1 text-[11px] font-semibold uppercase tracking-wider text-emerald-800">
            <Leaf size={12} /> Green Credits
          </p>
          <p data-testid="wallet-green-credits" className="mt-1 font-['Outfit'] text-2xl font-bold text-emerald-950">
            {wallet?.green_credits || 0}
          </p>
          <p className="mt-1 text-[11px] text-emerald-700">10 credits earned per kWh charged</p>
        </div>
      </div>

      {/* Add Money */}
      <section className="rounded-3xl border border-stone-200 bg-white p-6 shadow-xs space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-['Outfit'] text-lg font-bold text-stone-900">Add Money (Simulated)</h2>
            <p className="text-xs text-stone-500">Top up instantly in rupees; stored and billed in exact integer paise.</p>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          {[50, 100, 250, 500, 1000].map((amt) => (
            <Button
              key={amt}
              type="button"
              variant="outline"
              data-testid={`topup-preset-${amt}`}
              disabled={adding}
              onClick={() => handleTopup(amt)}
              className="rounded-full border-stone-200 px-4 text-xs font-semibold hover:border-emerald-300 hover:bg-emerald-50 hover:text-emerald-800"
            >
              <Plus size={12} className="mr-1" /> ₹{amt}
            </Button>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleTopup(topupAmount);
          }}
          className="flex flex-wrap items-end gap-3 pt-1"
        >
          <div className="min-w-[180px] flex-1 max-w-xs space-y-1">
            <Label htmlFor="custom-topup" className="text-xs font-semibold text-stone-700">
              Custom Amount (₹)
            </Label>
            <Input
              id="custom-topup"
              data-testid="custom-topup-input"
              type="number"
              min="1"
              max="20000"
              step="1"
              value={topupAmount}
              onChange={(e) => setTopupAmount(e.target.value)}
              className="h-10 rounded-xl"
            />
          </div>
          <Button
            type="submit"
            data-testid="topup-submit"
            disabled={adding}
            className="h-10 rounded-xl bg-emerald-600 px-6 font-semibold text-white hover:bg-emerald-700"
          >
            {adding ? "Adding…" : `Add ₹${Number(topupAmount || 0).toFixed(0)}`}
          </Button>
        </form>
      </section>

      {/* Activity Ledger */}
      <section className="rounded-3xl border border-stone-200 bg-white p-6 shadow-xs space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="font-['Outfit'] text-lg font-bold text-stone-900">Recent Wallet Activity</h2>
          <span className="text-xs text-stone-500">{wallet?.transactions?.length || 0} entries</span>
        </div>

        {!wallet?.transactions || wallet.transactions.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-stone-200 p-8 text-center text-sm text-stone-500">
            No wallet transactions yet. Add ₹100 above to start charging with live per-kWh billing.
          </div>
        ) : (
          <div className="divide-y divide-stone-100">
            {wallet.transactions.map((tx) => {
              const badge = TX_BADGE[tx.tx_type] || { label: tx.tx_type, cls: "bg-stone-100 text-stone-700" };
              const isCredit = tx.direction === "credit";
              const isInfo = tx.direction === "hold" || tx.direction === "info";
              const clickable = tx.tx_type === "charge";
              return (
                <button
                  key={tx.tx_id}
                  type="button"
                  disabled={!clickable}
                  onClick={() => clickable && setSelectedTx(tx)}
                  className={`flex w-full items-center justify-between gap-3 py-3.5 text-left transition-colors ${
                    clickable ? "cursor-pointer rounded-xl px-2 hover:bg-stone-50" : "cursor-default px-2"
                  }`}
                >
                  <div className="flex min-w-0 items-start gap-3">
                    <span
                      className={`mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-xl ${
                        isCredit
                          ? "bg-emerald-50 text-emerald-700"
                          : isInfo
                          ? "bg-amber-50 text-amber-700"
                          : "bg-stone-100 text-stone-800"
                      }`}
                    >
                      {isCredit ? <ArrowDownLeft size={15} /> : isInfo ? <Lock size={14} /> : <ArrowUpRight size={15} />}
                    </span>
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="truncate text-sm font-semibold text-stone-900">
                          {tx.in_progress
                            ? `Charging at ${tx.station_name || "Station"}`
                            : tx.description}
                        </p>
                        <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${badge.cls}`}>
                          {tx.in_progress ? "In progress" : badge.label}
                        </span>
                      </div>
                      <p className="mt-0.5 text-xs text-stone-500">
                        {new Date(tx.created_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}
                        {" · "}Balance after: {formatINR(tx.balance_after_paise)}
                      </p>
                    </div>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <span
                      className={`font-['Outfit'] text-sm font-bold ${
                        isCredit ? "text-emerald-700" : isInfo ? "text-amber-700" : "text-stone-900"
                      }`}
                    >
                      {isCredit ? "+" : isInfo ? "" : "-"}{formatINR(tx.amount_paise)}
                    </span>
                    {clickable && <ChevronRight size={15} className="text-stone-400" />}
                  </div>
                </button>
              );
            })}
          </div>
        )}
      </section>

      {/* Session Charge Breakdown Modal */}
      <Dialog open={Boolean(selectedTx)} onOpenChange={(o) => !o && setSelectedTx(null)}>
        <DialogContent data-testid="wallet-tx-breakdown" className="max-h-[88vh] overflow-y-auto sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="font-['Outfit'] text-xl font-bold text-stone-900">
              {selectedTx?.station_name || "Charging Breakdown"}
            </DialogTitle>
            <DialogDescription className="text-xs text-stone-500">
              Session {selectedTx?.session_id} · Status: {selectedTx?.display_status}
            </DialogDescription>
          </DialogHeader>
          {selectedTx && (
            <div className="space-y-4 text-sm">
              <div className="grid grid-cols-2 gap-2.5 rounded-2xl border border-stone-200 bg-stone-50 p-4">
                <div>
                  <p className="text-[10px] font-semibold uppercase text-stone-500">Total Billed</p>
                  <p className="font-['Outfit'] text-lg font-bold text-stone-900">{formatINR(selectedTx.amount_paise)}</p>
                </div>
                <div>
                  <p className="text-[10px] font-semibold uppercase text-stone-500">Energy</p>
                  <p className="font-['Outfit'] text-lg font-bold text-stone-900">
                    {Number(selectedTx.kwh_delivered || selectedTx.kwh_metered || selectedTx.metadata?.kwh || 0).toFixed(3)} kWh
                  </p>
                </div>
                {selectedTx.co2_saved_kg > 0 && (
                  <div>
                    <p className="text-[10px] font-semibold uppercase text-stone-500">CO₂ Saved (est.)</p>
                    <p className="font-semibold text-emerald-700">{selectedTx.co2_saved_kg} kg</p>
                  </div>
                )}
                {selectedTx.green_credits_awarded > 0 && (
                  <div>
                    <p className="text-[10px] font-semibold uppercase text-stone-500">Green Credits</p>
                    <p className="font-semibold text-emerald-700">+{selectedTx.green_credits_awarded}</p>
                  </div>
                )}
              </div>

              {selectedTx.ledger && selectedTx.ledger.length > 0 && (
                <div className="space-y-1.5">
                  <p className="text-xs font-semibold text-stone-700">Per-Minute Metering Ledger</p>
                  <div className="max-h-48 overflow-y-auto rounded-xl border border-stone-200 divide-y divide-stone-100 text-xs">
                    {selectedTx.ledger.map((row) => (
                      <div key={row.minute_bucket} className="flex items-center justify-between px-3 py-2">
                        <span className="text-stone-600">
                          Minute {row.minute_bucket + 1} ({row.tick_count} ticks)
                        </span>
                        <span className="font-medium text-stone-800">
                          {Number(row.kwh_delta).toFixed(4)} kWh · {formatINR(row.amount_paise)}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {selectedTx.in_progress && (
                <Link to={`/session/${selectedTx.session_id}`}>
                  <Button className="w-full rounded-xl bg-emerald-600 text-white hover:bg-emerald-700">
                    <BatteryCharging size={15} className="mr-1.5" /> Open Live Session
                  </Button>
                </Link>
              )}
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setSelectedTx(null)} className="rounded-xl">
              Close
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </main>
  );
}
