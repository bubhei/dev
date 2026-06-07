/**
 * Super-admin client onboarding wizard.
 * 4 steps: Basic Info → Branding → Plan → Invite Admin
 */

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  Building2,
  Check,
  CreditCard,
  Loader2,
  Palette,
  UserPlus,
} from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router-dom";
import { z } from "zod";

import { errorMessage } from "@/lib/api";
import { api } from "@/lib/api";
import { listPlans, listSchoolLevels } from "@/lib/endpoints";
import type { Plan, School } from "@/types";

// ---------------------------------------------------------------- schemas
const step1Schema = z.object({
  name: z.string().min(2, "At least 2 characters"),
  subdomain: z
    .string()
    .min(2)
    .regex(/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/, "Lowercase letters, digits, hyphens only"),
  timezone: z.string().min(1),
});

const step2Schema = z.object({
  primary_color: z.string().regex(/^#[0-9a-fA-F]{6}$/, "Enter a valid hex color").optional(),
  secondary_color: z.string().regex(/^#[0-9a-fA-F]{6}$/).optional(),
  tagline: z.string().max(255).optional(),
  support_email: z.string().email().optional().or(z.literal("")),
  support_phone: z.string().max(20).optional(),
  website: z.string().url().optional().or(z.literal("")),
  logo_url: z.string().url().optional().or(z.literal("")),
});

const step4Schema = z.object({
  email: z.string().email("Enter a valid email"),
  full_name: z.string().min(2, "At least 2 characters"),
});

type Step1 = z.infer<typeof step1Schema>;
type Step2 = z.infer<typeof step2Schema>;
type Step4 = z.infer<typeof step4Schema>;

// ---------------------------------------------------------------- step indicator
const STEPS = [
  { label: "Basic info", icon: Building2 },
  { label: "Branding", icon: Palette },
  { label: "Plan", icon: CreditCard },
  { label: "Invite admin", icon: UserPlus },
];

function StepIndicator({ current }: { current: number }) {
  return (
    <div className="mb-8 flex items-center gap-2">
      {STEPS.map((s, i) => {
        const Icon = s.icon;
        const done = i < current;
        const active = i === current;
        return (
          <div key={s.label} className="flex items-center gap-2">
            <div
              className={`flex h-8 w-8 items-center justify-center rounded-full text-xs font-bold transition-colors ${
                done
                  ? "bg-emerald-500 text-white"
                  : active
                    ? "bg-brand-600 text-white"
                    : "bg-slate-100 text-slate-400"
              }`}
            >
              {done ? <Check className="h-4 w-4" /> : <Icon className="h-4 w-4" />}
            </div>
            <span
              className={`hidden text-xs font-medium sm:inline ${active ? "text-slate-800" : "text-slate-400"}`}
            >
              {s.label}
            </span>
            {i < STEPS.length - 1 && <ArrowRight className="h-4 w-4 text-slate-300" />}
          </div>
        );
      })}
    </div>
  );
}

// ---------------------------------------------------------------- main wizard
export default function OnboardingWizard() {
  const navigate = useNavigate();
  const [step, setStep] = useState(0);
  const [school, setSchool] = useState<School | null>(null);
  const [selectedPlanId, setSelectedPlanId] = useState<string>("");
  const [selectedLevelId, setSelectedLevelId] = useState<string>("");
  const [submitError, setSubmitError] = useState<string | null>(null);

  // Fetch available school levels for the dropdown
  const levels = useQuery({ queryKey: ["school-levels"], queryFn: listSchoolLevels });

  // ---- Step 1
  const form1 = useForm<Step1>({
    resolver: zodResolver(step1Schema),
    defaultValues: { timezone: "Africa/Nairobi" },
  });
  const createSchool = useMutation({
    mutationFn: (data: Step1) =>
      api
        .post<School>("/onboarding/schools", {
          ...data,
          level_id: selectedLevelId || null,
        })
        .then((r) => r.data),
    onSuccess: (s) => { setSchool(s); setStep(1); },
    onError: (e) => setSubmitError(errorMessage(e)),
  });

  // ---- Step 2
  const form2 = useForm<Step2>({ resolver: zodResolver(step2Schema) });
  const updateProfile = useMutation({
    mutationFn: (data: Step2) =>
      api.put<School>(`/onboarding/schools/${school!.id}/profile`, data).then((r) => r.data),
    onSuccess: (s) => { setSchool(s); setStep(2); },
    onError: (e) => setSubmitError(errorMessage(e)),
  });

  // ---- Step 3 — plan selection
  const plans = useQuery({ queryKey: ["plans"], queryFn: listPlans });

  const subscribePlan = useMutation({
    mutationFn: () =>
      api
        .post(`/subscriptions`, { plan_id: selectedPlanId, school_id: school!.id })
        .then((r) => r.data),
    onSuccess: () => setStep(3),
    onError: (e) => setSubmitError(errorMessage(e)),
  });

  // ---- Step 4
  const form4 = useForm<Step4>({ resolver: zodResolver(step4Schema) });
  const inviteAdmin = useMutation({
    mutationFn: (data: Step4) =>
      api
        .post(`/onboarding/schools/${school!.id}/invite`, data)
        .then((r) => r.data),
    onSuccess: () => navigate("/schools"),
    onError: (e) => setSubmitError(errorMessage(e)),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Onboard new client</h1>
        <p className="mt-1 text-sm text-slate-500">
          Complete all 4 steps to fully provision the school.
        </p>
      </div>

      <div className="card p-6 sm:p-8">
        <StepIndicator current={step} />
        {submitError && (
          <div className="mb-4 rounded-lg bg-red-50 px-3 py-2.5 text-sm text-red-700 ring-1 ring-inset ring-red-100">
            {submitError}
          </div>
        )}

        {/* ---- Step 1: Basic Info ---- */}
        {step === 0 && (
          <form
            onSubmit={form1.handleSubmit((d) => { setSubmitError(null); createSchool.mutate(d); })}
            className="space-y-4"
          >
            <h2 className="text-lg font-semibold text-slate-800">School details</h2>
            <div>
              <label className="label">School name</label>
              <input className="input" placeholder="Greenfield Academy" {...form1.register("name")} />
              {form1.formState.errors.name && (
                <p className="mt-1 text-xs text-red-600">{form1.formState.errors.name.message}</p>
              )}
            </div>
            <div>
              <label className="label">Subdomain</label>
              <div className="flex items-center gap-0">
                <input
                  className="input rounded-r-none"
                  placeholder="greenfield"
                  {...form1.register("subdomain")}
                />
                <span className="flex h-10 items-center rounded-r-xl border border-l-0 border-slate-200 bg-slate-50 px-3 text-sm text-slate-500">
                  .platform.com
                </span>
              </div>
              {form1.formState.errors.subdomain && (
                <p className="mt-1 text-xs text-red-600">
                  {form1.formState.errors.subdomain.message}
                </p>
              )}
            </div>
            <div>
              <label className="label">Timezone</label>
              <select className="input" {...form1.register("timezone")}>
                <option value="Africa/Nairobi">Africa/Nairobi (EAT)</option>
                <option value="UTC">UTC</option>
                <option value="Africa/Lagos">Africa/Lagos (WAT)</option>
                <option value="Africa/Johannesburg">Africa/Johannesburg (SAST)</option>
              </select>
            </div>
            <div>
              <label className="label">
                School level <span className="text-slate-400 font-normal">(optional)</span>
              </label>
              {levels.isLoading ? (
                <div className="h-10 skeleton rounded-xl" />
              ) : (
                <select
                  className="input"
                  value={selectedLevelId}
                  onChange={(e) => setSelectedLevelId(e.target.value)}
                >
                  <option value="">— Select a level —</option>
                  {levels.data
                    ?.filter((l) => l.is_active)
                    .map((l) => (
                      <option key={l.id} value={l.id}>
                        {l.name}
                        {l.description ? ` — ${l.description}` : ""}
                      </option>
                    ))}
                </select>
              )}
            </div>
            <button
              type="submit"
              disabled={createSchool.isPending}
              className="btn-primary mt-2 flex items-center gap-2"
            >
              {createSchool.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              Create school & provision KC client
            </button>
          </form>
        )}

        {/* ---- Step 2: Branding ---- */}
        {step === 1 && school && (
          <form
            onSubmit={form2.handleSubmit((d) => { setSubmitError(null); updateProfile.mutate(d); })}
            className="space-y-4"
          >
            <h2 className="text-lg font-semibold text-slate-800">
              Branding — {school.name}
            </h2>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="label">Logo URL</label>
                <input
                  className="input"
                  placeholder="https://…/logo.png"
                  {...form2.register("logo_url")}
                />
              </div>
              <div>
                <label className="label">Tagline</label>
                <input
                  className="input"
                  placeholder="Empowering learners…"
                  {...form2.register("tagline")}
                />
              </div>
              <div>
                <label className="label">Primary color</label>
                <div className="flex items-center gap-2">
                  <input
                    type="color"
                    className="h-10 w-12 cursor-pointer rounded border border-slate-200"
                    {...form2.register("primary_color")}
                  />
                  <input
                    className="input flex-1"
                    placeholder="#4f46e5"
                    {...form2.register("primary_color")}
                  />
                </div>
              </div>
              <div>
                <label className="label">Secondary color</label>
                <div className="flex items-center gap-2">
                  <input
                    type="color"
                    className="h-10 w-12 cursor-pointer rounded border border-slate-200"
                    {...form2.register("secondary_color")}
                  />
                  <input
                    className="input flex-1"
                    placeholder="#818cf8"
                    {...form2.register("secondary_color")}
                  />
                </div>
              </div>
              <div>
                <label className="label">Support email</label>
                <input
                  className="input"
                  placeholder="support@school.ac.ke"
                  {...form2.register("support_email")}
                />
              </div>
              <div>
                <label className="label">Website</label>
                <input
                  className="input"
                  placeholder="https://school.ac.ke"
                  {...form2.register("website")}
                />
              </div>
            </div>
            <div className="flex gap-3">
              <button type="button" className="btn-ghost" onClick={() => setStep(0)}>
                Back
              </button>
              <button
                type="submit"
                disabled={updateProfile.isPending}
                className="btn-primary flex items-center gap-2"
              >
                {updateProfile.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                Save branding
              </button>
            </div>
          </form>
        )}

        {/* ---- Step 3: Plan ---- */}
        {step === 2 && school && (
          <div className="space-y-4">
            <h2 className="text-lg font-semibold text-slate-800">Select a plan</h2>
            {plans.isLoading ? (
              <div className="flex items-center gap-2 text-sm text-slate-500">
                <Loader2 className="h-4 w-4 animate-spin" /> Loading plans…
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                {(plans.data ?? []).map((p: Plan) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => setSelectedPlanId(p.id)}
                    className={`rounded-xl border p-4 text-left transition-all ${
                      selectedPlanId === p.id
                        ? "border-brand-500 bg-brand-50 ring-1 ring-brand-400"
                        : "border-slate-200 hover:border-slate-300"
                    }`}
                  >
                    <div className="font-semibold text-slate-800">{p.name}</div>
                    <div className="mt-1 text-xl font-bold text-slate-900">
                      KES {p.price_kes.toLocaleString()}
                      <span className="ml-1 text-xs font-normal text-slate-500">
                        /{p.billing_period}
                      </span>
                    </div>
                    <ul className="mt-2 space-y-1 text-xs text-slate-500">
                      {p.student_limit > 0 && <li>Up to {p.student_limit} students</li>}
                      {p.device_limit > 0 && <li>Up to {p.device_limit} devices</li>}
                      {p.sms_quota > 0 && <li>{p.sms_quota} SMS / year</li>}
                    </ul>
                  </button>
                ))}
              </div>
            )}
            <div className="flex gap-3">
              <button type="button" className="btn-ghost" onClick={() => setStep(1)}>
                Back
              </button>
              <button
                disabled={!selectedPlanId || subscribePlan.isPending}
                onClick={() => { setSubmitError(null); subscribePlan.mutate(); }}
                className="btn-primary flex items-center gap-2"
              >
                {subscribePlan.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                Assign plan
              </button>
              <button type="button" className="btn-ghost" onClick={() => setStep(3)}>
                Skip for now
              </button>
            </div>
          </div>
        )}

        {/* ---- Step 4: Invite Admin ---- */}
        {step === 3 && school && (
          <form
            onSubmit={form4.handleSubmit((d) => { setSubmitError(null); inviteAdmin.mutate(d); })}
            className="space-y-4"
          >
            <h2 className="text-lg font-semibold text-slate-800">
              Invite first School Admin
            </h2>
            <p className="text-sm text-slate-500">
              A Keycloak user will be created and an invitation email sent.
            </p>
            <div>
              <label className="label">Admin email</label>
              <input
                className="input"
                type="email"
                placeholder="admin@school.ac.ke"
                {...form4.register("email")}
              />
              {form4.formState.errors.email && (
                <p className="mt-1 text-xs text-red-600">{form4.formState.errors.email.message}</p>
              )}
            </div>
            <div>
              <label className="label">Full name</label>
              <input
                className="input"
                placeholder="Jane Doe"
                {...form4.register("full_name")}
              />
              {form4.formState.errors.full_name && (
                <p className="mt-1 text-xs text-red-600">
                  {form4.formState.errors.full_name.message}
                </p>
              )}
            </div>
            <div className="flex gap-3">
              <button type="button" className="btn-ghost" onClick={() => setStep(2)}>
                Back
              </button>
              <button
                type="submit"
                disabled={inviteAdmin.isPending}
                className="btn-primary flex items-center gap-2"
              >
                {inviteAdmin.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                Send invite & finish
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
