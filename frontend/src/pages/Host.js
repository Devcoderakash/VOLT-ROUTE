import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import L from "leaflet";
import { MapContainer, Marker, TileLayer, useMap, useMapEvents } from "react-leaflet";
import {
  AlertTriangle, CheckCircle2, Clock, Crosshair, Home as HomeIcon,
  IndianRupee, LogOut, MapPin, PauseCircle, Play, RefreshCw,
  ShieldCheck, Store, Upload, Utensils, Wallet, XCircle, Zap,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { TurnstileWidget } from "@/components/TurnstileWidget";
import {
  acceptBooking, completeSession, declineBooking, fetchHostDashboard,
  fetchHostRequests, fetchProfileHosts, getHostAuth, loginHost, registerHost, resolveMediaUrl, setHostAuth,
  startSession, updateHostStation, uploadHostPhoto,
} from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { toast } from "sonner";

const UPI_REGEX = /^[a-zA-Z0-9._-]{2,256}@[a-zA-Z0-9]{2,64}$/;

const pinIcon = L.divIcon({
  html: `<div class="ev-marker ev-marker-host">🏠</div>`,
  className: "",
  iconSize: [34, 34],
  iconAnchor: [17, 17],
});

const PinSelector = ({ lat, lng, onPick }) => {
  useMapEvents({
    click(e) {
      onPick(Number(e.latlng.lat.toFixed(6)), Number(e.latlng.lng.toFixed(6)));
    },
  });
  const map = useMap();
  useEffect(() => {
    map.setView([lat, lng]);
  }, [lat, lng, map]);
  return <Marker position={[lat, lng]} icon={pinIcon} />;
};

const Host = () => {
  const { user, loading: authLoading, openLoginModal } = useAuth();
  const [ownedHosts, setOwnedHosts] = useState([]);
  const [auth, setAuthState] = useState(() => getHostAuth());
  const [viewMode, setViewMode] = useState(() => (getHostAuth() ? "dashboard" : "register"));

  useEffect(() => {
    if (!user) {
      setOwnedHosts([]);
      return;
    }
    fetchProfileHosts()
      .then((list) => {
        setOwnedHosts(list);
        if (list.length > 0 && !getHostAuth()) {
          const first = { station_id: list[0].station_id, host_token: "", name: list[0].name };
          setHostAuth(first);
          setAuthState(first);
          setViewMode("dashboard");
        }
      })
      .catch(() => {});
  }, [user]);

  const saveAuth = (next) => {
    setHostAuth(next);
    setAuthState(next);
    setViewMode(next ? "dashboard" : "register");
  };

  if (!authLoading && !user) {
    return (
      <main data-testid="host-page" className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
        <div className="rounded-3xl border border-stone-200 bg-white p-8 text-center shadow-xs">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-800">
            <Zap size={12} /> Peer-to-Peer Mobile-Station
          </span>
          <h1 className="mt-3 font-['Outfit'] text-3xl font-bold text-stone-900">Sign in to Host a Charger</h1>
          <p className="mx-auto mt-2 max-w-md text-sm text-stone-600">
            Verify your Google identity to register your home, shop, or dhaba EV point, accept driver requests, and track UPI payouts.
          </p>
          <Button
            onClick={() => openLoginModal("Sign in with Google to become a Mobile-Station host")}
            className="mt-6 rounded-full bg-orange-600 px-7 text-white hover:bg-orange-700"
          >
            Sign in with Google
          </Button>
          <p className="mt-4 text-[11px] text-stone-400">
            <Link to="/privacy" className="underline">Privacy Policy</Link> · <Link to="/terms" className="underline">Terms</Link>
          </p>
        </div>
      </main>
    );
  }

  return (
    <main data-testid="host-page" className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4 border-b border-stone-200/80 pb-6">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-800 ring-1 ring-amber-600/20">
            <Zap size={12} /> Peer-to-Peer Host Charging
          </span>
          <h1 className="mt-2 font-['Outfit'] text-3xl font-bold tracking-tight text-stone-900 sm:text-4xl">
            Be a Mobile-Station
          </h1>
          <p className="mt-1.5 max-w-2xl text-sm text-stone-600">
            Share your home, shop, restaurant, or highway dhaba EV charger with stranded or nearby EV drivers and get paid directly via UPI.
          </p>
        </div>
        {(auth || ownedHosts.length > 0) && (
          <div className="flex flex-wrap items-center gap-2">
            {ownedHosts.length > 1 && (
              <select
                className="h-9 rounded-full border border-stone-200 bg-white px-3 text-xs font-semibold"
                value={auth?.station_id || ownedHosts[0]?.station_id}
                onChange={(e) => {
                  const chosen = ownedHosts.find((h) => h.station_id === e.target.value);
                  if (chosen) saveAuth({ station_id: chosen.station_id, host_token: "", name: chosen.name });
                }}
              >
                {ownedHosts.map((h) => (
                  <option key={h.station_id} value={h.station_id}>{h.name}</option>
                ))}
              </select>
            )}
            <Button
              variant="outline"
              onClick={() => setViewMode(viewMode === "dashboard" ? "register" : "dashboard")}
              className="rounded-full border-stone-200 text-xs font-semibold"
            >
              {viewMode === "dashboard" ? "+ Register Another" : "Back to My Station"}
            </Button>
            {auth && (
              <Button
                variant="ghost"
                onClick={() => {
                  saveAuth(null);
                  toast.success("Switched host view");
                }}
                className="rounded-full text-xs font-semibold text-red-600 hover:bg-red-50"
              >
                <LogOut size={14} className="mr-1.5" /> Switch Host
              </Button>
            )}
          </div>
        )}
      </div>

      {viewMode === "dashboard" && auth ? (
        <HostDashboard auth={auth} onLogout={() => saveAuth(null)} />
      ) : (
        <HostRegistration
          defaultUser={user}
          onRegistered={(res) => {
            saveAuth({ station_id: res.station_id, host_token: res.host_token, name: res.name });
            fetchProfileHosts().then(setOwnedHosts).catch(() => {});
          }}
        />
      )}
    </main>
  );
};

const HostRegistration = ({ defaultUser, onRegistered }) => {
  const [form, setForm] = useState({
    name: "",
    host_name: defaultUser?.name || "",
    host_phone: defaultUser?.phone || "",
    host_category: "home",
    lat: 12.9716,
    lng: 77.5946,
    address: "",
    charger_kw: 3.3,
    connector_type: "15A socket",
    price_per_kwh: 18,
    open_from: "07:00",
    open_to: "22:00",
    host_upi_id: "",
    photo_url: "",
    safety_earthing: false,
    safety_evse: false,
    safety_mcb: false,
    terms_accepted: false,
    location_consent: false,
    phone_consent: false,
  });
  const [turnstileToken, setTurnstileToken] = useState("");
  const [uploadingPhoto, setUploadingPhoto] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [locating, setLocating] = useState(false);
  const [loginData, setLoginData] = useState({ station_id: "", host_phone: "" });
  const [loggingIn, setLoggingIn] = useState(false);

  const showHomeSocketWarning =
    form.connector_type === "15A socket" ||
    (form.host_category === "home" && Number(form.charger_kw) > 3.3);

  const detectGPS = () => {
    if (!navigator.geolocation) {
      toast.error("Geolocation not supported in this browser");
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setForm((f) => ({
          ...f,
          lat: Number(pos.coords.latitude.toFixed(6)),
          lng: Number(pos.coords.longitude.toFixed(6)),
        }));
        toast.success("GPS coordinates updated");
        setLocating(false);
      },
      (err) => {
        toast.error(`GPS failed: ${err.message}`);
        setLocating(false);
      },
      { enableHighAccuracy: true, timeout: 10000 }
    );
  };

  const handlePhotoUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      toast.error("Please choose a JPG, PNG, or WebP image smaller than 5 MB");
      return;
    }
    setUploadingPhoto(true);
    try {
      const uploaded = await uploadHostPhoto(file);
      setForm((f) => ({ ...f, photo_url: uploaded.photo_url }));
      toast.success("Photo verified & uploaded (EXIF GPS stripped)");
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Invalid photo file (JPG, PNG, or WebP up to 5 MB)");
    } finally {
      setUploadingPhoto(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const digits = form.host_phone.replace(/\D/g, "");
    if (!form.name.trim() || !form.host_name.trim() || !form.address.trim()) {
      toast.error("Please fill station name, your name, and address");
      return;
    }
    if (digits.length < 10 || digits.length > 15) {
      toast.error("Enter a valid 10–15 digit phone number");
      return;
    }
    if (!UPI_REGEX.test(form.host_upi_id.trim())) {
      toast.error("Enter a valid UPI ID (e.g. yourname@okicici)");
      return;
    }
    if (Number(form.charger_kw) < 1 || Number(form.charger_kw) > 60) {
      toast.error("Charger power must be between 1 and 60 kW");
      return;
    }
    if (Number(form.price_per_kwh) < 1 || Number(form.price_per_kwh) > 100) {
      toast.error("Price per kWh must be between ₹1 and ₹100");
      return;
    }
    if (!form.safety_earthing || !form.safety_evse || !form.safety_mcb || !form.terms_accepted) {
      toast.error("Please confirm all electrical safety checks and terms");
      return;
    }
    if (!form.location_consent || !form.phone_consent) {
      toast.error("Please confirm both explicit DPDP consents to publish station coordinates and phone");
      return;
    }

    setSubmitting(true);
    try {
      const res = await registerHost({
        ...form,
        charger_kw: Number(form.charger_kw),
        price_per_kwh: Number(form.price_per_kwh),
        lat: Number(form.lat),
        lng: Number(form.lng),
        photo_url: form.photo_url || null,
        cf_turnstile_response: turnstileToken || undefined,
      });
      toast.success(`Host station registered (${res.station_id})!`);
      onRegistered(res);
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Registration failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleLogin = async (e) => {
    e.preventDefault();
    if (!loginData.station_id.trim() || !loginData.host_phone.trim()) {
      toast.error("Enter both Station ID and registered Phone");
      return;
    }
    setLoggingIn(true);
    try {
      const res = await loginHost(loginData);
      toast.success(`Welcome back to ${res.name}`);
      onRegistered(res);
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Host login failed");
    } finally {
      setLoggingIn(false);
    }
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      <form onSubmit={handleSubmit} className="min-w-0 space-y-6 rounded-2xl border border-stone-200/90 bg-white p-5 shadow-xs sm:p-6 lg:col-span-8">
        <div>
          <h2 className="font-['Outfit'] text-xl font-bold text-stone-900">Register Your Charging Point</h2>
          <p className="text-xs text-stone-500">Your station appears alongside public chargers during open hours.</p>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <Label className="text-xs font-semibold text-stone-700">Station Display Name</Label>
            <Input
              data-testid="host-station-name"
              placeholder="e.g. Sharma Chai & Charge"
              value={form.name}
              onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
              className="mt-1.5 h-10 rounded-xl"
            />
          </div>
          <div>
            <Label className="text-xs font-semibold text-stone-700">Host Category</Label>
            <Select value={form.host_category} onValueChange={(v) => setForm((f) => ({ ...f, host_category: v }))}>
              <SelectTrigger data-testid="host-category-select" className="mt-1.5 h-10 rounded-xl">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="home"><span className="inline-flex items-center gap-1.5"><HomeIcon size={13} /> Home / Garage</span></SelectItem>
                <SelectItem value="shop"><span className="inline-flex items-center gap-1.5"><Store size={13} /> Local Shop / Tea Stall</span></SelectItem>
                <SelectItem value="restaurant"><span className="inline-flex items-center gap-1.5"><Utensils size={13} /> Restaurant / Cafe</span></SelectItem>
                <SelectItem value="dhaba"><span className="inline-flex items-center gap-1.5"><Utensils size={13} /> Highway Dhaba</span></SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div>
            <Label className="text-xs font-semibold text-stone-700">Host Full Name</Label>
            <Input
              data-testid="host-owner-name"
              placeholder="e.g. Ramesh Kumar"
              value={form.host_name}
              onChange={(e) => setForm((f) => ({ ...f, host_name: e.target.value }))}
              className="mt-1.5 h-10 rounded-xl"
            />
          </div>
          <div>
            <Label className="text-xs font-semibold text-stone-700">Phone Number (masked until booking accepted)</Label>
            <Input
              data-testid="host-phone"
              placeholder="9876543210"
              value={form.host_phone}
              onChange={(e) => setForm((f) => ({ ...f, host_phone: e.target.value }))}
              className="mt-1.5 h-10 rounded-xl"
            />
          </div>
        </div>

        {/* Location Picker */}
        <div className="space-y-3 rounded-2xl border border-stone-200/80 bg-stone-50/70 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Label className="flex items-center gap-1.5 text-xs font-semibold text-stone-700">
              <MapPin size={14} className="text-amber-600" /> Pin Charger Location (click map or use GPS)
            </Label>
            <Button type="button" variant="outline" size="sm" onClick={detectGPS} disabled={locating} className="rounded-xl bg-white text-xs">
              <Crosshair size={13} className="mr-1.5 text-emerald-600" /> {locating ? "Locating…" : "Use My GPS"}
            </Button>
          </div>
          <div className="h-52 overflow-hidden rounded-xl border border-stone-200">
            <MapContainer center={[form.lat, form.lng]} zoom={13} className="h-full w-full">
              <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
              <PinSelector lat={form.lat} lng={form.lng} onPick={(lat, lng) => setForm((f) => ({ ...f, lat, lng }))} />
            </MapContainer>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <Input
              type="number"
              step="0.000001"
              placeholder="Latitude"
              value={form.lat}
              onChange={(e) => setForm((f) => ({ ...f, lat: Number(e.target.value) }))}
              className="h-9 rounded-xl bg-white"
            />
            <Input
              type="number"
              step="0.000001"
              placeholder="Longitude"
              value={form.lng}
              onChange={(e) => setForm((f) => ({ ...f, lng: Number(e.target.value) }))}
              className="h-9 rounded-xl bg-white"
            />
            <Input
              data-testid="host-address"
              placeholder="Landmark / Street Address"
              value={form.address}
              onChange={(e) => setForm((f) => ({ ...f, address: e.target.value }))}
              className="h-9 rounded-xl bg-white"
            />
          </div>
        </div>

        {/* Charger Specs & Pricing */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <Label className="text-xs font-semibold text-stone-700">Connector Type</Label>
            <Select value={form.connector_type} onValueChange={(v) => setForm((f) => ({ ...f, connector_type: v }))}>
              <SelectTrigger data-testid="host-connector-select" className="mt-1.5 h-10 rounded-xl">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="15A socket">15A Socket</SelectItem>
                <SelectItem value="Type2">Type2 AC</SelectItem>
                <SelectItem value="Bharat AC-001">Bharat AC-001</SelectItem>
                <SelectItem value="CCS2">CCS2 DC</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div>
            <Label className="text-xs font-semibold text-stone-700">Charger Output (kW)</Label>
            <Input
              data-testid="host-kw"
              type="number"
              step="0.1"
              min={1}
              max={60}
              value={form.charger_kw}
              onChange={(e) => setForm((f) => ({ ...f, charger_kw: e.target.value }))}
              className="mt-1.5 h-10 rounded-xl"
            />
          </div>
          <div>
            <Label className="text-xs font-semibold text-stone-700">Price (₹ / kWh)</Label>
            <Input
              data-testid="host-price"
              type="number"
              step="0.5"
              min={1}
              max={100}
              value={form.price_per_kwh}
              onChange={(e) => setForm((f) => ({ ...f, price_per_kwh: e.target.value }))}
              className="mt-1.5 h-10 rounded-xl"
            />
          </div>
          <div>
            <Label className="text-xs font-semibold text-stone-700">UPI ID (for payouts)</Label>
            <Input
              data-testid="host-upi"
              placeholder="name@okicici"
              value={form.host_upi_id}
              onChange={(e) => setForm((f) => ({ ...f, host_upi_id: e.target.value }))}
              className="mt-1.5 h-10 rounded-xl"
            />
          </div>
        </div>

        {/* Safety warning for home 15A sockets */}
        <div className={`flex items-start gap-2.5 rounded-xl border p-3.5 text-xs ${
          showHomeSocketWarning && Number(form.charger_kw) > 3.3
            ? "border-red-300 bg-red-50 text-red-900"
            : "border-amber-200 bg-amber-50/80 text-amber-900"
        }`}>
          <AlertTriangle size={16} className="mt-0.5 shrink-0" />
          <div>
            <p className="font-semibold">Electrical Load Notice</p>
            <p className="mt-0.5 leading-relaxed">
              Normal home 15A sockets must not exceed ~3.3 kW continuous load unless a proper dedicated EVSE wallbox with appropriate cabling is installed.
            </p>
          </div>
        </div>

        {/* Open Hours & Photo */}
        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <Label className="text-xs font-semibold text-stone-700">Open From (IST)</Label>
            <Input type="time" value={form.open_from} onChange={(e) => setForm((f) => ({ ...f, open_from: e.target.value }))} className="mt-1.5 h-10 rounded-xl" />
          </div>
          <div>
            <Label className="text-xs font-semibold text-stone-700">Open To (IST)</Label>
            <Input type="time" value={form.open_to} onChange={(e) => setForm((f) => ({ ...f, open_to: e.target.value }))} className="mt-1.5 h-10 rounded-xl" />
          </div>
          <div>
            <Label className="text-xs font-semibold text-stone-700">Station Photo (JPG/PNG/WebP · max 5 MB)</Label>
            <label className="mt-1.5 flex h-10 cursor-pointer items-center gap-2 rounded-xl border border-stone-200 bg-stone-50 px-3 text-xs font-medium text-stone-700 hover:bg-stone-100">
              <Upload size={14} className="text-emerald-600" />
              <span className="truncate">
                {uploadingPhoto ? "Uploading…" : form.photo_url ? "Photo uploaded (EXIF stripped) ✓" : "Upload photo"}
              </span>
              <input type="file" accept="image/jpeg,image/png,image/webp" onChange={handlePhotoUpload} className="hidden" />
            </label>
            {form.photo_url && (
              <img
                src={resolveMediaUrl(form.photo_url)}
                alt="Uploaded station preview"
                className="mt-2 h-16 w-28 rounded-lg border border-stone-200 object-cover"
              />
            )}
          </div>
        </div>

        {/* Safety Checklist */}
        <div className="space-y-2.5 rounded-2xl border border-stone-200 bg-stone-50/60 p-4">
          <p className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-stone-700">
            <ShieldCheck size={14} className="text-emerald-600" /> Mandatory Safety Checklist
          </p>
          {[
            ["safety_earthing", "Proper earthing is verified at this charging outlet"],
            ["safety_evse", "Proper 15A industrial/domestic socket or dedicated EVSE is installed"],
            ["safety_mcb", "MCB / RCCB circuit breaker protection is installed"],
            ["terms_accepted", "I accept VoltRoute Host Safety Terms & accurate pricing policy"],
            ["location_consent", "I consent to display my pinned station coordinates to EV drivers on the map"],
            ["phone_consent", "I consent to share my phone number with a driver only after I accept their booking"],
          ].map(([key, label]) => (
            <label key={key} className="flex cursor-pointer items-center gap-2.5 text-xs text-stone-700">
              <input
                type="checkbox"
                data-testid={`check-${key}`}
                checked={form[key]}
                onChange={(e) => setForm((f) => ({ ...f, [key]: e.target.checked }))}
                className="h-4 w-4 rounded border-stone-300 text-emerald-600 focus:ring-emerald-600"
              />
              <span>{label}</span>
            </label>
          ))}
        </div>

        <TurnstileWidget action="host_register" onToken={setTurnstileToken} />

        <Button
          type="submit"
          data-testid="host-register-submit"
          disabled={submitting}
          className="h-11 w-full rounded-xl bg-emerald-600 text-sm font-semibold text-white shadow-xs hover:bg-emerald-700"
        >
          {submitting ? "Registering Mobile-Station…" : "Register & Open Host Dashboard"}
        </Button>
      </form>

      {/* Returning Host / Demo Station Access */}
      <div className="min-w-0 space-y-4 lg:col-span-4">
        <form onSubmit={handleLogin} className="rounded-2xl border border-stone-200/90 bg-white p-6 shadow-xs space-y-4">
          <div>
            <h3 className="font-['Outfit'] text-lg font-bold text-stone-900">Already Registered?</h3>
            <p className="text-xs text-stone-500">Access your Host Dashboard using your Station ID and phone.</p>
          </div>
          <div>
            <Label className="text-xs font-semibold text-stone-700">Station ID</Label>
            <Input
              data-testid="host-login-id"
              placeholder="e.g. HST-001"
              value={loginData.station_id}
              onChange={(e) => setLoginData((s) => ({ ...s, station_id: e.target.value }))}
              className="mt-1.5 h-10 rounded-xl"
            />
          </div>
          <div>
            <Label className="text-xs font-semibold text-stone-700">Registered Phone</Label>
            <Input
              data-testid="host-login-phone"
              placeholder="9845011223"
              value={loginData.host_phone}
              onChange={(e) => setLoginData((s) => ({ ...s, host_phone: e.target.value }))}
              className="mt-1.5 h-10 rounded-xl"
            />
          </div>
          <Button type="submit" variant="outline" disabled={loggingIn} className="w-full rounded-xl border-stone-300 font-semibold">
            {loggingIn ? "Signing in…" : "Open Host Dashboard"}
          </Button>
          <div className="rounded-xl bg-stone-50 p-3 text-[11px] text-stone-600 space-y-1">
            <p className="font-semibold text-stone-800">Demo Host Quick-Access:</p>
            <p>Tea Stall: <span className="font-mono">HST-001</span> · <span className="font-mono">9845011223</span></p>
            <p>Home EV: <span className="font-mono">HST-002</span> · <span className="font-mono">9900122334</span></p>
          </div>
        </form>
      </div>
    </div>
  );
};

const HostDashboard = ({ auth, onLogout }) => {
  const [dash, setDash] = useState(null);
  const [requests, setRequests] = useState([]);
  const [loading, setLoading] = useState(true);
  const [edit, setEdit] = useState({ price_per_kwh: 18, open_from: "07:00", open_to: "22:00" });
  const [kwhInputs, setKwhInputs] = useState({});
  const [tick, setTick] = useState(0);

  const loadAll = useCallback(async () => {
    try {
      const [d, reqs] = await Promise.all([
        fetchHostDashboard(auth.station_id, auth.host_token),
        fetchHostRequests(auth.station_id, auth.host_token),
      ]);
      setDash(d);
      setRequests(reqs);
      setEdit((prev) => ({
        price_per_kwh: d.station.price_per_kwh,
        open_from: d.station.open_from,
        open_to: d.station.open_to,
        ...prev._dirty ? prev : {},
      }));
    } catch (err) {
      if (err?.response?.status === 401 || err?.response?.status === 403 || err?.response?.status === 404) {
        toast.error("Host session expired or invalid");
        onLogout();
      }
    } finally {
      setLoading(false);
    }
  }, [auth.station_id, auth.host_token, onLogout]);

  useEffect(() => {
    loadAll();
    const poll = setInterval(loadAll, 5000);
    const timer = setInterval(() => setTick((t) => t + 1), 1000);
    return () => {
      clearInterval(poll);
      clearInterval(timer);
    };
  }, [loadAll]);

  const setStatus = async (host_status) => {
    try {
      await updateHostStation(auth.station_id, { host_status }, auth.host_token);
      toast.success(`Status updated to ${host_status}`);
      loadAll();
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Failed to update status");
    }
  };

  const saveSettings = async () => {
    try {
      await updateHostStation(
        auth.station_id,
        { price_per_kwh: Number(edit.price_per_kwh), open_from: edit.open_from, open_to: edit.open_to },
        auth.host_token
      );
      setEdit((e) => ({ ...e, _dirty: false }));
      toast.success("Price & open hours saved");
      loadAll();
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Failed to save settings");
    }
  };

  const onRespond = async (bookingId, action) => {
    try {
      if (action === "accept") await acceptBooking(bookingId, auth.host_token);
      else await declineBooking(bookingId, auth.host_token);
      toast.success(action === "accept" ? "Request accepted!" : "Request declined");
      loadAll();
    } catch (err) {
      toast.error(err?.response?.data?.detail || `Failed to ${action}`);
    }
  };

  const onStart = async (sessionId) => {
    try {
      await startSession(sessionId, auth.host_token);
      toast.success("Charging session started");
      loadAll();
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Failed to start session");
    }
  };

  const onComplete = async (sessionId, defaultKwh, isSimWallet = false) => {
    const kwh = isSimWallet ? null : Number(kwhInputs[sessionId] ?? defaultKwh ?? 10);
    if (!isSimWallet && (!kwh || kwh <= 0)) {
      toast.error("Enter valid kWh delivered (> 0)");
      return;
    }
    try {
      const res = await completeSession(sessionId, kwh, auth.host_token);
      toast.success(`Session completed! Amount: ₹${res.amount}`);
      loadAll();
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Failed to complete session");
    }
  };

  if (loading || !dash) {
    return <div className="rounded-2xl border border-stone-200 bg-white p-10 text-center text-sm text-stone-500">Loading host dashboard…</div>;
  }

  const st = dash.station;
  const activeReqs = requests.filter((r) => ["PENDING", "ACCEPTED", "CHARGING"].includes(r.status));

  return (
    <div data-testid="host-dashboard" className="space-y-6">
      {/* Station Header & Status Toggle */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-stone-200 bg-white p-6 shadow-xs">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-md bg-amber-50 px-2 py-0.5 text-xs font-bold uppercase text-amber-800 ring-1 ring-amber-600/20">
              {st.host_category}
            </span>
            <span className="font-mono text-xs text-stone-500">{st.station_id}</span>
            {st.verified && <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">✓ Verified</span>}
          </div>
          <h2 className="mt-1.5 font-['Outfit'] text-2xl font-bold text-stone-900">{st.name}</h2>
          <p className="text-xs text-stone-500">{st.address} · {st.charger_kw} kW ({st.connector_type}) · UPI: {st.host_upi_id}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {[
            { id: "available", label: "Available", cls: "bg-emerald-600 text-white" },
            { id: "busy", label: "Busy", cls: "bg-amber-500 text-white" },
            { id: "paused", label: "Paused", cls: "bg-stone-800 text-white" },
          ].map((opt) => (
            <button
              key={opt.id}
              data-testid={`host-status-${opt.id}`}
              onClick={() => setStatus(opt.id)}
              className={`rounded-full px-4 py-1.5 text-xs font-semibold transition-all ${
                st.host_status === opt.id ? opt.cls : "border border-stone-200 bg-stone-50 text-stone-700 hover:bg-stone-100"
              }`}
            >
              {opt.id === "paused" && <PauseCircle size={12} className="mr-1 inline" />}
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {/* Earnings Summary */}
      <div className="grid gap-4 sm:grid-cols-3">
        <SummaryCard icon={<Wallet size={18} />} label="Total Earnings (Settled)" value={`₹${dash.earnings.total_amount.toFixed(2)}`} />
        <SummaryCard icon={<Zap size={18} />} label="Energy Delivered" value={`${dash.earnings.total_kwh} kWh`} />
        <SummaryCard icon={<CheckCircle2 size={18} />} label="Completed Sessions" value={dash.earnings.completed_sessions} />
      </div>

      {/* Active Live Session Card (Driver First Name Only) */}
      {dash.live_session && (
        <div
          data-testid="host-live-session-card"
          className="rounded-2xl border border-emerald-300 bg-stone-950 p-5 text-white shadow-xs"
        >
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/20 px-2.5 py-0.5 text-[11px] font-bold text-emerald-300">
                  <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-400" /> Live Session Active
                </span>
                {dash.live_session.is_estimated && (
                  <span className="rounded-full bg-amber-500/20 px-2 py-0.5 text-[10px] font-semibold text-amber-200">
                    {dash.live_session.meter_label || "Estimated (demo metering)"}
                  </span>
                )}
              </div>
              <p className="mt-2 font-['Outfit'] text-lg font-bold">
                Driver: {dash.live_session.driver_first_name}
              </p>
              <p className="text-xs text-stone-300">
                Elapsed: {Math.floor((dash.live_session.elapsed_seconds || 0) / 60)}m {(dash.live_session.elapsed_seconds || 0) % 60}s ·{" "}
                Energy est.: {Number(dash.live_session.kwh_metered || 0).toFixed(3)} kWh ·{" "}
                Amount so far: <strong>₹{((dash.live_session.cost_so_far_paise || 0) / 100).toFixed(2)}</strong>
              </p>
              {dash.live_session.warning === "low_balance" && (
                <p className="mt-1 text-xs font-semibold text-amber-300">
                  Driver wallet balance running low — auto-stop may trigger soon.
                </p>
              )}
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {dash.live_session.meter_mode === "manual" && (
                <Input
                  type="number"
                  step="0.5"
                  min="0.5"
                  placeholder="Final kWh"
                  value={kwhInputs[dash.live_session.session_id] ?? dash.live_session.kwh_metered ?? ""}
                  onChange={(e) => setKwhInputs((k) => ({ ...k, [dash.live_session.session_id]: e.target.value }))}
                  className="h-9 w-28 rounded-xl bg-white text-stone-900"
                />
              )}
              <Button
                size="sm"
                variant="destructive"
                data-testid="host-end-live-session"
                onClick={() =>
                  onComplete(
                    dash.live_session.session_id,
                    dash.live_session.kwh_metered || 1,
                    dash.live_session.billing_mode === "wallet" && dash.live_session.meter_mode !== "manual"
                  )
                }
                className="rounded-xl px-4 font-semibold"
              >
                End Session
              </Button>
            </div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Incoming Requests */}
        <div className="min-w-0 space-y-4 rounded-2xl border border-stone-200 bg-white p-5 shadow-xs sm:p-6 lg:col-span-7">
          <div className="flex items-center justify-between">
            <h3 className="font-['Outfit'] text-lg font-bold text-stone-900">Incoming Requests & Active Sessions</h3>
            <Button variant="ghost" size="sm" onClick={loadAll} className="rounded-xl text-xs">
              <RefreshCw size={13} className="mr-1" /> Refresh
            </Button>
          </div>
          {activeReqs.length === 0 ? (
            <div className="rounded-xl border border-dashed border-stone-200 p-8 text-center text-sm text-stone-500">
              No pending or active charging requests right now.
            </div>
          ) : (
            <div className="space-y-3">
              {activeReqs.map((r) => {
                const rem = Math.max(0, (r.seconds_remaining || 0) - (tick % 5));
                const mm = String(Math.floor(rem / 60)).padStart(2, "0");
                const ss = String(rem % 60).padStart(2, "0");
                return (
                  <div key={r.booking_id} data-testid={`host-req-${r.booking_id}`} className="rounded-xl border border-stone-200 bg-stone-50/60 p-4 space-y-3">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <p className="font-['Outfit'] text-base font-bold text-stone-900">{r.name} · <span className="text-sm font-medium text-stone-600">{r.phone}</span></p>
                        <p className="text-xs text-stone-500">Arrival: {r.expected_arrival} · Needs ~{r.required_charge} kWh</p>
                      </div>
                      <div className="flex items-center gap-2">
                        {r.status === "PENDING" && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-bold text-amber-800">
                            <Clock size={12} /> {mm}:{ss} left
                          </span>
                        )}
                        <span className="rounded-full bg-white px-2.5 py-0.5 text-xs font-semibold text-stone-700 ring-1 ring-stone-200">{r.status}</span>
                      </div>
                    </div>

                    {r.status === "PENDING" && (
                      <div className="flex gap-2">
                        <Button size="sm" data-testid={`accept-${r.booking_id}`} onClick={() => onRespond(r.booking_id, "accept")} className="rounded-xl bg-emerald-600 text-white hover:bg-emerald-700">
                          <CheckCircle2 size={14} className="mr-1" /> Accept
                        </Button>
                        <Button size="sm" variant="outline" data-testid={`decline-${r.booking_id}`} onClick={() => onRespond(r.booking_id, "decline")} className="rounded-xl border-red-200 text-red-600 hover:bg-red-50">
                          <XCircle size={14} className="mr-1" /> Decline
                        </Button>
                      </div>
                    )}

                    {r.status === "ACCEPTED" && r.session_id && (
                      <div className="flex flex-wrap items-center gap-2">
                        <Button size="sm" data-testid={`start-${r.session_id}`} onClick={() => onStart(r.session_id)} className="rounded-xl bg-stone-900 text-white hover:bg-stone-800">
                          <Play size={13} className="mr-1" /> Start Charging
                        </Button>
                      </div>
                    )}

                    {(r.status === "CHARGING" || r.status === "ACCEPTED") && r.session_id && (
                      <div className="flex flex-wrap items-center gap-2 border-t border-stone-200/80 pt-3">
                        <Input
                          type="number"
                          step="0.5"
                          min="0.5"
                          placeholder={`kWh (e.g. ${r.required_charge})`}
                          value={kwhInputs[r.session_id] ?? r.required_charge}
                          onChange={(e) => setKwhInputs((k) => ({ ...k, [r.session_id]: e.target.value }))}
                          className="h-9 w-36 rounded-xl bg-white"
                        />
                        <Button size="sm" data-testid={`complete-${r.session_id}`} onClick={() => onComplete(r.session_id, r.required_charge)} className="rounded-xl bg-emerald-600 text-white hover:bg-emerald-700">
                          Complete & Bill (₹/kWh: {st.price_per_kwh})
                        </Button>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Edit Price / Timing + Past Sessions */}
        <div className="min-w-0 space-y-6 lg:col-span-5">
          <div className="rounded-2xl border border-stone-200 bg-white p-6 shadow-xs space-y-4">
            <h3 className="font-['Outfit'] text-lg font-bold text-stone-900">Tariff & Open Hours</h3>
            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <Label className="text-xs font-semibold text-stone-700">₹ / kWh</Label>
                <Input
                  type="number"
                  min={1}
                  max={100}
                  value={edit.price_per_kwh}
                  onChange={(e) => setEdit((s) => ({ ...s, price_per_kwh: e.target.value, _dirty: true }))}
                  className="mt-1 h-9 rounded-xl"
                />
              </div>
              <div>
                <Label className="text-xs font-semibold text-stone-700">Open From</Label>
                <Input
                  type="time"
                  value={edit.open_from}
                  onChange={(e) => setEdit((s) => ({ ...s, open_from: e.target.value, _dirty: true }))}
                  className="mt-1 h-9 rounded-xl"
                />
              </div>
              <div>
                <Label className="text-xs font-semibold text-stone-700">Open To</Label>
                <Input
                  type="time"
                  value={edit.open_to}
                  onChange={(e) => setEdit((s) => ({ ...s, open_to: e.target.value, _dirty: true }))}
                  className="mt-1 h-9 rounded-xl"
                />
              </div>
            </div>
            <Button onClick={saveSettings} className="w-full rounded-xl bg-stone-900 text-white hover:bg-stone-800">
              Save Changes
            </Button>
          </div>

          <div className="rounded-2xl border border-stone-200 bg-white p-6 shadow-xs space-y-3">
            <h3 className="font-['Outfit'] text-lg font-bold text-stone-900">Past Sessions</h3>
            {dash.past_sessions.length === 0 ? (
              <p className="text-xs text-stone-500">No sessions recorded yet.</p>
            ) : (
              <div className="max-h-72 space-y-2 overflow-y-auto pr-1">
                {dash.past_sessions.map((s) => (
                  <div key={s.session_id} className="flex items-center justify-between rounded-xl border border-stone-100 bg-stone-50 px-3 py-2.5 text-xs">
                    <div>
                      <p className="font-semibold text-stone-900">{s.driver_name} · {s.status}</p>
                      <p className="text-stone-500">{s.kwh_delivered || 0} kWh · {s.session_id}</p>
                    </div>
                    <span className="inline-flex items-center font-['Outfit'] text-sm font-bold text-emerald-700">
                      <IndianRupee size={13} /> {Number(s.amount || 0).toFixed(2)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

const SummaryCard = ({ icon, label, value }) => (
  <div className="flex items-center gap-3.5 rounded-2xl border border-stone-200 bg-white p-5 shadow-xs">
    <span className="grid h-10 w-10 place-items-center rounded-xl bg-emerald-50 text-emerald-700">{icon}</span>
    <div>
      <p className="text-[11px] font-semibold uppercase tracking-wider text-stone-500">{label}</p>
      <p className="font-['Outfit'] text-2xl font-bold text-stone-900">{value}</p>
    </div>
  </div>
);

export default Host;
