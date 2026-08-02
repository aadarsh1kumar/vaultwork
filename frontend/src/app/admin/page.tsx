"use client";

import { useEffect, useState } from "react";
import { api, ApiRequestError } from "@/lib/api";
import type { AdminUser, AdminProject, Dispute } from "@/lib/types";
import { Card, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Textarea, Label } from "@/components/ui/textarea";
import { StatusBadge } from "@/components/ui/badge";
import { PageSpinner } from "@/components/ui/spinner";
import { formatMoney, formatDate, cn } from "@/lib/utils";

type Tab = "users" | "projects" | "disputes";

export default function AdminDashboard() {
  const [tab, setTab] = useState<Tab>("disputes");

  return (
    <div>
      <h1 className="mb-6 font-display text-2xl text-text-primary">Admin</h1>
      <div className="mb-6 flex gap-1 border-b border-border">
        {(["disputes", "projects", "users"] as Tab[]).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={cn(
              "border-b-2 px-4 py-2 text-sm capitalize transition-colors",
              tab === t
                ? "border-verify text-text-primary"
                : "border-transparent text-text-muted hover:text-text-primary",
            )}
          >
            {t}
          </button>
        ))}
      </div>
      {tab === "disputes" && <DisputesTab />}
      {tab === "projects" && <ProjectsTab />}
      {tab === "users" && <UsersTab />}
    </div>
  );
}

function DisputesTab() {
  const [disputes, setDisputes] = useState<Dispute[] | null>(null);

  async function load() {
    const data = await api.get<Dispute[]>("/api/v1/admin/disputes");
    setDisputes(data);
  }

  useEffect(() => {
    load();
  }, []);

  if (disputes === null) return <PageSpinner />;
  if (disputes.length === 0) return <Card className="text-center">No disputes.</Card>;

  return (
    <div className="space-y-4">
      {disputes.map((d) => (
        <DisputeCard key={d.id} dispute={d} onChanged={load} />
      ))}
    </div>
  );
}

function DisputeCard({ dispute, onChanged }: { dispute: Dispute; onChanged: () => void }) {
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const resolvable = dispute.status === "open" || dispute.status === "under_review";

  async function resolve(resolution: "release_to_freelancer" | "refund_to_client" | "dismissed") {
    setError(null);
    if (notes.trim().length < 5) {
      setError("Add a short resolution note first (min 5 characters).");
      return;
    }
    setBusy(true);
    try {
      await api.post(`/api/v1/admin/disputes/${dispute.id}/resolve`, {
        resolution,
        admin_resolution_notes: notes,
      });
      onChanged();
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Could not resolve dispute");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <div className="flex items-start justify-between gap-3">
        <div>
          <CardTitle className="text-base">Dispute</CardTitle>
          <p className="mt-1 text-sm text-text-muted">{dispute.reason}</p>
        </div>
        <StatusBadge status={dispute.status} />
      </div>

      {dispute.ai_dispute_summary && (
        <div className="mt-3 rounded border border-border bg-surface-raised p-3 text-sm text-text-muted">
          <span className="mb-1 block text-xs font-medium text-milestone">AI summary</span>
          {dispute.ai_dispute_summary}
        </div>
      )}

      {dispute.admin_resolution_notes && (
        <div className="mt-3 rounded border border-verify/30 bg-verify/5 p-3 text-sm">
          <span className="font-medium text-text-primary">Resolution: </span>
          <span className="text-text-muted">{dispute.admin_resolution_notes}</span>
        </div>
      )}

      {resolvable && (
        <div className="mt-4 border-t border-border pt-4">
          <Label htmlFor={`notes-${dispute.id}`}>Resolution notes</Label>
          <Textarea
            id={`notes-${dispute.id}`}
            rows={2}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Explain the decision — shared with both parties."
          />
          <div className="mt-3 flex flex-wrap gap-2">
            <Button size="sm" loading={busy} onClick={() => resolve("release_to_freelancer")}>
              Release to freelancer
            </Button>
            <Button
              size="sm"
              variant="secondary"
              loading={busy}
              onClick={() => resolve("refund_to_client")}
            >
              Refund client
            </Button>
            <Button
              size="sm"
              variant="outline"
              loading={busy}
              onClick={() => resolve("dismissed")}
            >
              Dismiss
            </Button>
          </div>
          {error && <p className="mt-2 text-sm text-alert">{error}</p>}
        </div>
      )}
    </Card>
  );
}

function ProjectsTab() {
  const [projects, setProjects] = useState<AdminProject[] | null>(null);

  useEffect(() => {
    api.get<AdminProject[]>("/api/v1/admin/projects").then(setProjects);
  }, []);

  if (projects === null) return <PageSpinner />;

  return (
    <div className="overflow-hidden rounded-lg border border-border">
      <table className="w-full text-sm">
        <thead className="bg-surface-raised text-left text-xs uppercase text-text-muted">
          <tr>
            <th className="px-4 py-3">Title</th>
            <th className="px-4 py-3">Status</th>
            <th className="px-4 py-3">Budget</th>
            <th className="px-4 py-3">Created</th>
          </tr>
        </thead>
        <tbody>
          {projects.map((p) => (
            <tr key={p.id} className="border-t border-border">
              <td className="px-4 py-3 text-text-primary">{p.title}</td>
              <td className="px-4 py-3">
                <StatusBadge status={p.status} />
              </td>
              <td className="px-4 py-3 font-mono text-text-muted">
                {formatMoney(p.total_budget, p.currency)}
              </td>
              <td className="px-4 py-3 text-text-muted">{formatDate(p.created_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function UsersTab() {
  const [users, setUsers] = useState<AdminUser[] | null>(null);

  async function load() {
    const data = await api.get<AdminUser[]>("/api/v1/admin/users");
    setUsers(data);
  }

  useEffect(() => {
    load();
  }, []);

  async function toggleActive(user: AdminUser) {
    try {
      await api.patch(`/api/v1/admin/users/${user.id}/active-status`, {
        is_active: !user.is_active,
      });
      load();
    } catch {
      // surfaced implicitly by the row not updating; acceptable for MVP admin tooling
    }
  }

  if (users === null) return <PageSpinner />;

  return (
    <div className="overflow-hidden rounded-lg border border-border">
      <table className="w-full text-sm">
        <thead className="bg-surface-raised text-left text-xs uppercase text-text-muted">
          <tr>
            <th className="px-4 py-3">Name</th>
            <th className="px-4 py-3">Email</th>
            <th className="px-4 py-3">Role</th>
            <th className="px-4 py-3">Status</th>
            <th className="px-4 py-3"></th>
          </tr>
        </thead>
        <tbody>
          {users.map((u) => (
            <tr key={u.id} className="border-t border-border">
              <td className="px-4 py-3 text-text-primary">{u.full_name}</td>
              <td className="px-4 py-3 font-mono text-xs text-text-muted">{u.email}</td>
              <td className="px-4 py-3 capitalize text-text-muted">{u.role}</td>
              <td className="px-4 py-3">
                <StatusBadge status={u.is_active ? "active" : "cancelled"} />
              </td>
              <td className="px-4 py-3 text-right">
                {u.role !== "admin" && (
                  <Button size="sm" variant="ghost" onClick={() => toggleActive(u)}>
                    {u.is_active ? "Deactivate" : "Activate"}
                  </Button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
