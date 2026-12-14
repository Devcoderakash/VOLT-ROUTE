import "@/App.css";
import { BrowserRouter, Routes, Route, useLocation } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import Navbar from "@/components/Navbar";
import Home from "@/pages/Home";
import Dashboard from "@/pages/Dashboard";
import BookingStatus from "@/pages/BookingStatus";
import Host from "@/pages/Host";
import { EVProvider } from "@/context/EVContext";
import { AuthProvider } from "@/context/AuthContext";
import Login from "@/pages/Login";
import Profile from "@/pages/Profile";
import Wallet from "@/pages/Wallet";
import Session from "@/pages/Session";
import CookieNotice from "@/components/CookieNotice";
import { PrivacyPolicyPage, TermsPage, GrievancePage } from "@/pages/LegalPages";
import { AdminAuthGuard } from "@/admin/AdminShared";
import AdminLogin from "@/admin/AdminLogin";
import AdminLayout from "@/admin/AdminLayout";
import AdminDashboard from "@/admin/AdminDashboard";
import HostVerificationPage from "@/admin/HostVerificationPage";
import HostsAndStationsPage from "@/admin/HostsAndStationsPage";
import BookingsAndSessionsPage from "@/admin/BookingsAndSessionsPage";
import RatingsAndReportsPage from "@/admin/RatingsAndReportsPage";
import UsersPage from "@/admin/UsersPage";
import SettingsPage from "@/admin/SettingsPage";
import AuditLogPage from "@/admin/AuditLogPage";
import AdminsPage from "@/admin/AdminsPage";

function AppShell() {
  const { pathname } = useLocation();
  const isAdminRoute = pathname.startsWith("/admin");

  return (
    <div className={`min-h-screen w-full overflow-x-clip bg-stone-50 text-stone-900 ${isAdminRoute ? "" : "pb-20 md:pb-0"}`}>
      {!isAdminRoute && <Navbar />}
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/bookings" element={<BookingStatus />} />
        <Route path="/host" element={<Host />} />
        <Route path="/login" element={<Login />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="/wallet" element={<Wallet />} />
        <Route path="/session" element={<Session />} />
        <Route path="/session/:sessionId" element={<Session />} />
        <Route path="/activate" element={<Session />} />
        <Route path="/privacy" element={<PrivacyPolicyPage />} />
        <Route path="/terms" element={<TermsPage />} />
        <Route path="/grievance" element={<GrievancePage />} />

        <Route path="/admin/login" element={<AdminLogin />} />
        <Route
          path="/admin"
          element={
            <AdminAuthGuard>
              <AdminLayout />
            </AdminAuthGuard>
          }
        >
          <Route index element={<AdminDashboard />} />
          <Route path="verification" element={<HostVerificationPage />} />
          <Route path="stations" element={<HostsAndStationsPage />} />
          <Route path="bookings" element={<BookingsAndSessionsPage />} />
          <Route path="reports" element={<RatingsAndReportsPage />} />
          <Route path="users" element={<UsersPage />} />
          <Route path="audit" element={<AuditLogPage />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="admins" element={<AdminsPage />} />
        </Route>
      </Routes>
      {!isAdminRoute && <CookieNotice />}
      <Toaster position="top-right" richColors />
    </div>
  );
}

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <EVProvider>
          <AppShell />
        </EVProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
