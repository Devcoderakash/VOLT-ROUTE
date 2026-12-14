import { Zap, MapPin, Users, Clock, Star, ShieldCheck, AlertTriangle, LifeBuoy } from "lucide-react";
import SlotPulse from "@/components/SlotPulse";

const CATEGORY_LABELS = {
  home: "Home",
  shop: "Shop",
  restaurant: "Restaurant",
  dhaba: "Dhaba",
};

const StationCard = ({ station, isBest, isSelected, onSelect }) => {
  const avail = station.available_slots;
  const availTone = avail === 0 ? "text-red-700 bg-red-50" : avail < 3 ? "text-amber-700 bg-amber-50" : "text-emerald-700 bg-emerald-50";
  const isHost = station.station_type === "host";

  return (
    <button
      type="button"
      data-testid={`station-card-${station.station_id}`}
      onClick={onSelect}
      className={`w-full rounded-xl border p-3.5 text-left transition-all duration-150 ${
        isSelected
          ? "border-emerald-600 bg-emerald-50/20 shadow-xs ring-2 ring-emerald-600/15"
          : "border-stone-200/90 bg-white hover:border-stone-300 hover:shadow-2xs"
      }`}
    >
      <div className="mb-1.5 flex items-start justify-between gap-1.5">
        <p className="flex-1 truncate font-['Outfit'] text-sm font-bold text-stone-900">{station.name}</p>
        <div className="flex shrink-0 items-center gap-1">
          {isBest && <span className="rounded-full bg-emerald-600 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-white">Best</span>}
          {station.fast_charger_count > 0 && <span className="rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-amber-800">Fast</span>}
        </div>
      </div>

      {/* Host / Rescue / Open / Slow Badges */}
      <div className="mb-2 flex flex-wrap items-center gap-1">
        {isHost && (
          <span className="rounded-full bg-orange-50 border border-orange-200 px-2 py-0.5 text-[10px] font-bold text-orange-800">
            Host · {CATEGORY_LABELS[station.host_category] || "Community"}
          </span>
        )}
        {station.source === "google_places" && (
          <span className="rounded-full bg-blue-50 border border-blue-200 px-2 py-0.5 text-[10px] font-bold text-blue-700">
            Google Maps
          </span>
        )}
        {station.source === "osm_live" && (
          <span className="rounded-full bg-blue-50 border border-blue-200 px-2 py-0.5 text-[10px] font-bold text-blue-700">
            OSM Live
          </span>
        )}
        {station.last_resort_rescue && (
          <span className="inline-flex items-center gap-0.5 rounded-full bg-red-50 border border-red-200 px-2 py-0.5 text-[10px] font-bold text-red-700">
            <LifeBuoy size={10} /> Last-resort rescue
          </span>
        )}
        <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
          station.is_open_now ? "bg-emerald-50 text-emerald-700" : "bg-stone-100 text-stone-500"
        }`}>
          {station.is_open_now ? "Open now" : "Closed"}
        </span>
        {isHost && station.verified && (
          <span className="inline-flex items-center gap-0.5 rounded-full bg-blue-50 px-2 py-0.5 text-[10px] font-semibold text-blue-700">
            <ShieldCheck size={10} /> Verified
          </span>
        )}
        {station.is_slow_charger && (
          <span className="inline-flex items-center gap-0.5 rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
            <AlertTriangle size={10} /> Slow charger
          </span>
        )}
      </div>

      <p className="mb-2 flex items-center justify-between text-xs text-stone-500 font-medium">
        <span className="flex items-center gap-1">
          <MapPin size={12} className="text-stone-400" /> {station.distance_km} km · {station.travel_time_min.toFixed(0)}m
        </span>
        <span className="inline-flex items-center gap-0.5 font-semibold text-stone-700">
          <Star size={11} className="text-amber-500 fill-amber-500" /> {station.rating}
        </span>
      </p>

      <div className="mb-2.5">
        <SlotPulse available_slots={station.available_slots} wait_time_min={station.wait_time_min} compact />
      </div>

      <div className="grid grid-cols-3 gap-1.5 text-[11px]">
        <Tag icon={<Users size={11} />} value={`${avail}/${station.total_slots} bays`} customCls={availTone} />
        <Tag icon={<Zap size={11} />} value={`${station.charger_kw || station.charging_rate} kW`} customCls="bg-stone-50 text-stone-700" />
        <Tag icon={<Clock size={11} />} value={`₹${station.price_per_kwh}/u`} customCls="bg-stone-50 text-stone-700" />
      </div>

      <div className="mt-2.5 flex items-center justify-between border-t border-stone-100 pt-2 text-xs">
        <span className="text-[11px] font-medium text-stone-500">Est. ₹{Math.round(station.estimated_cost || 0)}</span>
        <span className="font-['Outfit'] text-sm font-bold text-emerald-700">Score {station.score.toFixed(1)}</span>
      </div>
    </button>
  );
};

const Tag = ({ icon, value, customCls = "bg-stone-50 text-stone-700" }) => (
  <div className={`flex items-center justify-center gap-1 rounded-md py-1 font-medium ${customCls}`}>
    {icon} {value}
  </div>
);

export default StationCard;
