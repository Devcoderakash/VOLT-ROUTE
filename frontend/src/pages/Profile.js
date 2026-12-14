import { useCallback, useEffect, useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import * as Tabs from "@radix-ui/react-tabs";
import {
  BatteryCharging,
  Calendar,
  Car,
  CheckCircle2,
  CreditCard,
  Download,
  IndianRupee,
  Leaf,
  LifeBuoy,
  LogOut,
  Plus,
  Settings,
  ShieldCheck,
  Star,
  Store,
  Trash2,
  User,
  Zap,
} from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useAuth } from "@/context/AuthContext";
import { useEV } from "@/context/EVContext";
import {
  createVehicle,
  deleteProfileAccount,
  deleteVehicle,
  exportProfileData,
  fetchConsents,
  fetchProfileBookings,
  fetchProfileEarnings,
  fetchProfileHosts,
  fetchProfileSessions,
  fetchProfileStats,
  fetchVehicles,
  updateConsent,
  updateHostStation,
  updateProfile,
  updateVehicle,
} from "@/lib/api";

const TAB_DEFS = [
  { id: "overview", label: "Overview", icon: User },
  { id: "vehicles", label: "Vehicles", icon: Car },
  { id: "bookings", label: "Bookings", icon: Calendar },
  { id: "payments", label: "Payments & Earnings", icon: CreditCard },
  { id: "host", label: "My Mobile-Station", icon: Store },
  { id: "settings", label: "Settings", icon: Settings },
];

