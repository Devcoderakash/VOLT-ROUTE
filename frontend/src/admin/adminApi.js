import axios from "axios";
import { API } from "@/lib/api";

const ADMIN_SESSION_KEY = "voltroute_admin_session";
let memorySession = null;

function decodeJwtExpMs(token) {
  try {
    const parts = token.split(".");
    if (parts.length !== 3) return null;
    const payload = JSON.parse(atob(parts[1].replace(/-/g, "+").replace(/_/g, "/")));
    return typeof payload.exp === "number" ? payload.exp * 1000 : null;
  } catch {
    return null;
  }
}

export function getAdminSession() {
  if (memorySession?.access_token) return memorySession;
  try {
    const raw = sessionStorage.getItem(ADMIN_SESSION_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    memorySession = parsed;
    return parsed;
  } catch {
    return null;
  }
}

export function isAdminSessionValid() {
  const s = getAdminSession();
  if (!s?.access_token) return false;
  const expMs = s.expires_at ? Date.parse(s.expires_at) : decodeJwtExpMs(s.access_token);
  if (expMs && Date.now() >= expMs) {
    clearAdminSession("expired");
    return false;
  }
  return true;
}

export function setAdminSession(sessionData) {
  memorySession = sessionData;
  try {
    if (sessionData) {
      sessionStorage.setItem(ADMIN_SESSION_KEY, JSON.stringify(sessionData));
    } else {
      sessionStorage.removeItem(ADMIN_SESSION_KEY);
    }
  } catch {
    // Ignore storage quota errors; memorySession remains active
  }
}

export function clearAdminSession(reason = "logout") {
  memorySession = null;
  try {
    sessionStorage.removeItem(ADMIN_SESSION_KEY);
  } catch {
    // Ignore
  }
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent("voltroute:admin-logout", { detail: { reason } }));
  }
}

export const adminApi = axios.create({ baseURL: `${API}/admin`, timeout: 30000 });

adminApi.interceptors.request.use((config) => {
  const session = getAdminSession();
  if (session?.access_token) {
    const expMs = session.expires_at ? Date.parse(session.expires_at) : decodeJwtExpMs(session.access_token);
    if (expMs && Date.now() >= expMs) {
      clearAdminSession("expired");
      return Promise.reject(new Error("Admin session expired"));
    }
    config.headers = config.headers || {};
    config.headers.Authorization = `Bearer ${session.access_token}`;
  }
  return config;
});

adminApi.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err?.response?.status === 401 && !err?.config?.url?.endsWith("/login")) {
      clearAdminSession("unauthorized");
    }
    return Promise.reject(err);
  }
);

export const adminLogin = (email, password) =>
  adminApi.post("/login", { email, password }).then((r) => {
    setAdminSession(r.data);
    return r.data;
  });

export const fetchAdminMe = () => adminApi.get("/me").then((r) => r.data);
export const fetchAdminStats = () => adminApi.get("/stats").then((r) => r.data);
export const fetchAdminAnalytics = () => adminApi.get("/analytics").then((r) => r.data);
export const fetchAdminMapStations = () => adminApi.get("/map-stations").then((r) => r.data);

export const fetchAdminHosts = (params) => adminApi.get("/hosts", { params }).then((r) => r.data);
export const fetchAdminHostDetail = (id) => adminApi.get(`/hosts/${id}`).then((r) => r.data);
export const verifyAdminHost = (id) => adminApi.post(`/hosts/${id}/verify`).then((r) => r.data);
export const rejectAdminHost = (id, reason) => adminApi.post(`/hosts/${id}/reject`, { reason }).then((r) => r.data);
export const suspendAdminHost = (id, reason) => adminApi.post(`/hosts/${id}/suspend`, { reason }).then((r) => r.data);
export const unsuspendAdminHost = (id) => adminApi.post(`/hosts/${id}/unsuspend`).then((r) => r.data);
export const requestHostInfo = (id, note) => adminApi.post(`/hosts/${id}/request-info`, { note }).then((r) => r.data);
export const patchAdminHost = (id, payload) => adminApi.patch(`/hosts/${id}`, payload).then((r) => r.data);

export const fetchAdminStations = (params) => adminApi.get("/stations", { params }).then((r) => r.data);
export const createAdminStation = (payload) => adminApi.post("/stations", payload).then((r) => r.data);
export const updateAdminStation = (id, payload) => adminApi.patch(`/stations/${id}`, payload).then((r) => r.data);
export const deleteAdminStation = (id) => adminApi.delete(`/stations/${id}`).then((r) => r.data);

export const fetchAdminBookings = (params) => adminApi.get("/bookings", { params }).then((r) => r.data);
export const fetchAdminSessions = (params) => adminApi.get("/sessions", { params }).then((r) => r.data);
export const forceCancelBooking = (id, reason) => adminApi.post(`/bookings/${id}/force-cancel`, { reason }).then((r) => r.data);
export const forceCompleteSession = (id, kwh_delivered) =>
  adminApi.post(`/sessions/${id}/force-complete`, { kwh_delivered }).then((r) => r.data);
export const forceStopSession = (id, reason) =>
  adminApi.post(`/sessions/${id}/force-stop`, { reason }).then((r) => r.data);

export const fetchAdminRatings = (params) => adminApi.get("/ratings", { params }).then((r) => r.data);
export const deleteAdminRating = (id) => adminApi.delete(`/ratings/${id}`).then((r) => r.data);
export const fetchAdminReports = (params) => adminApi.get("/reports", { params }).then((r) => r.data);
export const actOnAdminReport = (id, payload) => adminApi.post(`/reports/${id}/action`, payload).then((r) => r.data);

export const fetchAdminUsers = (params) => adminApi.get("/users", { params }).then((r) => r.data);
export const fetchAdminUserBookings = (token) => adminApi.get(`/users/${token}/bookings`).then((r) => r.data);
export const blockAdminUser = (token, reason) => adminApi.post(`/users/${token}/block`, { reason }).then((r) => r.data);
export const unblockAdminUser = (token) => adminApi.post(`/users/${token}/unblock`).then((r) => r.data);
export const adjustAdminUserWallet = (userId, delta_paise, reason) =>
  adminApi.post(`/users/${userId}/wallet-adjust`, { delta_paise, reason }).then((r) => r.data);

export const fetchAdminSettings = () => adminApi.get("/settings").then((r) => r.data);
export const updateAdminSettings = (payload) => adminApi.patch("/settings", payload).then((r) => r.data);

export const fetchAdminAuditLogs = (params) => adminApi.get("/audit-logs", { params }).then((r) => r.data);
export const fetchAdmins = () => adminApi.get("/admins").then((r) => r.data);
export const createAdminAccount = (payload) => adminApi.post("/admins", payload).then((r) => r.data);
export const deleteAdminAccount = (id) => adminApi.delete(`/admins/${id}`).then((r) => r.data);

export async function downloadAdminCsv(resource) {
  const res = await adminApi.get(`/export/${resource}.csv`, { responseType: "blob" });
  const url = window.URL.createObjectURL(new Blob([res.data], { type: "text/csv" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = `voltroute-${resource}.csv`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}
