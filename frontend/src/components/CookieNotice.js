import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ShieldCheck, X } from "lucide-react";

const NOTICE_KEY = "voltroute_essential_notice_ack";

export default function CookieNotice() {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    try {
      if (!sessionStorage.getItem(NOTICE_KEY)) {
        setVisible(true);
      }
    } catch {
      setVisible(true);
    }
  }, []);

  if (!visible) return null;

  const dismiss = () => {
    try {
      sessionStorage.setItem(NOTICE_KEY, "1");
    } catch {
      // ignore storage failure
    }
    setVisible(false);
  };

  return (
    <div
      role="status"
      className="fixed bottom-16 left-3 right-3 z-40 mx-auto max-w-xl rounded-2xl border border-stone-200 bg-white/95 p-3.5 text-xs text-stone-700 shadow-lg backdrop-blur md:bottom-4 md:left-4 md:right-auto"
    >
      <div className="flex items-start gap-2.5">
        <ShieldCheck size={16} className="mt-0.5 shrink-0 text-emerald-600" />
        <p className="flex-1 leading-relaxed">
          VoltRoute uses <strong>only essential authentication cookies &amp; session storage</strong> (no third-party analytics or ad tracking).{" "}
          <Link to="/privacy" className="font-semibold text-emerald-700 underline">
            Privacy Policy
          </Link>{" "}
          ·{" "}
          <Link to="/grievance" className="font-semibold text-emerald-700 underline">
            Grievance Officer
          </Link>
        </p>
        <button
          type="button"
          onClick={dismiss}
          aria-label="Acknowledge cookie notice"
          className="rounded-lg p-1 text-stone-400 hover:bg-stone-100 hover:text-stone-700"
        >
          <X size={14} />
        </button>
      </div>
    </div>
  );
}
