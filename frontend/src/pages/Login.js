import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { ShieldCheck, Zap } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { EmailAuthForm, GoogleSignInWidget, useAuth } from "@/context/AuthContext";

export default function Login() {
  const { user, loading, login, authBusy } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTo = location.state?.from || "/profile";
  const [age18Plus, setAge18Plus] = useState(false);
  const [dpdpConsent, setDpdpConsent] = useState(false);

  if (!loading && user) {
    return <Navigate to={redirectTo} replace />;
  }

  return (
    <main className="mx-auto flex min-h-[calc(100vh-80px)] max-w-md items-center justify-center px-4 py-10">
      <div className="w-full rounded-3xl border border-stone-200 bg-white p-7 shadow-sm sm:p-8">
        <div className="mb-6 flex items-center gap-3">
          <span className="grid h-11 w-11 place-items-center rounded-2xl bg-emerald-600 text-white shadow-xs">
            <Zap size={22} />
          </span>
          <div>
            <h1 className="font-['Outfit'] text-2xl font-bold text-stone-900">Sign in to VoltRoute</h1>
            <p className="text-xs text-stone-500">One account for EV drivers &amp; Mobile-Station hosts</p>
          </div>
        </div>

        <p className="mb-4 text-sm text-stone-600">
          Browsing charging stations is open to guests. Sign in with Google or email to reserve slots, manage saved vehicles, rate stations, or host a charger.
        </p>

        <div className="mb-4 space-y-2 rounded-2xl border border-stone-200 bg-stone-50/70 p-3 text-xs text-stone-700">
          <label className="flex cursor-pointer items-start gap-2">
            <input
              type="checkbox"
              data-testid="login-age-18-check"
              checked={age18Plus}
              onChange={(e) => setAge18Plus(e.target.checked)}
              className="mt-0.5 h-4 w-4 rounded border-stone-300 text-emerald-600"
            />
            <span>I confirm I am <strong>18 years or older</strong> (required for new registrations).</span>
          </label>
          <label className="flex cursor-pointer items-start gap-2">
            <input
              type="checkbox"
              data-testid="login-dpdp-consent-check"
              checked={dpdpConsent}
              onChange={(e) => setDpdpConsent(e.target.checked)}
              className="mt-0.5 h-4 w-4 rounded border-stone-300 text-emerald-600"
            />
            <span>
              I give explicit consent to collect &amp; process my name, email, location, and phone per the{" "}
              <Link to="/privacy" className="font-semibold text-emerald-700 underline">Privacy Policy</Link> (withdraw anytime).
            </span>
          </label>
        </div>

        <div className="space-y-4">
          <GoogleSignInWidget
            onAuthenticated={(idToken) =>
              login({
                id_token: idToken,
                age_confirmed_18_plus: age18Plus || undefined,
                consent_accepted: dpdpConsent || undefined,
              })
                .then(() => navigate(redirectTo, { replace: true }))
                .catch(() => {})
            }
            onError={(msg) => toast.error(msg)}
          />
          <div className="relative flex items-center py-1">
            <div className="grow border-t border-stone-200" />
            <span className="mx-3 shrink text-[11px] font-medium uppercase text-stone-400">or</span>
            <div className="grow border-t border-stone-200" />
          </div>
          <EmailAuthForm
            age18Plus={age18Plus}
            dpdpConsent={dpdpConsent}
            onRequireConsent={() =>
              toast.error("Please tick the 18+ age and Privacy Consent boxes above before creating an account.")
            }
            onComplete={() => navigate(redirectTo, { replace: true })}
          />
          {authBusy && <p className="text-center text-xs font-medium text-emerald-700">Completing sign-in…</p>}
        </div>

        <div className="mt-6 flex items-start gap-2 rounded-xl bg-stone-50 p-3 text-[11px] text-stone-500">
          <ShieldCheck size={14} className="mt-0.5 shrink-0 text-emerald-600" />
          <span>
            Requested scopes: basic profile (<code>openid</code>, <code>email</code>, <code>profile</code>). Read our{" "}
            <Link to="/privacy" className="font-semibold text-emerald-700 underline">
              Privacy Policy
            </Link>
            ,{" "}
            <Link to="/terms" className="font-semibold text-emerald-700 underline">
              Terms of Service
            </Link>
            , and{" "}
            <Link to="/grievance" className="font-semibold text-emerald-700 underline">
              Grievance Officer
            </Link>
            .
          </span>
        </div>

        <div className="mt-5 border-t border-stone-100 pt-4 text-center">
          <Button type="button" variant="ghost" size="sm" onClick={() => navigate("/dashboard")}>
            Continue as guest
          </Button>
        </div>
      </div>
    </main>
  );
}
