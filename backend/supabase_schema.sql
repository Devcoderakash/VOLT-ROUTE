-- VoltRoute PostgreSQL / Supabase Schema, Indexes & Row-Level Security
-- Safe to run multiple times (idempotent) in Supabase SQL Editor or via db.init_db().

CREATE TABLE IF NOT EXISTS public.public_stations (
    station_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lng DOUBLE PRECISION NOT NULL,
    total_slots INTEGER NOT NULL DEFAULT 4,
    available_slots INTEGER NOT NULL DEFAULT 2,
    fast_charger_count INTEGER NOT NULL DEFAULT 1,
    charging_rate DOUBLE PRECISION NOT NULL DEFAULT 50.0,
    charger_kw DOUBLE PRECISION NOT NULL DEFAULT 50.0,
    connector_type TEXT NOT NULL DEFAULT 'CCS2',
    pricing TEXT NOT NULL DEFAULT 'off-peak',
    price_per_kwh DOUBLE PRECISION NOT NULL DEFAULT 18.0,
    rating DOUBLE PRECISION NOT NULL DEFAULT 4.4,
    rating_count INTEGER NOT NULL DEFAULT 20,
    image TEXT,
    address TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    open_from TEXT NOT NULL DEFAULT '00:00',
    open_to TEXT NOT NULL DEFAULT '23:59',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS public.users (
    id TEXT PRIMARY KEY,
    driver_token TEXT UNIQUE,
    google_sub TEXT UNIQUE,
    email TEXT,
    password_hash TEXT,
    name TEXT NOT NULL,
    picture_url TEXT,
    phone TEXT,
    phone_verified INTEGER NOT NULL DEFAULT 0,
    role TEXT NOT NULL DEFAULT 'driver',
    created_at TEXT NOT NULL,
    last_login TEXT,
    last_seen_at TEXT,
    is_blocked INTEGER NOT NULL DEFAULT 0,
    blocked INTEGER NOT NULL DEFAULT 0,
    blocked_reason TEXT,
    language TEXT NOT NULL DEFAULT 'en',
    notification_prefs TEXT NOT NULL DEFAULT '{"booking_updates": true, "rescue_alerts": true, "promos": false}',
    is_deleted INTEGER NOT NULL DEFAULT 0,
    deleted_at TEXT,
    age_confirmed_18_plus INTEGER NOT NULL DEFAULT 0,
    wallet_balance_paise INTEGER NOT NULL DEFAULT 0,
    session_due_paise INTEGER NOT NULL DEFAULT 0,
    green_credits INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS public.hosts_stations (
    station_id TEXT PRIMARY KEY,
    owner_user_id TEXT REFERENCES public.users(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    host_category TEXT NOT NULL,
    host_name TEXT NOT NULL,
    host_phone TEXT NOT NULL,
    host_upi_id TEXT NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lng DOUBLE PRECISION NOT NULL,
    address TEXT NOT NULL,
    price_per_kwh DOUBLE PRECISION NOT NULL DEFAULT 18.0,
    open_from TEXT NOT NULL DEFAULT '07:00',
    open_to TEXT NOT NULL DEFAULT '22:00',
    host_status TEXT NOT NULL DEFAULT 'available',
    charger_kw DOUBLE PRECISION NOT NULL,
    connector_type TEXT NOT NULL,
    verified INTEGER NOT NULL DEFAULT 0,
    verification_status TEXT NOT NULL DEFAULT 'pending',
    rejection_reason TEXT,
    verified_at TEXT,
    verified_by TEXT,
    info_request_note TEXT,
    flagged INTEGER NOT NULL DEFAULT 0,
    flag_reason TEXT,
    warn_count INTEGER NOT NULL DEFAULT 0,
    price_cap DOUBLE PRECISION,
    max_kw DOUBLE PRECISION,
    rating DOUBLE PRECISION NOT NULL DEFAULT 4.5,
    rating_count INTEGER NOT NULL DEFAULT 0,
    photo_url TEXT,
    safety_earthing INTEGER NOT NULL DEFAULT 1,
    safety_evse INTEGER NOT NULL DEFAULT 1,
    safety_mcb INTEGER NOT NULL DEFAULT 1,
    terms_accepted INTEGER NOT NULL DEFAULT 1,
    host_token TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS public.vehicles (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    model TEXT NOT NULL,
    range_km DOUBLE PRECISION NOT NULL,
    battery_kwh DOUBLE PRECISION NOT NULL,
    connector_type TEXT NOT NULL DEFAULT 'CCS2',
    plate_number TEXT,
    max_charge_kw DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    is_default INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS public.bookings (
    booking_id TEXT PRIMARY KEY,
    station_id TEXT NOT NULL,
    station_name TEXT NOT NULL,
    station_type TEXT NOT NULL DEFAULT 'public',
    user_id TEXT REFERENCES public.users(id) ON DELETE SET NULL,
    driver_token TEXT NOT NULL,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    slot_number INTEGER NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    status TEXT NOT NULL,
    booking_type TEXT NOT NULL DEFAULT 'booked',
    is_rescue INTEGER NOT NULL DEFAULT 0,
    is_emergency INTEGER NOT NULL DEFAULT 0,
    cancelled_by TEXT,
    created_at TEXT NOT NULL,
    expected_arrival TEXT NOT NULL,
    required_charge DOUBLE PRECISION NOT NULL DEFAULT 30.0,
    battery_level DOUBLE PRECISION NOT NULL DEFAULT 50.0,
    responded_at TEXT,
    activation_code TEXT
);

CREATE TABLE IF NOT EXISTS public.sessions (
    session_id TEXT PRIMARY KEY,
    booking_id TEXT NOT NULL UNIQUE REFERENCES public.bookings(booking_id) ON DELETE CASCADE,
    station_id TEXT NOT NULL,
    user_id TEXT REFERENCES public.users(id) ON DELETE SET NULL,
    driver_token TEXT NOT NULL,
    price_per_kwh DOUBLE PRECISION NOT NULL,
    price_per_kwh_paise INTEGER NOT NULL DEFAULT 0,
    charger_kw DOUBLE PRECISION NOT NULL DEFAULT 7.4,
    vehicle_max_kw DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    meter_mode TEXT NOT NULL DEFAULT 'simulated',
    billing_mode TEXT NOT NULL DEFAULT 'wallet',
    status TEXT NOT NULL DEFAULT 'READY',
    kwh_delivered DOUBLE PRECISION DEFAULT 0.0,
    kwh_metered DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    target_kwh DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    amount DOUBLE PRECISION DEFAULT 0.0,
    reserved_paise INTEGER NOT NULL DEFAULT 0,
    billed_paise INTEGER NOT NULL DEFAULT 0,
    platform_fee DOUBLE PRECISION DEFAULT 0.0,
    net_host_amount DOUBLE PRECISION DEFAULT 0.0,
    payment_status TEXT NOT NULL DEFAULT 'UNPAID',
    stop_reason TEXT,
    warning TEXT,
    auto_stop_pending INTEGER NOT NULL DEFAULT 0,
    green_credits_awarded INTEGER NOT NULL DEFAULT 0,
    co2_saved_kg DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    last_tick_at TEXT,
    last_tick_seq INTEGER NOT NULL DEFAULT 0,
    last_tick_id TEXT,
    window_end_at TEXT,
    settled_at TEXT,
    started_at TEXT,
    completed_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS public.ratings (
    rating_id TEXT PRIMARY KEY,
    station_id TEXT NOT NULL,
    booking_id TEXT,
    user_id TEXT REFERENCES public.users(id) ON DELETE SET NULL,
    driver_token TEXT NOT NULL,
    rating INTEGER NOT NULL,
    comment TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS public.reports (
    report_id TEXT PRIMARY KEY,
    station_id TEXT NOT NULL,
    booking_id TEXT,
    user_id TEXT REFERENCES public.users(id) ON DELETE SET NULL,
    driver_token TEXT,
    reporter_name TEXT,
    reason TEXT NOT NULL,
    details TEXT,
    status TEXT NOT NULL DEFAULT 'open',
    admin_note TEXT,
    created_at TEXT NOT NULL,
    resolved_at TEXT,
    resolved_by TEXT
);

CREATE TABLE IF NOT EXISTS public.admins (
    admin_id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS public.audit_logs (
    log_id TEXT PRIMARY KEY,
    admin_id TEXT NOT NULL,
    admin_email TEXT NOT NULL,
    action TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    before_json TEXT,
    after_json TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS public.settings (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    updated_by TEXT
);

CREATE TABLE IF NOT EXISTS public.recommendation_events (
    event_id TEXT PRIMARY KEY,
    emergency_mode INTEGER NOT NULL DEFAULT 0,
    remaining_range_km DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    best_station_id TEXT,
    is_rescue INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS public.user_consents (
    consent_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    purpose TEXT NOT NULL,
    version TEXT NOT NULL,
    granted INTEGER NOT NULL DEFAULT 1,
    consent_text TEXT,
    ip_address TEXT,
    created_at TEXT NOT NULL,
    withdrawn_at TEXT
);

CREATE TABLE IF NOT EXISTS public.grievances (
    grievance_id TEXT PRIMARY KEY,
    user_id TEXT REFERENCES public.users(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    category TEXT NOT NULL,
    subject TEXT NOT NULL,
    message TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    officer_note TEXT,
    created_at TEXT NOT NULL,
    resolved_at TEXT
);

CREATE TABLE IF NOT EXISTS public.host_photos (
    photo_id TEXT PRIMARY KEY,
    filename TEXT NOT NULL UNIQUE,
    owner_user_id TEXT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    station_id TEXT,
    mime_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    content_b64 TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS public.wallet_holds (
    hold_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL UNIQUE,
    user_id TEXT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    initial_paise INTEGER NOT NULL DEFAULT 0,
    amount_paise INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    released_at TEXT
);

CREATE TABLE IF NOT EXISTS public.wallet_transactions (
    tx_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    tx_type TEXT NOT NULL,
    direction TEXT NOT NULL DEFAULT 'debit',
    amount_paise INTEGER NOT NULL DEFAULT 0,
    balance_after_paise INTEGER NOT NULL DEFAULT 0,
    session_id TEXT,
    station_id TEXT,
    station_name TEXT,
    description TEXT NOT NULL,
    metadata_json TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS public.session_ledger (
    ledger_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    minute_bucket INTEGER NOT NULL,
    kwh_delta DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    amount_paise INTEGER NOT NULL DEFAULT 0,
    tick_count INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (session_id, minute_bucket)
);

-- Foreign key & query performance indexes
CREATE INDEX IF NOT EXISTS idx_hosts_owner_user_id ON public.hosts_stations (owner_user_id);
CREATE INDEX IF NOT EXISTS idx_hosts_status_verif ON public.hosts_stations (verification_status, host_status);
CREATE INDEX IF NOT EXISTS idx_vehicles_user_id ON public.vehicles (user_id);
CREATE INDEX IF NOT EXISTS idx_bookings_user_id ON public.bookings (user_id);
CREATE INDEX IF NOT EXISTS idx_bookings_station_status ON public.bookings (station_id, status);
CREATE INDEX IF NOT EXISTS idx_bookings_created_at ON public.bookings (created_at);
CREATE INDEX IF NOT EXISTS idx_sessions_booking_id ON public.sessions (booking_id);
CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON public.sessions (user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_station_id ON public.sessions (station_id);
CREATE INDEX IF NOT EXISTS idx_sessions_status ON public.sessions (status);
CREATE INDEX IF NOT EXISTS idx_ratings_station_id ON public.ratings (station_id);
CREATE INDEX IF NOT EXISTS idx_ratings_user_id ON public.ratings (user_id);
CREATE INDEX IF NOT EXISTS idx_reports_station_status ON public.reports (station_id, status);
CREATE INDEX IF NOT EXISTS idx_reports_user_id ON public.reports (user_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at ON public.audit_logs (created_at);
CREATE INDEX IF NOT EXISTS idx_user_consents_user_id ON public.user_consents (user_id);
CREATE INDEX IF NOT EXISTS idx_grievances_user_id ON public.grievances (user_id);
CREATE INDEX IF NOT EXISTS idx_host_photos_owner ON public.host_photos (owner_user_id);
CREATE INDEX IF NOT EXISTS idx_wallet_holds_user_status ON public.wallet_holds (user_id, status);
CREATE INDEX IF NOT EXISTS idx_wallet_tx_user_created ON public.wallet_transactions (user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_wallet_tx_session_type ON public.wallet_transactions (session_id, tx_type);
CREATE INDEX IF NOT EXISTS idx_session_ledger_session ON public.session_ledger (session_id, minute_bucket);

-- Enable Row Level Security on all tables in exposed public schema.
-- Backend connects server-side with privileged Postgres connection; direct anon/authenticated Data API access is locked down.
ALTER TABLE public.public_stations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.hosts_stations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.vehicles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.bookings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ratings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.admins ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.recommendation_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_consents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.grievances ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.host_photos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.wallet_holds ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.wallet_transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.session_ledger ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated;
