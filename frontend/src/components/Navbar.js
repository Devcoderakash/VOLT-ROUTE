import { Link, NavLink, useNavigate } from "react-router-dom";
import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import { BatteryCharging, Calendar, Car, Download, LogIn, LogOut, MapPin, Store, User, Wallet as WalletIcon, Zap } from "lucide-react";
import { toast } from "sonner";
import { useAuth } from "@/context/AuthContext";

const linkBase = "px-3.5 py-1.5 rounded-full text-sm font-medium transition-all duration-150";
const inactive = "text-stone-600 hover:text-stone-900 hover:bg-stone-100";
const active = "bg-stone-900 text-white shadow-xs";

const mobileTabCls = ({ isActive }) =>
  `flex flex-1 flex-col items-center justify-center gap-0.5 py-2 text-[11px] font-semibold transition-colors ${
    isActive ? "text-emerald-700" : "text-stone-500 hover:text-stone-900"
  }`;

const Navbar = () => {
  const { user, logout, openLoginModal } = useAuth();
  const navigate = useNavigate();

  const initials = (user?.name || "EV")
    .split(" ")
    .map((p) => p[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <>
      <header data-testid="top-navbar" className="sticky top-0 z-40 w-full border-b border-stone-200/80 bg-white/95 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-2 px-3 py-2.5 sm:px-6 sm:py-3">
          <Link to="/" data-testid="nav-logo" className="flex min-w-0 items-center gap-2 group sm:gap-2.5">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-emerald-600 text-white shadow-xs transition-transform group-hover:scale-105">
              <Zap size={18} strokeWidth={2.5} />
            </span>
            <div className="min-w-0 leading-tight">
              <div className="flex items-center gap-2">
                <span className="font-['Outfit'] text-base font-bold tracking-tight text-stone-900 sm:text-lg">VoltRoute</span>
                <span className="hidden rounded-md bg-emerald-50 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-700 ring-1 ring-emerald-600/20 sm:inline-block">
                  AI Decision Engine
                </span>
              </div>
              <p className="truncate text-[10px] font-medium tracking-wide text-stone-500">Smart EV Charging · India</p>
            </div>
          </Link>

          <nav className="hidden items-center gap-1.5 rounded-full border border-stone-200 bg-stone-50/80 p-1 md:flex">
            <NavLink to="/" end data-testid="nav-home" className={({ isActive }) => `${linkBase} ${isActive ? active : inactive}`}>Home</NavLink>
            <NavLink to="/dashboard" data-testid="nav-dashboard" className={({ isActive }) => `${linkBase} ${isActive ? active : inactive}`}>Dashboard</NavLink>
            <NavLink to="/bookings" data-testid="nav-bookings" className={({ isActive }) => `${linkBase} ${isActive ? active : inactive}`}>Bookings</NavLink>
            <NavLink to="/session" data-testid="nav-session" className={({ isActive }) => `${linkBase} ${isActive ? active : inactive}`}>Live Session</NavLink>
            <NavLink to="/wallet" data-testid="nav-wallet" className={({ isActive }) => `${linkBase} ${isActive ? active : inactive}`}>Wallet</NavLink>
            <NavLink to="/host" data-testid="nav-host" className={({ isActive }) => `${linkBase} ${isActive ? active : inactive}`}>Host</NavLink>
          </nav>

          <div className="flex items-center gap-2">
            {user && (
              <Link
                to="/wallet"
                data-testid="nav-wallet-pill"
                className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-[11px] font-bold text-emerald-800 hover:bg-emerald-100"
              >
                <WalletIcon size={12} />
                <span>₹{((user.wallet_balance_paise || 0) / 100).toFixed(0)}</span>
              </Link>
            )}
            <a
              href="/downloads/voltroute-app.apk"
              download="VoltRoute-App.apk"
              data-testid="nav-download-apk"
              onClick={() => toast.success("Downloading VoltRoute Android App (20.2 MB)…")}
              className="hidden items-center gap-1.5 rounded-full border border-stone-200 bg-white px-3 py-1.5 text-xs font-semibold text-stone-800 shadow-2xs transition-colors hover:border-emerald-300 hover:bg-emerald-50 hover:text-emerald-800 sm:inline-flex sm:px-3.5 sm:py-2"
            >
              <Download size={14} className="text-emerald-600" />
              <span>Get App</span>
            </a>

            {user ? (
              <DropdownMenu.Root>
                <DropdownMenu.Trigger asChild>
                  <button
                    type="button"
                    data-testid="nav-user-menu"
                    className="flex items-center gap-2 rounded-full border border-stone-200 bg-white p-1 pr-3 text-xs font-semibold text-stone-800 shadow-2xs transition-colors hover:bg-stone-50"
                  >
                    {user.picture_url ? (
                      <img src={user.picture_url} alt={user.name} className="h-7 w-7 rounded-full object-cover" />
                    ) : (
                      <span className="grid h-7 w-7 place-items-center rounded-full bg-emerald-600 text-[11px] font-bold text-white">
                        {initials}
                      </span>
                    )}
                    <span className="hidden max-w-[110px] truncate sm:inline">{user.name}</span>
                  </button>
                </DropdownMenu.Trigger>
                <DropdownMenu.Portal>
                  <DropdownMenu.Content
                    align="end"
                    sideOffset={8}
                    className="z-50 min-w-[210px] rounded-2xl border border-stone-200 bg-white p-1.5 shadow-lg"
                  >
                    <div className="border-b border-stone-100 px-3 py-2">
                      <p className="truncate text-xs font-bold text-stone-900">{user.name}</p>
                      <p className="truncate text-[11px] text-stone-500">{user.email}</p>
                    </div>
                    <DropdownMenu.Item
                      onSelect={() => navigate("/profile")}
                      className="mt-1 flex cursor-pointer items-center gap-2 rounded-xl px-3 py-2 text-xs font-medium text-stone-700 outline-none hover:bg-stone-100"
                    >
                      <User size={14} className="text-emerald-600" /> Profile &amp; Vehicles
                    </DropdownMenu.Item>
                    <DropdownMenu.Item
                      onSelect={() => navigate("/bookings")}
                      className="flex cursor-pointer items-center gap-2 rounded-xl px-3 py-2 text-xs font-medium text-stone-700 outline-none hover:bg-stone-100"
                    >
                      <Calendar size={14} className="text-blue-600" /> My Bookings
                    </DropdownMenu.Item>
                    <DropdownMenu.Item
                      onSelect={() => navigate("/wallet")}
                      className="flex cursor-pointer items-center gap-2 rounded-xl px-3 py-2 text-xs font-medium text-stone-700 outline-none hover:bg-stone-100"
                    >
                      <WalletIcon size={14} className="text-emerald-600" /> Charging Wallet
                    </DropdownMenu.Item>
                    <DropdownMenu.Item
                      onSelect={() => navigate("/session")}
                      className="flex cursor-pointer items-center gap-2 rounded-xl px-3 py-2 text-xs font-medium text-stone-700 outline-none hover:bg-stone-100"
                    >
                      <BatteryCharging size={14} className="text-blue-600" /> Live Session
                    </DropdownMenu.Item>
                    <DropdownMenu.Item
                      onSelect={() => navigate("/host")}
                      className="flex cursor-pointer items-center gap-2 rounded-xl px-3 py-2 text-xs font-medium text-stone-700 outline-none hover:bg-stone-100"
                    >
                      <Store size={14} className="text-orange-600" /> Host Dashboard
                    </DropdownMenu.Item>
                    <DropdownMenu.Separator className="my-1 h-px bg-stone-100" />
                    <DropdownMenu.Item
                      onSelect={() => logout()}
                      className="flex cursor-pointer items-center gap-2 rounded-xl px-3 py-2 text-xs font-medium text-red-600 outline-none hover:bg-red-50"
                    >
                      <LogOut size={14} /> Logout
                    </DropdownMenu.Item>
                  </DropdownMenu.Content>
                </DropdownMenu.Portal>
              </DropdownMenu.Root>
            ) : (
              <button
                type="button"
                data-testid="nav-signin-btn"
                onClick={() => openLoginModal()}
                className="inline-flex items-center gap-1.5 rounded-full bg-stone-900 px-3.5 py-1.5 text-xs font-semibold text-white shadow-xs transition-colors hover:bg-stone-800 sm:px-4 sm:py-2"
              >
                <LogIn size={13} />
                <span>Sign in</span>
              </button>
            )}

            <Link to="/dashboard" data-testid="nav-cta" className="hidden rounded-full bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-xs transition-colors hover:bg-emerald-700 lg:inline-block lg:px-4 lg:py-2 lg:text-sm">
              Find station
            </Link>
          </div>
        </div>
      </header>

      {/* Native-style fixed mobile bottom tab bar */}
      <nav
        data-testid="mobile-bottom-nav"
        className="fixed bottom-0 inset-x-0 z-50 flex items-center border-t border-stone-200 bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur-md shadow-[0_-4px_20px_rgba(0,0,0,0.06)] md:hidden"
      >
        <NavLink to="/dashboard" data-testid="nav-dashboard-mobile" className={mobileTabCls}>
          {({ isActive }) => (
            <>
              <span className={`rounded-full px-3 py-1 ${isActive ? "bg-emerald-50 text-emerald-700" : ""}`}>
                <MapPin size={18} />
              </span>
              <span>Explore</span>
            </>
          )}
        </NavLink>
        <NavLink to="/" end data-testid="nav-home-mobile" className={mobileTabCls}>
          {({ isActive }) => (
            <>
              <span className={`rounded-full px-3 py-1 ${isActive ? "bg-emerald-50 text-emerald-700" : ""}`}>
                <Car size={18} />
              </span>
              <span>Garage</span>
            </>
          )}
        </NavLink>
        <NavLink to="/bookings" data-testid="nav-bookings-mobile" className={mobileTabCls}>
          {({ isActive }) => (
            <>
              <span className={`rounded-full px-3 py-1 ${isActive ? "bg-emerald-50 text-emerald-700" : ""}`}>
                <Calendar size={18} />
              </span>
              <span>Bookings</span>
            </>
          )}
        </NavLink>
        <NavLink to="/host" data-testid="nav-host-mobile" className={mobileTabCls}>
          {({ isActive }) => (
            <>
              <span className={`rounded-full px-3 py-1 ${isActive ? "bg-orange-50 text-orange-700" : ""}`}>
                <Store size={18} />
              </span>
              <span>Host</span>
            </>
          )}
        </NavLink>
        <NavLink to="/profile" data-testid="nav-profile-mobile" className={mobileTabCls}>
          {({ isActive }) => (
            <>
              <span className={`rounded-full px-3 py-1 ${isActive ? "bg-emerald-50 text-emerald-700" : ""}`}>
                <User size={18} />
              </span>
              <span>Profile</span>
            </>
          )}
        </NavLink>
      </nav>
    </>
  );
};

export default Navbar;
