"use client";

import { useEffect, useState, use as usePromise, FormEvent } from "react";
import { api, ApiRequestError } from "@/lib/api";
import type { ProjectDetail, Milestone, FileAsset } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea, Label } from "@/components/ui/textarea";
import { StatusBadge, Badge } from "@/components/ui/badge";
import { PageSpinner } from "@/components/ui/spinner";
import { FundMilestoneButton } from "@/components/fund-milestone-button";
import { formatMoney } from "@/lib/utils";
import { Sparkles, UserPlus, AlertTriangle } from "lucide-react";

export default function ClientProjectPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = usePromise(params);
  const [project, setProject] = useState<ProjectDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      const data = await api.get<ProjectDetail>(`/api/v1/projects/${id}`);
      setProject(data);
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Could not load project");
    }
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  if (error) return <p className="text-alert">{error}</p>;
  if (!project) return <PageSpinner />;

  return (
    <div className="space-y-6">
      <ProjectHeader project={project} onChanged={load} />

      {project.milestones.length === 0 ? (
        <GenerateMilestonesCard projectId={project.id} onGenerated={load} />
      ) : (
        <div className="space-y-4">
          <h2 className="font-display text-lg text-text-primary">Milestones</h2>
          {project.milestones.map((m) => (
            <MilestoneCard key={m.id} milestone={m} onChanged={load} />
          ))}
        </div>
      )}
    </div>
  );
}

function ProjectHeader({
  project,
  onChanged,
}: {
  project: ProjectDetail;
  onChanged: () => void;
}) {
  const [assigning, setAssigning] = useState(false);
  return (
    <Card>
      <div className="flex items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="font-display text-2xl text-text-primary">{project.title}</h1>
            <StatusBadge status={project.status} />
          </div>
          <p className="mt-2 max-w-2xl text-sm text-text-muted">{project.description}</p>
        </div>
        <div className="text-right">
          <div className="font-mono text-lg text-text-primary">
            {formatMoney(project.total_budget, project.currency)}
          </div>
          {project.ai_estimated_duration_days && (
            <div className="text-xs text-text-muted">
              ~{project.ai_estimated_duration_days} days estimated
            </div>
          )}
        </div>
      </div>

      {!project.freelancer_id && (
        <div className="mt-4 border-t border-border pt-4">
          {assigning ? (
            <AssignFreelancerForm
              projectId={project.id}
              onDone={() => {
                setAssigning(false);
                onChanged();
              }}
              onCancel={() => setAssigning(false)}
            />
          ) : (
            <Button size="sm" variant="outline" onClick={() => setAssigning(true)}>
              <UserPlus className="h-4 w-4" />
              Assign a freelancer
            </Button>
          )}
        </div>
      )}
    </Card>
  );
}

function AssignFreelancerForm({
  projectId,
  onDone,
  onCancel,
}: {
  projectId: string;
  onDone: () => void;
  onCancel: () => void;
}) {
  const [freelancerId, setFreelancerId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await api.post(`/api/v1/projects/${projectId}/assign-freelancer`, {
        freelancer_id: freelancerId,
      });
      onDone();
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Could not assign freelancer");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="flex flex-wrap items-end gap-3">
      <div className="flex-1 min-w-[240px]">
        <Label htmlFor="freelancerId">Freelancer account ID</Label>
        <Input
          id="freelancerId"
          required
          value={freelancerId}
          onChange={(e) => setFreelancerId(e.target.value)}
          placeholder="Ask your freelancer for the ID on their dashboard"
        />
      </div>
      <Button type="submit" size="sm" loading={loading}>
        Assign
      </Button>
      <Button type="button" size="sm" variant="ghost" onClick={onCancel}>
        Cancel
      </Button>
      {error && <p className="w-full text-sm text-alert">{error}</p>}
    </form>
  );
}

function GenerateMilestonesCard({
  projectId,
  onGenerated,
}: {
  projectId: string;
  onGenerated: () => void;
}) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function generate() {
    setError(null);
    setLoading(true);
    try {
      await api.post(`/api/v1/projects/${projectId}/milestones/generate`, {});
      onGenerated();
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Could not generate milestones");
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card className="text-center">
      <Sparkles className="mx-auto mb-3 h-6 w-6 text-milestone" />
      <CardTitle className="mb-1">No milestones yet</CardTitle>
      <p className="mx-auto mb-4 max-w-md text-sm text-text-muted">
        AI will draft a milestone breakdown and payment split from your project description. You
        can review it before funding anything.
      </p>
      <Button onClick={generate} loading={loading} className="mx-auto">
        <Sparkles className="h-4 w-4" />
        Generate milestones
      </Button>
      {error && <p className="mt-3 text-sm text-alert">{error}</p>}
    </Card>
  );
}

