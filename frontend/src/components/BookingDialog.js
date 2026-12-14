import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { CheckCircle2, Clock, KeyRound, Phone, RefreshCw, Share2, XCircle } from "lucide-react";
import { bookSlot, fetchBookingById } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { toast } from "sonner";

const BookingDialog = ({ open, onOpenChange, station, battery, required }) => {
  const { user, openLoginModal } = useAuth();
  const [form, setForm] = useState({ name: "", phone: "", expected_arrival: "18:00" });
  const [submitting, setSubmitting] = useState(false);
  const [confirmation, setConfirmation] = useState(null);
  const [secondsLeft, setSecondsLeft] = useState(120);

  const isHost = station?.station_type === "host";

  useEffect(() => {
    if (open && user) {
      setForm((f) => ({
        ...f,
        name: f.name || user.name || "",
        phone: f.phone || user.phone || "",
      }));
    }
  }, [open, user]);

  const reset = () => {
    setConfirmation(null);
    setSecondsLeft(120);
    setForm({ name: user?.name || "", phone: user?.phone || "", expected_arrival: "18:00" });
  };

  const refreshPending = async (bookingId) => {
    try {
      const updated = await fetchBookingById(bookingId);
      setConfirmation(updated);
      if (typeof updated.seconds_remaining === "number") {
        setSecondsLeft(updated.seconds_remaining);
      }
      if (updated.status === "ACCEPTED") {
        toast.success("Host accepted your request! Phone number revealed.");
      } else if (updated.status === "DECLINED") {
        toast.error("Host declined the request.");
      } else if (updated.status === "EXPIRED") {
        toast.error("Request expired after 2 minutes.");
      }
    } catch {
      // Ignore transient poll errors
    }
  };

  useEffect(() => {
    if (!open || !confirmation || confirmation.status !== "PENDING") return undefined;
    const poll = setInterval(() => refreshPending(confirmation.booking_id), 3000);
    const tick = setInterval(() => setSecondsLeft((s) => Math.max(0, s - 1)), 1000);
    return () => {
      clearInterval(poll);
      clearInterval(tick);
    };
  }, [open, confirmation?.booking_id, confirmation?.status]);

  const submit = async () => {
    if (!station) return;
    if (!user) {
      openLoginModal("Sign in with Google to reserve or request a charging bay");
      return;
    }
    if (!form.name.trim() || !form.phone.trim()) {
      toast.error("Please enter your name and phone");
      return;
    }
    setSubmitting(true);
    try {
      const res = await bookSlot({
        station_id: station.station_id,
        name: form.name.trim(),
        phone: form.phone.trim(),
        expected_arrival: form.expected_arrival,
        required_charge: required,
        battery_level: battery,
        is_rescue: Boolean(station.last_resort_rescue),
      });
      setConfirmation(res);
      setSecondsLeft(res.seconds_remaining ?? 120);
      toast.success(isHost ? "Request sent to host! Waiting for acceptance." : "Slot booked successfully");
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Booking failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleOpenChange = (next) => {
    if (!next) reset();
    onOpenChange(next);
  };

  const mm = String(Math.floor(secondsLeft / 60)).padStart(2, "0");
  const ss = String(secondsLeft % 60).padStart(2, "0");

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent data-testid="booking-dialog" className="max-h-[90vh] overflow-y-auto sm:max-w-md">
        {!confirmation ? (
          <>
            <DialogHeader>
              <DialogTitle className="font-['Outfit'] text-2xl font-bold tracking-tight text-stone-900">
                {isHost ? "Request Host Charging Slot" : "Reserve Charging Bay"}
              </DialogTitle>
              <DialogDescription className="text-stone-600 text-sm">
                {isHost ? (
                  <>Send a 2-minute slot request to <span className="font-semibold text-stone-900">{station?.name}</span> (₹{station?.price_per_kwh}/kWh).</>
                ) : (
                  <>Lock in your charging slot at <span className="font-semibold text-stone-900">{station?.name}</span> before departure.</>
                )}
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-4 py-2">
              <div>
                <Label htmlFor="name" className="text-xs font-semibold text-stone-700">Driver Full Name</Label>
                <Input id="name" data-testid="booking-name" value={form.name} onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))} placeholder="Alex Driver" className="mt-1.5 h-11 rounded-xl border-stone-200" />
              </div>
              <div>
                <Label htmlFor="phone" className="text-xs font-semibold text-stone-700">Phone / WhatsApp Number</Label>
                <Input id="phone" data-testid="booking-phone" value={form.phone} onChange={(e) => setForm((f) => ({ ...f, phone: e.target.value }))} placeholder="+91 98765 43210" className="mt-1.5 h-11 rounded-xl border-stone-200" />
              </div>
              <div>
                <Label htmlFor="arrival" className="text-xs font-semibold text-stone-700">Estimated Arrival Time</Label>
                <Input id="arrival" data-testid="booking-arrival" type="time" value={form.expected_arrival} onChange={(e) => setForm((f) => ({ ...f, expected_arrival: e.target.value }))} className="mt-1.5 h-11 rounded-xl border-stone-200" />
              </div>
            </div>
            <DialogFooter className="gap-2 sm:gap-0">
              <Button variant="ghost" onClick={() => handleOpenChange(false)} className="rounded-xl text-stone-600" data-testid="booking-cancel">Cancel</Button>
              <Button
                data-testid="booking-submit"
                onClick={submit}
                disabled={submitting}
                className={`rounded-xl px-6 text-white font-semibold shadow-xs ${
                  isHost ? "bg-orange-600 hover:bg-orange-700" : "bg-emerald-600 hover:bg-emerald-700"
                }`}
              >
                {submitting ? "Sending…" : isHost ? "Request Slot" : "Confirm Reservation"}
              </Button>
            </DialogFooter>
          </>
        ) : confirmation.status === "PENDING" ? (
          <>
            <div className="flex flex-col items-center py-4 text-center">
              <span className="grid h-12 w-12 place-items-center rounded-full bg-amber-100 text-amber-700 animate-pulse">
                <Clock size={26} />
              </span>
              <DialogTitle className="mt-3 font-['Outfit'] text-2xl font-bold tracking-tight text-stone-900">Waiting for Host</DialogTitle>
              <p className="mt-1 text-sm text-stone-600">
                Request sent to <span className="font-semibold text-stone-900">{confirmation.station_name}</span>. Host has <span className="font-bold text-amber-700">{mm}:{ss}</span> to accept.
              </p>
              <div className="mt-4 w-full space-y-2 rounded-2xl border border-amber-200 bg-amber-50/70 p-4 text-left">
                <Row label="Status" value="PENDING HOST ACCEPTANCE" />
                <Row label="Reference" value={confirmation.booking_id.slice(0, 8)} />
              </div>
            </div>
            <DialogFooter className="flex-col gap-2 sm:flex-row">
              <Button variant="outline" onClick={() => refreshPending(confirmation.booking_id)} className="rounded-xl border-stone-200">
                <RefreshCw size={14} className="mr-1.5" /> Refresh
              </Button>
              <Link to="/bookings">
                <Button onClick={() => handleOpenChange(false)} className="w-full rounded-xl bg-stone-900 px-6 text-white hover:bg-stone-800">
                  Track in Bookings
                </Button>
              </Link>
            </DialogFooter>
          </>
        ) : confirmation.status === "DECLINED" || confirmation.status === "EXPIRED" ? (
          <>
            <div className="flex flex-col items-center py-4 text-center">
              <span className="grid h-12 w-12 place-items-center rounded-full bg-red-100 text-red-700">
                <XCircle size={26} />
              </span>
              <DialogTitle className="mt-3 font-['Outfit'] text-2xl font-bold tracking-tight text-stone-900">
                Request {confirmation.status === "EXPIRED" ? "Expired" : "Declined"}
              </DialogTitle>
              <p className="mt-1 text-sm text-stone-600">Please pick another nearby station on the dashboard.</p>
            </div>
            <DialogFooter>
              <Button onClick={() => handleOpenChange(false)} className="w-full rounded-xl bg-stone-900 text-white">Close</Button>
            </DialogFooter>
          </>
        ) : (
          <>
            <div className="flex flex-col items-center py-4">
              <span className="grid h-12 w-12 place-items-center rounded-full bg-emerald-100 text-emerald-700">
                <CheckCircle2 size={26} />
              </span>
              <DialogTitle className="mt-3 font-['Outfit'] text-2xl font-bold tracking-tight text-stone-900">
                {confirmation.status === "ACCEPTED" ? "Host Accepted!" : "Slot Confirmed"}
              </DialogTitle>
              <p className="mt-1 text-center text-sm font-medium text-stone-600">{confirmation.station_name}</p>
              <div data-testid="booking-confirmation" className="mt-4 w-full space-y-2.5 rounded-2xl bg-emerald-50/70 p-4 border border-emerald-600/20">
                <Row label="Allocated Bay" value={`Slot #${confirmation.slot_number}`} />
                <Row label="Reservation Start" value={new Date(confirmation.start_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} />
                <Row label="Estimated Departure" value={new Date(confirmation.end_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} />
                <Row label="Booking Reference" value={confirmation.booking_id.slice(0, 8)} />
                {confirmation.activation_code && (
                  <div className="flex items-center justify-between border-t border-emerald-200/70 pt-2">
                    <span className="flex items-center gap-1 text-xs font-bold uppercase tracking-[0.15em] text-green-800">
                      <KeyRound size={12} /> 6-Digit Activation Code
                    </span>
                    <span data-testid="booking-activation-code" className="font-mono text-base font-extrabold tracking-[0.2em] text-green-950">
                      {confirmation.activation_code}
                    </span>
                  </div>
                )}
                {confirmation.host_phone && (
                  <div className="flex items-center justify-between border-t border-emerald-200/70 pt-2">
                    <span className="flex items-center gap-1 text-xs font-bold uppercase tracking-[0.15em] text-green-800">
                      <Phone size={12} /> Host Phone
                    </span>
                    <span className="font-['Outfit'] text-sm font-bold text-green-950">{confirmation.host_phone}</span>
                  </div>
                )}
              </div>
            </div>
            <DialogFooter className="flex-col gap-2 sm:flex-row">
              <Button variant="outline" onClick={() => handleOpenChange(false)} className="rounded-xl border-stone-200" data-testid="booking-close">Close</Button>
              <Button
                variant="outline"
                data-testid="booking-whatsapp"
                onClick={() => {
                  const msg = encodeURIComponent(
                    `🔋 VoltRoute booking confirmed!\n\nStation: ${confirmation.station_name}\nSlot: #${confirmation.slot_number}\nStart: ${new Date(confirmation.start_time).toLocaleString()}\nEnd: ${new Date(confirmation.end_time).toLocaleString()}\nBooking ID: ${confirmation.booking_id.slice(0, 8)}`
                  );
                  window.open(`https://wa.me/?text=${msg}`, "_blank", "noopener,noreferrer");
                }}
                className="rounded-xl border-emerald-600 text-emerald-700 hover:bg-emerald-50 font-semibold"
              >
                <Share2 size={14} className="mr-1.5" /> Share via WhatsApp
              </Button>
              <Link to={confirmation.activation_code ? `/session?bookingId=${confirmation.booking_id}&code=${confirmation.activation_code}` : "/bookings"}>
                <Button onClick={() => handleOpenChange(false)} data-testid="booking-view-all" className="w-full rounded-xl bg-emerald-600 px-6 text-white hover:bg-emerald-700 font-semibold shadow-xs">
                  {confirmation.activation_code ? "Activate Charger Now" : "View all bookings"}
                </Button>
              </Link>
            </DialogFooter>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
};

const Row = ({ label, value }) => (
  <div className="flex items-center justify-between">
    <span className="text-xs font-bold uppercase tracking-[0.15em] text-green-800">{label}</span>
    <span className="font-['Outfit'] text-sm font-semibold text-green-950">{value}</span>
  </div>
);

export default BookingDialog;
