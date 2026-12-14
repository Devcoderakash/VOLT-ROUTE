import { useCallback, useEffect, useState } from "react";
import L from "leaflet";
import { MapContainer, Marker, TileLayer } from "react-leaflet";
import { toast } from "sonner";
import { CheckCircle2, Info, MapPin, ShieldCheck, UserCheck, XCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { fetchAdminHosts, rejectAdminHost, requestHostInfo, verifyAdminHost } from "@/admin/adminApi";
import { resolveMediaUrl } from "@/lib/api";
import {
  CardsSkeleton,
  ConfirmActionDialog,
  EmptyState,
  ErrorBanner,
  PaginationBar,
  StatusBadge,
} from "@/admin/AdminShared";

const buildMiniPin = () =>
  L.divIcon({
    html: `<div style="width:26px;height:26px;border-radius:50%;background:#ea580c;border:3px solid #fff;box-shadow:0 3px 8px rgba(0,0,0,0.25);"></div>`,
    className: "",
    iconSize: [26, 26],
    iconAnchor: [13, 13],
  });

export default function HostVerificationPage() {
  const [data, setData] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modal, setModal] = useState(null); // { type: 'reject' | 'info' | 'verify', host }
  const [submitting, setSubmitting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetchAdminHosts({ status: "pending", page, page_size: 12 });
      setData(res);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to load verification queue");
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => {
    load();
  }, [load]);

  const handleConfirm = async (reasonOrNote) => {
    if (!modal) return;
    setSubmitting(true);
    try {
      if (modal.type === "verify") {
        await verifyAdminHost(modal.host.station_id);
        toast.success(`${modal.host.name} is now verified and live for drivers.`);
      } else if (modal.type === "reject") {
        await rejectAdminHost(modal.host.station_id, reasonOrNote);
        toast.success(`${modal.host.name} rejected.`);
      } else if (modal.type === "info") {
        await requestHostInfo(modal.host.station_id, reasonOrNote);
        toast.success(`Requested additional info from ${modal.host.host_name}.`);
      }
      setModal(null);
      load();
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Action failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-['Outfit'] text-2xl font-bold text-stone-900">Host Verification Queue</h1>
        <p className="text-sm text-stone-500">
          Review newly submitted Mobile-Stations, safety checklists, photos, and map locations before approving.
        </p>
      </div>

      {error && <ErrorBanner message={error} onRetry={load} />}

      {loading ? (
        <CardsSkeleton count={4} />
      ) : data.items.length === 0 ? (
        <EmptyState
          icon={UserCheck}
          title="Verification queue is clear"
          description="All pending Mobile-Station host registrations have been reviewed."
        />
      ) : (
        <div className="grid gap-5 md:grid-cols-2">
          {data.items.map((host) => {
            const checklist = [
              { ok: host.safety_earthing, label: "Earthing" },
              { ok: host.safety_evse, label: "EVSE / Safe Socket" },
              { ok: host.safety_mcb, label: "MCB Protection" },
              { ok: host.terms_accepted, label: "Terms Accepted" },
            ];
            return (
              <div key={host.station_id} className="overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-sm">
                {host.photo_url && (
                  <div className="relative h-40 w-full bg-stone-100">
                    <img
                      src={resolveMediaUrl(host.photo_url)}
                      alt={host.name}
                      className="h-full w-full object-cover"
                    />
                    <div className="absolute left-3 top-3 flex items-center gap-1.5 rounded-full bg-white/95 px-2.5 py-1 text-xs font-semibold capitalize text-stone-800 shadow-sm">
                      <span>{host.host_category}</span>
                      <span>·</span>
                      <StatusBadge status={host.verification_status} />
                    </div>
                  </div>
                )}

                <div className="space-y-4 p-4 sm:p-5">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h2 className="font-['Outfit'] text-lg font-bold text-stone-900">{host.name}</h2>
                      <p className="text-xs text-stone-500">
                        Host: <strong className="text-stone-700">{host.host_name}</strong> · {host.host_phone_masked}
                      </p>
                      <p className="mt-1 flex items-center gap-1 text-xs text-stone-600">
                        <MapPin className="h-3.5 w-3.5 shrink-0 text-orange-600" />
                        <span>{host.address}</span>
                      </p>
                    </div>
                    <span className="rounded-lg bg-stone-100 px-2 py-1 text-xs font-mono text-stone-700">
                      {host.station_id}
                    </span>
                  </div>

                  <div className="grid grid-cols-3 gap-2 rounded-xl bg-stone-50 p-3 text-center text-xs">
                    <div>
                      <div className="text-stone-500">Power</div>
                      <div className="font-['Outfit'] text-sm font-bold text-stone-900">{host.charger_kw} kW</div>
                    </div>
                    <div>
                      <div className="text-stone-500">Rate</div>
                      <div className="font-['Outfit'] text-sm font-bold text-emerald-700">₹{host.price_per_kwh}/kWh</div>
                    </div>
                    <div>
                      <div className="text-stone-500">Connector</div>
                      <div className="font-semibold text-stone-900">{host.connector_type}</div>
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <div className="flex items-center gap-1.5 text-xs font-semibold text-stone-700">
                      <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" /> Safety Checklist
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {checklist.map((item) => (
                        <span
                          key={item.label}
                          className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                            item.ok ? "bg-emerald-50 text-emerald-700" : "bg-red-50 text-red-700"
                          }`}
                        >
                          {item.ok ? "✓" : "✕"} {item.label}
                        </span>
                      ))}
                    </div>
                  </div>

                  {host.info_request_note && (
                    <div className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                      <strong>Requested info:</strong> {host.info_request_note}
                    </div>
                  )}

                  <div className="h-36 overflow-hidden rounded-xl border border-stone-200">
                    <MapContainer
                      center={[host.lat, host.lng]}
                      zoom={14}
                      scrollWheelZoom={false}
                      dragging={false}
                      zoomControl={false}
                      className="h-full w-full"
                      style={{ height: "100%", width: "100%" }}
                    >
                      <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
                      <Marker position={[host.lat, host.lng]} icon={buildMiniPin()} />
                    </MapContainer>
                  </div>

                  <div className="flex flex-wrap gap-2 pt-1">
                    <Button
                      size="sm"
                      className="flex-1 bg-emerald-600 hover:bg-emerald-700"
                      onClick={() => setModal({ type: "verify", host })}
                    >
                      <CheckCircle2 className="mr-1.5 h-4 w-4" /> Verify
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => setModal({ type: "info", host })}
                    >
                      <Info className="mr-1.5 h-4 w-4" /> Request Info
                    </Button>
                    <Button
                      size="sm"
                      variant="destructive"
                      onClick={() => setModal({ type: "reject", host })}
                    >
                      <XCircle className="mr-1.5 h-4 w-4" /> Reject
                    </Button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      <PaginationBar
        page={data.page}
        totalPages={data.total_pages}
        total={data.total}
        onPageChange={setPage}
      />

      <ConfirmActionDialog
        open={Boolean(modal)}
        onOpenChange={(o) => !o && setModal(null)}
        title={
          modal?.type === "verify"
            ? `Verify ${modal?.host?.name}?`
            : modal?.type === "reject"
            ? `Reject ${modal?.host?.name}`
            : `Request Info for ${modal?.host?.name}`
        }
        description={
          modal?.type === "verify"
            ? "This Mobile-Station will immediately become visible to drivers in VoltRoute search and recommendations."
            : modal?.type === "reject"
            ? "Provide a clear rejection reason stored in the audit log."
            : "Send a verification note asking the host to clarify or update their charger details."
        }
        confirmLabel={
          modal?.type === "verify" ? "Verify Host" : modal?.type === "reject" ? "Reject Host" : "Save Request"
        }
        destructive={modal?.type === "reject"}
        requireInput={modal?.type === "reject" || modal?.type === "info"}
        inputLabel={modal?.type === "reject" ? "Rejection reason (required)" : "Note / missing details (required)"}
        inputPlaceholder={
          modal?.type === "reject" ? "e.g. Photo does not show dedicated MCB" : "e.g. Upload clearer photo of earthing socket"
        }
        loading={submitting}
        onConfirm={handleConfirm}
      />
    </div>
  );
}
