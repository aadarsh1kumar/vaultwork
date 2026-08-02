"use client";

import { useEffect, useState, FormEvent } from "react";
import Link from "next/link";
import { api, ApiRequestError } from "@/lib/api";
import type { Project } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea, Label } from "@/components/ui/textarea";
import { StatusBadge } from "@/components/ui/badge";
import { PageSpinner } from "@/components/ui/spinner";
import { formatMoney, formatDate } from "@/lib/utils";
import { Plus } from "lucide-react";

export default function ClientDashboard() {
  const [projects, setProjects] = useState<Project[] | null>(null);
  const [showForm, setShowForm] = useState(false);

  async function load() {
    const data = await api.get<Project[]>("/api/v1/projects");
    setProjects(data);
  }

  useEffect(() => {
    load();
  }, []);

  if (projects === null) return <PageSpinner />;

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="font-display text-2xl text-text-primary">Your projects</h1>
          <p className="mt-1 text-sm text-text-muted">
            Create a project, let AI draft milestones, then fund and review as work lands.
          </p>
        </div>
        <Button onClick={() => setShowForm((v) => !v)}>
          <Plus className="h-4 w-4" />
          New project
        </Button>
      </div>

      {showForm && (
        <CreateProjectForm
          onCreated={() => {
            setShowForm(false);
            load();
          }}
        />
      )}

      {projects.length === 0 && !showForm && (
        <Card className="text-center">
          <p className="text-text-muted">No projects yet. Create your first one to get started.</p>
        </Card>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {projects.map((p) => (
          <Link key={p.id} href={`/client/projects/${p.id}`}>
            <Card className="h-full transition-colors hover:border-verify/40">
              <div className="mb-2 flex items-start justify-between gap-2">
                <CardTitle className="text-base">{p.title}</CardTitle>
                <StatusBadge status={p.status} />
              </div>
              <p className="line-clamp-2 text-sm text-text-muted">{p.description}</p>
              <div className="mt-4 flex items-center justify-between text-sm">
                <span className="font-mono text-text-primary">
                  {formatMoney(p.total_budget, p.currency)}
                </span>
                <span className="text-xs text-text-muted">{formatDate(p.created_at)}</span>
              </div>
            </Card>
          </Link>
        ))}
      </div>
    </div>
  );
}

function CreateProjectForm({ onCreated }: { onCreated: () => void }) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [budget, setBudget] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await api.post("/api/v1/projects", {
        title,
        description,
        total_budget: budget,
        currency: "INR",
      });
      onCreated();
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Could not create project");
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card className="mb-6">
      <CardTitle className="mb-4">New project</CardTitle>
      <form onSubmit={onSubmit} className="space-y-4">
        <div>
          <Label htmlFor="title">Title</Label>
          <Input
            id="title"
            required
            minLength={3}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Landing page redesign"
          />
        </div>
        <div>
          <Label htmlFor="description">Requirements</Label>
          <Textarea
            id="description"
            required
            minLength={20}
            rows={4}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Describe what you need built. AI will use this to draft milestones."
          />
        </div>
        <div>
          <Label htmlFor="budget">Total budget (INR)</Label>
          <Input
            id="budget"
            type="number"
            step="0.01"
            min="1"
            required
            value={budget}
            onChange={(e) => setBudget(e.target.value)}
            placeholder="1200.00"
          />
        </div>
        {error && <p className="text-sm text-alert">{error}</p>}
        <Button type="submit" loading={loading}>
          Create project
        </Button>
      </form>
    </Card>
  );
}
