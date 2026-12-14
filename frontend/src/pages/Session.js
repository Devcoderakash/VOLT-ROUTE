import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  BatteryCharging,
  CheckCircle2,
  Clock,
  IndianRupee,
  KeyRound,
  Leaf,
  Lock,
  Plus,
  RefreshCw,
  Square,
  Star,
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
import {
  activateSession,
  fetchActiveSession,
  fetchBookings,
  fetchLiveSession,
  fetchWallet,
  rateStation,
  stopSession,
  topupWallet,
} from "@/lib/api";

const formatINR = (paise) => `₹${(Number(paise || 0) / 100).toFixed(2)}`;

const formatElapsed = (secs) => {
  const s = Math.max(0, Math.floor(Number(secs || 0)));
  const hh = Math.floor(s / 3600);
  const mm = Math.floor((s % 3600) / 60);
  const ss = s % 60;
  if (hh > 0) {
    return `${String(hh).padStart(2, "0")}:${String(mm).padStart(2, "0")}:${String(ss).padStart(2, "0")}`;
  }
  return `${String(mm).padStart(2, "0")}:${String(ss).padStart(2, "0")}`;
};

const STOP_REASON_LABELS = {
  driver_stop: "Stopped by driver",
  host_complete: "Completed by host",
  wallet_exhausted: "Charging stopped: wallet balance finished",
  target_kwh_reached: "Target energy reached",
  booking_window_ended: "Booking window ended",
  admin_force_stop: "Stopped by administrator",
};

