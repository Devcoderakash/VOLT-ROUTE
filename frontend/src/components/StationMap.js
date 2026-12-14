import { useEffect, useRef } from "react";
import L from "leaflet";
import { MapContainer, TileLayer, Marker, Popup, Polyline, useMap } from "react-leaflet";

const buildIcon = ({ variant = "public", label = "" }) => {
  const cls =
    variant === "best" ? "ev-marker ev-marker-best" :
    variant === "emergency" ? "ev-marker ev-marker-emergency" :
    variant === "host" ? "ev-marker ev-marker-host" : "ev-marker ev-marker-public";
  return L.divIcon({
    html: `<div class="${cls}">${label}</div>`,
    className: "",
    iconSize: [34, 34],
    iconAnchor: [17, 17],
  });
};

const userIcon = L.divIcon({
  html: `<div style="width:18px;height:18px;border-radius:50%;background:#0f172a;border:4px solid #fde68a;box-shadow:0 0 0 4px rgba(15,23,42,0.15);"></div>`,
  className: "",
  iconSize: [18, 18],
  iconAnchor: [9, 9],
});

const sourceBadgeText = (s) => {
  if (s.station_type === "host") return `Host · ${s.host_category || "Community"}${s.verified ? " ✓" : ""}`;
  if (s.source === "google_places") return "Google Maps · Live";
  if (s.source === "osm_live") return "OpenStreetMap · Live";
  return "VoltRoute Network";
};

const ResizeController = ({ containerRef }) => {
  const map = useMap();
  useEffect(() => {
    const syncSize = () => {
      try {
        map.invalidateSize({ animate: false });
      } catch {}
    };
    const t1 = setTimeout(syncSize, 120);
    const t2 = setTimeout(syncSize, 450);
    window.addEventListener("resize", syncSize);
    let ro;
    if (containerRef?.current && typeof ResizeObserver !== "undefined") {
      ro = new ResizeObserver(syncSize);
      ro.observe(containerRef.current);
    }
    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
      window.removeEventListener("resize", syncSize);
      if (ro) ro.disconnect();
    };
  }, [map, containerRef]);
  return null;
};

const FocusController = ({ selected }) => {
  const map = useMap();
  useEffect(() => {
    if (selected) {
      map.flyTo([selected.lat, selected.lng], Math.max(map.getZoom(), 13), { duration: 0.7 });
    }
  }, [selected, map]);
  return null;
};

const BoundsController = ({ user, stations }) => {
  const map = useMap();
  useEffect(() => {
    if (!user || typeof user.lat !== "number" || typeof user.lng !== "number") return;
    if (!stations || stations.length === 0) {
      map.flyTo([user.lat, user.lng], 12, { duration: 0.7 });
      return;
    }
    const pts = [[user.lat, user.lng], ...stations.slice(0, 6).map((s) => [s.lat, s.lng])];
    const bounds = L.latLngBounds(pts);
    if (bounds.isValid()) {
      map.fitBounds(bounds, { padding: [38, 38], maxZoom: 14, animate: true });
    }
  }, [user?.lat, user?.lng, stations?.length, map]);
  return null;
};

const StationMap = ({ stations = [], user, selected, best, onSelect, emergency = false }) => {
  const wrapRef = useRef(null);
  return (
    <div ref={wrapRef} className="relative h-full w-full">
      <MapContainer
        center={[user.lat, user.lng]}
        zoom={12}
        scrollWheelZoom
        zoomControl
        className="h-full w-full"
        style={{ height: "100%", width: "100%" }}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <Marker position={[user.lat, user.lng]} icon={userIcon}>
          <Popup>You are here</Popup>
        </Marker>
        {best && (
          <Polyline
            positions={[[user.lat, user.lng], [best.lat, best.lng]]}
            pathOptions={{ color: "#059669", weight: 4, opacity: 0.85, dashArray: "8 8" }}
          />
        )}
        {stations.map((s) => {
          const isBest = best && s.station_id === best.station_id;
          const isHost = s.station_type === "host";
          const variant = isBest ? "best" : emergency ? "emergency" : isHost ? "host" : "public";
          const label = isHost ? "🏠" : s.fast_charger_count > 0 ? "⚡" : "";
          return (
            <Marker
              key={s.station_id}
              position={[s.lat, s.lng]}
              icon={buildIcon({ variant, label })}
              eventHandlers={{ click: () => onSelect && onSelect(s) }}
            >
              <Popup>
                <div style={{ minWidth: 195 }}>
                  <div style={{ fontWeight: 700, fontFamily: "Outfit, sans-serif" }}>
                    {s.name}
                  </div>
                  <div style={{ fontSize: 11, fontWeight: 600, color: isHost ? "#c2410c" : "#1d4ed8", marginTop: 2 }}>
                    {sourceBadgeText(s)}
                  </div>
                  <div style={{ fontSize: 12, color: "#57534e", marginTop: 2 }}>
                    {s.distance_km} km • {s.available_slots}/{s.total_slots} slots • ₹{s.price_per_kwh}/kWh
                  </div>
                  <div style={{ fontSize: 12, marginTop: 4 }}>
                    ⚡ {s.charger_kw || s.charging_rate} kW · {s.connector_type}
                  </div>
                </div>
              </Popup>
            </Marker>
          );
        })}
        <ResizeController containerRef={wrapRef} />
        <FocusController selected={selected} />
        <BoundsController user={user} stations={stations} />
      </MapContainer>
      <div className="pointer-events-none absolute bottom-3 left-3 right-3 z-[400] flex flex-wrap items-center gap-x-2.5 gap-y-1 rounded-xl border border-stone-200 bg-white/95 px-2.5 py-1.5 text-[10px] font-medium text-stone-700 shadow-sm backdrop-blur-xs sm:right-auto sm:px-3 sm:text-[11px]">
        <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-blue-600" /> Public</span>
        <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-orange-600" /> Host</span>
        <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-emerald-600 ring-2 ring-amber-300" /> Top</span>
        <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-red-500" /> Low SoC</span>
      </div>
    </div>
  );
};

export default StationMap;
