import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Ban, Check, Copy, KeyRound, Loader2, MapPin, Pencil, Plus, RefreshCw, X } from "lucide-react";
import { useState } from "react";

import ConfirmDialog from "@/components/ConfirmDialog";
import DeviceOnboardingGuide from "@/components/DeviceOnboardingGuide";
import { errorMessage } from "@/lib/api";
import {
  createLocation,
  listDevices,
  listLocations,
  registerDevice,
  revokeDevice,
  rotateDeviceKey,
  updateDevice,
} from "@/lib/endpoints";
import type { Device, LocationKind } from "@/types";

export default function Devices() {
  const qc = useQueryClient();
  const [serial, setSerial] = useState("");
  const [name, setName] = useState("");
  const [newKey, setNewKey] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirmRevoke, setConfirmRevoke] = useState<{ id: string; serial: string } | null>(null);

  // Edit modal state
  const [editDevice, setEditDevice] = useState<Device | null>(null);
  const [editName, setEditName] = useState("");
  const [editLocationId, setEditLocationId] = useState("");
  const [showNewLoc, setShowNewLoc] = useState(false);
  const [newLocName, setNewLocName] = useState("");
  const [newLocKind, setNewLocKind] = useState<LocationKind>("gate");

  const devices = useQuery({ queryKey: ["devices"], queryFn: listDevices });
  const locations = useQuery({ queryKey: ["locations"], queryFn: listLocations });
  const locationName = (id: string | null) =>
    id ? (locations.data?.find((l) => l.id === id)?.name ?? "—") : "—";

  function openEdit(d: Device) {
    setEditDevice(d);
    setEditName(d.name);
    setEditLocationId(d.location_id ?? "");
    setShowNewLoc(false);
    setError(null);
  }

  const register = useMutation({
    mutationFn: registerDevice,
    onSuccess: (device) => {
      setNewKey(device.api_key);
      setSerial("");
      setName("");
      setError(null);
      qc.invalidateQueries({ queryKey: ["devices"] });
    },
    onError: (err) => setError(errorMessage(err, "Could not register device")),
  });

  const rotate = useMutation({
    mutationFn: (id: string) => rotateDeviceKey(id),
    onSuccess: (device) => {
      setNewKey(device.api_key);
      setError(null);
      qc.invalidateQueries({ queryKey: ["devices"] });
    },
    onError: (err) => setError(errorMessage(err, "Could not rotate key")),
  });

  const revoke = useMutation({
    mutationFn: (id: string) => revokeDevice(id),
    onSuccess: () => {
      setConfirmRevoke(null);
      qc.invalidateQueries({ queryKey: ["devices"] });
    },
    onError: (err) => {
      setError(errorMessage(err, "Could not revoke device"));
      setConfirmRevoke(null);
    },
  });

  const saveEdit = useMutation({
    mutationFn: () =>
      updateDevice(editDevice!.id, {
        name: editName,
        location_id: editLocationId || null,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["devices"] });
      setEditDevice(null);
      setError(null);
    },
    onError: (err) => setError(errorMessage(err, "Could not update device")),
  });

  const addLocation = useMutation({
    mutationFn: () => createLocation({ name: newLocName, kind: newLocKind }),
    onSuccess: (loc) => {
      qc.invalidateQueries({ queryKey: ["locations"] });
      setEditLocationId(loc.id);
      setShowNewLoc(false);
      setNewLocName("");
    },
    onError: (err) => setError(errorMessage(err, "Could not create location")),
  });

  async function copyKey() {
    if (!newKey) return;
    try {
      await navigator.clipboard.writeText(newKey);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard unavailable */
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="page-title">Devices</h1>
        <p className="page-subtitle">Register and monitor your biometric fingerprint readers.</p>
      </div>

      <DeviceOnboardingGuide />

      {newKey && (
        <div className="card animate-fade-in border-amber-200 bg-amber-50 p-4">
          <div className="flex items-center gap-2 text-amber-800">
            <KeyRound className="h-4 w-4" />
            <p className="text-sm font-semibold">
              Device API key — copy it now, it won't be shown again
            </p>
          </div>
          <div className="mt-3 flex items-center gap-2">
            <code className="block flex-1 break-all rounded-lg bg-white px-3 py-2 font-mono text-xs ring-1 ring-inset ring-amber-200">
              {newKey}
            </code>
            <button
              className="btn-ghost shrink-0"
              onClick={copyKey}
              title="Copy API key"
            >
              {copied ? <Check className="h-4 w-4 text-emerald-500" /> : <Copy className="h-4 w-4" />}
              {copied ? "Copied" : "Copy"}
            </button>
          </div>
          <button className="btn-ghost mt-3" onClick={() => setNewKey(null)}>
            Dismiss
          </button>
        </div>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          register.mutate({ serial_number: serial, name: name || undefined });
        }}
        className="card flex flex-wrap items-end gap-4 p-5"
      >
        <div className="grow sm:grow-0">
          <label className="label">Serial number</label>
          <input
            className="input sm:w-56"
            placeholder="e.g. ZK-AX100-0042"
            value={serial}
            onChange={(e) => setSerial(e.target.value)}
            required
          />
        </div>
        <div className="grow sm:grow-0">
          <label className="label">Name</label>
          <input
            className="input sm:w-56"
            placeholder="e.g. Main Gate Reader"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </div>
        <button className="btn-primary" disabled={register.isPending || !serial}>
          {register.isPending ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Registering…
            </>
          ) : (
            <>
              <Plus className="h-4 w-4" />
              Register device
            </>
          )}
        </button>
        {error && <p className="w-full text-sm text-red-600">{error}</p>}
      </form>

      <div className="card overflow-hidden">
        <table className="table">
          <thead>
            <tr>
              <th>Serial</th>
              <th>Name</th>
              <th>Location</th>
              <th>Status</th>
              <th>Online</th>
              <th className="w-56" />
            </tr>
          </thead>
          <tbody>
            {devices.isLoading && (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-400">
                  Loading…
                </td>
              </tr>
            )}
            {devices.data?.map((d) => (
              <tr key={d.id}>
                <td className="font-mono text-xs">{d.serial_number}</td>
                <td>{d.name || "—"}</td>
                <td className="text-slate-500">{locationName(d.location_id)}</td>
                <td>
                  <span
                    className={`badge ${
                      d.status === "active"
                        ? "bg-emerald-50 text-emerald-700 ring-emerald-100"
                        : "bg-red-50 text-red-700 ring-red-100"
                    }`}
                  >
                    {d.status}
                  </span>
                </td>
                <td>
                  <span
                    className={`badge ${
                      d.online
                        ? "bg-emerald-50 text-emerald-700 ring-emerald-100"
                        : "bg-slate-100 text-slate-500 ring-slate-200"
                    }`}
                  >
                    <span
                      className={`h-1.5 w-1.5 rounded-full ${
                        d.online ? "bg-emerald-500" : "bg-slate-400"
                      }`}
                    />
                    {d.online ? "online" : "offline"}
                  </span>
                </td>
                <td>
                  {d.status === "active" ? (
                    <div className="flex items-center justify-end gap-1.5">
                      <button
                        className="btn-ghost px-2.5 py-1.5 text-xs"
                        onClick={() => openEdit(d)}
                        title="Edit name / location"
                      >
                        <Pencil className="h-3.5 w-3.5" />
                        Edit
                      </button>
                      <button
                        className="btn-ghost px-2.5 py-1.5 text-xs"
                        onClick={() => rotate.mutate(d.id)}
                        disabled={rotate.isPending}
                        title="Issue a new API key (old one stops working)"
                      >
                        <RefreshCw className="h-3.5 w-3.5" />
                        Rotate
                      </button>
                      <button
                        className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-red-50 hover:text-red-600"
                        onClick={() => setConfirmRevoke({ id: d.id, serial: d.serial_number })}
                        title="Revoke this device"
                        aria-label="Revoke device"
                      >
                        <Ban className="h-4 w-4" />
                      </button>
                    </div>
                  ) : (
                    <span className="block text-right text-xs text-slate-400">revoked</span>
                  )}
                </td>
              </tr>
            ))}
            {devices.data && devices.data.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-slate-400">
                  No devices registered yet — follow the guide above to add your first reader.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Edit device modal */}
      {editDevice && (
        <div
          className="fixed inset-0 z-20 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-sm"
          onClick={() => !saveEdit.isPending && setEditDevice(null)}
        >
          <form
            className="card w-full max-w-md animate-fade-in-up p-6"
            onClick={(e) => e.stopPropagation()}
            onSubmit={(e) => {
              e.preventDefault();
              saveEdit.mutate();
            }}
          >
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-lg font-semibold text-slate-900">Edit device</h3>
              <button
                type="button"
                className="text-slate-400 hover:text-slate-600"
                onClick={() => setEditDevice(null)}
                aria-label="Close"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="mb-4 font-mono text-xs text-slate-500">{editDevice.serial_number}</p>

            <div className="space-y-4">
              <div>
                <label className="label">Name</label>
                <input
                  className="input"
                  placeholder="e.g. Main Gate Reader"
                  value={editName}
                  onChange={(e) => setEditName(e.target.value)}
                />
              </div>
              <div>
                <label className="label">Location</label>
                <div className="flex items-center gap-2">
                  <div className="relative flex-1">
                    <MapPin className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                    <select
                      className="input pl-10"
                      value={editLocationId}
                      onChange={(e) => setEditLocationId(e.target.value)}
                    >
                      <option value="">No location</option>
                      {locations.data?.map((l) => (
                        <option key={l.id} value={l.id}>
                          {l.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <button
                    type="button"
                    className="btn-ghost shrink-0"
                    onClick={() => setShowNewLoc((v) => !v)}
                  >
                    <Plus className="h-4 w-4" />
                    New
                  </button>
                </div>
              </div>

              {showNewLoc && (
                <div className="flex items-end gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <div className="flex-1">
                    <label className="label">New location name</label>
                    <input
                      className="input"
                      placeholder="e.g. Hostel Gate"
                      value={newLocName}
                      onChange={(e) => setNewLocName(e.target.value)}
                    />
                  </div>
                  <select
                    className="input w-28"
                    value={newLocKind}
                    onChange={(e) => setNewLocKind(e.target.value as LocationKind)}
                  >
                    <option value="gate">Gate</option>
                    <option value="building">Building</option>
                    <option value="other">Other</option>
                  </select>
                  <button
                    type="button"
                    className="btn-ghost shrink-0"
                    onClick={() => addLocation.mutate()}
                    disabled={addLocation.isPending || !newLocName.trim()}
                  >
                    Add
                  </button>
                </div>
              )}

              {error && (
                <div className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-inset ring-red-100">
                  {error}
                </div>
              )}
            </div>

            <div className="mt-6 flex justify-end gap-3">
              <button
                type="button"
                className="btn-ghost"
                onClick={() => setEditDevice(null)}
                disabled={saveEdit.isPending}
              >
                Cancel
              </button>
              <button className="btn-primary" disabled={saveEdit.isPending}>
                {saveEdit.isPending ? "Saving…" : "Save changes"}
              </button>
            </div>
          </form>
        </div>
      )}

      <ConfirmDialog
        open={!!confirmRevoke}
        danger
        title="Revoke device?"
        message={
          <>
            Device <span className="font-mono font-medium">{confirmRevoke?.serial}</span> will stop
            being able to send scans. You can re-register it later with a new key.
          </>
        }
        confirmLabel="Revoke"
        pending={revoke.isPending}
        onConfirm={() => confirmRevoke && revoke.mutate(confirmRevoke.id)}
        onCancel={() => setConfirmRevoke(null)}
      />
    </div>
  );
}
