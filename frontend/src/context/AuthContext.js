import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { GoogleLogin, GoogleOAuthProvider, useGoogleOAuth } from "@react-oauth/google";
import { ShieldCheck, Zap } from "lucide-react";
import { toast } from "sonner";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { TurnstileWidget } from "@/components/TurnstileWidget";
import {
  fetchAuthMe,
  loginWithEmail,
  logoutUser,
  registerWithEmail,
  setHostAuth,
  setUserAuthToken,
  signInWithGoogle,
} from "@/lib/api";

const AuthContext = createContext(null);
const SESSION_HINT_KEY = "voltroute_has_session";

function hasSessionHint() {
  try {
    return Boolean(sessionStorage.getItem(SESSION_HINT_KEY) || sessionStorage.getItem("voltroute_user_token"));
  } catch {
    return false;
  }
}

function setSessionHint(active) {
  try {
    if (active) sessionStorage.setItem(SESSION_HINT_KEY, "1");
    else sessionStorage.removeItem(SESSION_HINT_KEY);
  } catch {
    // ignore storage errors
  }
}

export const GOOGLE_WEB_CLIENT_ID = (process.env.REACT_APP_GOOGLE_CLIENT_ID || "").trim();

function GoogleButtonInner({ onAuthenticated, onError }) {
  const { scriptLoadedSuccessfully } = useGoogleOAuth();
  const boxRef = useRef(null);
  const [renderFailed, setRenderFailed] = useState(false);

  useEffect(() => {
    setRenderFailed(false);
    const timer = setTimeout(() => {
      const hasIframe = boxRef.current?.querySelector("iframe, [role='button']");
      if (!scriptLoadedSuccessfully || !hasIframe) {
        setRenderFailed(true);
      }
    }, 1800);
    return () => clearTimeout(timer);
  }, [scriptLoadedSuccessfully]);

  return (
    <div className="space-y-2">
      <div ref={boxRef} className="flex min-h-[44px] justify-center">
        <GoogleLogin
          onSuccess={(credentialResponse) => {
            if (credentialResponse?.credential) {
              onAuthenticated(credentialResponse.credential);
            } else {
              onError?.("Google did not return an ID token.");
            }
          }}
          onError={() => onError?.("Google sign-in cancelled or failed.")}
          useOneTap={false}
          shape="pill"
          size="large"
          theme="outline"
          text="signin_with"
          width="280"
        />
      </div>
      {renderFailed && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
          <p className="font-semibold">Google Sign-In button unavailable on this origin</p>
          <p className="mt-1 leading-relaxed">
            In Google Cloud Console → Web Client → <strong>Authorized JavaScript origins</strong>, add{" "}
            <code>{window.location.origin}</code> (and allow <code>accounts.google.com</code> if blocked by Safari), or use Email Sign-In below.
          </p>
        </div>
      )}
    </div>
  );
}

export function GoogleSignInWidget({ onAuthenticated, onError }) {
  if (!GOOGLE_WEB_CLIENT_ID) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900">
        <p className="font-semibold">Google Client ID not configured</p>
        <p className="mt-1">
          Set <code>REACT_APP_GOOGLE_CLIENT_ID</code> in <code>frontend/.env</code> to enable Google Sign-In.
        </p>
      </div>
    );
  }

  return <GoogleButtonInner onAuthenticated={onAuthenticated} onError={onError} />;
}

