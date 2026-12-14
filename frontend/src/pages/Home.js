import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { ArrowRight, Battery, Gauge, Shield, Cpu, Zap, Sparkles, Navigation, Plus, Car, Search, CircleDot, Download, Smartphone } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useEV } from "@/context/EVContext";
import { VEHICLES, findVehicle, CUSTOM_VEHICLE_ID } from "@/data/vehicles";

const HERO_BG = "https://static.prod-images.emergentagent.com/jobs/0f072ec4-51b7-4eaa-897e-73ecfafd0da9/images/229922d003405d501c20e076401acd4e92e8c5ae20d6a85368658de3730d5f6d.png";
const ABSTRACT = "https://static.prod-images.emergentagent.com/jobs/0f072ec4-51b7-4eaa-897e-73ecfafd0da9/images/08f18b56bc160f6a6d50ea7cc8b520e78e775b764d6dea5ff632ec3ffe88ab33.png";
const BRANDS = Array.from(new Set(VEHICLES.map((v) => v.brand)));
const TABS = [
  { id: "performance", label: "Performance", icon: Gauge },
  { id: "design", label: "Design", icon: CircleDot },
  { id: "safety", label: "Safety", icon: Shield },
  { id: "tech", label: "Tech", icon: Cpu },
  { id: "charging", label: "Charging", icon: Zap },
];

