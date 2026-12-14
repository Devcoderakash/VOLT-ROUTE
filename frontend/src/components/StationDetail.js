import { MapPin, Zap, Users, Clock, Star, Route, DollarSign, Navigation, ShieldCheck, Phone, AlertTriangle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { resolveMediaUrl } from "@/lib/api";

const StationDetail = ({ station, onBook, emergency }) => {
  if (!station) {
    return (
      <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-8 text-center text-sm text-stone-500">
        Select a station to see details.
      </div>
    );
  }

  const isHost = station.station_type === "host";
  const canBook = station.can_book !== false;

  const navigate = () => {
    const url = `https://www.google.com/maps/dir/?api=1&destination=${station.lat},${station.lng}`;
    window.open(url, "_blank", "noopener,noreferrer");
  };

  return (
    <div data-testid="station-detail" className="sticky top-20 overflow-hidden rounded-2xl border border-stone-200/90 bg-white shadow-xs">
      <div className="relative h-40 w-full overflow-hidden bg-stone-900">
        <img
          src={resolveMediaUrl(station.photo_url || station.image)}
          alt={station.name}
          className="h-full w-full object-cover opacity-90 transition-opacity"
          onError={(e) => { e.currentTarget.src = "https://images.unsplash.com/photo-1671785253964-bdb43087ed99?auto=format&fit=crop&w=800&q=80"; }}
        />
        <div className="absolute inset-0 bg-gradient-to-t from-stone-950/80 via-stone-950/30 to-transparent" />
        <div className="absolute bottom-3 left-4 right-4 text-white">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="inline-block rounded-md bg-white/20 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider backdrop-blur-xs">
              {station.station_id}
            </span>
            {isHost && (
              <span className="inline-block rounded-md bg-orange-500/90 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider text-white">
                Host · {station.host_category}
              </span>
            )}
          </div>
          <h3 className="font-['Outfit'] text-xl font-bold leading-tight tracking-tight mt-1">{station.name}</h3>
        </div>
        <span className="absolute top-3 right-3 flex items-center gap-1 rounded-full bg-white/95 px-2.5 py-1 text-xs font-bold text-stone-900 shadow-2xs">
          <Star size={12} className="text-amber-500 fill-amber-500" /> {station.rating}
          {station.rating_count > 0 && <span className="text-[10px] font-normal text-stone-500">({station.rating_count})</span>}
        </span>
      </div>

      <div className="space-y-4 p-5">
        <p className="flex items-start gap-1.5 text-xs text-stone-600 font-medium">
          <MapPin size={13} className="text-stone-400 shrink-0 mt-0.5" />
          <span>{station.address}</span>
        </p>

        {station.emergency_note && (
          <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
            <AlertTriangle size={14} className="mt-0.5 shrink-0" />
            <span className="font-medium">{station.emergency_note}</span>
          </div>
        )}

        <div className="grid grid-cols-2 gap-2.5">
          <Field icon={<Route size={13} />} label="Distance" value={`${station.distance_km} km`} />
          <Field icon={<Clock size={13} />} label="Travel Time" value={`${station.travel_time_min} min`} />
          <Field icon={<Users size={13} />} label="Available Bays" value={`${station.available_slots} / ${station.total_slots}`} />
          <Field icon={<Zap size={13} />} label="Charger" value={`${station.charger_kw || station.charging_rate} kW · ${station.connector_type}`} />
          <Field icon={<DollarSign size={13} />} label="Tariff" value={`₹${station.price_per_kwh}/kWh`} />
          <Field icon={<DollarSign size={13} />} label="Est. Total" value={`₹${Math.round(station.estimated_cost || 0)}`} />
          {isHost ? (
            <>
              <Field icon={<Clock size={13} />} label="Open Hours (IST)" value={`${station.open_from}–${station.open_to}`} />
              <Field icon={<ShieldCheck size={13} />} label="Trust" value={station.verified ? "Verified Host ✓" : "Community Host"} />
            </>
          ) : (
            <>
              <Field icon={<Clock size={13} />} label="Wait Time" value={`${station.wait_time_min} min`} />
              <Field icon={<Zap size={13} />} label="Fast Chargers" value={`${station.fast_charger_count} units`} />
            </>
          )}
        </div>

        {isHost && (
          <div className="space-y-2 rounded-xl border border-stone-200/80 bg-stone-50/80 p-3 text-xs text-stone-700">
            <div className="flex items-center gap-1.5 font-semibold text-stone-900">
              <ShieldCheck size={14} className="text-emerald-600" /> Host Safety Confirmed
            </div>
            <p className="text-[11px] text-stone-600">Earthing, MCB circuit protection & socket/EVSE checklist confirmed by {station.host_name || "host"}.</p>
            <div className="flex items-center gap-1.5 pt-1 text-[11px] font-medium text-stone-700">
              <Phone size={12} className="text-stone-400" />
              <span>Contact: {station.host_phone || "Hidden"} (full number revealed after host accepts)</span>
            </div>
          </div>
        )}

        <div className="flex flex-col gap-2 pt-1">
          {canBook ? (
            <>
              <Button
                data-testid="detail-book-btn"
                onClick={onBook}
                className={`h-11 rounded-xl font-semibold text-white shadow-xs transition-colors ${
                  emergency ? "bg-red-600 hover:bg-red-700" : isHost ? "bg-orange-600 hover:bg-orange-700" : "bg-emerald-600 hover:bg-emerald-700"
                }`}
              >
                {isHost ? "Request charging slot" : "Reserve charging slot"}
              </Button>
              <Button variant="outline" data-testid="detail-navigate-btn" onClick={navigate} className="h-11 rounded-xl border-stone-200 font-semibold text-stone-800 hover:bg-stone-50 transition-colors">
                <Navigation size={14} className="mr-1.5 text-emerald-600" /> Open Navigation Route
              </Button>
            </>
          ) : (
            <Button
              data-testid="detail-navigate-btn"
              onClick={navigate}
              className="h-11 rounded-xl bg-emerald-600 font-semibold text-white shadow-xs hover:bg-emerald-700 transition-colors"
            >
              <Navigation size={14} className="mr-1.5" /> Open Navigation Route
            </Button>
          )}
        </div>
      </div>
    </div>
  );
};

const Field = ({ icon, label, value }) => (
  <div className="rounded-xl bg-stone-50 p-3">
    <div className="mb-0.5 flex items-center gap-1 text-[10px] font-bold uppercase tracking-[0.15em] text-stone-500">
      {icon} {label}
    </div>
    <p className="font-['Outfit'] text-sm font-semibold text-stone-900 truncate">{value}</p>
  </div>
);

export default StationDetail;
