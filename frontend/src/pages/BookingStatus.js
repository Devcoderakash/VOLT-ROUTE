import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  BatteryCharging, Calendar, CheckCircle2, Clock, ExternalLink, IndianRupee,
  KeyRound, Phone, RefreshCw, Star, Trash2, User, Zap,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { cancelBooking, fetchBookings, getSessionPayLink, rateStation } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { toast } from "sonner";

const formatTime = (iso) => {
  if (!iso) return "—";
  try {
    const d = new Date(iso);
    if (isNaN(d.getTime())) return iso;
    return d.toLocaleString("en-US", { hour: "2-digit", minute: "2-digit", day: "2-digit", month: "short" });
  } catch { return iso; }
};

const STATUS_BADGE = {
  CONFIRMED: "bg-emerald-50 text-emerald-800 ring-1 ring-emerald-600/30",
  ACCEPTED: "bg-emerald-50 text-emerald-800 ring-1 ring-emerald-600/30",
  CHARGING: "bg-blue-50 text-blue-800 ring-1 ring-blue-600/30",
  COMPLETED: "bg-emerald-600 text-white",
  PENDING: "bg-amber-50 text-amber-800 ring-1 ring-amber-600/30",
  DECLINED: "bg-red-50 text-red-700 ring-1 ring-red-200",
  EXPIRED: "bg-stone-100 text-stone-600",
  CANCELLED: "bg-stone-100 text-stone-600",
};

