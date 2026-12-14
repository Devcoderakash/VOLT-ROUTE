import { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  Building2,
  CalendarClock,
  ClipboardList,
  LogOut,
  Menu,
  MoreHorizontal,
  Settings,
  ShieldAlert,
  ShieldCheck,
  UserCheck,
  Users,
  X,
  Zap,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { clearAdminSession, getAdminSession } from "@/admin/adminApi";
import { StatusBadge } from "@/admin/AdminShared";

const NAV_ITEMS = [
  { to: "/admin", label: "Dashboard", icon: Activity, end: true },
  { to: "/admin/verification", label: "Host Verification", icon: UserCheck },
  { to: "/admin/stations", label: "Hosts & Stations", icon: Building2 },
  { to: "/admin/bookings", label: "Bookings & Sessions", icon: CalendarClock },
  { to: "/admin/reports", label: "Ratings & Reports", icon: ShieldAlert },
  { to: "/admin/users", label: "Users", icon: Users },
  { to: "/admin/audit", label: "Audit Log", icon: ClipboardList },
  { to: "/admin/settings", label: "Settings", icon: Settings, superOnly: true },
  { to: "/admin/admins", label: "Admin Team", icon: ShieldCheck, superOnly: true },
];

export default function AdminLayout() {
  const navigate = useNavigate();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const session = getAdminSession();
  const admin = session?.admin || { name: "Admin", email: "", role: "moderator" };
  const isSuper = admin.role === "super_admin";

  useEffect(() => {
    let meta = document.querySelector('meta[name="robots"]');
    const created = !meta;
    const prev = meta?.getAttribute("content") || "";
    if (!meta) {
      meta = document.createElement("meta");
      meta.setAttribute("name", "robots");
      document.head.appendChild(meta);
    }
    meta.setAttribute("content", "noindex, nofollow");
    return () => {
      if (created) meta?.remove();
      else meta?.setAttribute("content", prev);
    };
  }, []);

  const visibleNav = NAV_ITEMS.filter((item) => !item.superOnly || isSuper);

  const handleLogout = () => {
    clearAdminSession("manual");
    navigate("/admin/login", { replace: true });
  };

  const renderLink = (item, onClick) => {
    const Icon = item.icon;
    return (
      <NavLink
        key={item.to}
        to={item.to}
        end={item.end}
        onClick={onClick}
        className={({ isActive }) =>
          `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors ${
            isActive
              ? "bg-emerald-600 text-white shadow-sm"
              : "text-stone-600 hover:bg-stone-100 hover:text-stone-900"
          }`
        }
      >
        <Icon className="h-4 w-4 shrink-0" />
        <span className="truncate">{item.label}</span>
      </NavLink>
    );
  };

  return (
    <div className="flex min-h-screen bg-stone-50 text-stone-900">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-stone-200 bg-white lg:flex">
        <div className="flex h-16 items-center gap-2.5 border-b border-stone-200 px-5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-600 text-white">
            <Zap className="h-5 w-5" />
          </div>
          <div>
            <div className="font-['Outfit'] text-base font-bold leading-none text-stone-900">VoltRoute</div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-emerald-700">Admin Console</div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
          {visibleNav.map((item) => renderLink(item))}
        </nav>

        <div className="border-t border-stone-200 p-4">
          <div className="mb-3 rounded-xl bg-stone-50 p-3">
            <div className="truncate text-sm font-semibold text-stone-900">{admin.name}</div>
            <div className="truncate text-xs text-stone-500">{admin.email}</div>
            <div className="mt-2">
              <StatusBadge status={admin.role} />
            </div>
          </div>
          <Button variant="outline" size="sm" className="w-full justify-start text-stone-700" onClick={handleLogout}>
            <LogOut className="mr-2 h-4 w-4" /> Sign out
          </Button>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {drawerOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/50" onClick={() => setDrawerOpen(false)} />
          <div className="relative z-10 flex w-72 max-w-[85vw] flex-col bg-white shadow-xl">
            <div className="flex h-14 items-center justify-between border-b border-stone-200 px-4">
              <div className="flex items-center gap-2">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-600 text-white">
                  <Zap className="h-4 w-4" />
                </div>
                <span className="font-['Outfit'] font-bold text-stone-900">VoltRoute Ops</span>
              </div>
              <button
                type="button"
                aria-label="Close navigation menu"
                onClick={() => setDrawerOpen(false)}
                className="rounded-lg p-1.5 text-stone-500 hover:bg-stone-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <nav className="flex-1 space-y-1 overflow-y-auto p-3">
              {visibleNav.map((item) => renderLink(item, () => setDrawerOpen(false)))}
            </nav>
            <div className="border-t border-stone-200 p-4">
              <div className="mb-2 flex items-center justify-between gap-2">
                <span className="truncate text-xs font-medium text-stone-600">{admin.email}</span>
                <StatusBadge status={admin.role} />
              </div>
              <Button variant="outline" size="sm" className="w-full justify-start" onClick={handleLogout}>
                <LogOut className="mr-2 h-4 w-4" /> Sign out
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Mobile Top Bar */}
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-stone-200 bg-white/95 px-4 backdrop-blur lg:hidden">
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              aria-label="Open navigation menu"
              onClick={() => setDrawerOpen(true)}
              className="rounded-lg border border-stone-200 p-1.5 text-stone-700 hover:bg-stone-100"
            >
              <Menu className="h-5 w-5" />
            </button>
            <span className="font-['Outfit'] text-base font-bold text-stone-900">VoltRoute Admin</span>
          </div>
          <StatusBadge status={admin.role} />
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-5 pb-24 sm:px-6 lg:px-8 lg:py-7 lg:pb-10">
          <Outlet />
        </main>

        {/* Mobile Bottom Bar */}
        <nav className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t border-stone-200 bg-white/95 py-1.5 backdrop-blur lg:hidden">
          {[
            { to: "/admin", label: "Home", icon: Activity, end: true },
            { to: "/admin/verification", label: "Verify", icon: UserCheck },
            { to: "/admin/stations", label: "Stations", icon: Building2 },
            { to: "/admin/bookings", label: "Bookings", icon: CalendarClock },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `flex flex-col items-center justify-center gap-0.5 py-1 text-[11px] font-medium ${
                    isActive ? "text-emerald-700" : "text-stone-500"
                  }`
                }
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            className="flex flex-col items-center justify-center gap-0.5 py-1 text-[11px] font-medium text-stone-500"
          >
            <MoreHorizontal className="h-4 w-4" />
            <span>More</span>
          </button>
        </nav>
      </div>
    </div>
  );
}