const Home = () => {
  const { vehicle, setVehicle, setForm } = useEV();
  const navigate = useNavigate();

  const activeBrand = useMemo(() => {
    if (vehicle.mode === "custom") return "Custom";
    const v = findVehicle(vehicle.id);
    return v ? v.brand : BRANDS[0];
  }, [vehicle]);

  const [tab, setTab] = useState("design");

  useEffect(() => {
    let range_km = 400;
    if (vehicle.mode === "preset") {
      const v = findVehicle(vehicle.id);
      if (v) range_km = v.range_km;
    } else {
      range_km = Number(vehicle.custom.range_km) || 350;
    }
    setForm((f) => ({ ...f, vehicle_range_km: range_km }));
  }, [vehicle, setForm]);

  const activeVehicle = vehicle.mode === "custom"
    ? {
        id: CUSTOM_VEHICLE_ID,
        brand: vehicle.custom.brand || "Custom",
        model: vehicle.custom.model || "Your EV",
        year: new Date().getFullYear(),
        range_km: Number(vehicle.custom.range_km) || 350,
        battery_kwh: 40, power_kw: 100, fast_charge: "—", color: "#16a34a",
      }
    : findVehicle(vehicle.id) || VEHICLES[0];

  const selectBrand = (brand) => {
    if (brand === "Custom") { setVehicle((s) => ({ ...s, mode: "custom" })); return; }
    const first = VEHICLES.find((v) => v.brand === brand);
    if (first) setVehicle((s) => ({ ...s, mode: "preset", id: first.id }));
  };

  const vehicleOptions = vehicle.mode === "custom" ? [] : VEHICLES.filter((v) => v.brand === activeBrand);
  const gotoDashboard = () => navigate("/dashboard");

  return (
    <main data-testid="home-page" className="relative w-full overflow-x-clip">
      <div aria-hidden className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-[700px] bg-gradient-to-b from-green-50/70 via-stone-50 to-stone-50" />

      <section className="mx-auto max-w-7xl px-4 pb-6 pt-5 sm:px-6 sm:pt-10">
        <div className="flex flex-col gap-4 sm:flex-row sm:flex-wrap sm:items-end sm:justify-between sm:gap-6">
          <div className="min-w-0 flex-1">
            <AnimatePresence mode="wait">
              <motion.h1
                key={activeVehicle.id}
                initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -16 }}
                transition={{ duration: 0.4 }}
                className="font-['Outfit'] text-3xl font-bold leading-tight tracking-tight text-stone-900 sm:text-4xl lg:text-5xl"
              >
                {activeVehicle.brand}
                <span className="text-stone-300"> — </span>
                <span className="text-green-700">{activeVehicle.model.split(" ")[0]}</span>
              </motion.h1>
            </AnimatePresence>
            <p className="mt-3 text-sm text-stone-500">{activeVehicle.model} · {activeVehicle.year}</p>
          </div>

          <div className="flex w-full gap-1.5 overflow-x-auto rounded-2xl border border-stone-200 bg-white p-1.5 shadow-sm sm:w-auto sm:flex-wrap sm:rounded-full sm:gap-2">
            {[...BRANDS, "Custom"].map((b) => {
              const active = activeBrand === b;
              return (
                <button key={b} data-testid={`brand-${b.toLowerCase()}`} onClick={() => selectBrand(b)} className="relative shrink-0 rounded-full px-3.5 py-1.5 text-xs font-medium transition-colors sm:text-sm">
                  {active && <motion.span layoutId="brand-pill" transition={{ type: "spring", stiffness: 380, damping: 30 }} className="absolute inset-0 rounded-full bg-stone-900" />}
                  <span className={`relative z-10 ${active ? "text-white" : "text-stone-700 hover:text-stone-900"}`}>{b}</span>
                </button>
              );
            })}
          </div>
        </div>

        <div className="mt-8 grid grid-cols-1 gap-5 lg:mt-10 lg:grid-cols-12">
          <div className="min-w-0 lg:col-span-2">
            <div className="flex w-full flex-row gap-2 overflow-x-auto pb-1 lg:sticky lg:top-24 lg:flex-col">
              {TABS.map(({ id, label, icon: Ic }) => {
                const active = tab === id;
                return (
                  <button key={id} data-testid={`hero-tab-${id}`} onClick={() => setTab(id)}
                    className={`flex shrink-0 items-center gap-2 rounded-full border px-4 py-2.5 font-['Outfit'] text-sm font-medium transition-all ${active ? "border-stone-900 bg-stone-900 text-white shadow-sm" : "border-stone-200 bg-white text-stone-700 hover:border-stone-300"}`}>
                    <Ic size={14} /> {label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="min-w-0 lg:col-span-7">
            <motion.div key={activeVehicle.id} initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}
              className="relative overflow-hidden rounded-3xl border border-stone-200 bg-gradient-to-br from-white via-stone-50 to-green-50 p-5 shadow-sm sm:p-8 sm:min-h-[380px]">
              <div aria-hidden className="absolute inset-0 opacity-60 mix-blend-multiply" style={{ backgroundImage: `url(${ABSTRACT})`, backgroundSize: "cover", backgroundPosition: "center" }} />
              <div aria-hidden className="absolute inset-0 bg-gradient-to-br from-white/80 via-white/60 to-transparent" />
              <div aria-hidden className="absolute left-1/2 top-1/2 h-[280px] w-[280px] -translate-x-1/2 -translate-y-1/2 rounded-full blur-3xl sm:h-[520px] sm:w-[520px]"
                style={{ background: `radial-gradient(closest-side, ${activeVehicle.color}33, transparent)` }} />

              <div className="relative flex min-h-[190px] flex-col items-center justify-center text-center sm:min-h-[220px]">
                <span className="rounded-full bg-stone-900/5 px-3 py-1 text-[10px] font-bold uppercase tracking-[0.25em] text-stone-600 backdrop-blur-xs">
                  {activeVehicle.year} Edition · {activeVehicle.brand}
                </span>
                <motion.p key={activeVehicle.id + "-n"} initial={{ scale: 0.96, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} transition={{ duration: 0.4 }}
                  className="mt-3 break-words font-['Outfit'] text-3xl font-bold leading-tight tracking-tight text-stone-900 sm:text-5xl lg:text-6xl">
                  {activeVehicle.model}
                </motion.p>
                <p className="mt-3 max-w-lg text-sm text-stone-600 leading-relaxed">
                  Calibrated for intelligent highway range, smart queue prediction, and zero-anxiety DC fast charging.
                </p>
              </div>

              {/* Integrated Specification Dock (Responsive & Legible) */}
              <div className="relative mt-6 grid grid-cols-2 gap-2.5 rounded-2xl border border-stone-200/80 bg-white/90 p-3 backdrop-blur-md sm:grid-cols-4 sm:p-4">
                <SpecItem label="Claimed Range" value={`${activeVehicle.range_km} km`} sub="Certified Range" />
                <SpecItem label="Battery Pack" value={`${activeVehicle.battery_kwh} kWh`} sub="Lithium-ion" />
                <SpecItem label="Peak Power" value={`${activeVehicle.power_kw} kW`} sub="Electric Motor" />
                <SpecItem label="Fast Charge" value={activeVehicle.fast_charge} sub="CCS2 Standard" />
              </div>
            </motion.div>

            {vehicle.mode === "preset" && vehicleOptions.length > 0 && (
              <div className="mt-4 flex flex-wrap gap-2">
                {vehicleOptions.map((v) => {
                  const active = vehicle.id === v.id;
                  return (
                    <button key={v.id} data-testid={`vehicle-chip-${v.id}`}
                      onClick={() => setVehicle((s) => ({ ...s, mode: "preset", id: v.id }))}
                      className={`flex items-center gap-2 rounded-full border px-4 py-2 text-sm font-medium transition-all ${active ? "border-emerald-600 bg-emerald-50/80 text-emerald-950 font-semibold shadow-xs" : "border-stone-200 bg-white text-stone-700 hover:border-stone-300 hover:bg-stone-50"}`}>
                      <Car size={14} className={active ? "text-emerald-600" : "text-stone-400"} /> {v.model}
                      <span className={`text-xs ${active ? "text-emerald-700 font-normal" : "text-stone-500"}`}>{v.range_km} km</span>
                    </button>
                  );
                })}
              </div>
            )}

            {vehicle.mode === "custom" && (
              <div className="mt-4 rounded-2xl border border-stone-200 bg-white p-5 shadow-xs">
                <div className="mb-3 flex items-center gap-2">
                  <Plus size={14} className="text-emerald-700" />
                  <p className="text-xs font-bold uppercase tracking-[0.18em] text-stone-500">Custom vehicle specifications</p>
                </div>
                <div className="grid gap-3 sm:grid-cols-3">
                  <Input data-testid="custom-brand" placeholder="Brand (e.g. Tesla, BYD)" value={vehicle.custom.brand}
                    onChange={(e) => setVehicle((s) => ({ ...s, custom: { ...s.custom, brand: e.target.value } }))}
                    className="h-10 rounded-xl" />
                  <Input data-testid="custom-model" placeholder="Model (e.g. Model Y)" value={vehicle.custom.model}
                    onChange={(e) => setVehicle((s) => ({ ...s, custom: { ...s.custom, model: e.target.value } }))}
                    className="h-10 rounded-xl" />
                  <Input data-testid="custom-range" type="number" placeholder="Range in km (e.g. 450)" value={vehicle.custom.range_km}
                    onChange={(e) => setVehicle((s) => ({ ...s, custom: { ...s.custom, range_km: Number(e.target.value) } }))}
                    className="h-10 rounded-xl" />
                </div>
              </div>
            )}
          </div>

          <div className="min-w-0 lg:col-span-3">
            <AnimatePresence mode="wait">
              <motion.div key={tab} initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.25 }} className="min-w-0 rounded-3xl bg-stone-900 p-5 text-white shadow-md sm:p-6">
                <div className="mb-4 flex items-center gap-2.5">
                  <span className="grid h-9 w-9 place-items-center rounded-xl bg-white/10 text-emerald-400"><Sparkles size={16} /></span>
                  <div className="leading-tight">
                    <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-stone-400">EV Profile</p>
                    <p className="font-['Outfit'] text-lg font-semibold">{tabToHeadline(tab)}</p>
                  </div>
                </div>
                <div className="rounded-2xl bg-stone-800/90 border border-stone-700/60 p-4 text-stone-200">
                  <p className="text-sm leading-relaxed text-stone-300">{tabToDescription(tab, activeVehicle)}</p>
                </div>
                <div className="mt-4 grid grid-cols-2 gap-2">
                  <HiStat label="Rated Range" value={`${activeVehicle.range_km} km`} />
                  <HiStat label="Pack Size" value={`${activeVehicle.battery_kwh} kWh`} />
                </div>
                <button data-testid="feature-card-cta" onClick={gotoDashboard}
                  className="mt-5 flex w-full items-center justify-between rounded-xl bg-emerald-600 px-4 py-3 text-sm font-semibold text-white transition-colors hover:bg-emerald-500 shadow-xs">
                  <span>Launch Decision Engine</span><ArrowRight size={14} />
                </button>
              </motion.div>
            </AnimatePresence>

            <div className="mt-3 rounded-2xl border border-stone-200 bg-white p-4 shadow-xs">
              <button onClick={gotoDashboard} className="flex w-full items-center justify-between text-left group">
                <div>
                  <p className="text-[10px] font-bold uppercase tracking-wider text-emerald-700">Live Station Network</p>
                  <p className="font-['Outfit'] text-sm font-semibold text-stone-900">Pan-India · Real + Host Stations</p>
                </div>
                <div className="grid h-8 w-8 place-items-center rounded-full bg-stone-100 text-stone-600 transition-colors group-hover:bg-emerald-50 group-hover:text-emerald-700">
                  <ArrowRight size={14} />
                </div>
              </button>
            </div>
          </div>
        </div>

        <div className="mt-16 flex items-end justify-between">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.2em] text-emerald-700">System Capabilities</p>
            <h2 className="mt-1 font-['Outfit'] text-3xl font-semibold tracking-tight text-stone-900 sm:text-4xl">Designed for intelligent charging</h2>
          </div>
          <div className="hidden items-center gap-2 rounded-full border border-stone-200/80 bg-white px-3.5 py-1.5 text-xs font-medium text-stone-600 sm:flex shadow-2xs">
            <Shield size={12} className="text-emerald-600" /> Real-time route optimization
          </div>
        </div>

        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {HIGHLIGHTS.map((h, i) => (
            <motion.div key={h.title} initial={{ opacity: 0, y: 12 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ duration: 0.3, delay: i * 0.05 }}
              className="rounded-2xl border border-stone-200/80 bg-white p-6 shadow-xs transition-all hover:border-stone-300 hover:shadow-sm">
              <span className="grid h-10 w-10 place-items-center rounded-xl bg-emerald-50 text-emerald-700"><h.icon size={18} /></span>
              <h3 className="mt-4 font-['Outfit'] text-base font-semibold tracking-tight text-stone-900">{h.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-stone-600">{h.body}</p>
            </motion.div>
          ))}
        </div>

        <div className="relative mt-10 flex min-h-[340px] items-center overflow-hidden rounded-3xl border border-stone-200 shadow-xs sm:mt-14 sm:min-h-[320px]">
          <img src={HERO_BG} alt="EV station" className="absolute inset-0 h-full w-full object-cover" />
          <div className="absolute inset-0 bg-gradient-to-r from-stone-950/90 via-stone-950/70 to-stone-950/30" />
          <div className="relative z-10 w-full p-6 sm:p-12">
            <div className="max-w-xl text-white">
              <span className="inline-block rounded-full bg-emerald-500/20 px-3 py-1 text-[10px] font-bold uppercase tracking-[0.2em] text-emerald-300 ring-1 ring-emerald-500/30">
                Instant Slot Reservation
              </span>
              <h3 className="mt-3 font-['Outfit'] text-2xl font-semibold leading-tight tracking-tight sm:text-4xl">Charge smarter. Arrive worry-free.</h3>
              <p className="mt-3 text-sm leading-relaxed text-stone-300">
                Provide your battery level and destination — VoltRoute calculates reachability, predicts wait times, and reserves your charging bay.
              </p>
              <div className="mt-6 flex flex-wrap gap-3">
                <Button data-testid="cta-find-station" onClick={gotoDashboard}
                  className="rounded-full bg-emerald-600 px-6 py-3 font-semibold text-white shadow-sm hover:bg-emerald-700">
                  Find best station <ArrowRight size={14} className="ml-1" />
                </Button>
                <Button data-testid="cta-be-host" variant="outline" onClick={() => navigate("/host")}
                  className="rounded-full border-white/30 bg-white/10 px-6 py-3 font-semibold text-white backdrop-blur-xs hover:bg-white/20 hover:text-white">
                  Be a Mobile-Station <Zap size={14} className="ml-1 text-amber-300" />
                </Button>
                <a
                  href="/downloads/voltroute-app.apk"
                  download="VoltRoute-App.apk"
                  data-testid="cta-download-apk"
                  onClick={() => toast.success("Downloading VoltRoute Android App (20.2 MB)…")}
                  className="inline-flex items-center gap-2 rounded-full border border-emerald-400/40 bg-emerald-500/20 px-5 py-2.5 text-sm font-semibold text-emerald-100 backdrop-blur-xs transition-colors hover:bg-emerald-500/30"
                >
                  <Download size={15} /> Download Android APK
                </a>
              </div>
            </div>
          </div>
        </div>

        {/* Dedicated Android App Download Card */}
        <div id="download-app" className="mt-10 rounded-3xl border border-stone-200 bg-white p-6 shadow-xs sm:p-8">
          <div className="flex flex-wrap items-center justify-between gap-6">
            <div className="flex items-start gap-4 max-w-xl">
              <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-emerald-600 text-white shadow-xs">
                <Smartphone size={22} />
              </span>
              <div>
                <span className="inline-block rounded-full bg-emerald-50 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-emerald-800 ring-1 ring-emerald-600/20">
                  Android Native App · v1.0
                </span>
                <h3 className="mt-1.5 font-['Outfit'] text-xl font-bold text-stone-900 sm:text-2xl">
                  Get the VoltRoute Android App
                </h3>
                <p className="mt-1 text-xs leading-relaxed text-stone-600 sm:text-sm">
                  Map-first EV charger finder, live GPS routing, 2-minute host booking alerts, and direct UPI payments. After downloading, tap the `.apk` file and allow browser install if prompted.
                </p>
              </div>
            </div>
            <div className="flex flex-col items-start gap-2 sm:items-end">
              <a
                href="/downloads/voltroute-app.apk"
                download="VoltRoute-App.apk"
                data-testid="home-download-apk"
                onClick={() => toast.success("Downloading VoltRoute-App.apk (20.2 MB)…")}
                className="inline-flex items-center gap-2 rounded-full bg-stone-900 px-6 py-3 text-sm font-semibold text-white shadow-xs transition-colors hover:bg-emerald-600"
              >
                <Download size={16} /> Download APK (20.2 MB)
              </a>
              <a
                href="/downloads/voltroute-armv7.apk"
                download="VoltRoute-ARMv7.apk"
                onClick={() => toast.success("Downloading 32-bit ARMv7 APK (17.8 MB)…")}
                className="text-xs font-medium text-stone-500 underline-offset-2 hover:text-stone-800 hover:underline"
              >
                Older 32-bit Android? Download ARMv7 APK (17.8 MB)
              </a>
            </div>
          </div>
        </div>
      </section>

      <footer className="border-t border-stone-200 px-4 py-8 text-center text-xs text-stone-500">
        © 2026 VoltRoute — Smart EV Decision Engine · All-India Charging Network
      </footer>
    </main>
  );
};

const SpecItem = ({ label, value, sub }) => (
  <div className="rounded-xl bg-stone-50/80 p-2.5 sm:p-3">
    <p className="text-[10px] font-semibold uppercase tracking-wider text-stone-500">{label}</p>
    <p className="font-['Outfit'] text-base font-bold text-stone-900 sm:text-lg">{value}</p>
    {sub && <p className="text-[10px] text-stone-400">{sub}</p>}
  </div>
);

const HiStat = ({ label, value }) => (
  <div className="rounded-xl bg-stone-800 p-3 border border-stone-700/60">
    <p className="text-[10px] font-semibold uppercase tracking-wider text-stone-400">{label}</p>
    <p className="font-['Outfit'] text-base font-bold text-white sm:text-lg">{value}</p>
  </div>
);

const HIGHLIGHTS = [
  { icon: Battery, title: "Smart battery range", body: "Every recommendation checks reachability using your EV's real-world range." },
  { icon: Zap, title: "AI ranking", body: "Groq AI blends distance, wait time, and speed into one decisive score." },
  { icon: Navigation, title: "One-tap navigation", body: "Optimal routes and slot reservations in under 30 seconds." },
  { icon: Shield, title: "Emergency mode", body: "Low battery? We switch to nearest fast charger instantly." },
];

function tabToHeadline(tab) {
  if (tab === "performance") return "Responsive drive";
  if (tab === "design") return "Unsurpassed Range";
  if (tab === "safety") return "Confident journeys";
  if (tab === "tech") return "Intelligent cabin";
  return "Rapid replenishment";
}
function tabToDescription(tab, v) {
  if (tab === "performance") return `${v.power_kw} kW motor delivers smooth torque — ideal for daily commutes and weekend runs.`;
  if (tab === "design") return `A handcrafted ${v.battery_kwh} kWh lithium-ion pack unleashes a ${v.range_km} km range with a potent ${v.power_kw} kW motor. Fast charge ${v.fast_charge}.`;
  if (tab === "safety") return "Advanced driver assistance with collision mitigation, 6 airbags, and structural integrity.";
  if (tab === "tech") return "Over-the-air updates, smart cabin automation, and companion app control.";
  return `Fast charging: ${v.fast_charge}. Compatible with CCS2 DC fast chargers across VoltRoute's curated stations.`;
}

export default Home;
