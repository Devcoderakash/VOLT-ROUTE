import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { VEHICLES } from "@/data/vehicles";
import { useAuth } from "@/context/AuthContext";
import { fetchVehicles } from "@/lib/api";

const EVContext = createContext(null);

export const EVProvider = ({ children }) => {
  const { user } = useAuth();
  const [form, setForm] = useState({
    battery_level: 42,
    required_charge: 30,
    vehicle_range_km: VEHICLES[0].range_km,
    user_lat: 12.9716,
    user_lng: 77.5946,
    locationLabel: "MG Road, Bangalore",
  });
  const [vehicle, setVehicle] = useState({
    mode: "preset",
    id: VEHICLES[0].id,
    custom: { brand: "", model: "", range_km: 350, battery_kwh: 40 },
  });

  const syncDefaultVehicle = useCallback(async () => {
    if (!user) return;
    try {
      const list = await fetchVehicles();
      const def = list.find((v) => v.is_default) || list[0];
      if (!def) return;
      const presetMatch = VEHICLES.find(
        (p) => `${p.brand} ${p.model}`.toLowerCase() === def.model.toLowerCase() || p.model.toLowerCase() === def.model.toLowerCase()
      );
      if (presetMatch) {
        setVehicle((s) => ({ ...s, mode: "preset", id: presetMatch.id }));
      } else {
        setVehicle((s) => ({
          ...s,
          mode: "custom",
          custom: {
            brand: "",
            model: def.model,
            range_km: def.range_km,
            battery_kwh: def.battery_kwh,
          },
        }));
      }
      setForm((f) => ({ ...f, vehicle_range_km: Number(def.range_km) }));
    } catch {
      // Ignore silent sync errors
    }
  }, [user]);

  useEffect(() => {
    syncDefaultVehicle();
  }, [syncDefaultVehicle]);

  const value = useMemo(
    () => ({ form, setForm, vehicle, setVehicle, syncDefaultVehicle }),
    [form, vehicle, syncDefaultVehicle]
  );
  return <EVContext.Provider value={value}>{children}</EVContext.Provider>;
};

export const useEV = () => {
  const ctx = useContext(EVContext);
  if (!ctx) throw new Error("useEV must be used inside EVProvider");
  return ctx;
};
