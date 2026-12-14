import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { FileText, Mail, Send, ShieldCheck } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { TurnstileWidget } from "@/components/TurnstileWidget";
import { fetchGrievanceInfo, submitGrievance } from "@/lib/api";

export function PrivacyPolicyPage() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <div className="rounded-3xl border border-stone-200 bg-white p-6 shadow-xs sm:p-8">
        <div className="mb-4 flex items-center gap-2.5 text-emerald-700">
          <ShieldCheck className="h-6 w-6" />
          <span className="text-xs font-bold uppercase tracking-wider">VoltRoute Legal &amp; DPDP Privacy Notice</span>
        </div>
        <h1 className="font-['Outfit'] text-3xl font-bold text-stone-900">Privacy Policy</h1>
        <p className="mt-1 text-xs text-stone-500">Last updated: December 2026 · Version 2026-12-v1 (Pending final legal review prior to commercial launch)</p>

        <div className="mt-6 space-y-5 text-sm leading-relaxed text-stone-700">
          <section>
            <h2 className="font-['Outfit'] text-base font-bold text-stone-900">1. Data We Collect &amp; Why</h2>
            <p className="mt-1">
              We request only minimal scopes (<code>openid</code>, <code>email</code>, <code>profile</code> for Google Sign-In) and process personal data under explicit consent under India&apos;s Digital Personal Data Protection (DPDP) Act:
            </p>
            <ul className="mt-2 list-disc space-y-1 pl-5">
              <li><strong>Account Identity:</strong> Name, verified email address, Google subject ID, and avatar URL to authenticate your account.</li>
              <li><strong>Contact Phone:</strong> Optional phone number for booking coordination. Masked publicly; shared with the counterparty only after a host accepts a booking.</li>
              <li><strong>Location Coordinates:</strong> Driver search origin (GPS or manual pin) to find nearby reachable chargers, and Mobile-Station host charger pin coordinates to show on the charging map.</li>
              <li><strong>Vehicle Specs:</strong> EV model, rated range, battery kWh, connector type, and optional registration plate to calculate range &amp; compatibility.</li>
              <li><strong>Bookings, Sessions, Ratings &amp; UPI Handle:</strong> Slot status, kWh delivered, tariff amount, and host UPI ID (never shown publicly; used solely inside <code>upi://pay</code> payment intents after session completion).</li>
              <li><strong>Host Charger Photos:</strong> JPG/PNG/WebP photos validated via magic bytes with EXIF/GPS camera metadata stripped before private storage.</li>
            </ul>
          </section>

          <section>
            <h2 className="font-['Outfit'] text-base font-bold text-stone-900">2. Who Sees Your Data</h2>
            <p className="mt-1">
              Drivers see only masked host phones (<code>98****1234</code>) before booking acceptance; full host phone &amp; UPI payment deep-link unlock only after the host accepts. Hosts see a driver&apos;s full phone number only after accepting a booking (masked while <code>PENDING</code>). Authorised VoltRoute admins audit verification &amp; safety reports with logged actions.
            </p>
          </section>

          <section>
            <h2 className="font-['Outfit'] text-base font-bold text-stone-900">3. Third-Party Processors</h2>
            <ul className="mt-2 list-disc space-y-1 pl-5">
              <li><strong>Google Sign-In (Google LLC):</strong> Server-side verified OAuth authentication.</li>
              <li><strong>Groq AI (`llama-3.3-70b-versatile`):</strong> Generates charger recommendation explanations using only non-personal station telemetry (never driver phone, email, or host UPI ID).</li>
              <li><strong>OpenStreetMap / Nominatim / Photon / Overpass:</strong> Renders map tiles and looks up Indian cities/public chargers.</li>
              <li><strong>Vercel, Render &amp; Supabase PostgreSQL:</strong> Cloud hosting, TLS delivery, and encrypted database persistence.</li>
              <li><strong>Cloudflare Turnstile:</strong> Protects login, sign-up, host onboarding, and report forms against automated abuse.</li>
            </ul>
          </section>

          <section>
            <h2 className="font-['Outfit'] text-base font-bold text-stone-900">4. Retention Schedule</h2>
            <ul className="mt-2 list-disc space-y-1 pl-5">
              <li><strong>Profile, Vehicles, Consents &amp; Photos:</strong> Retained while your account is active and erased/anonymized immediately upon account deletion.</li>
              <li><strong>Completed Session Financials (kWh &amp; Amount):</strong> Personal identifiers (name, email, phone) are scrubbed upon deletion while anonymized accounting/safety ledgers are kept as required by law (up to 7 years).</li>
            </ul>
          </section>

          <section>
            <h2 className="font-['Outfit'] text-base font-bold text-stone-900">5. Cookies &amp; Local Storage</h2>
            <p className="mt-1">
              VoltRoute uses <strong>only essential authentication cookies</strong> (<code>voltroute_user_session</code>, <code>HttpOnly</code>, <code>Secure</code>, <code>SameSite</code>) and <code>sessionStorage</code> session/host state (plus <code>flutter_secure_storage</code> on Android). We do not use advertising or third-party analytics cookies.
            </p>
          </section>

          <section>
            <h2 className="font-['Outfit'] text-base font-bold text-stone-900">6. Your Rights &amp; Age Requirement (18+)</h2>
            <p className="mt-1">
              VoltRoute is intended only for individuals aged <strong>18 years and older</strong>. In <strong>Profile → Settings</strong> (Web &amp; Android app), you can inspect/edit details, withdraw optional consents, export your data as JSON, or permanently delete/anonymize your account. For complaints, contact our{" "}
              <Link to="/grievance" className="font-semibold text-emerald-700 underline">Grievance Redressal Officer</Link>.
            </p>
          </section>
        </div>

        <div className="mt-8 flex flex-wrap gap-4 border-t border-stone-200 pt-5 text-xs font-semibold text-emerald-700">
          <Link to="/terms" className="hover:underline">View Terms of Service →</Link>
          <Link to="/grievance" className="hover:underline">Grievance Redressal →</Link>
          <Link to="/login" className="hover:underline">Back to Sign In</Link>
        </div>
      </div>
    </main>
  );
}