function MilestoneCard({ milestone, onChanged }: { milestone: Milestone; onChanged: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [decisionNotes, setDecisionNotes] = useState("");
  const [showDispute, setShowDispute] = useState(false);
  const [files, setFiles] = useState<FileAsset[] | null>(null);

  const isReviewable = milestone.status === "submitted" || milestone.status === "in_review";

  useEffect(() => {
    if (isReviewable || milestone.status === "approved") {
      api
        .get<FileAsset[]>(`/api/v1/milestones/${milestone.id}/files`)
        .then(setFiles)
        .catch(() => setFiles([]));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [milestone.status]);

  async function decide(decision: "approved" | "revision_requested" | "rejected") {
    setError(null);
    setBusy(true);
    try {
      await api.post(`/api/v1/milestones/${milestone.id}/decision`, {
        decision,
        notes: decisionNotes || undefined,
      });
      onChanged();
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Could not record decision");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1">
          <div className="flex items-center gap-2">
            <CardTitle className="text-base">{milestone.title}</CardTitle>
            <StatusBadge status={milestone.status} />
          </div>
          <p className="mt-1 text-sm text-text-muted">{milestone.description}</p>
          <div className="mt-2 flex items-center gap-3 font-mono text-xs text-text-muted">
            <span>{formatMoney(milestone.amount, "INR")}</span>
            <span>{milestone.payment_percentage}%</span>
          </div>
        </div>

        {milestone.status === "pending" && (
          <FundMilestoneButton
            milestoneId={milestone.id}
            milestoneTitle={milestone.title}
            onFunded={onChanged}
          />
        )}
      </div>

      {milestone.ai_analysis_summary && (
        <div className="mt-4 rounded border border-border bg-surface-raised p-3">
          <div className="mb-1 flex items-center gap-2 text-xs font-medium text-milestone">
            <Sparkles className="h-3.5 w-3.5" />
            AI progress check
            {milestone.ai_recommendation && (
              <Badge tone="milestone">{milestone.ai_recommendation.replace("_", " ")}</Badge>
            )}
            {milestone.ai_progress_score && (
              <span className="font-mono text-text-muted">{milestone.ai_progress_score}/100</span>
            )}
          </div>
          <p className="text-sm text-text-muted">{milestone.ai_analysis_summary}</p>
        </div>
      )}

      {(milestone.submission_notes || milestone.repo_url) && (
        <div className="mt-3 border-t border-border pt-3 text-sm">
          {milestone.submission_notes && (
            <p className="text-text-muted">
              <span className="text-text-primary">Freelancer notes: </span>
              {milestone.submission_notes}
            </p>
          )}
          {milestone.repo_url && (
            <a
              href={milestone.repo_url}
              target="_blank"
              rel="noreferrer"
              className="mt-1 inline-block text-verify hover:underline"
            >
              {milestone.repo_url}
            </a>
          )}
          {files && files.length > 0 && (
            <ul className="mt-2 space-y-1">
              {files.map((f) => (
                <li key={f.id} className="font-mono text-xs text-text-muted">
                  {f.file_name}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {isReviewable && (
        <div className="mt-4 border-t border-border pt-4">
          <Label htmlFor={`notes-${milestone.id}`}>Notes (optional)</Label>
          <Textarea
            id={`notes-${milestone.id}`}
            rows={2}
            value={decisionNotes}
            onChange={(e) => setDecisionNotes(e.target.value)}
            placeholder="Feedback for the freelancer..."
          />
          <div className="mt-3 flex flex-wrap gap-2">
            <Button size="sm" loading={busy} onClick={() => decide("approved")}>
              Approve &amp; release payment
            </Button>
            <Button
              size="sm"
              variant="secondary"
              loading={busy}
              onClick={() => decide("revision_requested")}
            >
              Request revision
            </Button>
            <Button size="sm" variant="danger" loading={busy} onClick={() => decide("rejected")}>
              Reject
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => setShowDispute((v) => !v)}
              className="ml-auto"
            >
              <AlertTriangle className="h-4 w-4" />
              Raise a dispute
            </Button>
          </div>
          {error && <p className="mt-2 text-sm text-alert">{error}</p>}
        </div>
      )}

      {showDispute && (
        <DisputeForm
          projectId={milestone.project_id}
          milestoneId={milestone.id}
          onDone={() => {
            setShowDispute(false);
            onChanged();
          }}
        />
      )}
    </Card>
  );
}

function DisputeForm({
  projectId,
  milestoneId,
  onDone,
}: {
  projectId: string;
  milestoneId: string;
  onDone: () => void;
}) {
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await api.post("/api/v1/disputes", { project_id: projectId, milestone_id: milestoneId, reason });
      onDone();
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Could not open dispute");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="mt-3 rounded border border-alert/30 bg-alert/5 p-3">
      <Label htmlFor={`dispute-${milestoneId}`}>What went wrong?</Label>
      <Textarea
        id={`dispute-${milestoneId}`}
        required
        minLength={10}
        rows={2}
        value={reason}
        onChange={(e) => setReason(e.target.value)}
        placeholder="Explain the disagreement — an admin will review it."
      />
      <Button type="submit" size="sm" variant="danger" loading={loading} className="mt-2">
        Open dispute
      </Button>
      {error && <p className="mt-2 text-sm text-alert">{error}</p>}
    </form>
  );
}
