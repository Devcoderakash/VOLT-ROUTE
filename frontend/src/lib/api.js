import axios from "axios";

const BACKEND_URL =
  process.env.REACT_APP_BACKEND_URL !== undefined
    ? process.env.REACT_APP_BACKEND_URL
    : process.env.NODE_ENV === "production"
      ? ""
      : "http://localhost:8000";
export const API = `${BACKEND_URL}/api`;

export const resolveMediaUrl = (url) => {
  if (!url) return "";
  const raw = String(url).trim();
  if (raw.startsWith("http://") || raw.startsWith("https://")) return raw;
  if (raw.startsWith("/api/")) return `${BACKEND_URL}${raw}`;
  return raw;
};

const HOST_AUTH_KEY = "voltroute_host_auth";
const USER_TOKEN_KEY = "voltroute_user_token";
let inMemoryUserToken = null;

function readSessionUserToken() {
  if (inMemoryUserToken) return inMemoryUserToken;
  try {
    const saved = sessionStorage.getItem(USER_TOKEN_KEY);
    if (saved) inMemoryUserToken = saved;
    return saved || null;
  } catch {
    return null;
  }
}

export const setUserAuthToken = (token) => {
  inMemoryUserToken = token || null;
  try {
    if (token) sessionStorage.setItem(USER_TOKEN_KEY, token);
    else sessionStorage.removeItem(USER_TOKEN_KEY);
  } catch {
    // Ignore storage restriction
  }
};

export const getUserAuthToken = () => readSessionUserToken();