export function TermsPage() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <div className="rounded-3xl border border-stone-200 bg-white p-6 shadow-xs sm:p-8">
        <div className="mb-4 flex items-center gap-2.5 text-emerald-700">
          <FileText className="h-6 w-6" />
          <span className="text-xs font-bold uppercase tracking-wider">VoltRoute Legal &amp; Safety</span>
        </div>
        <h1 className="font-['Outfit'] text-3xl font-bold text-stone-900">Terms of Service</h1>
        <p className="mt-1 text-xs text-stone-500">Last updated: December 2026</p>

        <div className="mt-6 space-y-5 text-sm leading-relaxed text-stone-700">
          <section>
            <h2 className="font-['Outfit'] text-base font-bold text-stone-900">1. Eligibility &amp; Platform Usage</h2>
            <p className="mt-1">
              You must be 18 years or older to create an account, drive/book chargers, or register a Mobile-Station. Browsing stations is open to guests; bookings, hosting, and ratings require authentication.
            </p>
          </section>

          <section>
            <h2 className="font-['Outfit'] text-base font-bold text-stone-900">2. Electrical Safety for Hosts</h2>
            <p className="mt-1">
              Community hosts must ensure proper earthing, MCB/RCCB circuit protection, and safe wiring. Standard domestic 15A sockets must not exceed 3.3 kW continuous load without a dedicated EVSE. VoltRoute admins may suspend unverified or unsafe stations.
            </p>
          </section>

          <section>
            <h2 className="font-['Outfit'] text-base font-bold text-stone-900">3. UPI Intent Payments &amp; Estimates</h2>
            <p className="mt-1">
              Charging bills are computed server-side from delivered kWh and tariff rate, settled peer-to-peer via <code>upi://pay</code> intent deep-links (payment confirmation is not gateway-webhook verified in the current release). CO₂ savings (`kWh × 0.7 kg/kWh`) and travel ETAs are estimates.
            </p>
          </section>
        </div>

        <div className="mt-8 flex flex-wrap gap-4 border-t border-stone-200 pt-5 text-xs font-semibold text-emerald-700">
          <Link to="/privacy" className="hover:underline">View Privacy Policy →</Link>
          <Link to="/grievance" className="hover:underline">Grievance Redressal →</Link>
          <Link to="/login" className="hover:underline">Back to Sign In</Link>
        </div>
      </div>
    </main>
  );
}

