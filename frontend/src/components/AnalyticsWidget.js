import { useEffect, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, PieChart, Pie, Cell, Legend } from "recharts";
import { fetchAnalytics } from "@/lib/api";

const COLORS = ["#16a34a", "#f59e0b", "#0ea5e9", "#8b5cf6", "#ef4444"];

const AnalyticsWidget = () => {
  const [stats, setStats] = useState(null);
  useEffect(() => { fetchAnalytics().then(setStats).catch(() => setStats(null)); }, []);

  if (!stats) return <div className="rounded-2xl border border-stone-200 bg-white p-8 text-sm text-stone-500">Loading analytics…</div>;

  const tod = Object.entries(stats.sessions_by_time_of_day || {}).map(([k, v]) => ({ name: k, value: v }));
  const chargers = Object.entries(stats.charger_type_distribution || {}).map(([k, v]) => ({ name: k, value: v }));
  const rates = Object.entries(stats.avg_rate_by_charger || {}).map(([k, v]) => ({ name: k, value: v }));

  const items = [
    { k: stats.total_sessions, l: "Total sessions" },
    { k: `${stats.avg_duration_hours}h`, l: "Avg duration" },
    { k: `${stats.avg_energy_kwh} kWh`, l: "Avg energy" },
    { k: `$${stats.avg_cost_usd}`, l: "Avg cost" },
  ];

  return (
    <div data-testid="analytics-widget" className="space-y-4">
      <div className="rounded-2xl border border-stone-200/90 bg-white p-5 shadow-xs">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-stone-100 pb-3">
          <div>
            <h3 className="font-['Outfit'] text-lg font-bold text-stone-900">EV Fleet Telemetry & Charging Patterns</h3>
            <p className="text-xs text-stone-500">Historical insights computed from session dataset records</p>
          </div>
          <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800 ring-1 ring-emerald-600/20">
            {stats.total_sessions} Historical Sessions Analyzed
          </span>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {items.map((x, i) => (
            <div key={i} className="rounded-xl bg-stone-50/80 border border-stone-100 p-4">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-stone-500">{x.l}</p>
              <p className="font-['Outfit'] text-2xl font-bold text-stone-900 mt-1">{x.k}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="min-w-0 rounded-2xl border border-stone-200/90 bg-white p-4 shadow-xs sm:p-5 lg:col-span-2">
          <div className="mb-4">
            <h4 className="font-['Outfit'] text-sm font-bold text-stone-900">Charging Sessions by Time of Day</h4>
            <p className="text-xs text-stone-500">Hourly session clustering across network</p>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={tod}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f5f5f4" vertical={false} />
                <XAxis dataKey="name" stroke="#a8a29e" fontSize={11} tickLine={false} />
                <YAxis stroke="#a8a29e" fontSize={11} tickLine={false} axisLine={false} />
                <Tooltip contentStyle={{ borderRadius: 12, border: "1px solid #e7e5e4", boxShadow: "0 4px 6px -1px rgba(0,0,0,0.05)" }} />
                <Bar dataKey="value" fill="#059669" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="min-w-0 rounded-2xl border border-stone-200/90 bg-white p-4 shadow-xs sm:p-5">
          <div className="mb-4">
            <h4 className="font-['Outfit'] text-sm font-bold text-stone-900">Charger Type Share</h4>
            <p className="text-xs text-stone-500">Distribution by hardware standard</p>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={chargers} dataKey="value" nameKey="name" innerRadius={46} outerRadius={76} paddingAngle={3}>
                  {chargers.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                </Pie>
                <Tooltip contentStyle={{ borderRadius: 12, border: "1px solid #e7e5e4", boxShadow: "0 4px 6px -1px rgba(0,0,0,0.05)" }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="min-w-0 rounded-2xl border border-stone-200/90 bg-white p-4 shadow-xs sm:p-5 lg:col-span-3">
          <div className="mb-4">
            <h4 className="font-['Outfit'] text-sm font-bold text-stone-900">Average Rate (kW) Delivered by Charger Category</h4>
            <p className="text-xs text-stone-500">Effective charging speeds observed</p>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={rates}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f5f5f4" vertical={false} />
                <XAxis dataKey="name" stroke="#a8a29e" fontSize={11} tickLine={false} />
                <YAxis stroke="#a8a29e" fontSize={11} tickLine={false} axisLine={false} />
                <Tooltip contentStyle={{ borderRadius: 12, border: "1px solid #e7e5e4", boxShadow: "0 4px 6px -1px rgba(0,0,0,0.05)" }} />
                <Bar dataKey="value" fill="#0284c7" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
};

export default AnalyticsWidget;
