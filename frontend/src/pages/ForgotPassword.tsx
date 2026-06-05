import { useMutation } from "@tanstack/react-query";
import { ArrowLeft, CheckCircle2, Loader2, Mail } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { errorMessage } from "@/lib/api";
import { forgotPassword } from "@/lib/endpoints";

export default function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [subdomain, setSubdomain] = useState("");
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () => forgotPassword({ email, subdomain }),
    onError: (e) => setError(errorMessage(e, "Could not send reset link")),
  });

  return (
    <div className="flex min-h-full items-center justify-center bg-slate-50 px-4 py-12">
      <div className="w-full max-w-sm animate-fade-in-up">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Forgot password</h1>
        <p className="mt-1 text-sm text-slate-500">
          Enter your account email and we'll send a reset link.
        </p>

        {mutation.isSuccess ? (
          <div className="card mt-8 p-6 text-center">
            <CheckCircle2 className="mx-auto h-10 w-10 text-emerald-500" />
            <p className="mt-3 text-sm text-slate-700">
              If an account exists for <span className="font-medium">{email}</span>, a reset link is
              on its way. Check your inbox.
            </p>
            <Link to="/login" className="btn-ghost mt-5 w-full">
              Back to sign in
            </Link>
          </div>
        ) : (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setError(null);
              mutation.mutate();
            }}
            className="card mt-8 space-y-4 p-6"
          >
            <div>
              <label className="label">Email</label>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  className="input pl-10"
                  type="email"
                  autoComplete="username"
                  placeholder="you@school.ac.ke"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
              </div>
            </div>
            <div>
              <label className="label">
                School subdomain{" "}
                <span className="font-normal text-slate-400">(blank for platform admin)</span>
              </label>
              <input
                className="input"
                placeholder="e.g. greenfield"
                value={subdomain}
                onChange={(e) => setSubdomain(e.target.value)}
              />
            </div>

            {error && (
              <div className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-inset ring-red-100">
                {error}
              </div>
            )}

            <button type="submit" disabled={mutation.isPending} className="btn-primary w-full py-2.5">
              {mutation.isPending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Sending…
                </>
              ) : (
                "Send reset link"
              )}
            </button>

            <Link
              to="/login"
              className="flex items-center justify-center gap-1.5 text-sm font-medium text-slate-500 transition-colors hover:text-brand-600"
            >
              <ArrowLeft className="h-4 w-4" />
              Back to sign in
            </Link>
          </form>
        )}
      </div>
    </div>
  );
}
