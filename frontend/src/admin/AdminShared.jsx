import { useEffect, useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { toast } from "sonner";
import { AlertTriangle, ChevronLeft, ChevronRight, Inbox, RefreshCw } from "lucide-react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { clearAdminSession, getAdminSession, isAdminSessionValid } from "@/admin/adminApi";

export function AdminAuthGuard({ children }) {
  const location = useLocation();
  const [valid, setValid] = useState(() => isAdminSessionValid());

  useEffect(() => {
    const handleLogout = (e) => {
      setValid(false);
      const reason = e?.detail?.reason;
      if (reason === "expired" || reason === "unauthorized") {
        toast.error("Admin session expired. Please sign in again.");
      }
    };
    window.addEventListener("voltroute:admin-logout", handleLogout);
    const id = setInterval(() => {
      setValid(isAdminSessionValid());
    }, 15000);
    return () => {
      window.removeEventListener("voltroute:admin-logout", handleLogout);
      clearInterval(id);
    };
  }, []);

  if (!valid || !getAdminSession()?.access_token) {
    return <Navigate to="/admin/login" state={{ from: location.pathname }} replace />;
  }
  return children;
}

export function StatusBadge({ status }) {
  const val = (status || "").toLowerCase();
  const styles = {
    verified: "bg-emerald-50 text-emerald-700 border-emerald-200",
    active: "bg-emerald-50 text-emerald-700 border-emerald-200",
    available: "bg-emerald-50 text-emerald-700 border-emerald-200",
    completed: "bg-emerald-50 text-emerald-700 border-emerald-200",
    confirmed: "bg-emerald-50 text-emerald-700 border-emerald-200",
    accepted: "bg-blue-50 text-blue-700 border-blue-200",
    charging: "bg-amber-50 text-amber-800 border-amber-200",
    ready: "bg-sky-50 text-sky-700 border-sky-200",
    pending: "bg-amber-50 text-amber-700 border-amber-200",
    open: "bg-amber-50 text-amber-700 border-amber-200",
    busy: "bg-amber-50 text-amber-700 border-amber-200",
    paused: "bg-stone-100 text-stone-700 border-stone-200",
    inactive: "bg-stone-100 text-stone-700 border-stone-200",
    maintenance: "bg-orange-50 text-orange-700 border-orange-200",
    dismissed: "bg-stone-100 text-stone-600 border-stone-200",
    expired: "bg-stone-100 text-stone-600 border-stone-200",
    warned: "bg-orange-50 text-orange-700 border-orange-200",
    rejected: "bg-red-50 text-red-700 border-red-200",
    suspended: "bg-red-50 text-red-700 border-red-200",
    declined: "bg-red-50 text-red-700 border-red-200",
    cancelled: "bg-red-50 text-red-700 border-red-200",
    blocked: "bg-red-50 text-red-700 border-red-200",
    super_admin: "bg-purple-50 text-purple-700 border-purple-200",
    moderator: "bg-sky-50 text-sky-700 border-sky-200",
  };
  const cls = styles[val] || "bg-stone-100 text-stone-700 border-stone-200";
  return (
    <span className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-semibold capitalize ${cls}`}>
      {(status || "unknown").replace(/_/g, " ")}
    </span>
  );
}

export function ConfirmActionDialog({
  open,
  onOpenChange,
  title,
  description,
  confirmLabel = "Confirm",
  destructive = false,
  requireInput = false,
  inputLabel = "Reason",
  inputPlaceholder = "Enter reason...",
  minLength = 3,
  loading = false,
  onConfirm,
}) {
  const [text, setText] = useState("");
  useEffect(() => {
    if (!open) setText("");
  }, [open]);

  const canSubmit = !requireInput || text.trim().length >= minLength;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="font-['Outfit'] text-stone-900">{title}</DialogTitle>
          {description && <DialogDescription>{description}</DialogDescription>}
        </DialogHeader>
        {requireInput && (
          <div className="space-y-1.5 py-2">
            <Label>{inputLabel}</Label>
            <Input
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder={inputPlaceholder}
              autoFocus
            />
          </div>
        )}
        <DialogFooter className="gap-2">
          <Button type="button" variant="outline" onClick={() => onOpenChange(false)} disabled={loading}>
            Cancel
          </Button>
          <Button
            type="button"
            variant={destructive ? "destructive" : "default"}
            disabled={!canSubmit || loading}
            onClick={() => onConfirm(text.trim())}
          >
            {loading ? "Working..." : confirmLabel}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function TableSkeleton({ rows = 5 }) {
  return (
    <div className="space-y-2.5 p-4">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-12 w-full animate-pulse rounded-xl bg-stone-100" />
      ))}
    </div>
  );
}

export function CardsSkeleton({ count = 4 }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="h-28 animate-pulse rounded-2xl border border-stone-200 bg-white p-4">
          <div className="h-3 w-24 rounded bg-stone-200" />
          <div className="mt-4 h-7 w-16 rounded bg-stone-200" />
        </div>
      ))}
    </div>
  );
}

export function EmptyState({ icon: Icon = Inbox, title, description, action }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-stone-300 bg-white px-6 py-12 text-center">
      <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-stone-100 text-stone-500">
        <Icon className="h-5 w-5" />
      </div>
      <h3 className="font-['Outfit'] text-base font-semibold text-stone-900">{title}</h3>
      {description && <p className="mt-1 max-w-sm text-sm text-stone-500">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorBanner({ message, onRetry }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
      <div className="flex items-center gap-2">
        <AlertTriangle className="h-4 w-4 shrink-0" />
        <span>{message || "Failed to load data."}</span>
      </div>
      {onRetry && (
        <Button size="sm" variant="outline" className="h-8 border-red-300 bg-white text-red-700" onClick={onRetry}>
          <RefreshCw className="mr-1.5 h-3.5 w-3.5" /> Retry
        </Button>
      )}
    </div>
  );
}

export function PaginationBar({ page, totalPages, total, onPageChange }) {
  if (!totalPages || totalPages <= 1) return null;
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-stone-200 px-4 py-3 text-xs text-stone-600">
      <span>
        Page <strong>{page}</strong> of <strong>{totalPages}</strong> ({total} total)
      </span>
      <div className="flex items-center gap-1.5">
        <Button
          size="sm"
          variant="outline"
          className="h-8 px-2.5"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
        >
          <ChevronLeft className="h-4 w-4" />
        </Button>
        <Button
          size="sm"
          variant="outline"
          className="h-8 px-2.5"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
        >
          <ChevronRight className="h-4 w-4" />
        </Button>
      </div>
    </div>
  );
}

export function formatAdminTime(iso) {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString("en-IN", {
      timeZone: "Asia/Kolkata",
      day: "2-digit",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

export { clearAdminSession };
