import { useCallback, useEffect, useState } from "react";
import L from "leaflet";
import { MapContainer, Marker, Popup, TileLayer } from "react-leaflet";
import { toast } from "sonner";
import {
  Building2,
  Eye,
  Map as MapIcon,
  PauseCircle,
  Pencil,
  Plus,
  Search,
  ShieldCheck,
  Trash2,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import {
  createAdminStation,
  deleteAdminStation,
  fetchAdminHostDetail,
  fetchAdminHosts,
  fetchAdminMapStations,
  fetchAdminStations,
  getAdminSession,
  patchAdminHost,
  suspendAdminHost,
  unsuspendAdminHost,
  updateAdminStation,
  verifyAdminHost,
} from "@/admin/adminApi";
import { resolveMediaUrl } from "@/lib/api";
import {
  ConfirmActionDialog,
  EmptyState,
  ErrorBanner,
  PaginationBar,
  StatusBadge,
  TableSkeleton,
} from "@/admin/AdminShared";

const markerIcon = (station) => {
  const isSuspendedOrDown =
    station.status === "suspended" ||
    station.status === "rejected" ||
    station.status === "inactive" ||
    station.status === "maintenance";
  const bg = isSuspendedOrDown
    ? "#6b7280"
    : station.station_type === "public"
    ? "#2563eb"
    : "#ea580c";
  const label = station.station_type === "public" ? "P" : "H";
  return L.divIcon({
    html: `<div style="width:28px;height:28px;border-radius:50%;background:${bg};border:3px solid #fff;box-shadow:0 3px 8px rgba(0,0,0,0.22);display:flex;align-items:center;justify-content:center;color:#fff;font-size:11px;font-weight:700;">${label}</div>`,
    className: "",
    iconSize: [28, 28],
    iconAnchor: [14, 14],
  });
};

const EMPTY_STATION = {
  name: "",
  address: "",
  lat: "12.9716",
  lng: "77.5946",
  charger_kw: "50",
  price_per_kwh: "18",
  total_slots: "6",
  available_slots: "4",
  connector_type: "CCS2",
  pricing: "off-peak",
  status: "active",
};

export default function HostsAndStationsPage() {
  const isSuper = getAdminSession()?.admin?.role === "super_admin";
  const [tab, setTab] = useState("hosts"); // hosts | public | map

  // Hosts state
  const [hosts, setHosts] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [hostSearch, setHostSearch] = useState("");
  const [hostStatus, setHostStatus] = useState("all");
  const [hostCategory, setHostCategory] = useState("all");
  const [hostPage, setHostPage] = useState(1);

  // Public stations state
  const [pubs, setPubs] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [pubSearch, setPubSearch] = useState("");
  const [pubStatus, setPubStatus] = useState("all");
  const [pubPage, setPubPage] = useState(1);

  // Map state
  const [mapStations, setMapStations] = useState([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Drawer & modals
  const [hostDrawer, setHostDrawer] = useState(null);
  const [hostCaps, setHostCaps] = useState({ price_cap: "", max_kw: "", price_per_kwh: "", host_status: "available" });
  const [confirmDlg, setConfirmDlg] = useState(null);
  const [stationModal, setStationModal] = useState(null); // { mode: 'create'|'edit', stationId? }
  const [stationForm, setStationForm] = useState(EMPTY_STATION);
  const [busy, setBusy] = useState(false);

  const loadTab = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      if (tab === "hosts") {
        const res = await fetchAdminHosts({
          search: hostSearch || undefined,
          status: hostStatus,
          category: hostCategory,
          page: hostPage,
          page_size: 12,
        });
        setHosts(res);
      } else if (tab === "public") {
        const res = await fetchAdminStations({
          search: pubSearch || undefined,
          status: pubStatus,
          page: pubPage,
          page_size: 12,
        });
        setPubs(res);
      } else {
        const res = await fetchAdminMapStations();
        setMapStations(res);
      }
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to load stations");
    } finally {
      setLoading(false);
    }
  }, [tab, hostSearch, hostStatus, hostCategory, hostPage, pubSearch, pubStatus, pubPage]);

  useEffect(() => {
    loadTab();
  }, [loadTab]);

  const openHostDrawer = async (stationId) => {
    try {
      const detail = await fetchAdminHostDetail(stationId);
      setHostDrawer(detail);
      setHostCaps({
        price_per_kwh: String(detail.host.price_per_kwh ?? ""),
        price_cap: detail.host.price_cap != null ? String(detail.host.price_cap) : "",
        max_kw: detail.host.max_kw != null ? String(detail.host.max_kw) : "",
        host_status: detail.host.host_status || "available",
      });
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Could not load host details");
    }
  };

  const handleSaveHostCaps = async (e) => {
    e.preventDefault();
    if (!hostDrawer) return;
    setBusy(true);
    try {
      await patchAdminHost(hostDrawer.host.station_id, {
        price_per_kwh: Number(hostCaps.price_per_kwh),
        price_cap: hostCaps.price_cap ? Number(hostCaps.price_cap) : undefined,
        max_kw: hostCaps.max_kw ? Number(hostCaps.max_kw) : undefined,
        host_status: hostCaps.host_status,
      });
      toast.success("Host limits updated");
      await openHostDrawer(hostDrawer.host.station_id);
      loadTab();
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Update failed");
    } finally {
      setBusy(false);
    }
  };

  const handleConfirm = async (reason) => {
    if (!confirmDlg) return;
    setBusy(true);
    try {
      if (confirmDlg.kind === "suspend") {
        await suspendAdminHost(confirmDlg.id, reason || "Suspended by admin");
        toast.success("Host suspended");
      } else if (confirmDlg.kind === "unsuspend") {
        await unsuspendAdminHost(confirmDlg.id);
        toast.success("Host restored");
      } else if (confirmDlg.kind === "verify") {
        await verifyAdminHost(confirmDlg.id);
        toast.success("Host verified");
      } else if (confirmDlg.kind === "delete_pub") {
        await deleteAdminStation(confirmDlg.id);
        toast.success("Public station deleted");
      }
      setConfirmDlg(null);
      if (hostDrawer?.host?.station_id === confirmDlg.id) {
        await openHostDrawer(confirmDlg.id);
      }
      loadTab();
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Action failed");
    } finally {
      setBusy(false);
    }
  };

  const handleSaveStation = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const payload = {
        name: stationForm.name.trim(),
        address: stationForm.address.trim(),
        lat: Number(stationForm.lat),
        lng: Number(stationForm.lng),
        charger_kw: Number(stationForm.charger_kw),
        price_per_kwh: Number(stationForm.price_per_kwh),
        total_slots: Number(stationForm.total_slots),
        available_slots: Number(stationForm.available_slots),
        connector_type: stationForm.connector_type,
        pricing: stationForm.pricing,
        status: stationForm.status,
      };
      if (stationModal.mode === "create") {
        await createAdminStation(payload);
        toast.success("Public station created");
      } else {
        await updateAdminStation(stationModal.stationId, payload);
        toast.success("Public station updated");
      }
      setStationModal(null);
      loadTab();
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Failed to save station");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-['Outfit'] text-2xl font-bold text-stone-900">Hosts &amp; Stations</h1>
          <p className="text-sm text-stone-500">Manage Mobile-Station hosts, public stations, and live network coverage.</p>
        </div>

        <div className="flex items-center gap-2 rounded-xl border border-stone-200 bg-white p-1">
          {[
            { id: "hosts", label: "Hosts" },
            { id: "public", label: "Public Stations" },
            { id: "map", label: "Map View", icon: MapIcon },
          ].map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                tab === t.id ? "bg-emerald-600 text-white" : "text-stone-600 hover:bg-stone-100"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={loadTab} />}

      {tab === "hosts" && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2.5">
            <div className="relative min-w-[200px] flex-1">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-stone-400" />
              <Input
                placeholder="Search name, host, address, ID..."
                className="bg-white pl-9"
                value={hostSearch}
                onChange={(e) => {
                  setHostPage(1);
                  setHostSearch(e.target.value);
                }}
              />
            </div>
            <select
              className="h-9 rounded-md border border-stone-200 bg-white px-3 text-sm"
              value={hostStatus}
              onChange={(e) => {
                setHostPage(1);
                setHostStatus(e.target.value);
              }}
            >
              <option value="all">All Statuses</option>
              <option value="pending">Pending</option>
              <option value="verified">Verified</option>
              <option value="suspended">Suspended</option>
              <option value="rejected">Rejected</option>
            </select>
            <select
              className="h-9 rounded-md border border-stone-200 bg-white px-3 text-sm"
              value={hostCategory}
              onChange={(e) => {
                setHostPage(1);
                setHostCategory(e.target.value);
              }}
            >
              <option value="all">All Categories</option>
              <option value="home">Home</option>
              <option value="shop">Shop / Tea Stall</option>
              <option value="restaurant">Restaurant</option>
              <option value="dhaba">Dhaba</option>
            </select>
          </div>

          <div className="overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-sm">
            {loading ? (
              <TableSkeleton />
            ) : hosts.items.length === 0 ? (
              <EmptyState title="No host stations match" description="Adjust filters or search terms." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-stone-200 bg-stone-50 text-xs uppercase text-stone-500">
                    <tr>
                      <th className="px-4 py-3">Station / Host</th>
                      <th className="px-4 py-3">Category</th>
                      <th className="px-4 py-3">Charger</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3">Rating</th>
                      <th className="px-4 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-stone-100">
                    {hosts.items.map((h) => (
                      <tr key={h.station_id} className="hover:bg-stone-50/70">
                        <td className="px-4 py-3">
                          <div className="font-semibold text-stone-900">{h.name}</div>
                          <div className="text-xs text-stone-500">
                            {h.host_name} · {h.station_id}
                            {h.flagged && (
                              <span className="ml-2 rounded bg-red-50 px-1.5 py-0.5 text-[10px] font-bold text-red-700">
                                FLAGGED
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="px-4 py-3 capitalize text-stone-700">{h.host_category}</td>
                        <td className="px-4 py-3 text-stone-700">
                          {h.charger_kw} kW · ₹{h.price_per_kwh}
                        </td>
                        <td className="px-4 py-3">
                          <div className="flex flex-wrap gap-1">
                            <StatusBadge status={h.verification_status} />
                            <StatusBadge status={h.host_status} />
                          </div>
                        </td>
                        <td className="px-4 py-3 text-stone-700">
                          {h.rating} ★ <span className="text-xs text-stone-400">({h.rating_count})</span>
                        </td>
                        <td className="px-4 py-3 text-right">
                          <div className="inline-flex items-center gap-1.5">
                            <Button size="sm" variant="outline" className="h-8 px-2.5" onClick={() => openHostDrawer(h.station_id)}>
                              <Eye className="mr-1 h-3.5 w-3.5" /> Detail
                            </Button>
                            {h.verification_status !== "verified" && (
                              <Button
                                size="sm"
                                className="h-8 bg-emerald-600 px-2.5 hover:bg-emerald-700"
                                onClick={() => setConfirmDlg({ kind: "verify", id: h.station_id, name: h.name })}
                              >
                                <ShieldCheck className="h-3.5 w-3.5" />
                              </Button>
                            )}
                            {h.verification_status !== "suspended" ? (
                              <Button
                                size="sm"
                                variant="destructive"
                                className="h-8 px-2.5"
                                onClick={() => setConfirmDlg({ kind: "suspend", id: h.station_id, name: h.name })}
                              >
                                <PauseCircle className="h-3.5 w-3.5" />
                              </Button>
                            ) : (
                              <Button
                                size="sm"
                                variant="outline"
                                className="h-8 px-2.5"
                                onClick={() => setConfirmDlg({ kind: "unsuspend", id: h.station_id, name: h.name })}
                              >
                                Unsuspend
                              </Button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <PaginationBar
              page={hosts.page}
              totalPages={hosts.total_pages}
              total={hosts.total}
              onPageChange={setHostPage}
            />
          </div>
        </div>
      )}

      {tab === "public" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2.5">
            <div className="flex flex-1 flex-wrap gap-2.5">
              <div className="relative min-w-[200px] flex-1">
                <Search className="absolute left-3 top-2.5 h-4 w-4 text-stone-400" />
                <Input
                  placeholder="Search public stations..."
                  className="bg-white pl-9"
                  value={pubSearch}
                  onChange={(e) => {
                    setPubPage(1);
                    setPubSearch(e.target.value);
                  }}
                />
              </div>
              <select
                className="h-9 rounded-md border border-stone-200 bg-white px-3 text-sm"
                value={pubStatus}
                onChange={(e) => {
                  setPubPage(1);
                  setPubStatus(e.target.value);
                }}
              >
                <option value="all">All Statuses</option>
                <option value="active">Active</option>
                <option value="maintenance">Maintenance</option>
                <option value="inactive">Inactive</option>
              </select>
            </div>
            <Button
              size="sm"
              className="bg-emerald-600 hover:bg-emerald-700"
              onClick={() => {
                setStationForm(EMPTY_STATION);
                setStationModal({ mode: "create" });
              }}
            >
              <Plus className="mr-1.5 h-4 w-4" /> Add Public Station
            </Button>
          </div>

          <div className="overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-sm">
            {loading ? (
              <TableSkeleton />
            ) : pubs.items.length === 0 ? (
              <EmptyState icon={Building2} title="No public stations found" description="Create a station to get started." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-stone-200 bg-stone-50 text-xs uppercase text-stone-500">
                    <tr>
                      <th className="px-4 py-3">Station</th>
                      <th className="px-4 py-3">Power / Connector</th>
                      <th className="px-4 py-3">Slots</th>
                      <th className="px-4 py-3">Price</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-stone-100">
                    {pubs.items.map((p) => (
                      <tr key={p.station_id} className="hover:bg-stone-50/70">
                        <td className="px-4 py-3">
                          <div className="font-semibold text-stone-900">{p.name}</div>
                          <div className="text-xs text-stone-500">{p.station_id} · {p.address}</div>
                        </td>
                        <td className="px-4 py-3 text-stone-700">{p.charger_kw} kW · {p.connector_type}</td>
                        <td className="px-4 py-3 text-stone-700">{p.available_slots}/{p.total_slots}</td>
                        <td className="px-4 py-3 text-stone-700">₹{p.price_per_kwh}/kWh</td>
                        <td className="px-4 py-3"><StatusBadge status={p.status} /></td>
                        <td className="px-4 py-3 text-right">
                          <div className="inline-flex gap-1.5">
                            <Button
                              size="sm"
                              variant="outline"
                              className="h-8 px-2.5"
                              onClick={() => {
                                setStationForm({
                                  name: p.name,
                                  address: p.address,
                                  lat: String(p.lat),
                                  lng: String(p.lng),
                                  charger_kw: String(p.charger_kw),
                                  price_per_kwh: String(p.price_per_kwh),
                                  total_slots: String(p.total_slots),
                                  available_slots: String(p.available_slots),
                                  connector_type: p.connector_type,
                                  pricing: p.pricing,
                                  status: p.status,
                                });
                                setStationModal({ mode: "edit", stationId: p.station_id });
                              }}
                            >
                              <Pencil className="h-3.5 w-3.5" />
                            </Button>
                            {isSuper && (
                              <Button
                                size="sm"
                                variant="destructive"
                                className="h-8 px-2.5"
                                onClick={() => setConfirmDlg({ kind: "delete_pub", id: p.station_id, name: p.name })}
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </Button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <PaginationBar
              page={pubs.page}
              totalPages={pubs.total_pages}
              total={pubs.total}
              onPageChange={setPubPage}
            />
          </div>
        </div>
      )}

      {tab === "map" && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-4 rounded-xl border border-stone-200 bg-white px-4 py-2.5 text-xs font-medium text-stone-700">
            <span className="flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-full bg-blue-600" /> Public Stations
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-full bg-orange-600" /> Host Mobile-Stations
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-full bg-gray-500" /> Suspended / Inactive / Rejected
            </span>
          </div>
          <div className="h-[520px] overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-sm">
            <MapContainer
              center={[12.9716, 77.5946]}
              zoom={11}
              className="h-full w-full"
              style={{ height: "100%", width: "100%" }}
            >
              <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
              {mapStations.map((s) => (
                <Marker key={s.station_id} position={[s.lat, s.lng]} icon={markerIcon(s)}>
                  <Popup>
                    <div className="space-y-1 text-xs">
                      <div className="font-bold text-stone-900">{s.name}</div>
                      <div className="text-stone-600">
                        {s.station_type === "public" ? "Public Hub" : `Host (${s.host_category})`} · {s.charger_kw} kW
                      </div>
                      <div className="font-medium">
                        ₹{s.price_per_kwh}/kWh · Status: <span className="capitalize">{s.status}</span>
                      </div>
                      <div className="text-stone-500">{s.address}</div>
                    </div>
                  </Popup>
                </Marker>
              ))}
            </MapContainer>
          </div>
        </div>
      )}

      {/* Host Detail Drawer */}
      {hostDrawer && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <div className="fixed inset-0 bg-black/40" onClick={() => setHostDrawer(null)} />
          <div className="relative z-10 h-full w-full max-w-lg overflow-y-auto bg-white p-5 shadow-2xl sm:p-6">
            <div className="flex items-start justify-between gap-2 border-b border-stone-200 pb-4">
              <div>
                <h2 className="font-['Outfit'] text-xl font-bold text-stone-900">{hostDrawer.host.name}</h2>
                <p className="text-xs text-stone-500">
                  {hostDrawer.host.station_id} · {hostDrawer.host.host_name} ({hostDrawer.host.host_phone})
                </p>
              </div>
              <button
                type="button"
                aria-label="Close drawer"
                onClick={() => setHostDrawer(null)}
                className="rounded-lg p-1.5 text-stone-500 hover:bg-stone-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mt-4 space-y-5 text-sm">
              {hostDrawer.host.photo_url && (
                <img
                  src={resolveMediaUrl(hostDrawer.host.photo_url)}
                  alt={hostDrawer.host.name}
                  className="h-44 w-full rounded-xl object-cover"
                />
              )}

              <div className="grid grid-cols-2 gap-3 rounded-xl bg-stone-50 p-3.5 text-xs">
                <div>
                  <span className="text-stone-500">UPI ID</span>
                  <div className="font-mono font-semibold text-stone-900">{hostDrawer.host.host_upi_id}</div>
                </div>
                <div>
                  <span className="text-stone-500">Timings (IST)</span>
                  <div className="font-semibold text-stone-900">
                    {hostDrawer.host.open_from} – {hostDrawer.host.open_to}
                  </div>
                </div>
                <div>
                  <span className="text-stone-500">Verification</span>
                  <div className="mt-0.5"><StatusBadge status={hostDrawer.host.verification_status} /></div>
                </div>
                <div>
                  <span className="text-stone-500">Rating &amp; Warnings</span>
                  <div className="font-semibold text-stone-900">
                    {hostDrawer.host.rating} ★ ({hostDrawer.host.rating_count}) · {hostDrawer.host.warn_count} warns
                  </div>
                </div>
              </div>

              <div>
                <h3 className="mb-2 font-['Outfit'] text-sm font-semibold text-stone-900">Edit Limits &amp; Status</h3>
                <form onSubmit={handleSaveHostCaps} className="grid grid-cols-2 gap-3 rounded-xl border border-stone-200 p-3.5">
                  <div>
                    <Label className="text-xs">Price ₹/kWh</Label>
                    <Input
                      type="number"
                      step="0.5"
                      value={hostCaps.price_per_kwh}
                      onChange={(e) => setHostCaps({ ...hostCaps, price_per_kwh: e.target.value })}
                    />
                  </div>
                  <div>
                    <Label className="text-xs">Price Cap (₹)</Label>
                    <Input
                      type="number"
                      step="0.5"
                      placeholder="No cap"
                      value={hostCaps.price_cap}
                      onChange={(e) => setHostCaps({ ...hostCaps, price_cap: e.target.value })}
                    />
                  </div>
                  <div>
                    <Label className="text-xs">Max kW Cap</Label>
                    <Input
                      type="number"
                      step="0.1"
                      placeholder="No cap"
                      value={hostCaps.max_kw}
                      onChange={(e) => setHostCaps({ ...hostCaps, max_kw: e.target.value })}
                    />
                  </div>
                  <div>
                    <Label className="text-xs">Host Availability</Label>
                    <select
                      className="h-9 w-full rounded-md border border-stone-200 px-2.5 text-sm"
                      value={hostCaps.host_status}
                      onChange={(e) => setHostCaps({ ...hostCaps, host_status: e.target.value })}
                    >
                      <option value="available">Available</option>
                      <option value="busy">Busy</option>
                      <option value="paused">Paused</option>
                    </select>
                  </div>
                  <div className="col-span-2 flex justify-end">
                    <Button type="submit" size="sm" disabled={busy}>
                      Save Changes
                    </Button>
                  </div>
                </form>
              </div>

              <div>
                <h3 className="mb-2 font-['Outfit'] text-sm font-semibold text-stone-900">
                  Recent Sessions ({hostDrawer.sessions.length})
                </h3>
                {hostDrawer.sessions.length === 0 ? (
                  <p className="text-xs text-stone-500">No charging sessions recorded yet.</p>
                ) : (
                  <div className="space-y-2">
                    {hostDrawer.sessions.slice(0, 6).map((s) => (
                      <div key={s.session_id} className="flex items-center justify-between rounded-lg bg-stone-50 px-3 py-2 text-xs">
                        <span>
                          {s.driver_name || "Driver"} · {s.kwh_delivered || 0} kWh · ₹{s.amount || 0}
                        </span>
                        <StatusBadge status={s.status} />
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div>
                <h3 className="mb-2 font-['Outfit'] text-sm font-semibold text-stone-900">
                  Ratings ({hostDrawer.ratings.length})
                </h3>
                {hostDrawer.ratings.length === 0 ? (
                  <p className="text-xs text-stone-500">No ratings submitted yet.</p>
                ) : (
                  <div className="space-y-2">
                    {hostDrawer.ratings.slice(0, 5).map((r) => (
                      <div key={r.rating_id} className="rounded-lg bg-stone-50 px-3 py-2 text-xs">
                        <div className="font-semibold">{r.rating} ★</div>
                        {r.comment && <p className="text-stone-600">{r.comment}</p>}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Add / Edit Public Station Modal */}
      <Dialog open={Boolean(stationModal)} onOpenChange={(o) => !o && setStationModal(null)}>
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg">
          <DialogHeader>
            <DialogTitle className="font-['Outfit']">
              {stationModal?.mode === "create" ? "Add Public Station" : `Edit ${stationModal?.stationId}`}
            </DialogTitle>
          </DialogHeader>
          <form onSubmit={handleSaveStation} className="grid grid-cols-2 gap-3 py-2">
            <div className="col-span-2">
              <Label>Station Name</Label>
              <Input required value={stationForm.name} onChange={(e) => setStationForm({ ...stationForm, name: e.target.value })} />
            </div>
            <div className="col-span-2">
              <Label>Address</Label>
              <Input required value={stationForm.address} onChange={(e) => setStationForm({ ...stationForm, address: e.target.value })} />
            </div>
            <div>
              <Label>Latitude</Label>
              <Input type="number" step="0.000001" required value={stationForm.lat} onChange={(e) => setStationForm({ ...stationForm, lat: e.target.value })} />
            </div>
            <div>
              <Label>Longitude</Label>
              <Input type="number" step="0.000001" required value={stationForm.lng} onChange={(e) => setStationForm({ ...stationForm, lng: e.target.value })} />
            </div>
            <div>
              <Label>Power (kW)</Label>
              <Input type="number" step="0.5" required value={stationForm.charger_kw} onChange={(e) => setStationForm({ ...stationForm, charger_kw: e.target.value })} />
            </div>
            <div>
              <Label>Price (₹/kWh)</Label>
              <Input type="number" step="0.5" required value={stationForm.price_per_kwh} onChange={(e) => setStationForm({ ...stationForm, price_per_kwh: e.target.value })} />
            </div>
            <div>
              <Label>Total Slots</Label>
              <Input type="number" required value={stationForm.total_slots} onChange={(e) => setStationForm({ ...stationForm, total_slots: e.target.value })} />
            </div>
            <div>
              <Label>Available Slots</Label>
              <Input type="number" required value={stationForm.available_slots} onChange={(e) => setStationForm({ ...stationForm, available_slots: e.target.value })} />
            </div>
            <div>
              <Label>Connector</Label>
              <Input required value={stationForm.connector_type} onChange={(e) => setStationForm({ ...stationForm, connector_type: e.target.value })} />
            </div>
            <div>
              <Label>Status</Label>
              <select
                className="h-9 w-full rounded-md border border-stone-200 px-3 text-sm"
                value={stationForm.status}
                onChange={(e) => setStationForm({ ...stationForm, status: e.target.value })}
              >
                <option value="active">Active</option>
                <option value="maintenance">Maintenance</option>
                <option value="inactive">Inactive</option>
              </select>
            </div>
            <DialogFooter className="col-span-2 mt-2">
              <Button type="button" variant="outline" onClick={() => setStationModal(null)}>Cancel</Button>
              <Button type="submit" disabled={busy} className="bg-emerald-600 hover:bg-emerald-700">
                {busy ? "Saving..." : "Save Station"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <ConfirmActionDialog
        open={Boolean(confirmDlg)}
        onOpenChange={(o) => !o && setConfirmDlg(null)}
        title={
          confirmDlg?.kind === "delete_pub"
            ? `Delete ${confirmDlg?.name}?`
            : confirmDlg?.kind === "suspend"
            ? `Suspend ${confirmDlg?.name}?`
            : confirmDlg?.kind === "verify"
            ? `Verify ${confirmDlg?.name}?`
            : `Restore ${confirmDlg?.name}?`
        }
        description={
          confirmDlg?.kind === "delete_pub"
            ? "This removes the public station from VoltRoute."
            : confirmDlg?.kind === "suspend"
            ? "Suspended hosts immediately vanish from driver searches."
            : undefined
        }
        destructive={confirmDlg?.kind === "delete_pub" || confirmDlg?.kind === "suspend"}
        requireInput={confirmDlg?.kind === "suspend"}
        inputLabel="Suspension reason"
        loading={busy}
        onConfirm={handleConfirm}
      />
    </div>
  );
}
