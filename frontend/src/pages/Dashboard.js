import { useEffect, useMemo, useState } from "react";
import { motion } from "framer-motion";
import { Battery, MapPin, Zap, Clock, TriangleAlert, Sparkles, Users, Gauge, ShieldCheck, BarChart3, Map, LifeBuoy, Navigation } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { useEV } from "@/context/EVContext";
import { useAuth } from "@/context/AuthContext";
import { recommendStation, explainRecommendation } from "@/lib/api";
import StationMap from "@/components/StationMap";
import StationCard from "@/components/StationCard";
import StationDetail from "@/components/StationDetail";
import BookingDialog from "@/components/BookingDialog";
import TimeBreakdown from "@/components/TimeBreakdown";
import InputPanel from "@/components/InputPanel";
import SlotPulse from "@/components/SlotPulse";
import AnalyticsWidget from "@/components/AnalyticsWidget";
import { toast } from "sonner";

const Dashboard = () => {
  const { form } = useEV();
  const { user, openLoginModal } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState(null);
  const [onlyFast, setOnlyFast] = useState(false);
  const [includeHost, setIncludeHost] = useState(true);
  const [explain, setExplain] = useState(null);
  const [explaining, setExplaining] = useState(false);
  const [bookingOpen, setBookingOpen] = useState(false);
  const [activeTab, setActiveTab] = useState("map");

  const loadExplanation = async (station, emergencyMode) => {
    if (!station) {
      setExplain(null);
      return;
    }
    setExplaining(true);
    try {
      const e = await explainRecommendation({
        station,
        battery_level: form.battery_level,
        required_charge: form.required_charge,
        emergency_mode: emergencyMode,
      });
      setExplain(e);
    } catch {
      setExplain({ explanation: "Could not fetch AI explanation.", source: "error" });
    } finally {
      setExplaining(false);
    }
  };

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await recommendStation({
        battery_level: form.battery_level,
        required_charge: form.required_charge,
        user_lat: form.user_lat,
        user_lng: form.user_lng,
        vehicle_range_km: form.vehicle_range_km,
        include_host: includeHost,
      });
      setData(res);
      setSelected(res.best);
      if (res.best) {
        await loadExplanation(res.best, res.emergency_mode);
      } else {
        setExplain(null);
      }
    } catch {
      toast.error("Failed to load stations. Is the backend running?");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [form.battery_level, form.required_charge, form.user_lat, form.user_lng, form.vehicle_range_km, includeHost]);

  const filteredStations = useMemo(() => {
    if (!data) return [];
    const list = data.ranked || [];
    return onlyFast ? list.filter((s) => s.fast_charger_count > 0) : list;
  }, [data, onlyFast]);

  const emergency = data?.emergency_mode;
  const best = useMemo(() => {
    if (!data) return null;
    if (!onlyFast) return data.best;
    return filteredStations[0] || null;
  }, [data, onlyFast, filteredStations]);

  useEffect(() => {
    if (!data) return;
    if (selected && !filteredStations.some((s) => s.station_id === selected.station_id)) {
      setSelected(best);
    }
    if (onlyFast && best && data.best && best.station_id !== data.best.station_id) {
      loadExplanation(best, Boolean(data.emergency_mode));
    } else if (!onlyFast && data.best && explain && best?.station_id === data.best.station_id) {
      // Keep current explanation when switching back if it already matches
    }
  }, [onlyFast, best?.station_id]);

  return (
    <main data-testid="dashboard-page" className="mx-auto max-w-[1600px] overflow-x-hidden px-3.5 py-5 sm:px-6 lg:px-8">
      <InputPanel />

      {emergency && (
        <div data-testid="emergency-banner" className="emergency-ring mb-5 flex items-center justify-between gap-3 rounded-2xl bg-red-600 px-5 py-3 text-white shadow-xs">
          <div className="flex items-center gap-3">
            <TriangleAlert className="shrink-0 text-white" />
            <div className="leading-tight">
              <p className="font-['Outfit'] text-base font-bold tracking-tight">Emergency Range Depletion</p>
              <p className="text-xs text-red-100">
                Battery at {form.battery_level}% — prioritized nearest reachable fast charger or rescue host.
                {best?.emergency_note ? ` (${best.emergency_note})` : ""}
              </p>
            </div>
          </div>
          <span className="hidden rounded-full bg-white/20 px-3 py-1 text-xs font-semibold uppercase tracking-wider sm:inline-block">
            Estimated Range: {data?.remaining_range_km} km
          </span>
        </div>
      )}

      {/* Primary Telemetry Grid */}
      <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <StatTile icon={<Battery size={16} />} label="Battery Charge" value={`${form.battery_level}%`} tone={emergency ? "red" : "green"} testid="stat-battery" />
        <StatTile icon={<Gauge size={16} />} label="Remaining Range" value={`${data?.remaining_range_km ?? "—"} km`} testid="stat-range" />
        <StatTile icon={<Zap size={16} />} label="Required Energy" value={`${form.required_charge} kWh`} testid="stat-required" />
        <StatTile icon={<MapPin size={16} />} label="Origin Coordinates" value={`${form.user_lat.toFixed(3)}, ${form.user_lng.toFixed(3)}`} testid="stat-location" />
      </div>

      {/* View Selector Bar */}
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3 border-b border-stone-200/80 pb-3">
        <div className="flex w-full items-center gap-1 rounded-full border border-stone-200 bg-stone-100/80 p-1 sm:w-auto">
          <button
            type="button"
            onClick={() => setActiveTab("map")}
            className={`flex flex-1 items-center justify-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition-all sm:flex-initial sm:px-4 ${
              activeTab === "map" ? "bg-white text-stone-900 shadow-xs" : "text-stone-600 hover:text-stone-900"
            }`}
          >
            <Map size={14} /> <span className="truncate">Map & Engine</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("analytics")}
            className={`flex flex-1 items-center justify-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition-all sm:flex-initial sm:px-4 ${
              activeTab === "analytics" ? "bg-white text-stone-900 shadow-xs" : "text-stone-600 hover:text-stone-900"
            }`}
          >
            <BarChart3 size={14} /> <span className="truncate">Fleet Analytics</span>
          </button>
        </div>
        <div className="text-xs text-stone-500 font-medium">
          {filteredStations.length} active stations available
        </div>
      </div>

      {activeTab === "analytics" ? (
        <div className="my-2">
          <AnalyticsWidget />
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          {/* Quick filter bar on mobile so users don't have to scroll past the map */}
          <div className="grid grid-cols-2 gap-2.5 lg:hidden">
            <div className="flex items-center justify-between rounded-xl border border-stone-200 bg-white px-3 py-2.5 shadow-2xs">
              <Label htmlFor="include-host-mobile" className="text-xs font-semibold text-stone-700">Host stations</Label>
              <Switch id="include-host-mobile" checked={includeHost} onCheckedChange={setIncludeHost} />
            </div>
            <div className="flex items-center justify-between rounded-xl border border-stone-200 bg-white px-3 py-2.5 shadow-2xs">
              <Label htmlFor="fast-only-mobile" className="text-xs font-semibold text-stone-700">Fast only</Label>
              <Switch id="fast-only-mobile" checked={onlyFast} onCheckedChange={setOnlyFast} />
            </div>
          </div>

          <aside className="order-3 min-w-0 lg:order-1 lg:col-span-3">
            <div className="rounded-2xl border border-stone-200 bg-white p-4 shadow-xs">
              <div className="mb-3 flex items-center justify-between">
                <p className="text-xs font-bold uppercase tracking-wider text-stone-500">Available Stations</p>
                <span className="rounded-full bg-stone-100 px-2 py-0.5 text-xs font-semibold text-stone-600">{filteredStations.length}</span>
              </div>
              <div className="mb-2.5 flex items-center justify-between rounded-xl bg-stone-50/80 border border-stone-100 p-3">
                <Label htmlFor="include-host" className="text-xs font-semibold text-stone-700">Include host stations</Label>
                <Switch id="include-host" checked={includeHost} onCheckedChange={setIncludeHost} data-testid="include-host-toggle" />
              </div>
              <div className="mb-4 flex items-center justify-between rounded-xl bg-stone-50/80 border border-stone-100 p-3">
                <Label htmlFor="fast-only" className="text-xs font-semibold text-stone-700">Fast chargers only</Label>
                <Switch id="fast-only" checked={onlyFast} onCheckedChange={setOnlyFast} data-testid="fast-only-toggle" />
              </div>
              <div className="-mx-1 max-h-[640px] space-y-2 overflow-y-auto px-1">
                {loading && <div className="grid place-items-center py-12 text-sm text-stone-500">Evaluating stations…</div>}
                {!loading && filteredStations.length === 0 && (
                  <div className="rounded-xl border border-dashed border-stone-200 p-6 text-center text-xs text-stone-500">
                    No stations match your active filters.
                  </div>
                )}
                {!loading && filteredStations.map((s, idx) => (
                  <motion.div key={s.station_id} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: idx * 0.02 }}>
                    <StationCard station={s} isBest={best && s.station_id === best.station_id} isSelected={selected && s.station_id === selected.station_id} onSelect={() => setSelected(s)} />
                  </motion.div>
                ))}
              </div>
            </div>
          </aside>

          <section className="order-1 min-w-0 lg:order-2 lg:col-span-6 space-y-5">
            {best ? (
              <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35 }}
                data-testid="recommended-card" className="relative overflow-hidden rounded-2xl border border-emerald-500/30 bg-gradient-to-br from-emerald-50/40 via-white to-white p-4 sm:p-6 shadow-xs">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="flex items-center gap-3.5">
                    <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-xl text-white shadow-xs ${best.last_resort_rescue ? "bg-red-600" : best.station_type === "host" ? "bg-orange-600" : "bg-emerald-600"}`}>
                      {best.last_resort_rescue ? <LifeBuoy size={18} /> : <Sparkles size={18} />}
                    </span>
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-800">Top Recommended Station</p>
                        {best.last_resort_rescue ? (
                          <span className="rounded-full bg-red-100 px-2 py-0.5 text-[10px] font-bold text-red-800">Last-Resort Rescue</span>
                        ) : (
                          <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-800">Best Match</span>
                        )}
                        {best.station_type === "host" && (
                          <span className="rounded-full bg-orange-100 px-2 py-0.5 text-[10px] font-semibold text-orange-800">
                            Host · {best.host_category}
                          </span>
                        )}
                      </div>
                      <h2 className="font-['Outfit'] text-xl font-bold tracking-tight text-stone-900 sm:text-2xl">{best.name}</h2>
                      <p className="text-xs sm:text-sm text-stone-600">
                        {best.address} • {best.distance_km} km away • Est. ₹{Math.round(best.estimated_cost || 0)}
                      </p>
                    </div>
                  </div>
                  <div className="flex w-full flex-wrap items-center gap-2 sm:w-auto sm:gap-2.5">
                    <span className="rounded-full bg-white px-3.5 py-1 text-sm font-bold text-emerald-700 ring-1 ring-emerald-600/30 shadow-2xs" data-testid="recommended-score">Score {best.score}</span>
                    <SlotPulse available_slots={best.available_slots} wait_time_min={best.wait_time_min} />
                    {best.can_book === false ? (
                      <Button
                        data-testid="book-cta"
                        onClick={() => window.open(`https://www.google.com/maps/dir/?api=1&destination=${best.lat},${best.lng}`, "_blank", "noopener,noreferrer")}
                        className="rounded-full bg-emerald-600 px-5 py-2 text-sm font-semibold text-white shadow-xs hover:bg-emerald-700"
                      >
                        <Navigation size={14} className="mr-1.5" /> Navigate
                      </Button>
                    ) : (
                      <Button
                        data-testid="book-cta"
                        onClick={() => {
                          setSelected(best);
                          if (!user) {
                            openLoginModal("Sign in with Google to reserve or request a charging bay", () => {
                              setSelected(best);
                              setBookingOpen(true);
                            });
                          } else {
                            setBookingOpen(true);
                          }
                        }}
                        className={`rounded-full px-5 py-2 text-sm font-semibold text-white shadow-xs ${
                          best.station_type === "host" ? "bg-orange-600 hover:bg-orange-700" : "bg-emerald-600 hover:bg-emerald-700"
                        }`}
                      >
                        {best.station_type === "host" ? "Request slot" : "Book slot"}
                      </Button>
                    )}
                  </div>
                </div>

                {best.reason_tags?.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {best.reason_tags.map((tag) => (
                      <span key={tag} className="rounded-full border border-stone-200 bg-white px-2.5 py-0.5 text-[11px] font-semibold text-stone-700">
                        {tag}
                      </span>
                    ))}
                  </div>
                )}

                {best.emergency_note && (
                  <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2 text-xs font-semibold text-amber-900">
                    {best.emergency_note}
                  </div>
                )}

                <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
                  <Metric icon={<Clock size={14} />} label="Travel Time" value={`${best.travel_time_min} min`} />
                  <Metric icon={<Users size={14} />} label="Queue Wait" value={`${best.wait_time_min} min`} />
                  <Metric icon={<Zap size={14} />} label="Charge Duration" value={`${best.charging_time_min} min`} />
                  <Metric icon={<ShieldCheck size={14} />} label="Charger Output" value={`${best.charger_kw || best.charging_rate} kW`} />
                </div>
                <TimeBreakdown travel={best.travel_time_min} wait={best.wait_time_min} charge={best.charging_time_min} />
                <div data-testid="ai-explanation" className="mt-5 rounded-xl border border-emerald-600/25 bg-emerald-50/50 p-4">
                  <div className="mb-2 flex items-center gap-2">
                    <Sparkles size={14} className="text-emerald-700" />
                    <p className="text-xs font-bold uppercase tracking-wider text-emerald-800">Recommendation Rationale</p>
                    {explain?.source && (
                      <span className="ml-auto rounded-full bg-white px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-emerald-700 ring-1 ring-emerald-600/20 shadow-2xs">
                        {explain.source === "groq" ? "Groq LLM (llama-3.3)" : explain.source === "fallback" ? "Engine Heuristics" : explain.source}
                      </span>
                    )}
                  </div>
                  {explaining ? (
                    <p className="text-sm text-emerald-900/80 animate-pulse">Analyzing traffic, queue time, and charger capacity…</p>
                  ) : (
                    <p className="text-sm leading-relaxed text-stone-800">{explain?.explanation || "Evaluating station parameters…"}</p>
                  )}
                </div>
              </motion.div>
            ) : !loading && (
              <div data-testid="no-recommended-card" className="rounded-2xl border border-dashed border-stone-300 bg-white p-8 text-center text-sm text-stone-500">
                No matching recommended station under current filters. Try turning off "Fast chargers only".
              </div>
            )}

            <div className="overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-xs">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-200 px-5 py-3">
                <div className="flex items-center gap-2">
                  <MapPin size={14} className="text-emerald-700" />
                  <p className="font-['Outfit'] text-sm font-semibold tracking-tight text-stone-900">Interactive Station Map</p>
                </div>
                <p className="text-xs text-stone-500">Blue = Public • Orange 🏠 = Host • Gold Ring = Top Match</p>
              </div>
              <div className="h-[320px] sm:h-[420px] lg:h-[460px] w-full" data-testid="station-map">
                <StationMap stations={filteredStations} user={{ lat: form.user_lat, lng: form.user_lng }} selected={selected} best={best} onSelect={setSelected} emergency={emergency} />
              </div>
            </div>
          </section>

          <aside className="order-2 min-w-0 lg:order-3 lg:col-span-3">
            <StationDetail
              station={selected}
              onBook={() => {
                if (!user) {
                  openLoginModal("Sign in with Google to reserve or request a charging bay", () => setBookingOpen(true));
                } else {
                  setBookingOpen(true);
                }
              }}
              emergency={emergency}
            />
          </aside>
        </div>
      )}

      <BookingDialog open={bookingOpen} onOpenChange={setBookingOpen} station={selected} battery={form.battery_level} required={form.required_charge} />
    </main>
  );
};

const StatTile = ({ icon, label, value, tone = "neutral", testid }) => {
  const toneCls = tone === "red"
    ? "bg-red-50 text-red-700 ring-1 ring-red-200"
    : tone === "green"
    ? "bg-emerald-50 text-emerald-800 ring-1 ring-emerald-200"
    : "bg-stone-50 text-stone-700 ring-1 ring-stone-200";
  return (
    <div data-testid={testid} className="flex items-center gap-3.5 rounded-2xl border border-stone-200/90 bg-white p-4 shadow-xs">
      <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-xl ${toneCls}`}>{icon}</span>
      <div className="min-w-0">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-stone-500">{label}</p>
        <p className="font-['Outfit'] text-xl font-bold tracking-tight text-stone-900 truncate">{value}</p>
      </div>
    </div>
  );
};

const Metric = ({ icon, label, value }) => (
  <div className="rounded-xl bg-white/90 p-3 ring-1 ring-stone-200/80 shadow-2xs">
    <div className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-stone-500">{icon} {label}</div>
    <p className="font-['Outfit'] text-base font-bold text-stone-900">{value}</p>
  </div>
);

export default Dashboard;