export default function Session() {
  const { sessionId: routeSessionId } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { user, loading: authLoading, openLoginModal } = useAuth();

  const [session, setSession] = useState(null);
  const [wallet, setWallet] = useState(null);
  const [activatableBookings, setActivatableBookings] = useState([]);
  const [loading, setLoading] = useState(true);

  const [bookingIdInput, setBookingIdInput] = useState(searchParams.get("bookingId") || "");
  const [codeInput, setCodeInput] = useState(searchParams.get("code") || "");
  const [activating, setActivating] = useState(false);

  // Smooth client-side visual interpolation between server polls (server stays source of truth)
  const [displayBalancePaise, setDisplayBalancePaise] = useState(0);
  const [displayCostPaise, setDisplayCostPaise] = useState(0);
  const [displayElapsedSec, setDisplayElapsedSec] = useState(0);
  const syncedAtRef = useRef(Date.now());

  const [topupOpen, setTopupOpen] = useState(false);
  const [topupCustom, setTopupCustom] = useState("100");
  const [topupBusy, setTopupBusy] = useState(false);

  const [stopConfirmOpen, setStopConfirmOpen] = useState(false);
  const [stopping, setStopping] = useState(false);

  const [rateOpen, setRateOpen] = useState(false);
  const [ratingVal, setRatingVal] = useState(5);
  const [ratingComment, setRatingComment] = useState("");
  const [ratingBusy, setRatingBusy] = useState(false);
  const shownAutoStopRef = useRef(false);

  const applyServerSnapshot = useCallback((snap) => {
    setSession(snap);
    syncedAtRef.current = Date.now();
    if (snap) {
      setDisplayBalancePaise(snap.wallet_balance_paise ?? 0);
      setDisplayCostPaise(snap.cost_so_far_paise ?? 0);
      setDisplayElapsedSec(snap.elapsed_seconds ?? 0);
      if (snap.status === "COMPLETED" && snap.stop_reason === "wallet_exhausted" && !shownAutoStopRef.current) {
        shownAutoStopRef.current = true;
        toast.error("Charging stopped: wallet balance finished");
      }
    }
  }, []);

  const loadInitial = useCallback(async () => {
    if (!user) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const [wRes, bRes] = await Promise.all([
        fetchWallet().catch(() => null),
        fetchBookings().catch(() => []),
      ]);
      if (wRes) setWallet(wRes);
      setActivatableBookings(
        (bRes || []).filter((b) => ["CONFIRMED", "ACCEPTED", "CHARGING"].includes(b.status))
      );

      if (routeSessionId) {
        const snap = await fetchLiveSession(routeSessionId);
        applyServerSnapshot(snap);
      } else {
        const actRes = await fetchActiveSession();
        if (actRes?.session) {
          applyServerSnapshot(actRes.session);
        }
      }
    } catch (err) {
      if (routeSessionId) {
        toast.error(err?.response?.data?.detail || "Could not load session");
      }
    } finally {
      setLoading(false);
    }
  }, [user, routeSessionId, applyServerSnapshot]);

  useEffect(() => {
    if (!authLoading) {
      loadInitial();
    }
  }, [authLoading, loadInitial]);

  // Poll /live every 3 seconds while session is active
  useEffect(() => {
    if (!user || !session || session.status !== "CHARGING") return undefined;
    const pollId = setInterval(async () => {
      try {
        const fresh = await fetchLiveSession(session.session_id);
        applyServerSnapshot(fresh);
      } catch {
        // Ignore transient poll glitches cleanly
      }
    }, 3000);
    return () => clearInterval(pollId);
  }, [user, session?.session_id, session?.status, applyServerSnapshot]);

  // Smoothly interpolate visual counter between 3s polls (resyncs strictly to server snapshot)
  useEffect(() => {
    if (!session || session.status !== "CHARGING") return undefined;
    const ratePerSec = Number(session.rate_paise_per_second || 0);
    const id = setInterval(() => {
      const dtSec = Math.max(0, (Date.now() - syncedAtRef.current) / 1000);
      const delta = Math.round(ratePerSec * dtSec);
      setDisplayElapsedSec((session.elapsed_seconds || 0) + Math.floor(dtSec));
      setDisplayCostPaise((session.cost_so_far_paise || 0) + delta);
      setDisplayBalancePaise(Math.max(0, (session.wallet_balance_paise || 0) - delta));
    }, 1000);
    return () => clearInterval(id);
  }, [session]);

  const handleActivate = async (e) => {
    if (e) e.preventDefault();
    if (!bookingIdInput.trim() || !/^\d{6}$/.test(codeInput.trim())) {
      toast.error("Enter a valid Booking ID and 6-digit activation code");
      return;
    }
    setActivating(true);
    shownAutoStopRef.current = false;
    try {
      const started = await activateSession(bookingIdInput.trim(), codeInput.trim());
      applyServerSnapshot(started);
      toast.success("Charging activated! Live wallet metering started.");
      navigate(`/session/${started.session_id}`, { replace: true });
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Could not activate session");
    } finally {
      setActivating(false);
    }
  };

  const handleInlineTopup = async (rupeesVal) => {
    const num = Number(rupeesVal);
    if (!Number.isFinite(num) || num < 1 || num > 20000) {
      toast.error("Enter an amount between ₹1 and ₹20,000");
      return;
    }
    setTopupBusy(true);
    try {
      const res = await topupWallet(Math.round(num * 100));
      setWallet(res);
      if (session?.session_id && session.status === "CHARGING") {
        const fresh = await fetchLiveSession(session.session_id);
        applyServerSnapshot(fresh);
      }
      toast.success(`Added ₹${num.toFixed(0)} (Simulated, no real charge)`);
      setTopupOpen(false);
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Top-up failed");
    } finally {
      setTopupBusy(false);
    }
  };

  const handleStop = async () => {
    if (!session) return;
    setStopping(true);
    try {
      const settled = await stopSession(session.session_id);
      applyServerSnapshot(settled);
      setStopConfirmOpen(false);
      toast.success("Session stopped and settled cleanly");
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Could not stop session");
    } finally {
      setStopping(false);
    }
  };

  const submitRating = async () => {
    if (!session) return;
    setRatingBusy(true);
    try {
      await rateStation(session.station_id, {
        rating: ratingVal,
        comment: ratingComment.trim() || null,
        booking_id: session.booking_id,
      });
      toast.success("Thanks for rating!");
      setRateOpen(false);
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Could not save rating");
    } finally {
      setRatingBusy(false);
    }
  };

  if (!authLoading && !user) {
    return (
      <main data-testid="session-guest" className="mx-auto max-w-3xl px-4 py-12">
        <div className="rounded-3xl border border-stone-200 bg-white p-10 text-center shadow-xs">
          <Zap size={32} className="mx-auto text-emerald-600" />
          <h1 className="mt-3 font-['Outfit'] text-2xl font-bold text-stone-900">Sign in to start or monitor charging</h1>
          <p className="mx-auto mt-1.5 max-w-md text-sm text-stone-500">
            Activate a reserved bay with your 6-digit code and track live wallet deductions per kWh.
          </p>
          <Button
            onClick={() => openLoginModal("Sign in to activate or view live charging sessions")}
            className="mt-5 rounded-full bg-emerald-600 px-6 text-white hover:bg-emerald-700"
          >
            Sign in
          </Button>
        </div>
      </main>
    );
  }

  if (authLoading || loading) {
    return (
      <main className="mx-auto max-w-3xl px-4 py-8 space-y-4">
        <div className="h-44 animate-pulse rounded-3xl border border-stone-200 bg-white" />
      </main>
    );
  }

  const minsLeft = Number(session?.minutes_of_balance_left || 0);
  const progressPct = Math.min(100, Math.max(4, Math.round((minsLeft / 15) * 100)));

  return (
    <main data-testid="session-page" className="mx-auto max-w-3xl px-4 py-8 sm:px-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-stone-200/80 pb-4">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-800 ring-1 ring-emerald-600/20">
            <BatteryCharging size={12} /> Live Charging Console
          </span>
          <h1 className="mt-2 font-['Outfit'] text-3xl font-bold tracking-tight text-stone-900">
            {session ? session.station_name : "Activate Charger"}
          </h1>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to="/wallet"
            className="inline-flex items-center gap-1.5 rounded-full border border-stone-200 bg-white px-4 py-2 text-xs font-semibold text-stone-800 hover:bg-stone-50"
          >
            <WalletIcon size={13} className="text-emerald-600" />
            Wallet: {formatINR(session ? displayBalancePaise : wallet?.available_balance_paise)}
          </Link>
        </div>
      </div>

      {/* No active/loaded session -> Activation form */}
      {!session && (
        <section className="rounded-3xl border border-stone-200 bg-white p-6 shadow-xs space-y-5">
          <div>
            <h2 className="font-['Outfit'] text-xl font-bold text-stone-900">Enter Booking ID &amp; 6-Digit Code</h2>
            <p className="mt-1 text-xs text-stone-500">
              Your wallet requires at least {formatINR(wallet?.min_start_balance_paise || 2000)} to initiate a pre-auth hold and begin metering.
            </p>
          </div>

          {wallet && wallet.available_balance_paise < wallet.min_start_balance_paise && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
              <span>
                Low wallet balance ({formatINR(wallet.available_balance_paise)}). Add at least ₹20 before activating.
              </span>
              <Button size="sm" onClick={() => setTopupOpen(true)} className="rounded-xl bg-amber-600 text-white hover:bg-amber-700">
                <Plus size={13} className="mr-1" /> Add Money
              </Button>
            </div>
          )}

          {activatableBookings.length > 0 && (
            <div className="space-y-2">
              <p className="text-xs font-semibold uppercase tracking-wider text-stone-500">Your Ready Bookings</p>
              <div className="grid gap-2 sm:grid-cols-2">
                {activatableBookings.map((b) => (
                  <button
                    key={b.booking_id}
                    type="button"
                    onClick={() => {
                      if (b.status === "CHARGING" && b.session_id) {
                        navigate(`/session/${b.session_id}`);
                        return;
                      }
                      setBookingIdInput(b.booking_id);
                      if (b.activation_code) setCodeInput(b.activation_code);
                    }}
                    className="rounded-2xl border border-stone-200 bg-stone-50/70 p-3 text-left transition-colors hover:border-emerald-300 hover:bg-emerald-50/40"
                  >
                    <p className="text-sm font-bold text-stone-900">{b.station_name}</p>
                    <p className="mt-0.5 font-mono text-[11px] text-stone-600">
                      ID: {b.booking_id.slice(0, 12)}… · {b.activation_code ? `Code: ${b.activation_code}` : b.status}
                    </p>
                  </button>
                ))}
              </div>
            </div>
          )}

          <form onSubmit={handleActivate} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="activate-booking-id" className="text-xs font-semibold text-stone-700">
                  Booking ID
                </Label>
                <Input
                  id="activate-booking-id"
                  data-testid="activate-booking-id"
                  value={bookingIdInput}
                  onChange={(e) => setBookingIdInput(e.target.value)}
                  placeholder="Paste Booking ID"
                  className="h-11 rounded-xl font-mono text-xs"
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="activate-code" className="text-xs font-semibold text-stone-700">
                  6-Digit Activation Code
                </Label>
                <Input
                  id="activate-code"
                  data-testid="activate-code"
                  maxLength={6}
                  inputMode="numeric"
                  value={codeInput}
                  onChange={(e) => setCodeInput(e.target.value.replace(/\D/g, "").slice(0, 6))}
                  placeholder="6 digits (e.g. 482910)"
                  className="h-11 rounded-xl font-mono text-base tracking-[0.25em]"
                  required
                />
              </div>
            </div>
            <Button
              type="submit"
              data-testid="activate-submit"
              disabled={activating}
              className="h-11 w-full rounded-xl bg-emerald-600 font-semibold text-white hover:bg-emerald-700 sm:w-auto sm:px-8"
            >
              <KeyRound size={15} className="mr-1.5" />
              {activating ? "Activating…" : "Activate & Start Charging"}
            </Button>
          </form>
        </section>
      )}

      {/* ACTIVE SESSION LIVE CARD */}
      {session && session.status === "CHARGING" && (
        <section data-testid="live-session-card" className="space-y-4">
          {session.warning === "low_balance" && (
            <div
              data-testid="low-balance-banner"
              className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-red-300 bg-red-50 p-4 text-red-900"
            >
              <div className="flex items-start gap-2.5">
                <AlertTriangle size={18} className="mt-0.5 shrink-0 text-red-600" />
                <div>
                  <p className="text-sm font-bold">
                    {session.auto_stop_pending
                      ? "Low Balance: Auto-stop imminent unless topped up!"
                      : `Low Balance Warning (~${session.minutes_of_balance_left} min left)`}
                  </p>
                  <p className="text-xs text-red-700">
                    Add money now to keep charging uninterrupted. Balance will never go below ₹0.00.
                  </p>
                </div>
              </div>
              <Button
                size="sm"
                data-testid="low-balance-topup-btn"
                onClick={() => setTopupOpen(true)}
                className="rounded-xl bg-red-600 text-white hover:bg-red-700"
              >
                <Plus size={13} className="mr-1" /> Add Money
              </Button>
            </div>
          )}

          <div className="rounded-3xl border border-stone-200 bg-stone-950 p-6 text-white shadow-sm space-y-6">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/20 px-3 py-1 text-xs font-bold text-emerald-300 ring-1 ring-emerald-400/30">
                    <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-400" /> CHARGING LIVE
                  </span>
                  {session.is_estimated && (
                    <span
                      data-testid="meter-estimated-badge"
                      className="rounded-full bg-amber-500/20 px-2.5 py-1 text-[11px] font-semibold text-amber-200 ring-1 ring-amber-400/30"
                    >
                      {session.meter_label || "Estimated (demo metering)"}
                    </span>
                  )}
                </div>
                <p className="mt-2 text-xs text-stone-400">
                  Session {session.session_id} · Rate ₹{Number(session.price_per_kwh).toFixed(2)}/kWh · Effective {session.effective_kw} kW
                </p>
              </div>
              <div className="text-right">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-stone-400">Wallet Remaining</p>
                <p data-testid="live-wallet-balance" className="font-['Outfit'] text-3xl font-bold text-emerald-400 tabular-nums">
                  {formatINR(displayBalancePaise)}
                </p>
                <p className="text-[11px] text-stone-400">
                  <Lock size={10} className="mr-1 inline" /> Hold: {formatINR(session.hold_remaining_paise)}
                </p>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-3">
              <div className="rounded-2xl bg-white/5 p-3.5">
                <p className="flex items-center gap-1 text-[10px] font-semibold uppercase text-stone-400">
                  <Clock size={11} /> Elapsed
                </p>
                <p data-testid="live-elapsed" className="mt-1 font-['Outfit'] text-xl font-bold tabular-nums">
                  {formatElapsed(displayElapsedSec)}
                </p>
              </div>
              <div className="rounded-2xl bg-white/5 p-3.5">
                <p className="flex items-center gap-1 text-[10px] font-semibold uppercase text-stone-400">
                  <Zap size={11} /> Energy
                </p>
                <p data-testid="live-kwh" className="mt-1 font-['Outfit'] text-xl font-bold tabular-nums">
                  {Number(session.kwh_metered || 0).toFixed(3)} <span className="text-xs font-normal text-stone-400">kWh</span>
                </p>
              </div>
              <div className="rounded-2xl bg-white/5 p-3.5">
                <p className="flex items-center gap-1 text-[10px] font-semibold uppercase text-stone-400">
                  <IndianRupee size={11} /> Cost So Far
                </p>
                <p data-testid="live-cost" className="mt-1 font-['Outfit'] text-xl font-bold text-white tabular-nums">
                  {formatINR(displayCostPaise)}
                </p>
              </div>
            </div>

            {/* Balance left / time left progress bar */}
            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs text-stone-300">
                <span>Balance &amp; Time Left at Current Rate</span>
                <span className="font-semibold text-emerald-300">~{session.minutes_of_balance_left} min left</span>
              </div>
              <div className="h-2.5 w-full overflow-hidden rounded-full bg-white/10">
                <div
                  className={`h-full rounded-full transition-all duration-500 ${
                    session.warning === "low_balance" ? "bg-red-500" : "bg-emerald-500"
                  }`}
                  style={{ width: `${progressPct}%` }}
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              <Button
                type="button"
                variant="outline"
                data-testid="session-add-money-btn"
                onClick={() => setTopupOpen(true)}
                className="rounded-xl border-white/20 bg-white/10 text-white hover:bg-white/20"
              >
                <Plus size={14} className="mr-1.5" /> Add Money
              </Button>
              <Button
                type="button"
                variant="destructive"
                data-testid="session-stop-btn"
                onClick={() => setStopConfirmOpen(true)}
                className="rounded-xl px-6 font-semibold"
              >
                <Square size={13} className="mr-1.5 fill-current" /> Stop Charging
              </Button>
            </div>
          </div>
        </section>
      )}

      {/* COMPLETED SUMMARY CARD */}
      {session && session.status === "COMPLETED" && (
        <section data-testid="session-summary-card" className="rounded-3xl border border-stone-200 bg-white p-6 shadow-xs space-y-5">
          {session.stop_reason === "wallet_exhausted" && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-900">
              <div className="flex items-center gap-2 font-bold">
                <AlertTriangle size={18} className="text-red-600" />
                Charging stopped: wallet balance finished
              </div>
              <Button size="sm" onClick={() => setTopupOpen(true)} className="rounded-xl bg-red-600 text-white hover:bg-red-700">
                Top-up Wallet
              </Button>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <span className="grid h-11 w-11 place-items-center rounded-2xl bg-emerald-100 text-emerald-700">
                <CheckCircle2 size={24} />
              </span>
              <div>
                <h2 className="font-['Outfit'] text-2xl font-bold text-stone-900">Session Settled</h2>
                <p className="text-xs text-stone-500">
                  {STOP_REASON_LABELS[session.stop_reason] || session.stop_reason || "Completed"} ·{" "}
                  {session.is_estimated ? session.meter_label : "Meter verified"}
                </p>
              </div>
            </div>
            <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-800">
              {session.payment_status === "SHORTFALL_DUE" ? "Shortfall Due" : "Settled via Wallet"}
            </span>
          </div>

          <div className="grid gap-3 sm:grid-cols-3">
            <SummaryTile label="Energy Delivered" value={`${Number(session.kwh_delivered || 0).toFixed(3)} kWh`} />
            <SummaryTile label="Final Amount" value={formatINR(session.cost_so_far_paise)} />
            <SummaryTile label="Wallet Balance After" value={formatINR(session.balance_after_paise)} />
            {session.show_platform_fee && session.platform_fee_paise !== null && (
              <SummaryTile label="Platform Fee" value={formatINR(session.platform_fee_paise)} />
            )}
            <SummaryTile label="CO₂ Saved (est.)" value={`${session.co2_saved_kg} kg`} />
            <SummaryTile label="Green Credits Earned" value={`+${session.green_credits_awarded} credits`} highlight />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-stone-100 pt-4">
            <div className="flex flex-wrap gap-2">
              <Link to="/wallet">
                <Button variant="outline" className="rounded-xl text-xs font-semibold">
                  View Wallet History
                </Button>
              </Link>
              <Link to="/dashboard">
                <Button variant="ghost" className="rounded-xl text-xs font-semibold">
                  Find Next Charger
                </Button>
              </Link>
            </div>
            <Button
              data-testid="summary-rate-btn"
              onClick={() => setRateOpen(true)}
              className="rounded-xl bg-emerald-600 text-white hover:bg-emerald-700"
            >
              <Star size={14} className="mr-1.5" /> Rate Station
            </Button>
          </div>
        </section>
      )}

      {/* Inline Add Money Modal */}
      <Dialog open={topupOpen} onOpenChange={setTopupOpen}>
        <DialogContent data-testid="session-topup-modal" className="sm:max-w-sm">
          <DialogHeader>
            <DialogTitle className="font-['Outfit'] text-xl font-bold text-stone-900">Add Money to Wallet</DialogTitle>
            <DialogDescription className="text-xs text-stone-500">
              Simulated top-up updates your active session balance immediately and clears auto-stop warnings.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-3 py-1">
            <div className="flex flex-wrap gap-2">
              {[50, 100, 250, 500].map((amt) => (
                <Button
                  key={amt}
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={topupBusy}
                  onClick={() => handleInlineTopup(amt)}
                  className="rounded-full text-xs font-semibold"
                >
                  +₹{amt}
                </Button>
              ))}
            </div>
            <div className="flex gap-2">
              <Input
                type="number"
                min="1"
                max="20000"
                value={topupCustom}
                onChange={(e) => setTopupCustom(e.target.value)}
                className="rounded-xl"
              />
              <Button
                onClick={() => handleInlineTopup(topupCustom)}
                disabled={topupBusy}
                className="rounded-xl bg-emerald-600 text-white hover:bg-emerald-700"
              >
                {topupBusy ? "Adding…" : "Add"}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>

      {/* Stop Confirm Modal */}
      <Dialog open={stopConfirmOpen} onOpenChange={setStopConfirmOpen}>
        <DialogContent className="sm:max-w-sm">
          <DialogHeader>
            <DialogTitle className="font-['Outfit']">Stop Charging Session?</DialogTitle>
            <DialogDescription className="text-xs text-stone-500">
              Charging will end now, settle the exact final bill ({formatINR(displayCostPaise)}), release any unused hold, and credit your eco rewards.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="gap-2 sm:gap-0">
            <Button variant="outline" onClick={() => setStopConfirmOpen(false)} className="rounded-xl">
              Keep Charging
            </Button>
            <Button
              variant="destructive"
              data-testid="confirm-stop-session"
              disabled={stopping}
              onClick={handleStop}
              className="rounded-xl"
            >
              {stopping ? "Settling…" : "Stop & Settle"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Rating Modal */}
      <Dialog open={rateOpen} onOpenChange={setRateOpen}>
        <DialogContent className="sm:max-w-sm">
          <DialogHeader>
            <DialogTitle className="font-['Outfit']">Rate {session?.station_name}</DialogTitle>
          </DialogHeader>
          <div className="space-y-3 py-1">
            <div className="flex gap-2">
              {[1, 2, 3, 4, 5].map((star) => (
                <button
                  key={star}
                  type="button"
                  onClick={() => setRatingVal(star)}
                  className={`rounded-xl border p-2.5 ${
                    ratingVal >= star ? "border-amber-300 bg-amber-50 text-amber-500" : "border-stone-200 text-stone-300"
                  }`}
                >
                  <Star size={18} className={ratingVal >= star ? "fill-amber-400" : ""} />
                </button>
              ))}
            </div>
            <Input
              placeholder="Optional feedback..."
              value={ratingComment}
              onChange={(e) => setRatingComment(e.target.value)}
              className="rounded-xl"
            />
          </div>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setRateOpen(false)}>Skip</Button>
            <Button disabled={ratingBusy} onClick={submitRating} className="bg-emerald-600 text-white hover:bg-emerald-700">
              {ratingBusy ? "Saving…" : "Submit"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </main>
  );
}

function SummaryTile({ label, value, highlight = false }) {
  return (
    <div className={`rounded-2xl border p-4 ${highlight ? "border-emerald-200 bg-emerald-50/70" : "border-stone-100 bg-stone-50"}`}>
      <p className="text-[10px] font-semibold uppercase tracking-wider text-stone-500">{label}</p>
      <p className={`mt-1 font-['Outfit'] text-lg font-bold ${highlight ? "text-emerald-800" : "text-stone-900"}`}>{value}</p>
    </div>
  );
}