export function EmailAuthForm({ onComplete, dpdpConsent, age18Plus, onRequireConsent }) {
  const { emailLogin, emailRegister, authBusy } = useAuth();
  const [isSignUp, setIsSignUp] = useState(false);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [phone, setPhone] = useState("");
  const [turnstileToken, setTurnstileToken] = useState("");
  const [localAge18, setLocalAge18] = useState(false);
  const [localConsent, setLocalConsent] = useState(false);

  const effectiveAge = typeof age18Plus === "boolean" ? age18Plus : localAge18;
  const effectiveConsent = typeof dpdpConsent === "boolean" ? dpdpConsent : localConsent;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (isSignUp && (!effectiveAge || !effectiveConsent)) {
      if (onRequireConsent) {
        onRequireConsent();
      } else {
        toast.error("Please confirm you are 18+ and accept the Privacy Policy to sign up.");
      }
      return;
    }
    try {
      const user = isSignUp
        ? await emailRegister({
            name,
            email,
            password,
            phone,
            age_confirmed_18_plus: effectiveAge,
            consent_accepted: effectiveConsent,
            cf_turnstile_response: turnstileToken || undefined,
          })
        : await emailLogin({
            email,
            password,
            cf_turnstile_response: turnstileToken || undefined,
          });
      onComplete?.(user);
    } catch {
      // toast handled in AuthContext
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-2.5">
      <div className="grid grid-cols-2 gap-1 rounded-xl border border-stone-200 bg-stone-50 p-1 text-xs font-semibold">
        <button
          type="button"
          onClick={() => setIsSignUp(false)}
          className={`rounded-lg py-1.5 transition ${!isSignUp ? "bg-white text-emerald-700 shadow-xs" : "text-stone-500"}`}
        >
          Email Sign In
        </button>
        <button
          type="button"
          onClick={() => setIsSignUp(true)}
          className={`rounded-lg py-1.5 transition ${isSignUp ? "bg-white text-emerald-700 shadow-xs" : "text-stone-500"}`}
        >
          Create Account
        </button>
      </div>
      {isSignUp && (
        <Input
          placeholder="Full name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          required
          minLength={2}
        />
      )}
      <Input
        type="email"
        placeholder="Email address"
        value={email}
        onChange={(e) => setEmail(e.target.value)}
        required
      />
      <Input
        type="password"
        placeholder={isSignUp ? "Password (min 8 characters)" : "Password"}
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        required
        minLength={isSignUp ? 8 : 1}
      />
      {isSignUp && (
        <Input
          type="tel"
          placeholder="Phone number (optional)"
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
        />
      )}
      {isSignUp && typeof age18Plus !== "boolean" && (
        <div className="space-y-1.5 rounded-xl border border-stone-200 bg-stone-50 p-2.5 text-[11.5px] text-stone-700">
          <label className="flex cursor-pointer items-start gap-2">
            <input
              type="checkbox"
              checked={localAge18}
              onChange={(e) => setLocalAge18(e.target.checked)}
              className="mt-0.5 h-3.5 w-3.5 rounded border-stone-300 text-emerald-600"
            />
            <span>I confirm I am 18 years or older.</span>
          </label>
          <label className="flex cursor-pointer items-start gap-2">
            <input
              type="checkbox"
              checked={localConsent}
              onChange={(e) => setLocalConsent(e.target.checked)}
              className="mt-0.5 h-3.5 w-3.5 rounded border-stone-300 text-emerald-600"
            />
            <span>
              I consent to collection of my account, EV, location &amp; phone data per the{" "}
              <Link to="/privacy" className="font-semibold text-emerald-700 underline">Privacy Policy</Link> (withdraw anytime).
            </span>
          </label>
        </div>
      )}
      <TurnstileWidget action={isSignUp ? "signup" : "login"} onToken={setTurnstileToken} />
      <Button type="submit" disabled={authBusy} className="w-full bg-emerald-600 hover:bg-emerald-700">
        {authBusy ? "Please wait..." : isSignUp ? "Create Account" : "Sign In with Email"}
      </Button>
    </form>
  );
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(null);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [modalReason, setModalReason] = useState("Sign in with your Google account to book chargers, host stations, and manage your EV profile.");
  const [authBusy, setAuthBusy] = useState(false);
  const pendingCallbackRef = useRef(null);

  const applySession = useCallback((nextUser, nextToken) => {
    setUser(nextUser);
    setToken(nextToken || null);
    setUserAuthToken(nextToken || null);
    setSessionHint(Boolean(nextUser));
  }, []);

  const refreshUser = useCallback(async () => {
    if (!hasSessionHint()) {
      setLoading(false);
      return null;
    }
    try {
      const me = await fetchAuthMe();
      setUser(me);
      return me;
    } catch {
      applySession(null, null);
      return null;
    } finally {
      setLoading(false);
    }
  }, [applySession]);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  useEffect(() => {
    const onAutoLogout = () => {
      applySession(null, null);
      setHostAuth(null);
      toast.error("Your session expired. Please sign in again.");
    };
    window.addEventListener("voltroute:user-logout", onAutoLogout);
    return () => window.removeEventListener("voltroute:user-logout", onAutoLogout);
  }, [applySession]);

  const finishSession = useCallback(
    (res) => {
      applySession(res.user, res.access_token);
      setModalOpen(false);
      toast.success(`Welcome, ${res.user.name}!`);
      const cb = pendingCallbackRef.current;
      pendingCallbackRef.current = null;
      if (typeof cb === "function") {
        setTimeout(() => cb(res.user), 50);
      }
      return res.user;
    },
    [applySession]
  );

  const login = useCallback(
    async (googlePayload) => {
      setAuthBusy(true);
      try {
        const res = await signInWithGoogle(googlePayload);
        return finishSession(res);
      } catch (err) {
        const msg = err?.response?.data?.detail || "Google authentication failed";
        toast.error(msg);
        throw err;
      } finally {
        setAuthBusy(false);
      }
    },
    [finishSession]
  );

  const emailLogin = useCallback(
    async (payload) => {
      setAuthBusy(true);
      try {
        const res = await loginWithEmail(payload);
        return finishSession(res);
      } catch (err) {
        const msg = err?.response?.data?.detail || "Email sign-in failed";
        toast.error(msg);
        throw err;
      } finally {
        setAuthBusy(false);
      }
    },
    [finishSession]
  );

  const emailRegister = useCallback(
    async (payload) => {
      setAuthBusy(true);
      try {
        const res = await registerWithEmail(payload);
        return finishSession(res);
      } catch (err) {
        const msg = err?.response?.data?.detail || "Account creation failed";
        toast.error(msg);
        throw err;
      } finally {
        setAuthBusy(false);
      }
    },
    [finishSession]
  );

  const logout = useCallback(async () => {
    try {
      await logoutUser();
    } catch {
      // Clear local session regardless
    }
    applySession(null, null);
    setHostAuth(null);
    pendingCallbackRef.current = null;
    toast.success("Signed out");
  }, [applySession]);

  const openLoginModal = useCallback((reason, onSuccess) => {
    if (reason) setModalReason(reason);
    pendingCallbackRef.current = onSuccess || null;
    setModalOpen(true);
  }, []);

  const closeLoginModal = useCallback(() => {
    setModalOpen(false);
    pendingCallbackRef.current = null;
  }, []);

  const value = useMemo(
    () => ({
      user,
      token,
      loading,
      authBusy,
      login,
      emailLogin,
      emailRegister,
      logout,
      refreshUser,
      setUser,
      openLoginModal,
      closeLoginModal,
    }),
    [user, token, loading, authBusy, login, emailLogin, emailRegister, logout, refreshUser, openLoginModal, closeLoginModal]
  );

  const inner = (
    <AuthContext.Provider value={value}>
      {children}
      <Dialog open={modalOpen} onOpenChange={(o) => !o && closeLoginModal()}>
        <DialogContent data-testid="google-login-modal" className="sm:max-w-md">
          <DialogHeader>
            <div className="mb-2 flex items-center gap-2.5">
              <span className="grid h-9 w-9 place-items-center rounded-xl bg-emerald-600 text-white">
                <Zap size={18} />
              </span>
              <DialogTitle className="font-['Outfit'] text-xl font-bold text-stone-900">
                Sign in to VoltRoute
              </DialogTitle>
            </div>
            <DialogDescription className="text-sm text-stone-600">
              {modalReason}
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-4 py-3">
            <GoogleSignInWidget
              onAuthenticated={(idToken) => login(idToken).catch(() => {})}
              onError={(msg) => toast.error(msg)}
            />
            <div className="relative flex items-center py-1">
              <div className="grow border-t border-stone-200" />
              <span className="mx-3 shrink text-[11px] font-medium uppercase text-stone-400">or</span>
              <div className="grow border-t border-stone-200" />
            </div>
            <EmailAuthForm />
            {authBusy && (
              <p className="text-center text-xs font-medium text-emerald-700">Verifying your account…</p>
            )}
            <div className="flex items-start gap-2 rounded-xl bg-stone-50 p-3 text-[11px] text-stone-500">
              <ShieldCheck size={14} className="mt-0.5 shrink-0 text-emerald-600" />
              <span>
                We only request basic profile scopes (<code>openid</code>, <code>email</code>, <code>profile</code>). By continuing you agree to our{" "}
                <Link to="/privacy" onClick={closeLoginModal} className="font-semibold text-emerald-700 underline">
                  Privacy Policy
                </Link>{" "}
                and{" "}
                <Link to="/terms" onClick={closeLoginModal} className="font-semibold text-emerald-700 underline">
                  Terms of Service
                </Link>{" "}
                ·{" "}
                <Link to="/grievance" onClick={closeLoginModal} className="font-semibold text-emerald-700 underline">
                  Grievance Officer
                </Link>
                .
              </span>
            </div>
          </div>

          <div className="flex justify-end">
            <Button type="button" variant="ghost" size="sm" onClick={closeLoginModal}>
              Continue browsing as guest
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </AuthContext.Provider>
  );

  if (GOOGLE_WEB_CLIENT_ID) {
    return <GoogleOAuthProvider clientId={GOOGLE_WEB_CLIENT_ID}>{inner}</GoogleOAuthProvider>;
  }
  return inner;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
