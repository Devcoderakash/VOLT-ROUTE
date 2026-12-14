import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { AlertTriangle, RotateCcw, Save, Settings as SettingsIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { fetchAdminSettings, getAdminSession, updateAdminSettings } from "@/admin/adminApi";
import { CardsSkeleton, ConfirmActionDialog, EmptyState, ErrorBanner } from "@/admin/AdminShared";

export default function SettingsPage() {
  const isSuper = getAdminSession()?.admin?.role === "super_admin";
  const [saved, setSaved] = useState(null);
  const [form, setForm] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    if (!isSuper) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const res = await fetchAdminSettings();
      setSaved(res);
      setForm(res);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to load platform settings");
    } finally {
      setLoading(false);
    }
  }, [isSuper]);

  useEffect(() => {
    load();
  }, [load]);

  const isDirty = saved && form && JSON.stringify(saved) !== JSON.stringify(form);

  useEffect(() => {
    if (!isDirty) return;
    const handler = (e) => {
      e.preventDefault();
      e.returnValue = "";
    };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [isDirty]);

  if (!isSuper) {
    return (
      <EmptyState
        icon={SettingsIcon}
        title="Super Admin access required"
        description="Moderators cannot view or modify global scoring and safety settings."
      />
    );
  }

  if (loading && !form) {
    return <CardsSkeleton count={4} />;
  }

  const updateWeight = (k, val) => {
    setForm((prev) => ({
      ...prev,
      score_weights: { ...prev.score_weights, [k]: val === "" ? "" : Number(val) },
    }));
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      const payload = {
        platform_fee_percent: Number(form.platform_fee_percent),
        max_home_kw: Number(form.max_home_kw),
        request_expiry_minutes: Number(form.request_expiry_minutes),
        emergency_battery_threshold: Number(form.emergency_battery_threshold),
        score_weights: {
          distance: Number(form.score_weights.distance),
          time: Number(form.score_weights.time),
          wait: Number(form.score_weights.wait),
          cost: Number(form.score_weights.cost),
          trust: Number(form.score_weights.trust),
        },
      };
      const res = await updateAdminSettings(payload);
      setSaved(res.settings);
      setForm(res.settings);
      setConfirmOpen(false);
      toast.success("Platform settings saved and recorded in audit log");
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Failed to save settings");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-['Outfit'] text-2xl font-bold text-stone-900">Platform Settings</h1>
          <p className="text-sm text-stone-500">
            Configure fees, electrical safety thresholds, request expiry timers, and scoring weights.
          </p>
        </div>
        {isDirty && (
          <div className="flex items-center gap-2 rounded-xl border border-amber-300 bg-amber-50 px-3.5 py-2 text-xs font-semibold text-amber-800">
            <AlertTriangle className="h-4 w-4" /> Unsaved changes
          </div>
        )}
      </div>

      {error && <ErrorBanner message={error} onRetry={load} />}

      {form && (
        <div className="grid gap-5 lg:grid-cols-2">
          <div className="space-y-4 rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
            <h2 className="font-['Outfit'] text-base font-semibold text-stone-900">Operations &amp; Safety Rules</h2>
            <div className="space-y-1.5">
              <Label>Platform Fee (%)</Label>
              <Input
                type="number"
                step="0.5"
                min="0"
                max="30"
                value={form.platform_fee_percent}
                onChange={(e) => setForm({ ...form, platform_fee_percent: e.target.value })}
              />
              <p className="text-xs text-stone-500">Default 5%. Computed on completed charging sessions.</p>
            </div>
            <div className="space-y-1.5">
              <Label>Max Home Socket Power (kW, without EVSE)</Label>
              <Input
                type="number"
                step="0.1"
                min="1"
                max="22"
                value={form.max_home_kw}
                onChange={(e) => setForm({ ...form, max_home_kw: e.target.value })}
              />
              <p className="text-xs text-stone-500">Default 3.3 kW for 15A home sockets.</p>
            </div>
            <div className="space-y-1.5">
              <Label>Host Request Auto-Expiry (minutes)</Label>
              <Input
                type="number"
                step="0.5"
                min="0.5"
                max="60"
                value={form.request_expiry_minutes}
                onChange={(e) => setForm({ ...form, request_expiry_minutes: e.target.value })}
              />
            </div>
            <div className="space-y-1.5">
              <Label>Emergency Battery Threshold (%)</Label>
              <Input
                type="number"
                step="1"
                min="5"
                max="40"
                value={form.emergency_battery_threshold}
                onChange={(e) => setForm({ ...form, emergency_battery_threshold: e.target.value })}
              />
              <p className="text-xs text-stone-500">Battery % below which Emergency Rescue routing triggers (default 15%).</p>
            </div>
          </div>

          <div className="space-y-4 rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
            <h2 className="font-['Outfit'] text-base font-semibold text-stone-900">Recommendation Scoring Weights</h2>
            <p className="text-xs text-stone-500">
              Controls how <code>_score_station()</code> ranks distance, charging time, wait time, cost, and trust.
            </p>
            {[
              { key: "distance", label: "Distance Weight (default 1.5)" },
              { key: "time", label: "Travel & Charge Time Weight (default 0.4)" },
              { key: "wait", label: "Bay Wait Time Weight (default 0.8)" },
              { key: "cost", label: "Cost Sensitivity Weight (default 0.45)" },
              { key: "trust", label: "Host Trust & Rating Multiplier (default 1.0)" },
            ].map((w) => (
              <div key={w.key} className="space-y-1">
                <Label>{w.label}</Label>
                <Input
                  type="number"
                  step="0.05"
                  min="0"
                  max="10"
                  value={form.score_weights?.[w.key] ?? ""}
                  onChange={(e) => updateWeight(w.key, e.target.value)}
                />
              </div>
            ))}
          </div>
        </div>
      )}

      {form && (
        <div className="flex flex-wrap items-center justify-end gap-2.5">
          <Button
            type="button"
            variant="outline"
            disabled={!isDirty || saving}
            onClick={() => setForm(saved)}
          >
            <RotateCcw className="mr-1.5 h-4 w-4" /> Discard Changes
          </Button>
          <Button
            type="button"
            disabled={!isDirty || saving}
            className="bg-emerald-600 hover:bg-emerald-700"
            onClick={() => setConfirmOpen(true)}
          >
            <Save className="mr-1.5 h-4 w-4" /> Save Settings
          </Button>
        </div>
      )}

      <ConfirmActionDialog
        open={confirmOpen}
        onOpenChange={setConfirmOpen}
        title="Apply Platform Settings?"
        description="These changes immediately affect live recommendations, fee calculations, and host limits across VoltRoute."
        confirmLabel="Apply Settings"
        loading={saving}
        onConfirm={handleSave}
      />
    </div>
  );
}
