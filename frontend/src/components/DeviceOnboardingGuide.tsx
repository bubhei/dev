import {
  Activity,
  AlertTriangle,
  Check,
  ChevronDown,
  Copy,
  KeyRound,
  MapPin,
  PlusCircle,
  Router,
  ScanLine,
} from "lucide-react";
import { useState } from "react";

const STORAGE_KEY = "bioattend-device-guide-open";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

interface Step {
  icon: typeof MapPin;
  title: string;
  body: React.ReactNode;
}

const STEPS: Step[] = [
  {
    icon: MapPin,
    title: "Create a location (optional)",
    body: "Group readers by where they're mounted — e.g. “Main Gate” or “Hostel Entrance”. You can also assign this later.",
  },
  {
    icon: PlusCircle,
    title: "Register the reader below",
    body: (
      <>
        Enter the <span className="font-medium text-slate-700">serial number</span> printed on the
        device and a friendly name, then click <span className="font-medium">Register device</span>.
      </>
    ),
  },
  {
    icon: KeyRound,
    title: "Copy the one-time API key",
    body: (
      <>
        Right after registering, an API key appears{" "}
        <span className="font-medium text-amber-700">once</span>. Copy and store it safely — it's how
        the reader authenticates.
      </>
    ),
  },
  {
    icon: Router,
    title: "Provision the key on the reader",
    body: (
      <>
        Configure the device (or its bridge/agent) with the API key and point it at the gateway URL
        below. It must send the key on every request via the{" "}
        <code className="rounded bg-slate-100 px-1 py-0.5 text-xs font-medium text-slate-700">
          X-Device-Key
        </code>{" "}
        header.
      </>
    ),
  },
  {
    icon: Activity,
    title: "Verify it's online",
    body: "The reader sends a heartbeat on connect and pushes scans in batches. Once it checks in, it shows as Online in the list below.",
  },
];

function CopyChip({ label, value }: { label: string; value: string }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard unavailable — ignore */
    }
  }
  return (
    <div className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2">
      <div className="min-w-0">
        <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
          {label}
        </div>
        <code className="block truncate font-mono text-xs text-slate-700">{value}</code>
      </div>
      <button
        type="button"
        onClick={copy}
        className="shrink-0 rounded-md p-1.5 text-slate-400 transition-colors hover:bg-white hover:text-brand-600"
        title="Copy"
        aria-label={`Copy ${label}`}
      >
        {copied ? <Check className="h-4 w-4 text-emerald-500" /> : <Copy className="h-4 w-4" />}
      </button>
    </div>
  );
}

export default function DeviceOnboardingGuide() {
  const [open, setOpen] = useState(() => {
    if (typeof window === "undefined") return true;
    return window.localStorage.getItem(STORAGE_KEY) !== "closed";
  });

  function toggle() {
    setOpen((v) => {
      const next = !v;
      window.localStorage.setItem(STORAGE_KEY, next ? "open" : "closed");
      return next;
    });
  }

  return (
    <div className="card overflow-hidden">
      <button
        type="button"
        onClick={toggle}
        className="flex w-full items-center gap-3 px-5 py-4 text-left transition-colors hover:bg-slate-50"
        aria-expanded={open}
      >
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-600 ring-1 ring-inset ring-brand-100">
          <ScanLine className="h-5 w-5" />
        </span>
        <span className="flex-1">
          <span className="block text-sm font-semibold text-slate-900">
            How to onboard a fingerprint reader
          </span>
          <span className="block text-xs text-slate-500">
            A 5-step guide to connecting a new device
          </span>
        </span>
        <ChevronDown
          className={`h-5 w-5 shrink-0 text-slate-400 transition-transform ${open ? "rotate-180" : ""}`}
        />
      </button>

      {open && (
        <div className="animate-fade-in border-t border-slate-100 px-5 py-5">
          {/* Steps */}
          <ol className="relative space-y-5 before:absolute before:left-[15px] before:top-2 before:h-[calc(100%-1.5rem)] before:w-px before:bg-slate-200">
            {STEPS.map((step, i) => {
              const Icon = step.icon;
              return (
                <li key={step.title} className="relative flex gap-4">
                  <span className="relative z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white ring-1 ring-slate-200">
                    <Icon className="h-4 w-4 text-brand-600" />
                  </span>
                  <div className="pt-0.5">
                    <div className="flex items-center gap-2">
                      <span className="flex h-5 w-5 items-center justify-center rounded-full bg-brand-600 text-[11px] font-bold text-white">
                        {i + 1}
                      </span>
                      <h4 className="text-sm font-semibold text-slate-900">{step.title}</h4>
                    </div>
                    <p className="mt-1 text-sm leading-relaxed text-slate-600">{step.body}</p>
                  </div>
                </li>
              );
            })}
          </ol>

          {/* Endpoints */}
          <div className="mt-6 rounded-xl border border-slate-200 bg-white p-4">
            <h4 className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-500">
              Device gateway — point the reader here
            </h4>
            <div className="grid gap-2 sm:grid-cols-2">
              <CopyChip label="Heartbeat (POST)" value={`${API_BASE}/gateway/heartbeat`} />
              <CopyChip label="Push scans (POST)" value={`${API_BASE}/gateway/events`} />
            </div>
            <div className="mt-2">
              <CopyChip label="Auth header" value="X-Device-Key: <your-api-key>" />
            </div>
          </div>

          {/* Gotchas */}
          <div className="mt-4 flex gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-500" />
            <ul className="space-y-1.5 text-sm text-amber-800">
              <li>
                <span className="font-semibold">Serial numbers are unique</span> — a physical reader
                can only belong to one school.
              </li>
              <li>
                <span className="font-semibold">The API key is shown once.</span> If it's lost,
                rotate the key and re-provision the reader.
              </li>
              <li>
                Each scan carries an{" "}
                <code className="rounded bg-amber-100 px-1 py-0.5 text-xs font-medium">
                  external_user_id
                </code>{" "}
                (the user enrolled on the reader) — make sure it maps to a student so attendance
                resolves.
              </li>
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
