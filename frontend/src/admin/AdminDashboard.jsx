import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  BatteryCharging,
  Building2,
  IndianRupee,
  LifeBuoy,
  RefreshCw,
  ShieldAlert,
  Star,
  UserCheck,
  Users,
  Zap,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Button } from "@/components/ui/button";
import { fetchAdminAnalytics, fetchAdminStats } from "@/admin/adminApi";
import { CardsSkeleton, EmptyState, ErrorBanner, formatAdminTime, StatusBadge } from "@/admin/AdminShared";

const PIE_COLORS = ["#16a34a", "#ea580c", "#2563eb", "#7c3aed"];

function KpiCard({ title, value, sub, icon: Icon, accent = "text-emerald-700 bg-emerald-50" }) {
  return (
    <div className="rounded-2xl border border-stone-200 bg-white p-4 shadow-sm">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-xs font-medium text-stone-500">{title}</p>
          <p className="mt-1.5 font-['Outfit'] text-2xl font-bold text-stone-900">{value}</p>
          {sub && <p className="mt-1 text-xs text-stone-500">{sub}</p>}
        </div>
        <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${accent}`}>
          <Icon className="h-4 w-4" />
        </div>
      </div>
    </div>
  );
}

export default function AdminDashboard() {
  const [stats, setStats] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [lastUpdated, setLastUpdated] = useState(null);

  const loadData = useCallback(async (silent = false) => {
    if (!silent) setLoading(true);
    setError("");
    try {
      const [sData, aData] = await Promise.all([fetchAdminStats(), fetchAdminAnalytics()]);
      setStats(sData);
      setAnalytics(aData);
      setLastUpdated(new Date());
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to fetch dashboard telemetry");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData(false);
    const id = setInterval(() => loadData(true), 15000);
    return () => clearInterval(id);
  }, [loadData]);

  if (loading && !stats) {
    return (
      <div className="space-y-6">
        <div className="h-8 w-56 animate-pulse rounded bg-stone-200" />
        <CardsSkeleton count={8} />
      </div>
    );
  }

  const alerts = stats?.alerts || {};
  const alertList = [
    {
      label: "Pending host verifications",
      count: alerts.pending_hosts || 0,
      to: "/admin/verification",
      color: "border-amber-200 bg-amber-50 text-amber-800",
    },
    {
      label: "Flagged low-rated hosts",
      count: alerts.flagged_low_rated_hosts || 0,
      to: "/admin/stations",
      color: "border-red-200 bg-red-50 text-red-800",
    },
    {
      label: "Stuck sessions (>2h)",
      count: alerts.stuck_sessions || 0,
      to: "/admin/bookings",
      color: "border-orange-200 bg-orange-50 text-orange-800",
    },
    {
      label: "Open driver reports",
      count: alerts.open_reports || 0,
      to: "/admin/reports",
      color: "border-red-200 bg-red-50 text-red-800",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-['Outfit'] text-2xl font-bold text-stone-900">Operations Overview</h1>
          <p className="text-sm text-stone-500">
            Live platform metrics, revenue, host health &amp; safety alerts (auto-refreshes every 15s)
          </p>
        </div>
        <div className="flex items-center gap-2">
          {lastUpdated && (
            <span className="text-xs text-stone-500">
              Updated {lastUpdated.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", second: "2-digit" })}
            </span>
          )}
          <Button variant="outline" size="sm" onClick={() => loadData(false)}>
            <RefreshCw className="mr-1.5 h-3.5 w-3.5" /> Refresh
          </Button>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={() => loadData(false)} />}

      {stats && (
        <>
          {/* Alerts Box */}
          <div className="rounded-2xl border border-stone-200 bg-white p-4 shadow-sm">
            <div className="mb-3 flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 text-amber-600" />
              <h2 className="font-['Outfit'] text-sm font-semibold text-stone-900">Action Alerts</h2>
            </div>
            <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
              {alertList.map((a) => (
                <Link
                  key={a.label}
                  to={a.to}
                  className={`flex items-center justify-between rounded-xl border px-3.5 py-2.5 text-sm transition-opacity hover:opacity-90 ${
                    a.count > 0 ? a.color : "border-stone-200 bg-stone-50 text-stone-600"
                  }`}
                >
                  <span className="font-medium">{a.label}</span>
                  <span className="font-['Outfit'] text-lg font-bold">{a.count}</span>
                </Link>
              ))}
            </div>
          </div>

          {/* KPI Cards */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard
              title="GMV Revenue"
              value={`₹${stats.total_revenue_gmv.toLocaleString("en-IN")}`}
              sub={`Platform fee earned: ₹${stats.platform_fee_earned.toLocaleString("en-IN")}`}
              icon={IndianRupee}
            />
            <KpiCard
              title="Energy Delivered"
              value={`${stats.total_kwh_delivered} kWh`}
              sub={`${stats.sessions.completed} completed / ${stats.sessions.charging} charging`}
              icon={BatteryCharging}
              accent="text-blue-700 bg-blue-50"
            />
            <KpiCard
              title="Bookings (Today / Week)"
              value={`${stats.bookings.today} / ${stats.bookings.week}`}
              sub={`${stats.bookings.total} total (${stats.bookings.walk_in} walk-in)`}
              icon={Activity}
              accent="text-purple-700 bg-purple-50"
            />
            <KpiCard
              title="Mobile-Station Hosts"
              value={`${stats.hosts.verified} verified`}
              sub={`${stats.hosts.pending} pending · ${stats.hosts.suspended} suspended`}
              icon={UserCheck}
              accent="text-orange-700 bg-orange-50"
            />
            <KpiCard
              title="Public Stations"
              value={`${stats.public_stations.active} active`}
              sub={`${stats.public_stations.total} total stations`}
              icon={Building2}
              accent="text-sky-700 bg-sky-50"
            />
            <KpiCard
              title="Registered Drivers"
              value={stats.users.total}
              sub={`${stats.users.blocked} blocked accounts`}
              icon={Users}
              accent="text-stone-700 bg-stone-100"
            />
            <KpiCard
              title="Emergency & Rescue"
              value={`${stats.emergency_mode_requests} / ${stats.rescue_bookings}`}
              sub="Emergency requests / rescue bookings"
              icon={LifeBuoy}
              accent="text-red-700 bg-red-50"
            />
            <KpiCard
              title="Average Rating"
              value={`${stats.average_rating} ★`}
              sub={`${stats.hosts.flagged} flagged hosts`}
              icon={Star}
              accent="text-amber-700 bg-amber-50"
            />
          </div>
        </>
      )}

      {/* Charts */}
      {analytics && (
        <div className="grid gap-5 lg:grid-cols-3">
          <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm lg:col-span-2">
            <h2 className="mb-1 font-['Outfit'] text-base font-semibold text-stone-900">Bookings &amp; Revenue Trend</h2>
            <p className="mb-4 text-xs text-stone-500">Daily volume &amp; GMV (INR)</p>
            {analytics.bookings_per_day.length === 0 ? (
              <EmptyState title="No booking history yet" description="Trends will populate once bookings are created." />
            ) : (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={analytics.bookings_per_day}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e7e5e4" />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Area type="monotone" dataKey="revenue" name="GMV (₹)" stroke="#16a34a" fill="#dcfce7" strokeWidth={2} />
                    <Area type="monotone" dataKey="count" name="Bookings" stroke="#2563eb" fill="#dbeafe" strokeWidth={2} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
            <h2 className="mb-1 font-['Outfit'] text-base font-semibold text-stone-900">Host Category Share</h2>
            <p className="mb-4 text-xs text-stone-500">Distribution of registered P2P hosts</p>
            {analytics.host_category_share.length === 0 ? (
              <EmptyState title="No host stations" description="Categories appear as hosts register." />
            ) : (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={analytics.host_category_share}
                      dataKey="count"
                      nameKey="category"
                      cx="50%"
                      cy="50%"
                      outerRadius={78}
                      label={({ category, count }) => `${category} (${count})`}
                    >
                      {analytics.host_category_share.map((_, i) => (
                        <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm lg:col-span-2">
            <h2 className="mb-1 font-['Outfit'] text-base font-semibold text-stone-900">Hourly Demand</h2>
            <p className="mb-4 text-xs text-stone-500">Bookings distributed across hours of the day</p>
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.bookings_per_hour}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e7e5e4" />
                  <XAxis dataKey="hour" tick={{ fontSize: 10 }} interval={2} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" name="Bookings" fill="#16a34a" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
            <h2 className="mb-3 font-['Outfit'] text-base font-semibold text-stone-900">Top Stations</h2>
            {analytics.top_stations.length === 0 ? (
              <p className="text-sm text-stone-500">No session activity recorded yet.</p>
            ) : (
              <div className="space-y-2.5">
                {analytics.top_stations.slice(0, 5).map((s) => (
                  <div key={s.station_id} className="flex items-center justify-between rounded-xl bg-stone-50 px-3 py-2 text-sm">
                    <div className="min-w-0">
                      <div className="truncate font-medium text-stone-900">{s.name}</div>
                      <div className="text-xs text-stone-500">
                        {s.station_type} · {s.bookings} bookings · {s.kwh} kWh
                      </div>
                    </div>
                    <span className="ml-2 shrink-0 font-['Outfit'] font-semibold text-emerald-700">₹{s.revenue}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Live Feed */}
      <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Zap className="h-4 w-4 text-emerald-600" />
            <h2 className="font-['Outfit'] text-base font-semibold text-stone-900">Live Activity Feed</h2>
          </div>
          <Link to="/admin/bookings" className="text-xs font-semibold text-emerald-700 hover:underline">
            View all bookings
          </Link>
        </div>
        {!stats?.live_feed?.length ? (
          <EmptyState icon={AlertTriangle} title="No bookings yet" description="Recent bookings and charging sessions appear here." />
        ) : (
          <div className="divide-y divide-stone-100">
            {stats.live_feed.map((item) => (
              <div key={item.booking_id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium text-stone-900">{item.driver_name}</span>
                    <span className="text-stone-400">→</span>
                    <span className="truncate font-medium text-stone-700">{item.station_name}</span>
                    {item.booking_type === "walk_in" && (
                      <span className="rounded-full bg-purple-50 px-2 py-0.5 text-[10px] font-semibold text-purple-700">
                        Walk-in
                      </span>
                    )}
                    {item.is_rescue === 1 && (
                      <span className="rounded-full bg-orange-50 px-2 py-0.5 text-[10px] font-semibold text-orange-700">
                        Rescue
                      </span>
                    )}
                  </div>
                  <div className="text-xs text-stone-500">
                    {formatAdminTime(item.created_at)} · {item.kwh_delivered ? `${item.kwh_delivered} kWh · ₹${item.amount}` : item.booking_id.slice(0, 8)}
                  </div>
                </div>
                <StatusBadge status={item.session_status || item.status} />
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