export function GrievancePage() {
  const [info, setInfo] = useState({
    officer_name: "<GRIEVANCE_OFFICER_NAME>",
    officer_email: "<EMAIL>",
    acknowledgement_sla: "24 hours",
    resolution_sla: "15 days (DPDP Act, 2023)",
  });
  const [form, setForm] = useState({
    name: "",
    email: "",
    category: "privacy",
    subject: "",
    message: "",
  });
  const [turnstileToken, setTurnstileToken] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [ticketId, setTicketId] = useState("");

  useEffect(() => {
    fetchGrievanceInfo().then(setInfo).catch(() => {});
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const res = await submitGrievance({
        ...form,
        cf_turnstile_response: turnstileToken || undefined,
      });
      setTicketId(res.grievance_id);
      setForm({ name: "", email: "", category: "privacy", subject: "", message: "" });
      toast.success(`Grievance submitted (${res.grievance_id})`);
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Could not submit grievance");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <div className="rounded-3xl border border-stone-200 bg-white p-6 shadow-xs sm:p-8 space-y-6">
        <div>
          <div className="mb-3 flex items-center gap-2 text-emerald-700">
            <Mail className="h-5 w-5" />
            <span className="text-xs font-bold uppercase tracking-wider">DPDP Act Grievance Redressal</span>
          </div>
          <h1 className="font-['Outfit'] text-3xl font-bold text-stone-900">Grievance Officer</h1>
          <p className="mt-1 text-sm text-stone-600">
            Contact our designated Grievance Officer regarding data access, corrections, consent withdrawal, safety, or privacy concerns.
          </p>
        </div>

        <div className="grid gap-3 rounded-2xl border border-stone-200 bg-stone-50/70 p-4 text-xs sm:grid-cols-2">
          <div>
            <p className="font-semibold uppercase text-stone-500">Grievance Officer</p>
            <p className="mt-0.5 text-sm font-bold text-stone-900">{info.officer_name}</p>
          </div>
          <div>
            <p className="font-semibold uppercase text-stone-500">Contact Email</p>
            <p className="mt-0.5 text-sm font-bold text-emerald-700">{info.officer_email}</p>
          </div>
          <div>
            <p className="font-semibold uppercase text-stone-500">Acknowledgement SLA</p>
            <p className="mt-0.5 font-semibold text-stone-800">{info.acknowledgement_sla}</p>
          </div>
          <div>
            <p className="font-semibold uppercase text-stone-500">Resolution SLA</p>
            <p className="mt-0.5 font-semibold text-stone-800">{info.resolution_sla}</p>
          </div>
        </div>

        {ticketId && (
          <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-900">
            Your grievance reference ID is <strong>{ticketId}</strong>. Our Grievance Officer will respond within {info.resolution_sla}.
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <Label className="text-xs">Your Name</Label>
              <Input required minLength={2} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Full name" className="mt-1" />
            </div>
            <div>
              <Label className="text-xs">Email Address</Label>
              <Input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="you@example.com" className="mt-1" />
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <Label className="text-xs">Category</Label>
              <select
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
                className="mt-1 h-9 w-full rounded-md border border-stone-200 bg-white px-2.5 text-sm"
              >
                <option value="privacy">Privacy / Data Protection</option>
                <option value="data_correction">Data Correction</option>
                <option value="consent_withdrawal">Consent Withdrawal</option>
                <option value="safety">Charger Safety Issue</option>
                <option value="billing">Billing / UPI Issue</option>
                <option value="other">Other</option>
              </select>
            </div>
            <div>
              <Label className="text-xs">Subject</Label>
              <Input required minLength={3} value={form.subject} onChange={(e) => setForm({ ...form, subject: e.target.value })} placeholder="Brief subject" className="mt-1" />
            </div>
          </div>
          <div>
            <Label className="text-xs">Details</Label>
            <textarea
              required
              minLength={10}
              maxLength={2000}
              rows={4}
              value={form.message}
              onChange={(e) => setForm({ ...form, message: e.target.value })}
              placeholder="Describe your grievance clearly…"
              className="mt-1 w-full rounded-xl border border-stone-200 bg-white p-3 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-600/30"
            />
          </div>

          <TurnstileWidget action="grievance" onToken={setTurnstileToken} />

          <Button type="submit" disabled={submitting} className="rounded-xl bg-emerald-600 hover:bg-emerald-700">
            <Send size={14} className="mr-1.5" />
            {submitting ? "Submitting…" : "Submit Grievance"}
          </Button>
        </form>

        <div className="flex flex-wrap gap-4 border-t border-stone-200 pt-4 text-xs font-semibold text-emerald-700">
          <Link to="/privacy" className="hover:underline">Privacy Policy →</Link>
          <Link to="/terms" className="hover:underline">Terms of Service →</Link>
        </div>
      </div>
    </main>
  );
}
