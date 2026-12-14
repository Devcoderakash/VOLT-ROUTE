import { Link } from "react-router-dom";
import { FileText, ShieldCheck } from "lucide-react";

export function PrivacyPolicyPage() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <div className="rounded-3xl border border-stone-200 bg-white p-6 shadow-xs sm:p-8">
        <div className="mb-4 flex items-center gap-2.5 text-emerald-700">
          <ShieldCheck className="h-6 w-6" />
          <span className="text-xs font-bold uppercase tracking-wider">VoltRoute Legal &amp; Privacy</span>
        </div>
        <h1 className="font-['Outfit'] text-3xl font-bold text-stone-900">Privacy Policy</h1>
        <p className="mt-1 text-xs text-stone-500">Last updated: December 2026</p>

        <div className="mt-6 space-y-5 text-sm leading-relaxed text-stone-700">
          <section>
            <h2 className="font-['Outfit'] text-base font-bold text-stone-900">1. Information We Collect</h2>
            <p className="mt-1">
              When you sign in with Google (using only basic OpenID scopes: <code>openid</code>, <code>email</code>, <code>profile</code>) and use VoltRoute, we collect:
            </p>
            <ul className="mt-2 list-disc space-y-1 pl-5">
              <li><strong>Account Identity:</strong> Your name, verified email address, Google account ID, and profile photo URL.</li>
              <li><strong>Contact Details:</strong> Optional phone number you add to your profile, booking form, or host registration (masked publicly; revealed to a driver only after a host accepts a booking).</li>
              <li><strong>Location Data:</strong> GPS coordinates or map coordinates you choose when finding nearby EV chargers or pinning a Mobile-Station host location.</li>
              <li><strong>Vehicle Profiles:</strong> Saved EV model, driving range, battery capacity, connector type, and optional registration plate.</li>
              <li><strong>Bookings, Sessions &amp; Payouts:</strong> Slot reservations, delivered kWh, bill amounts, UPI payment initiation status, ratings, and safety reports.</li>
            </ul>
          </section>

          <section>
            <h2 className="font-['Outfit'] text-base font-bold text-stone-900">2. How We Use Your Data</h2>
            <p className="mt-1">
              Your data powers reachability scoring, bay reservations, peer-to-peer host acceptance, UPI payment link generation, and safety moderation. We never sell your personal information to third-party advertisers.
            </p>
          </section>

          <section>
            <h2 className="font-['Outfit'] text-base font-bold text-stone-900">3. Data Retention &amp; Account Deletion</h2>
            <p className="mt-1">
              You can permanently delete your account anytime from <strong>Profile → Settings → Delete Account</strong>. Deletion cancels active bookings, scrubs your name, email, photo, and phone number, removes saved vehicles, and retains only anonymized financial/kWh transaction figures required for accounting and safety records.
            </p>
          </section>
        </div>

        <div className="mt-8 flex flex-wrap gap-4 border-t border-stone-200 pt-5 text-xs font-semibold text-emerald-700">
          <Link to="/terms" className="hover:underline">View Terms of Service →</Link>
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
            <h2 className="font-['Outfit'] text-base font-bold text-stone-900">1. Platform Usage</h2>
            <p className="mt-1">
              Browsing charging stations and EV range recommendations is available in Guest mode. Creating bookings, requesting host charging slots, registering a Mobile-Station, and rating stations require an authenticated Google account.
            </p>
          </section>

          <section>
            <h2 className="font-['Outfit'] text-base font-bold text-stone-900">2. Electrical Safety for Hosts</h2>
            <p className="mt-1">
              Community hosts must ensure proper earthing, MCB/RCCB circuit protection, and safe wiring. Standard domestic 15A sockets must not exceed 3.3 kW continuous load without a dedicated EVSE. VoltRoute admins may suspend unverified or unsafe stations.
            </p>
          </section>

          <section>
            <h2 className="font-['Outfit'] text-base font-bold text-stone-900">3. Payments &amp; Estimates</h2>
            <p className="mt-1">
              Charging amounts are computed from kWh delivered and transparent tariff rates and settled via UPI. CO₂ savings displayed in your profile are estimates (`kWh × 0.7 kg/kWh`) for informational purposes.
            </p>
          </section>
        </div>

        <div className="mt-8 flex flex-wrap gap-4 border-t border-stone-200 pt-5 text-xs font-semibold text-emerald-700">
          <Link to="/privacy" className="hover:underline">View Privacy Policy →</Link>
          <Link to="/login" className="hover:underline">Back to Sign In</Link>
        </div>
      </div>
    </main>
  );
}
