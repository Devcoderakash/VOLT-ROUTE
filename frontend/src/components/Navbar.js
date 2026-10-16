import { Link, NavLink } from "react-router-dom";
import { Zap } from "lucide-react";

const linkBase = "px-3.5 py-1.5 rounded-full text-sm font-medium transition-all duration-150";
const inactive = "text-stone-600 hover:text-stone-900 hover:bg-stone-100";
const active = "bg-stone-900 text-white shadow-xs";

const Navbar = () => (
  <header data-testid="top-navbar" className="sticky top-0 z-40 w-full border-b border-stone-200/80 bg-white/95 backdrop-blur-md">
    <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
      <Link to="/" data-testid="nav-logo" className="flex items-center gap-2.5 group">
        <span className="grid h-9 w-9 place-items-center rounded-xl bg-emerald-600 text-white shadow-xs transition-transform group-hover:scale-105">
          <Zap size={18} strokeWidth={2.5} />
        </span>
        <div className="leading-tight">
          <div className="flex items-center gap-2">
            <span className="font-['Outfit'] text-lg font-bold tracking-tight text-stone-900">VoltRoute</span>
            <span className="hidden rounded-md bg-emerald-50 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-700 ring-1 ring-emerald-600/20 sm:inline-block">
              AI Decision Engine
            </span>
          </div>
          <p className="text-[10px] font-medium tracking-wide text-stone-500">Smart EV Charging · Bengaluru</p>
        </div>
      </Link>
      <nav className="hidden items-center gap-1.5 rounded-full border border-stone-200 bg-stone-50/80 p-1 md:flex">
        <NavLink to="/" end data-testid="nav-home" className={({ isActive }) => `${linkBase} ${isActive ? active : inactive}`}>Home</NavLink>
        <NavLink to="/dashboard" data-testid="nav-dashboard" className={({ isActive }) => `${linkBase} ${isActive ? active : inactive}`}>Dashboard</NavLink>
        <NavLink to="/bookings" data-testid="nav-bookings" className={({ isActive }) => `${linkBase} ${isActive ? active : inactive}`}>Booking Status</NavLink>
      </nav>
      <div className="flex items-center gap-3">
        <Link to="/dashboard" data-testid="nav-cta" className="hidden rounded-full bg-emerald-600 px-4 py-2 text-sm font-semibold text-white shadow-xs transition-colors hover:bg-emerald-700 sm:inline-block">
          Find a station
        </Link>
      </div>
    </div>
    <div className="flex items-center justify-center gap-1 border-t border-stone-100 bg-stone-50/60 px-3 py-1.5 md:hidden">
      <NavLink to="/" end data-testid="nav-home-mobile" className={({ isActive }) => `${linkBase} ${isActive ? active : inactive}`}>Home</NavLink>
      <NavLink to="/dashboard" data-testid="nav-dashboard-mobile" className={({ isActive }) => `${linkBase} ${isActive ? active : inactive}`}>Dashboard</NavLink>
      <NavLink to="/bookings" data-testid="nav-bookings-mobile" className={({ isActive }) => `${linkBase} ${isActive ? active : inactive}`}>Bookings</NavLink>
    </div>
  </header>
);

export default Navbar;
