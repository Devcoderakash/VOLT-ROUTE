import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Calendar, CheckCircle2, Clock, Phone, Trash2, User } from "lucide-react";
import { Button } from "@/components/ui/button";
import { fetchBookings, cancelBooking } from "@/lib/api";
import { toast } from "sonner";

const formatTime = (iso) => {
  if (!iso) return "—";
  try {
    const d = new Date(iso);
    if (isNaN(d.getTime())) return iso;
    return d.toLocaleString("en-US", { hour: "2-digit", minute: "2-digit", day: "2-digit", month: "short" });
  } catch { return iso; }
};

const BookingStatus = () => {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try { setItems(await fetchBookings()); }
    catch (e) { toast.error("Failed to load bookings"); }
    finally { setLoading(false); }
  };

  useEffect(() => { load(); }, []);

  const onCancel = async (id) => {
    try { await cancelBooking(id); toast.success("Booking cancelled successfully"); load(); }
    catch (e) { toast.error("Cancellation could not be completed"); }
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
            Review active and historical slot allocations confirmed by the VoltRoute decision engine.
          </p>
        </div>
        <Link to="/dashboard" data-testid="book-new-link" className="rounded-full bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-emerald-700 transition-colors">
          Book another slot
        </Link>
      </div>

      {loading && <div className="grid place-items-center rounded-2xl border border-stone-200/90 bg-white py-16 text-sm text-stone-500 font-medium">Loading session reservations…</div>}

      {!loading && items.length === 0 && (
        <div data-testid="bookings-empty" className="rounded-2xl border border-dashed border-stone-300 bg-white p-12 text-center">
          <div className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-stone-100 text-stone-500">
            <Calendar size={22} />
          </div>
          <p className="mt-4 font-['Outfit'] text-xl font-bold text-stone-900">No active bookings</p>
          <p className="mx-auto mt-1 max-w-sm text-sm text-stone-500">
            You haven't reserved any charging slots in this session yet. Launch the dashboard to find the best station.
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
                <div className="flex items-center gap-2">
                  <span className="rounded-md bg-emerald-50 px-2 py-0.5 text-xs font-bold text-emerald-800 ring-1 ring-emerald-600/20">
                    Slot #{b.slot_number}
                  </span>
                  <span className="text-xs text-stone-400 font-mono">ID {b.station_id}</span>
                </div>
                <h3 className="mt-2 font-['Outfit'] text-xl font-bold text-stone-900">{b.station_name}</h3>
                <p className="text-xs text-stone-500">Booking Reference: <span className="font-mono text-stone-700">{b.booking_id}</span></p>
              </div>
              <div className="flex items-center gap-2">
                <span className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${
                  b.status === "CONFIRMED" ? "bg-emerald-50 text-emerald-800 ring-1 ring-emerald-600/30" : "bg-stone-100 text-stone-600"
                }`}>
                  <CheckCircle2 size={13} className={b.status === "CONFIRMED" ? "text-emerald-600" : "text-stone-400"} />
                  {b.status}
                </span>
                {b.status === "CONFIRMED" && (
                  <Button variant="ghost" size="sm" data-testid={`cancel-${b.booking_id}`} onClick={() => onCancel(b.booking_id)}
                    className="rounded-full text-red-600 hover:bg-red-50 hover:text-red-700 text-xs font-medium">
                    <Trash2 size={13} className="mr-1" /> Cancel
                  </Button>
                )}
              </div>
            </div>
            <div className="mt-5 grid gap-3 sm:grid-cols-4">
              <Detail icon={<User size={13} />} label="Driver Name" value={b.name} />
              <Detail icon={<Phone size={13} />} label="Contact Number" value={b.phone} />
              <Detail icon={<Clock size={13} />} label="Arrival Window" value={formatTime(b.start_time)} />
              <Detail icon={<Clock size={13} />} label="Departure Est." value={formatTime(b.end_time)} />
            </div>
          </div>
        ))}
      </div>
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
