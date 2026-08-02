"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { Project } from "@/lib/types";
import { Card, CardTitle } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/badge";
import { PageSpinner } from "@/components/ui/spinner";
import { formatMoney, formatDate } from "@/lib/utils";
import { Copy, Check } from "lucide-react";

export default function FreelancerDashboard() {
  const { user } = useAuth();
  const [projects, setProjects] = useState<Project[] | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    api.get<Project[]>("/api/v1/freelancer/projects").then(setProjects);
  }, []);

  async function copyId() {
    if (!user) return;
    await navigator.clipboard.writeText(user.id);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }

  return (
    <div>
      <div className="mb-6">
        <h1 className="font-display text-2xl text-text-primary">Your projects</h1>
        <p className="mt-1 text-sm text-text-muted">Projects a client has assigned you to.</p>
      </div>

      <Card className="mb-6 flex items-center justify-between gap-4 border-verify/30 bg-verify/5">
        <div>
          <p className="text-sm font-medium text-text-primary">Your account ID</p>
          <p className="text-xs text-text-muted">
            Share this with a client so they can assign you to a project.
          </p>
        </div>
        <button
          onClick={copyId}
          className="flex items-center gap-2 rounded border border-border bg-surface px-3 py-2 font-mono text-xs text-text-primary hover:bg-surface-raised"
        >
          {user?.id}
          {copied ? (
            <Check className="h-3.5 w-3.5 text-verify" />
          ) : (
            <Copy className="h-3.5 w-3.5 text-text-muted" />
          )}
        </button>
      </Card>

      {projects === null ? (
        <PageSpinner />
      ) : projects.length === 0 ? (
        <Card className="text-center">
          <p className="text-text-muted">No projects assigned yet.</p>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {projects.map((p) => (
            <Link key={p.id} href={`/freelancer/projects/${p.id}`}>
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
      )}
    </div>
  );
}