export const getHostAuth = () => {
  try {
    const raw = sessionStorage.getItem(HOST_AUTH_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
};

export const setHostAuth = (auth) => {
  try {
    if (!auth) sessionStorage.removeItem(HOST_AUTH_KEY);
    else sessionStorage.setItem(HOST_AUTH_KEY, JSON.stringify(auth));
  } catch {
    // Ignore
  }
};

export const api = axios.create({
  baseURL: API,
  timeout: 60000,
  withCredentials: true,
});

api.interceptors.request.use((config) => {
  const token = readSessionUserToken();
  if (token) {
    config.headers = config.headers || {};
    if (!config.headers.Authorization) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    const url = err?.config?.url || "";
    const status = err?.response?.status;
    if (
      status === 401 &&
      !url.includes("/auth/me") &&
      !url.includes("/auth/google") &&
      !url.includes("/auth/login") &&
      !url.includes("/auth/register") &&
      !url.includes("/auth/logout")
    ) {
      setUserAuthToken(null);
      if (typeof window !== "undefined") {
        window.dispatchEvent(new CustomEvent("voltroute:user-logout", { detail: { reason: "unauthorized" } }));
      }
    }
    return Promise.reject(err);
  }
);

const hostHeaders = (tokenOverride) => {
  const token = tokenOverride || getHostAuth()?.host_token || "";
  return token ? { "X-Host-Token": token } : {};
};

// Public / guest-friendly endpoints
export const geocodePlace = (q, limit = 6) => api.get("/geocode", { params: { q, limit } }).then((r) => r.data);
export const fetchStations = (params) => api.get("/stations", { params }).then((r) => r.data);
export const recommendStation = (payload) => api.post("/recommend", payload).then((r) => r.data);
export const explainRecommendation = (payload) => api.post("/explain", payload).then((r) => r.data);
export const fetchAnalytics = () => api.get("/analytics").then((r) => r.data);

// User Auth (Google + Email/Password)
export const signInWithGoogle = (payload) => {
  const body = typeof payload === "string" ? { id_token: payload } : payload;
  return api.post("/auth/google", body).then((r) => r.data);
};
export const loginWithEmail = (payload) => api.post("/auth/login", payload).then((r) => r.data);
export const registerWithEmail = (payload) => api.post("/auth/register", payload).then((r) => r.data);
export const fetchAuthMe = () => api.get("/auth/me").then((r) => r.data);
export const logoutUser = () => api.post("/auth/logout").then((r) => r.data);

// Profile, Vehicles & DPDP Rights
export const fetchProfile = () => api.get("/profile").then((r) => r.data);
export const updateProfile = (payload) => api.patch("/profile", payload).then((r) => r.data);
export const deleteProfileAccount = () => api.delete("/profile").then((r) => r.data);
export const exportProfileData = () => api.get("/profile/export").then((r) => r.data);
export const fetchConsents = () => api.get("/profile/consents").then((r) => r.data);
export const updateConsent = (payload) => api.post("/profile/consents", payload).then((r) => r.data);
export const fetchGrievanceInfo = () => api.get("/privacy/grievance-info").then((r) => r.data);
export const submitGrievance = (payload) => api.post("/privacy/grievance", payload).then((r) => r.data);
export const fetchVehicles = () => api.get("/profile/vehicles").then((r) => r.data);
export const createVehicle = (payload) => api.post("/profile/vehicles", payload).then((r) => r.data);
export const updateVehicle = (id, payload) => api.patch(`/profile/vehicles/${id}`, payload).then((r) => r.data);
export const deleteVehicle = (id) => api.delete(`/profile/vehicles/${id}`).then((r) => r.data);
export const fetchProfileBookings = () => api.get("/profile/bookings").then((r) => r.data);
export const fetchProfileSessions = () => api.get("/profile/sessions").then((r) => r.data);
export const fetchProfileStats = () => api.get("/profile/stats").then((r) => r.data);
export const fetchProfileHosts = () => api.get("/profile/hosts").then((r) => r.data);
export const fetchProfileEarnings = () => api.get("/profile/earnings").then((r) => r.data);

// Protected Driver Bookings, Payments & Ratings
export const bookSlot = (payload) => api.post("/book-slot", payload).then((r) => r.data);
export const fetchBookings = () => api.get("/bookings").then((r) => r.data);
export const fetchBookingById = (id) => api.get(`/bookings/${id}`).then((r) => r.data);
export const cancelBooking = (id) => api.delete(`/bookings/${id}`).then((r) => r.data);
export const getSessionPayLink = (sessionId) => api.get(`/sessions/${sessionId}/pay`).then((r) => r.data);
export const rateStation = (stationId, payload) => api.post(`/stations/${stationId}/rate`, payload).then((r) => r.data);
export const reportStation = (stationId, payload) => api.post(`/stations/${stationId}/report`, payload).then((r) => r.data);

// Wallet, Activation & Live Charging Billing
export const fetchWallet = () => api.get("/wallet").then((r) => r.data);
export const topupWallet = (amount_paise, note = null) =>
  api.post("/wallet/topup", { amount_paise, note }).then((r) => r.data);
export const fetchWalletTransactions = (limit = 50) =>
  api.get("/wallet/transactions", { params: { limit } }).then((r) => r.data);
export const activateSession = (booking_id, activation_code) =>
  api.post("/sessions/activate", { booking_id, activation_code }).then((r) => r.data);
export const fetchActiveSession = () => api.get("/sessions/active").then((r) => r.data);
export const fetchLiveSession = (sessionId) => api.get(`/sessions/${sessionId}/live`).then((r) => r.data);
export const stopSession = (sessionId) => api.post(`/sessions/${sessionId}/stop`).then((r) => r.data);

// Protected Host Operations
export const uploadHostPhoto = (file) => {
  const fd = new FormData();
  fd.append("file", file);
  return api
    .post("/host/upload-photo", fd, { headers: { "Content-Type": "multipart/form-data" } })
    .then((r) => r.data);
};
export const registerHost = (payload) => api.post("/host/register", payload).then((r) => r.data);
export const loginHost = (payload) => api.post("/host/login", payload).then((r) => r.data);
export const fetchHostDashboard = (stationId, token) =>
  api.get(`/host/${stationId}`, { headers: hostHeaders(token) }).then((r) => r.data);
export const updateHostStation = (stationId, payload, token) =>
  api.patch(`/host/${stationId}`, payload, { headers: hostHeaders(token) }).then((r) => r.data);
export const fetchHostRequests = (stationId, token) =>
  api.get(`/host/${stationId}/requests`, { headers: hostHeaders(token) }).then((r) => r.data);
export const acceptBooking = (bookingId, token) =>
  api.post(`/bookings/${bookingId}/accept`, {}, { headers: hostHeaders(token) }).then((r) => r.data);
export const declineBooking = (bookingId, token) =>
  api.post(`/bookings/${bookingId}/decline`, {}, { headers: hostHeaders(token) }).then((r) => r.data);
export const startSession = (sessionId, token) =>
  api.post(`/sessions/${sessionId}/start`, {}, { headers: hostHeaders(token) }).then((r) => r.data);
export const completeSession = (sessionId, kwh_delivered, token) =>
  api
    .post(
      `/sessions/${sessionId}/complete`,
      kwh_delivered ? { kwh_delivered: Number(kwh_delivered) } : {},
      { headers: hostHeaders(token) }
    )
    .then((r) => r.data);
