import { zodResolver } from "@hookform/resolvers/zod";
import {
  AlertCircle,
  CalendarCheck,
  Fingerprint,
  Loader2,
  Lock,
  Mail,
  ShieldCheck,
} from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { z } from "zod";

import { errorMessage } from "@/lib/api";
import { login } from "@/lib/endpoints";
import { useAuth } from "@/stores/auth";

const schema = z.object({
  email: z.string().email("Enter a valid email"),
  password: z.string().min(1, "Password is required"),
  subdomain: z.string().optional(),
  totp_code: z.string().optional(),
});
type FormValues = z.infer<typeof schema>;

const HIGHLIGHTS = [
  { icon: CalendarCheck, text: "Real-time attendance from biometric devices" },
  { icon: ShieldCheck, text: "Tenant-isolated, RLS-secured data" },
  { icon: Fingerprint, text: "Encrypted biometric templates" },
];

export default function Login() {
  const accessToken = useAuth((s) => s.accessToken);
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const [show2fa, setShow2fa] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema) });

  if (accessToken) return <Navigate to="/" replace />;

  async function onSubmit(values: FormValues) {
    setError(null);
    try {
      await login({ ...values, subdomain: values.subdomain ?? "" });
      navigate("/", { replace: true });
    } catch (err) {
      const detail = (err as { response?: { data?: { detail?: { code?: string } } } })?.response
        ?.data?.detail;
      if (detail && typeof detail === "object" && detail.code === "totp_required") {
        setShow2fa(true);
        setError("Enter your 2FA code to continue.");
        return;
      }
      setError(errorMessage(err, "Login failed"));
    }
  }

  return (
    <div className="grid min-h-full lg:grid-cols-2">
      {/* Brand panel */}
      <div className="relative hidden overflow-hidden bg-brand-700 lg:flex lg:flex-col lg:justify-between lg:p-12">
        <div
          className="pointer-events-none absolute inset-0 opacity-90"
          style={{
            background:
              "radial-gradient(circle at 20% 20%, #6366f1 0%, transparent 45%), radial-gradient(circle at 80% 0%, #8b5cf6 0%, transparent 40%), radial-gradient(circle at 60% 90%, #4338ca 0%, transparent 50%)",
          }}
        />
        <div
          className="pointer-events-none absolute inset-0 opacity-[0.06]"
          style={{
            backgroundImage:
              "linear-gradient(#fff 1px, transparent 1px), linear-gradient(90deg, #fff 1px, transparent 1px)",
            backgroundSize: "44px 44px",
          }}
        />

        <div className="relative flex items-center gap-3 text-white">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-white/15 backdrop-blur">
            <Fingerprint className="h-6 w-6" strokeWidth={2.25} />
          </div>
          <span className="text-xl font-bold tracking-tight">BioAttend</span>
        </div>

        <div className="relative text-white">
          <h2 className="max-w-md text-3xl font-bold leading-tight tracking-tight">
            Attendance, automated — from the gate to the guardian.
          </h2>
          <ul className="mt-8 space-y-4">
            {HIGHLIGHTS.map(({ icon: Icon, text }) => (
              <li key={text} className="flex items-center gap-3 text-sm text-white/90">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-white/15 backdrop-blur">
                  <Icon className="h-4 w-4" />
                </span>
                {text}
              </li>
            ))}
          </ul>
        </div>

        <div className="relative text-xs text-white/60">
          © {new Date().getFullYear()} BioAttend · Secure school attendance
        </div>
      </div>

      {/* Form panel */}
      <div className="flex items-center justify-center bg-slate-50 px-4 py-12">
        <div className="w-full max-w-sm animate-fade-in-up">
          <div className="mb-8 flex items-center gap-3 lg:hidden">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 to-brand-700 text-white shadow-glow">
              <Fingerprint className="h-6 w-6" strokeWidth={2.25} />
            </div>
            <span className="text-xl font-bold tracking-tight text-slate-900">BioAttend</span>
          </div>

          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Welcome back</h1>
          <p className="mt-1 text-sm text-slate-500">Sign in to your BioAttend account</p>

          <form onSubmit={handleSubmit(onSubmit)} className="mt-8 space-y-4">
            <div>
              <label className="label">Email</label>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  className="input pl-10"
                  type="email"
                  autoComplete="username"
                  placeholder="you@school.ac.ke"
                  {...register("email")}
                />
              </div>
              {errors.email && <p className="mt-1 text-xs text-red-600">{errors.email.message}</p>}
            </div>

            <div>
              <label className="label">Password</label>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  className="input pl-10"
                  type="password"
                  autoComplete="current-password"
                  placeholder="••••••••"
                  {...register("password")}
                />
              </div>
              {errors.password && (
                <p className="mt-1 text-xs text-red-600">{errors.password.message}</p>
              )}
              <div className="mt-1.5 text-right">
                <Link
                  to="/forgot-password"
                  className="text-xs font-medium text-brand-600 hover:underline"
                >
                  Forgot password?
                </Link>
              </div>
            </div>

            <div>
              <label className="label">
                School subdomain{" "}
                <span className="font-normal text-slate-400">(blank for platform admin)</span>
              </label>
              <input className="input" placeholder="e.g. greenfield" {...register("subdomain")} />
            </div>

            {show2fa && (
              <div className="animate-fade-in">
                <label className="label">2FA code</label>
                <input
                  className="input tracking-[0.3em]"
                  inputMode="numeric"
                  placeholder="000000"
                  {...register("totp_code")}
                />
              </div>
            )}

            {error && (
              <div className="flex items-start gap-2 rounded-lg bg-red-50 px-3 py-2.5 text-sm text-red-700 ring-1 ring-inset ring-red-100">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <button type="submit" disabled={isSubmitting} className="btn-primary w-full py-2.5">
              {isSubmitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Signing in…
                </>
              ) : (
                "Sign in"
              )}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
