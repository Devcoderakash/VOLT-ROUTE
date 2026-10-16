import { useState } from "react";
import { Link } from "react-router-dom";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { CheckCircle2, Share2 } from "lucide-react";
import { bookSlot } from "@/lib/api";
import { toast } from "sonner";

const BookingDialog = ({ open, onOpenChange, station, battery, required }) => {
  const [form, setForm] = useState({ name: "", phone: "", expected_arrival: "18:00" });
  const [submitting, setSubmitting] = useState(false);
  const [confirmation, setConfirmation] = useState(null);

  const reset = () => {
    setConfirmation(null);
    setForm({ name: "", phone: "", expected_arrival: "18:00" });
  };

  const submit = async () => {
    if (!station) return;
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
      });
      setConfirmation(res);
      toast.success("Slot booked successfully");
    } catch (e) {
      toast.error("Booking failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleOpenChange = (next) => {
    if (!next) reset();
    onOpenChange(next);
  };

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent data-testid="booking-dialog" className="sm:max-w-md">
        {!confirmation ? (
          <>
            <DialogHeader>
              <DialogTitle className="font-['Outfit'] text-2xl font-bold tracking-tight text-stone-900">Reserve Charging Bay</DialogTitle>
              <DialogDescription className="text-stone-600 text-sm">
                Lock in your charging slot at <span className="font-semibold text-stone-900">{station?.name}</span> before departure.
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
              <Button data-testid="booking-submit" onClick={submit} disabled={submitting} className="rounded-xl bg-emerald-600 px-6 text-white hover:bg-emerald-700 font-semibold shadow-xs">
                {submitting ? "Reserving slot…" : "Confirm Reservation"}
              </Button>
            </DialogFooter>
          </>
        ) : (
          <>
            <div className="flex flex-col items-center py-4">
              <span className="grid h-12 w-12 place-items-center rounded-full bg-emerald-100 text-emerald-700">
                <CheckCircle2 size={26} />
              </span>
              <DialogTitle className="mt-3 font-['Outfit'] text-2xl font-bold tracking-tight text-stone-900">Slot Confirmed</DialogTitle>
              <p className="mt-1 text-center text-sm font-medium text-stone-600">{confirmation.station_name}</p>
              <div data-testid="booking-confirmation" className="mt-4 w-full space-y-2.5 rounded-2xl bg-emerald-50/70 p-4 border border-emerald-600/20">
                <Row label="Allocated Bay" value={`Slot #${confirmation.slot_number}`} />
                <Row label="Reservation Start" value={new Date(confirmation.start_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} />
                <Row label="Estimated Departure" value={new Date(confirmation.end_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} />
                <Row label="Booking Reference" value={confirmation.booking_id.slice(0, 8)} />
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
              <Link to="/bookings">
                <Button onClick={() => handleOpenChange(false)} data-testid="booking-view-all" className="w-full rounded-xl bg-emerald-600 px-6 text-white hover:bg-emerald-700 font-semibold shadow-xs">
                  View all bookings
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