const BookingStatus = () => {
  const { user, loading: authLoading, openLoginModal } = useAuth();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [payInfo, setPayInfo] = useState(null);
  const [rateTarget, setRateTarget] = useState(null);
  const [ratingVal, setRatingVal] = useState(5);
  const [ratingComment, setRatingComment] = useState("");
  const [ratingSubmitting, setRatingSubmitting] = useState(false);

  const load = async (silent = false) => {
    if (!user) {
      setItems([]);
      setLoading(false);
      return;
    }
    if (!silent) setLoading(true);
    try { setItems(await fetchBookings()); }
    catch { if (!silent) toast.error("Failed to load bookings"); }
    finally { if (!silent) setLoading(false); }
  };

  useEffect(() => {
    if (!authLoading) load();
  }, [user, authLoading]);

  useEffect(() => {
    const hasActive = items.some((b) => ["PENDING", "ACCEPTED", "CHARGING"].includes(b.status));
    if (!hasActive) return undefined;
    const id = setInterval(() => load(true), 5000);
    return () => clearInterval(id);
  }, [items]);

  const onCancel = async (id) => {
    try { await cancelBooking(id); toast.success("Booking cancelled successfully"); load(); }
    catch (e) { toast.error(e?.response?.data?.detail || "Cancellation could not be completed"); }
  };

  const onPayUpi = async (b) => {
    try {
      const res = await getSessionPayLink(b.session_id || b.booking_id);
      setPayInfo({ ...res, booking: b });
      window.location.href = res.upi_link;
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Could not generate UPI link");
    }
  };

  const submitRating = async () => {
    if (!rateTarget) return;
    setRatingSubmitting(true);
    try {
      await rateStation(rateTarget.station_id, {
        rating: ratingVal,
        comment: ratingComment.trim() || null,
        booking_id: rateTarget.booking_id,
      });
      toast.success("Thanks for rating this host!");
      setRateTarget(null);
      setRatingVal(5);
      setRatingComment("");
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Could not submit rating");
    } finally {
      setRatingSubmitting(false);
    }
  };

  return (
    <main data-testid="bookings-page" className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4 border-b border-stone-200/80 pb-6">
        <div>
          <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-800 ring-1 ring-emerald-600/20">
            Live Session Records
          </span>
          <h1 className="mt-2 font-['Outfit'] text-3xl font-bold tracking-tight text-stone-900 sm:text-4xl">Charging Slot Reservations</h1>
          <p className="mt-1.5 text-sm text-stone-600 max-w-xl">
            Track public bookings and peer-to-peer host requests, pay via UPI on completion, and rate hosts.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" onClick={() => load()} className="rounded-full border-stone-200 text-xs font-semibold">
            <RefreshCw size={13} className="mr-1.5" /> Refresh
          </Button>
          <Link to="/dashboard" data-testid="book-new-link" className="rounded-full bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-emerald-700 transition-colors">
            Book another slot
          </Link>
        </div>
      </div>

      {!authLoading && !user && (
        <div className="rounded-2xl border border-stone-200 bg-white p-10 text-center shadow-xs">
          <p className="font-['Outfit'] text-xl font-bold text-stone-900">Sign in to view your bookings</p>
          <p className="mx-auto mt-1.5 max-w-md text-sm text-stone-500">
            Your charging reservations, UPI payments, and host phone numbers are private to your Google account.
          </p>
          <div className="mt-5 flex flex-wrap justify-center gap-3">
            <Button onClick={() => openLoginModal("Sign in with Google to view your charging reservations")} className="rounded-full bg-emerald-600 px-6 text-white hover:bg-emerald-700">
              Sign in with Google
            </Button>
          </div>
          <p className="mt-4 text-[11px] text-stone-400">
            <Link to="/privacy" className="underline">Privacy Policy</Link> · <Link to="/terms" className="underline">Terms</Link>
          </p>
        </div>
      )}

      {(authLoading || (user && loading)) && <div className="grid place-items-center rounded-2xl border border-stone-200/90 bg-white py-16 text-sm text-stone-500 font-medium">Loading session reservations…</div>}

      {user && !loading && items.length === 0 && (
        <div data-testid="bookings-empty" className="rounded-2xl border border-dashed border-stone-300 bg-white p-12 text-center">
          <div className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-stone-100 text-stone-500">
            <Calendar size={22} />
          </div>
          <p className="mt-4 font-['Outfit'] text-xl font-bold text-stone-900">No active bookings</p>
          <p className="mx-auto mt-1 max-w-sm text-sm text-stone-500">
            You haven't reserved any charging slots yet. Launch the dashboard to find the best station.
          </p>
          <Link to="/dashboard" className="mt-5 inline-block rounded-full bg-stone-900 px-6 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-stone-800 transition-colors">
            Go to dashboard
          </Link>
        </div>
      )}

      <div className="space-y-4">
        {items.map((b) => (
          <div key={b.booking_id} data-testid={`booking-${b.booking_id}`} className="rounded-2xl border border-stone-200/90 bg-white p-5 shadow-xs transition-shadow hover:shadow-sm sm:p-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-md bg-emerald-50 px-2 py-0.5 text-xs font-bold text-emerald-800 ring-1 ring-emerald-600/20">
                    Slot #{b.slot_number}
                  </span>
                  {b.station_type === "host" && (
                    <span className="rounded-md bg-orange-50 px-2 py-0.5 text-xs font-bold text-orange-800 ring-1 ring-orange-600/20">
                      Host Station
                    </span>
                  )}
                  <span className="text-xs text-stone-400 font-mono">ID {b.station_id}</span>
                </div>
                <h3 className="mt-2 font-['Outfit'] text-xl font-bold text-stone-900">{b.station_name}</h3>
                <p className="text-xs text-stone-500">Booking Reference: <span className="font-mono text-stone-700">{b.booking_id}</span></p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <span className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${STATUS_BADGE[b.status] || "bg-stone-100 text-stone-600"}`}>
                  <CheckCircle2 size={13} />
                  {b.status}
                  {b.status === "PENDING" && typeof b.seconds_remaining === "number" ? ` (${b.seconds_remaining}s)` : ""}
                </span>

                {["CONFIRMED", "ACCEPTED"].includes(b.status) && b.activation_code && (
                  <Link
                    to={`/session?bookingId=${b.booking_id}&code=${b.activation_code}`}
                    data-testid={`activate-link-${b.booking_id}`}
                    className="inline-flex items-center gap-1.5 rounded-full bg-emerald-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                  >
                    <KeyRound size={12} /> Activate ({b.activation_code})
                  </Link>
                )}

                {b.status === "CHARGING" && (
                  <Link
                    to={`/session/${b.session_id || b.booking_id}`}
                    data-testid={`live-link-${b.booking_id}`}
                    className="inline-flex items-center gap-1.5 rounded-full bg-blue-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
                  >
                    <BatteryCharging size={13} /> Live Session
                  </Link>
                )}

                {["CONFIRMED", "PENDING", "ACCEPTED"].includes(b.status) && (
                  <Button variant="ghost" size="sm" data-testid={`cancel-${b.booking_id}`} onClick={() => onCancel(b.booking_id)}
                    className="rounded-full text-red-600 hover:bg-red-50 hover:text-red-700 text-xs font-medium">
                    <Trash2 size={13} className="mr-1" /> Cancel
                  </Button>
                )}

                {b.status === "COMPLETED" && b.station_type === "host" && (
                  <>
                    {b.payment_status === "PAID_WALLET" ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800">
                        Paid via Wallet (₹{Number(b.amount || 0).toFixed(2)})
                      </span>
                    ) : (
                      <Button size="sm" data-testid={`pay-${b.booking_id}`} onClick={() => onPayUpi(b)}
                        className="rounded-full bg-emerald-600 px-4 text-xs font-semibold text-white hover:bg-emerald-700">
                        <IndianRupee size={13} className="mr-1" /> Pay via UPI (₹{Number(b.amount || 0).toFixed(2)})
                      </Button>
                    )}
                    <Button size="sm" variant="outline" data-testid={`rate-${b.booking_id}`} onClick={() => setRateTarget(b)}
                      className="rounded-full border-amber-300 text-xs font-semibold text-amber-800 hover:bg-amber-50">
                      <Star size={13} className="mr-1 fill-amber-400 text-amber-500" /> Rate Host
                    </Button>
                  </>
                )}
              </div>
            </div>

            <div className="mt-5 grid gap-3 sm:grid-cols-4">
              <Detail icon={<User size={13} />} label="Driver Name" value={b.name} />
              <Detail icon={<Phone size={13} />} label="Driver Phone" value={b.phone} />
              <Detail icon={<Clock size={13} />} label="Arrival Window" value={formatTime(b.start_time)} />
              <Detail icon={<Clock size={13} />} label="Departure Est." value={formatTime(b.end_time)} />
            </div>

            {(b.host_phone || b.status === "COMPLETED") && (
              <div className="mt-3 flex flex-wrap items-center gap-4 rounded-xl border border-stone-200/80 bg-stone-50/70 px-4 py-2.5 text-xs">
                {b.host_phone && (
                  <span className="inline-flex items-center gap-1.5 font-semibold text-stone-900" data-testid={`host-phone-${b.booking_id}`}>
                    <Phone size={13} className="text-emerald-600" /> Host Contact: {b.host_phone}
                  </span>
                )}
                {b.status === "COMPLETED" && (
                  <span className="inline-flex items-center gap-1.5 font-semibold text-emerald-800">
                    <Zap size={13} /> Delivered: {b.kwh_delivered} kWh · Bill: ₹{Number(b.amount || 0).toFixed(2)}
                  </span>
                )}
              </div>
            )}
          </div>
        ))}
      </div>

      {/* UPI Payment Modal */}
      <Dialog open={Boolean(payInfo)} onOpenChange={(o) => !o && setPayInfo(null)}>
        <DialogContent data-testid="upi-pay-dialog" className="max-h-[90vh] overflow-y-auto sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="font-['Outfit'] text-2xl font-bold text-stone-900">Pay Host via UPI</DialogTitle>
          </DialogHeader>
          {payInfo && (
            <div className="space-y-4 py-2 text-sm">
              <div className="rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4 space-y-1.5">
                <p className="text-xs font-bold uppercase tracking-wider text-emerald-800">{payInfo.station_name}</p>
                <p className="font-['Outfit'] text-3xl font-bold text-stone-900">₹{Number(payInfo.amount).toFixed(2)}</p>
                <p className="text-xs text-stone-600">Payable to {payInfo.host_name} ({payInfo.kwh_delivered} kWh delivered)</p>
              </div>
              <a
                href={payInfo.upi_link}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 px-4 py-3 text-sm font-semibold text-white hover:bg-emerald-700"
              >
                <ExternalLink size={15} /> Open UPI App
              </a>
              <p className="break-all rounded-xl bg-stone-100 p-2.5 font-mono text-[11px] text-stone-600">{payInfo.upi_link}</p>
            </div>
          )}
          <DialogFooter>
            <Button
              onClick={() => {
                const target = payInfo?.booking;
                setPayInfo(null);
                if (target) setRateTarget(target);
              }}
              className="w-full rounded-xl bg-stone-900 text-white"
            >
              Payment Done · Rate Host
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Rating Dialog */}
      <Dialog open={Boolean(rateTarget)} onOpenChange={(o) => !o && setRateTarget(null)}>
        <DialogContent data-testid="rate-dialog" className="max-h-[90vh] overflow-y-auto sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="font-['Outfit'] text-xl font-bold text-stone-900">Rate {rateTarget?.station_name}</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-2">
            <div>
              <Label className="text-xs font-semibold text-stone-700">Your Rating</Label>
              <div className="mt-2 flex gap-2">
                {[1, 2, 3, 4, 5].map((star) => (
                  <button
                    key={star}
                    type="button"
                    data-testid={`star-${star}`}
                    onClick={() => setRatingVal(star)}
                    className={`rounded-xl border p-2.5 transition-colors ${
                      ratingVal >= star ? "border-amber-300 bg-amber-50 text-amber-500" : "border-stone-200 bg-white text-stone-300"
                    }`}
                  >
                    <Star size={20} className={ratingVal >= star ? "fill-amber-400" : ""} />
                  </button>
                ))}
              </div>
            </div>
            <div>
              <Label className="text-xs font-semibold text-stone-700">Optional Comment</Label>
              <Input
                data-testid="rate-comment"
                placeholder="Helpful host, clean parking, accurate kW…"
                value={ratingComment}
                onChange={(e) => setRatingComment(e.target.value)}
                className="mt-1.5 h-10 rounded-xl"
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setRateTarget(null)} className="rounded-xl">Skip</Button>
            <Button data-testid="rate-submit" onClick={submitRating} disabled={ratingSubmitting} className="rounded-xl bg-emerald-600 text-white hover:bg-emerald-700">
              {ratingSubmitting ? "Saving…" : "Submit Rating"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </main>
  );
};

const Detail = ({ icon, label, value }) => (
  <div className="rounded-xl bg-stone-50/80 border border-stone-100 p-3">
    <div className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-stone-500">
      <span className="text-stone-400">{icon}</span> {label}
    </div>
    <p className="font-['Outfit'] text-sm font-semibold text-stone-900">{value}</p>
  </div>
);

export default BookingStatus;
