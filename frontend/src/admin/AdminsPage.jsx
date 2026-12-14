import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Plus, ShieldCheck, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { createAdminAccount, deleteAdminAccount, fetchAdmins, getAdminSession } from "@/admin/adminApi";
import {
  ConfirmActionDialog,
  EmptyState,
  ErrorBanner,
  formatAdminTime,
  StatusBadge,
  TableSkeleton,
} from "@/admin/AdminShared";

export default function AdminsPage() {
  const session = getAdminSession();
  const isSuper = session?.admin?.role === "super_admin";
  const myId = session?.admin?.admin_id;

  const [admins, setAdmins] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [addOpen, setAddOpen] = useState(false);
  const [form, setForm] = useState({ name: "", email: "", password: "", role: "moderator" });
  const [delTarget, setDelTarget] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!isSuper) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      setAdmins(await fetchAdmins());
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to load admin accounts");
    } finally {
      setLoading(false);
    }
  }, [isSuper]);

  useEffect(() => {
    load();
  }, [load]);

  if (!isSuper) {
    return (
      <EmptyState
        icon={ShieldCheck}
        title="Super Admin access required"
        description="Only super admins can invite or remove admin team members."
      />
    );
  }

  const handleCreate = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await createAdminAccount(form);
      toast.success(`Added ${form.role} account for ${form.email}`);
      setAddOpen(false);
      setForm({ name: "", email: "", password: "", role: "moderator" });
      load();
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Failed to create admin");
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async () => {
    if (!delTarget) return;
    setBusy(true);
    try {
      await deleteAdminAccount(delTarget.admin_id);
      toast.success(`Removed ${delTarget.email}`);
      setDelTarget(null);
      load();
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Failed to remove admin");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-['Outfit'] text-2xl font-bold text-stone-900">Admin Team</h1>
          <p className="text-sm text-stone-500">Manage super admins and platform moderators.</p>
        </div>
        <Button size="sm" className="bg-emerald-600 hover:bg-emerald-700" onClick={() => setAddOpen(true)}>
          <Plus className="mr-1.5 h-4 w-4" /> Add Admin
        </Button>
      </div>

      {error && <ErrorBanner message={error} onRetry={load} />}

      <div className="overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-sm">
        {loading ? (
          <TableSkeleton rows={3} />
        ) : admins.length === 0 ? (
          <EmptyState icon={ShieldCheck} title="No admins found" />
        ) : (
          <div className="divide-y divide-stone-100">
            {admins.map((a) => (
              <div key={a.admin_id} className="flex flex-wrap items-center justify-between gap-3 p-4">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-stone-900">{a.name}</span>
                    <StatusBadge status={a.role} />
                    {a.admin_id === myId && (
                      <span className="rounded bg-stone-100 px-1.5 py-0.5 text-[10px] font-semibold text-stone-600">
                        YOU
                      </span>
                    )}
                  </div>
                  <div className="text-xs text-stone-500">
                    {a.email} · Joined {formatAdminTime(a.created_at)}
                  </div>
                </div>
                {a.admin_id !== myId && (
                  <Button size="sm" variant="destructive" onClick={() => setDelTarget(a)}>
                    <Trash2 className="mr-1.5 h-3.5 w-3.5" /> Remove
                  </Button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      <Dialog open={addOpen} onOpenChange={setAddOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="font-['Outfit']">Add Admin Account</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleCreate} className="space-y-3">
            <div>
              <Label>Full Name</Label>
              <Input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
            <div>
              <Label>Email</Label>
              <Input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
            </div>
            <div>
              <Label>Strong Password (min 8 chars)</Label>
              <Input
                type="password"
                minLength={8}
                required
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
              />
            </div>
            <div>
              <Label>Role</Label>
              <select
                className="h-9 w-full rounded-md border border-stone-200 px-3 text-sm"
                value={form.role}
                onChange={(e) => setForm({ ...form, role: e.target.value })}
              >
                <option value="moderator">Moderator (verify hosts, handle reports/bookings)</option>
                <option value="super_admin">Super Admin (full access incl. settings &amp; deletes)</option>
              </select>
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setAddOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={busy} className="bg-emerald-600 hover:bg-emerald-700">
                {busy ? "Creating..." : "Create Account"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <ConfirmActionDialog
        open={Boolean(delTarget)}
        onOpenChange={(o) => !o && setDelTarget(null)}
        title={`Remove ${delTarget?.email}?`}
        description="This immediately revokes their admin console access."
        confirmLabel="Remove Admin"
        destructive
        loading={busy}
        onConfirm={handleDelete}
      />
    </div>
  );
}