export default function Profile() {
  const { user, loading: authLoading, setUser, refreshUser, logout } = useAuth();
  const { syncDefaultVehicle } = useEV();
  const location = useLocation();
  const navigate = useNavigate();

  const [tab, setTab] = useState("overview");
  const [loading, setLoading] = useState(true);
  const [stats, setStats] = useState(null);
  const [vehicles, setVehicles] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [hosts, setHosts] = useState([]);
  const [earnings, setEarnings] = useState(null);
  const [consents, setConsents] = useState({});
  const [exportingData, setExportingData] = useState(false);

  const [profileForm, setProfileForm] = useState({ name: "", phone: "", language: "en", notification_prefs: {} });
  const [savingProfile, setSavingProfile] = useState(false);

  const [vehModalOpen, setVehModalOpen] = useState(false);
  const [vehForm, setVehForm] = useState({
    model: "",
    range_km: "350",
    battery_kwh: "40",
    connector_type: "CCS2",
    plate_number: "",
    is_default: true,
  });
  const [savingVeh, setSavingVeh] = useState(false);

  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [deletingAcct, setDeletingAcct] = useState(false);

  const loadAll = useCallback(async () => {
    if (!user) return;
    setLoading(true);
    try {
      const [sRes, vRes, bRes, sesRes, hRes, cRes] = await Promise.all([
        fetchProfileStats(),
        fetchVehicles(),
        fetchProfileBookings(),
        fetchProfileSessions(),
        fetchProfileHosts(),
        fetchConsents().catch(() => ({ current: {} })),
      ]);
      setStats(sRes);
      setVehicles(vRes);
      setBookings(bRes);
      setSessions(sesRes);
      setHosts(hRes);
      setConsents(cRes?.current || {});
      if (hRes.length > 0 || user.role === "host" || user.role === "both") {
        try {
          setEarnings(await fetchProfileEarnings());
        } catch {
          setEarnings(null);
        }
      } else {
        setEarnings(null);
      }
    } catch {
      toast.error("Could not load profile details");
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    if (user) {
      setProfileForm({
        name: user.name || "",
        phone: user.phone || "",
        language: user.language || "en",
        notification_prefs: user.notification_prefs || { booking_updates: true, rescue_alerts: true, promos: false },
      });
      loadAll();
    }
  }, [user, loadAll]);

  if (!authLoading && !user) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  if (authLoading || (loading && !stats)) {
    return (
      <main className="mx-auto max-w-5xl space-y-4 px-4 py-8 sm:px-6">
        <div className="h-28 animate-pulse rounded-3xl border border-stone-200 bg-white" />
        <div className="grid gap-4 sm:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-24 animate-pulse rounded-2xl border border-stone-200 bg-white" />
          ))}
        </div>
      </main>
    );
  }

  const saveProfileFields = async (patch) => {
    setSavingProfile(true);
    try {
      const updated = await updateProfile(patch);
      setUser(updated);
      toast.success("Profile updated");
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Failed to update profile");
    } finally {
      setSavingProfile(false);
    }
  };

  const handleAddVehicle = async (e) => {
    e.preventDefault();
    setSavingVeh(true);
    try {
      await createVehicle({
        model: vehForm.model.trim(),
        range_km: Number(vehForm.range_km),
        battery_kwh: Number(vehForm.battery_kwh),
        connector_type: vehForm.connector_type,
        plate_number: vehForm.plate_number.trim() || null,
        is_default: vehForm.is_default,
      });
      toast.success("Vehicle added");
      setVehModalOpen(false);
      setVehForm({ model: "", range_km: "350", battery_kwh: "40", connector_type: "CCS2", plate_number: "", is_default: false });
      await Promise.all([loadAll(), syncDefaultVehicle()]);
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Could not add vehicle");
    } finally {
      setSavingVeh(false);
    }
  };

  const handleSetDefault = async (vid) => {
    try {
      await updateVehicle(vid, { is_default: true });
      toast.success("Default EV updated — Dashboard prefilled");
      await Promise.all([loadAll(), syncDefaultVehicle()]);
    } catch {
      toast.error("Failed to set default vehicle");
    }
  };

  const handleDeleteVehicle = async (vid) => {
    try {
      await deleteVehicle(vid);
      toast.success("Vehicle deleted");
      await Promise.all([loadAll(), syncDefaultVehicle()]);
    } catch {
      toast.error("Failed to remove vehicle");
    }
  };

  const toggleHostQuickStatus = async (stationId, hostStatus) => {
    try {
      await updateHostStation(stationId, { host_status: hostStatus });
      toast.success(`Station status set to ${hostStatus}`);
      loadAll();
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Failed to toggle station status");
    }
  };

  const handleDeleteAccount = async () => {
    setDeletingAcct(true);
    try {
      await deleteProfileAccount();
      toast.success("Your account has been deleted and personal data anonymized.");
      await refreshUser();
      navigate("/", { replace: true });
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Account deletion failed");
    } finally {
      setDeletingAcct(false);
    }
  };

  return (
    <main data-testid="profile-page" className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      {/* Header Banner */}
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4 rounded-3xl border border-stone-200 bg-white p-5 shadow-xs sm:p-6">
        <div className="flex items-center gap-4">
          {user.picture_url ? (
            <img src={user.picture_url} alt={user.name} className="h-14 w-14 rounded-2xl object-cover ring-2 ring-emerald-100" />
          ) : (
            <div className="grid h-14 w-14 place-items-center rounded-2xl bg-emerald-600 font-['Outfit'] text-xl font-bold text-white">
              {(user.name || "EV")[0]}
            </div>
          )}
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="font-['Outfit'] text-2xl font-bold text-stone-900">{user.name}</h1>
              <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold capitalize text-emerald-700 ring-1 ring-emerald-600/20">
                {user.role}
              </span>
            </div>
            <p className="text-xs text-stone-500">{user.email}</p>
          </div>
        </div>
        <Button variant="outline" size="sm" onClick={logout} className="rounded-full text-red-600 hover:bg-red-50">
          <LogOut size={14} className="mr-1.5" /> Logout
        </Button>
      </div>

      <Tabs.Root value={tab} onValueChange={setTab}>
        <Tabs.List className="mb-6 flex gap-1.5 overflow-x-auto rounded-2xl border border-stone-200 bg-white p-1.5">
          {TAB_DEFS.map((t) => {
            const Icon = t.icon;
            return (
              <Tabs.Trigger
                key={t.id}
                value={t.id}
                className={`flex shrink-0 items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold transition-colors ${
                  tab === t.id ? "bg-emerald-600 text-white shadow-xs" : "text-stone-600 hover:bg-stone-100"
                }`}
              >
                <Icon size={14} />
                <span>{t.label}</span>
              </Tabs.Trigger>
            );
          })}
        </Tabs.List>

        {/* OVERVIEW */}
        <Tabs.Content value="overview" className="space-y-6">
          {stats && (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <StatCard icon={<BatteryCharging size={17} />} label="Total Charged" value={`${stats.total_kwh_charged} kWh`} sub={`${stats.completed_sessions} sessions`} />
              <StatCard icon={<IndianRupee size={17} />} label="Money Spent" value={`₹${stats.money_spent.toLocaleString("en-IN")}`} sub={`${stats.total_bookings} bookings`} />
              <StatCard
                icon={<Leaf size={17} />}
                label="CO₂ Saved (est.)"
                value={`${stats.co2_saved_kg} kg`}
                sub={`${stats.green_credits || 0} Green Credits`}
              />
              <StatCard icon={<CreditCard size={17} />} label="Wallet Balance" value={`₹${((stats.available_balance_paise || 0) / 100).toFixed(2)}`} sub="Simulated wallet" />
              <StatCard icon={<LifeBuoy size={17} />} label="Rescue Bookings" value={stats.rescue_bookings_used} sub="Last-resort rescues" />
            </div>
          )}

          <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-xs sm:p-6">
            <h2 className="font-['Outfit'] text-lg font-bold text-stone-900">Contact &amp; Identity</h2>
            <p className="mt-0.5 text-xs text-stone-500">Your Google name and phone prefill charging bookings automatically.</p>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <div>
                <Label className="text-xs font-semibold">Full Name</Label>
                <Input
                  value={profileForm.name}
                  onChange={(e) => setProfileForm((p) => ({ ...p, name: e.target.value }))}
                  className="mt-1.5 h-10 rounded-xl"
                />
              </div>
              <div>
                <div className="flex items-center justify-between">
                  <Label className="text-xs font-semibold">Phone Number</Label>
                  <span className="text-[11px] font-medium text-amber-700">
                    {user.phone_verified ? "Verified ✓" : "Unverified (no OTP service)"}
                  </span>
                </div>
                <Input
                  placeholder="+91 98765 43210"
                  value={profileForm.phone}
                  onChange={(e) => setProfileForm((p) => ({ ...p, phone: e.target.value }))}
                  className="mt-1.5 h-10 rounded-xl"
                />
              </div>
            </div>
            <div className="mt-4 flex justify-end">
              <Button
                disabled={savingProfile}
                onClick={() => saveProfileFields({ name: profileForm.name, phone: profileForm.phone })}
                className="rounded-xl bg-emerald-600 text-white hover:bg-emerald-700"
              >
                {savingProfile ? "Saving…" : "Save Profile"}
              </Button>
            </div>
          </div>
        </Tabs.Content>

        {/* VEHICLES */}
        <Tabs.Content value="vehicles" className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="font-['Outfit'] text-lg font-bold text-stone-900">Saved EV Garage</h2>
              <p className="text-xs text-stone-500">Your default vehicle prefills range &amp; specs on the Dashboard.</p>
            </div>
            <Button size="sm" className="rounded-full bg-emerald-600 text-white hover:bg-emerald-700" onClick={() => setVehModalOpen(true)}>
              <Plus size={14} className="mr-1" /> Add Vehicle
            </Button>
          </div>

          {vehicles.length === 0 ? (
            <EmptyBox title="No saved vehicles" desc="Add your EV so VoltRoute remembers your exact range and connector." />
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              {vehicles.map((v) => (
                <div key={v.id} className="flex flex-col justify-between rounded-2xl border border-stone-200 bg-white p-4 shadow-xs">
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="font-['Outfit'] text-base font-bold text-stone-900">{v.model}</h3>
                      {v.is_default && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-bold text-emerald-700">
                          <CheckCircle2 size={11} /> Default
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-xs text-stone-600">
                      {v.range_km} km range · {v.battery_kwh} kWh · {v.connector_type}
                      {v.plate_number ? ` · ${v.plate_number}` : ""}
                    </p>
                  </div>
                  <div className="mt-4 flex items-center justify-end gap-2">
                    {!v.is_default && (
                      <Button size="sm" variant="outline" className="h-8 rounded-lg text-xs" onClick={() => handleSetDefault(v.id)}>
                        Set Default
                      </Button>
                    )}
                    <Button size="sm" variant="ghost" className="h-8 rounded-lg text-xs text-red-600" onClick={() => handleDeleteVehicle(v.id)}>
                      <Trash2 size={13} className="mr-1" /> Remove
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Tabs.Content>

        {/* BOOKINGS */}
        <Tabs.Content value="bookings" className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-['Outfit'] text-lg font-bold text-stone-900">Booking History</h2>
            <Link to="/bookings" className="text-xs font-semibold text-emerald-700 hover:underline">
              Open live bookings view →
            </Link>
          </div>
          {bookings.length === 0 ? (
            <EmptyBox title="No bookings yet" desc="Reserve a bay on the Dashboard to see your trip history here." />
          ) : (
            <div className="space-y-3">
              {bookings.map((b) => (
                <div key={b.booking_id} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-stone-200 bg-white p-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-['Outfit'] font-bold text-stone-900">{b.station_name}</span>
                      <span className="rounded bg-stone-100 px-2 py-0.5 text-[10px] font-semibold uppercase text-stone-700">{b.status}</span>
                    </div>
                    <p className="mt-0.5 text-xs text-stone-500">
                      Bay #{b.slot_number} · Arrival {b.expected_arrival}
                      {b.host_phone ? ` · Host: ${b.host_phone}` : ""}
                    </p>
                  </div>
                  {b.amount > 0 && <span className="font-['Outfit'] font-bold text-emerald-700">₹{Number(b.amount).toFixed(2)}</span>}
                </div>
              ))}
            </div>
          )}
        </Tabs.Content>

        {/* PAYMENTS & EARNINGS */}
        <Tabs.Content value="payments" className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4">
            <div>
              <p className="font-['Outfit'] text-base font-bold text-stone-900">
                Charging Wallet: ₹{((stats?.available_balance_paise ?? user?.wallet_balance_paise ?? 0) / 100).toFixed(2)}
              </p>
              <p className="text-xs text-stone-600">
                Green Credits: {stats?.green_credits || 0} · Manage top-ups &amp; per-session charge ledger.
              </p>
            </div>
            <div className="flex gap-2">
              <Link to="/wallet">
                <Button size="sm" className="rounded-xl bg-emerald-600 text-white hover:bg-emerald-700">Open Wallet</Button>
              </Link>
              <Link to="/session">
                <Button size="sm" variant="outline" className="rounded-xl">Live Session</Button>
              </Link>
            </div>
          </div>

          <div className="space-y-3">
            <h2 className="font-['Outfit'] text-lg font-bold text-stone-900">Charging Sessions &amp; Payments</h2>
            {sessions.length === 0 ? (
              <EmptyBox title="No charging sessions yet" desc="Completed sessions and UPI payments appear here." />
            ) : (
              <div className="space-y-2.5">
                {sessions.map((s) => (
                  <div key={s.session_id} className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-stone-200 bg-white p-4 text-sm">
                    <div>
                      <p className="font-semibold text-stone-900">{s.station_name}</p>
                      <p className="text-xs text-stone-500">
                        {s.kwh_delivered || 0} kWh · Status: {s.status} · Payment: {s.payment_status}
                      </p>
                    </div>
                    <span className="font-['Outfit'] text-base font-bold text-stone-900">₹{Number(s.amount || 0).toFixed(2)}</span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="space-y-3">
            <h2 className="font-['Outfit'] text-lg font-bold text-stone-900">Host Earnings</h2>
            {!earnings ? (
              <EmptyBox title="Host earnings unavailable" desc="Register a Mobile-Station under Host Hub to earn payouts via UPI." />
            ) : (
              <>
                <div className="grid gap-3 sm:grid-cols-3">
                  <StatCard icon={<IndianRupee size={17} />} label="Total Earned" value={`₹${earnings.total_earned.toFixed(2)}`} sub="Gross session revenue" />
                  <StatCard icon={<Zap size={17} />} label="Net Host Earnings" value={`₹${earnings.net_earned.toFixed(2)}`} sub="After platform fee" />
                  <StatCard icon={<CreditCard size={17} />} label="Pending Payouts" value={`₹${earnings.pending_payouts.toFixed(2)}`} sub="Awaiting settlement confirmation" />
                </div>
                {earnings.per_station.map((ps) => (
                  <div key={ps.station_id} className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-stone-200 bg-white p-4 text-xs">
                    <div>
                      <p className="font-['Outfit'] text-sm font-bold text-stone-900">{ps.name}</p>
                      <p className="text-stone-500">
                        {ps.completed_sessions} sessions · {ps.total_kwh} kWh · Verification: <strong className="capitalize">{ps.verification_status}</strong>
                      </p>
                    </div>
                    <span className="font-['Outfit'] text-base font-bold text-emerald-700">₹{ps.gross_earned.toFixed(2)}</span>
                  </div>
                ))}
              </>
            )}
          </div>
        </Tabs.Content>

        {/* MY MOBILE-STATION */}
        <Tabs.Content value="host" className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="font-['Outfit'] text-lg font-bold text-stone-900">My Mobile-Stations</h2>
              <p className="text-xs text-stone-500">Toggle availability quickly or open the full Host Hub for live requests.</p>
            </div>
            <Link to="/host" className="rounded-full bg-orange-600 px-4 py-2 text-xs font-semibold text-white hover:bg-orange-700">
              Open Host Hub
            </Link>
          </div>
          {hosts.length === 0 ? (
            <EmptyBox title="No Mobile-Stations registered" desc="Earn from your home, shop, or dhaba charger via VoltRoute." />
          ) : (
            <div className="space-y-3">
              {hosts.map((h) => (
                <div key={h.station_id} className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-stone-200 bg-white p-5">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-['Outfit'] text-lg font-bold text-stone-900">{h.name}</span>
                      <span className="rounded-full bg-stone-100 px-2.5 py-0.5 text-[11px] font-semibold capitalize text-stone-700">
                        {h.verification_status}
                      </span>
                      <span className="inline-flex items-center gap-0.5 text-xs font-semibold text-amber-600">
                        <Star size={12} className="fill-amber-400" /> {h.rating} ({h.rating_count})
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-stone-500">
                      {h.station_id} · {h.charger_kw} kW ({h.connector_type}) · ₹{h.price_per_kwh}/kWh · {h.open_from}–{h.open_to} IST
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {["available", "busy", "paused"].map((st) => (
                      <button
                        key={st}
                        type="button"
                        onClick={() => toggleHostQuickStatus(h.station_id, st)}
                        className={`rounded-full px-3 py-1 text-xs font-semibold capitalize ${
                          h.host_status === st ? "bg-stone-900 text-white" : "border border-stone-200 bg-stone-50 text-stone-700 hover:bg-stone-100"
                        }`}
                      >
                        {st}
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Tabs.Content>

        {/* SETTINGS */}
        <Tabs.Content value="settings" className="space-y-6">
          <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-xs space-y-4 sm:p-6">
            <h2 className="font-['Outfit'] text-lg font-bold text-stone-900">Preferences</h2>
            <div className="max-w-xs">
              <Label className="text-xs font-semibold">Language</Label>
              <select
                className="mt-1.5 h-10 w-full rounded-xl border border-stone-200 bg-white px-3 text-sm"
                value={profileForm.language}
                onChange={(e) => {
                  const language = e.target.value;
                  setProfileForm((p) => ({ ...p, language }));
                  saveProfileFields({ language });
                }}
              >
                <option value="en">English</option>
                <option value="hi">Hindi (हिन्दी)</option>
                <option value="kn">Kannada (ಕನ್ನಡ)</option>
                <option value="ta">Tamil (தமிழ்)</option>
                <option value="te">Telugu (తెలుగు)</option>
              </select>
            </div>

            <div className="space-y-3 border-t border-stone-100 pt-4">
              {[
                ["booking_updates", "Booking & Host Acceptance Alerts"],
                ["rescue_alerts", "Low-Battery Emergency Rescue Alerts"],
                ["promos", "Charging Discounts & Community Updates"],
              ].map(([key, label]) => (
                <div key={key} className="flex items-center justify-between gap-4">
                  <span className="text-sm text-stone-700">{label}</span>
                  <Switch
                    checked={Boolean(profileForm.notification_prefs?.[key])}
                    onCheckedChange={(checked) => {
                      const next = { ...(profileForm.notification_prefs || {}), [key]: checked };
                      setProfileForm((p) => ({ ...p, notification_prefs: next }));
                      saveProfileFields({ notification_prefs: next });
                    }}
                  />
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-xs space-y-4 sm:p-6">
            <div>
              <h2 className="font-['Outfit'] text-lg font-bold text-stone-900">Privacy, Consents &amp; Your Data (DPDP Act)</h2>
              <p className="mt-0.5 text-xs text-stone-500">
                Withdraw optional processing consents anytime or download a portable JSON copy of all personal &amp; transaction data.
              </p>
            </div>

            <div className="space-y-3 border-t border-stone-100 pt-4">
              {[
                ["location_charging", "GPS & Location Sharing for Charger Discovery"],
                ["phone_booking_host", "Phone Contact Sharing on Booking Acceptance"],
                ["essential_cookies", "Essential Authentication Session Cookie Notice"],
              ].map(([purpose, label]) => {
                const isGranted = consents?.[purpose]?.granted ?? false;
                return (
                  <div key={purpose} className="flex items-center justify-between gap-4">
                    <span className="text-sm text-stone-700">{label}</span>
                    <Switch
                      checked={Boolean(isGranted)}
                      onCheckedChange={async (checked) => {
                        try {
                          await updateConsent({ purpose, granted: checked });
                          setConsents((prev) => ({
                            ...prev,
                            [purpose]: { ...(prev?.[purpose] || {}), granted: checked },
                          }));
                          toast.success(checked ? "Consent recorded" : "Consent withdrawn");
                        } catch {
                          toast.error("Could not update consent");
                        }
                      }}
                    />
                  </div>
                );
              })}
            </div>

            <div className="flex flex-wrap items-center gap-3 border-t border-stone-100 pt-4">
              <Button
                type="button"
                variant="outline"
                disabled={exportingData}
                onClick={async () => {
                  setExportingData(true);
                  try {
                    const data = await exportProfileData();
                    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement("a");
                    a.href = url;
                    a.download = `voltroute-data-${user?.id || "export"}.json`;
                    a.click();
                    URL.revokeObjectURL(url);
                    toast.success("Downloaded personal data archive (JSON)");
                  } catch {
                    toast.error("Could not export your data");
                  } finally {
                    setExportingData(false);
                  }
                }}
                className="rounded-xl text-xs font-semibold"
              >
                <Download size={14} className="mr-1.5 text-emerald-600" />
                {exportingData ? "Preparing Export…" : "Download My Data (JSON)"}
              </Button>
              <Link
                to="/grievance"
                className="inline-flex items-center gap-1.5 rounded-xl border border-stone-200 px-3.5 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50"
              >
                <ShieldCheck size={14} className="text-emerald-600" /> Grievance Officer
              </Link>
              <Link to="/privacy" className="text-xs font-semibold text-emerald-700 hover:underline">
                Privacy Policy →
              </Link>
            </div>
          </div>

          <div className="rounded-2xl border border-red-200 bg-red-50/60 p-5 sm:p-6">
            <h2 className="font-['Outfit'] text-lg font-bold text-red-900">Delete Account</h2>
            <p className="mt-1 text-xs leading-relaxed text-red-800">
              Permanently deletes your profile, saved vehicles, and personal details (name, email, photo, phone), cancels active bookings, and suspends owned host chargers while retaining anonymized kWh/payment financial records.
            </p>
            <Button
              type="button"
              variant="destructive"
              className="mt-4 rounded-xl"
              onClick={() => setDeleteDialogOpen(true)}
            >
              <Trash2 size={14} className="mr-1.5" /> Delete My Account
            </Button>
          </div>
        </Tabs.Content>
      </Tabs.Root>

      {/* Add Vehicle Dialog */}
      <Dialog open={vehModalOpen} onOpenChange={setVehModalOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="font-['Outfit']">Add Electric Vehicle</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleAddVehicle} className="space-y-3 py-1">
            <div>
              <Label>Vehicle Model</Label>
              <Input
                required
                placeholder="e.g. Tata Nexon EV Max"
                value={vehForm.model}
                onChange={(e) => setVehForm({ ...vehForm, model: e.target.value })}
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label>Range (km)</Label>
                <Input
                  type="number"
                  required
                  min="20"
                  max="1200"
                  value={vehForm.range_km}
                  onChange={(e) => setVehForm({ ...vehForm, range_km: e.target.value })}
                />
              </div>
              <div>
                <Label>Battery (kWh)</Label>
                <Input
                  type="number"
                  step="0.5"
                  required
                  min="1"
                  max="250"
                  value={vehForm.battery_kwh}
                  onChange={(e) => setVehForm({ ...vehForm, battery_kwh: e.target.value })}
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label>Connector</Label>
                <select
                  className="h-9 w-full rounded-md border border-stone-200 bg-white px-2.5 text-sm"
                  value={vehForm.connector_type}
                  onChange={(e) => setVehForm({ ...vehForm, connector_type: e.target.value })}
                >
                  <option value="CCS2">CCS2</option>
                  <option value="Type2">Type2</option>
                  <option value="Bharat AC-001">Bharat AC-001</option>
                  <option value="15A socket">15A socket</option>
                </select>
              </div>
              <div>
                <Label>Plate Number (optional)</Label>
                <Input
                  placeholder="KA01EV1234"
                  value={vehForm.plate_number}
                  onChange={(e) => setVehForm({ ...vehForm, plate_number: e.target.value })}
                />
              </div>
            </div>
            <label className="flex items-center gap-2 text-xs text-stone-700 pt-1">
              <input
                type="checkbox"
                checked={vehForm.is_default}
                onChange={(e) => setVehForm({ ...vehForm, is_default: e.target.checked })}
              />
              Set as default EV (prefills Dashboard)
            </label>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setVehModalOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={savingVeh} className="bg-emerald-600 text-white hover:bg-emerald-700">
                {savingVeh ? "Saving…" : "Save Vehicle"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Account Delete Confirmation */}
      <Dialog open={deleteDialogOpen} onOpenChange={setDeleteDialogOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="font-['Outfit'] text-red-700">Confirm Account Deletion</DialogTitle>
            <DialogDescription>
              This action is permanent. Your active bookings will be cancelled and your name, email, photo, and phone will be anonymized.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="gap-2">
            <Button type="button" variant="outline" onClick={() => setDeleteDialogOpen(false)} disabled={deletingAcct}>
              Cancel
            </Button>
            <Button type="button" variant="destructive" onClick={handleDeleteAccount} disabled={deletingAcct}>
              {deletingAcct ? "Deleting…" : "Yes, Delete My Account"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </main>
  );
}

function StatCard({ icon, label, value, sub }) {
  return (
    <div className="rounded-2xl border border-stone-200 bg-white p-4 shadow-xs">
      <div className="flex items-center justify-between text-emerald-700">
        <span className="text-[11px] font-bold uppercase tracking-wider text-stone-500">{label}</span>
        {icon}
      </div>
      <p className="mt-2 font-['Outfit'] text-2xl font-bold text-stone-900">{value}</p>
      {sub && <p className="mt-0.5 text-[11px] text-stone-500">{sub}</p>}
    </div>
  );
}

function EmptyBox({ title, desc }) {
  return (
    <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-8 text-center">
      <p className="font-['Outfit'] text-base font-bold text-stone-900">{title}</p>
      <p className="mt-1 text-xs text-stone-500">{desc}</p>
    </div>
  );
}
