"use client";

import { useEffect, useState, use as usePromise, FormEvent, ChangeEvent } from "react";
import { api, ApiRequestError } from "@/lib/api";
import type { ProjectDetail, Milestone, FileAsset } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea, Label } from "@/components/ui/textarea";
import { StatusBadge, Badge } from "@/components/ui/badge";
import { PageSpinner } from "@/components/ui/spinner";
import { formatMoney } from "@/lib/utils";
import { Sparkles, Paperclip } from "lucide-react";

export default function FreelancerProjectPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = usePromise(params);
  const [project, setProject] = useState<ProjectDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      const data = await api.get<ProjectDetail>(`/api/v1/freelancer/projects/${id}`);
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
      <Card>
        <div className="flex items-center gap-2">
          <h1 className="font-display text-2xl text-text-primary">{project.title}</h1>
          <StatusBadge status={project.status} />
        </div>
        <p className="mt-2 max-w-2xl text-sm text-text-muted">{project.description}</p>
        <p className="mt-3 font-mono text-sm text-text-primary">
          {formatMoney(project.total_budget, project.currency)} total
        </p>
      </Card>

      <div className="space-y-4">
        <h2 className="font-display text-lg text-text-primary">Milestones</h2>
        {project.milestones.map((m) => (
          <MilestoneCard key={m.id} milestone={m} onChanged={load} />
        ))}
      </div>
    </div>
  );
}

function MilestoneCard({
  milestone,
  onChanged,
}: {
  milestone: Milestone;
  onChanged: () => void;
}) {
  const [files, setFiles] = useState<FileAsset[]>([]);
  const canWork = milestone.status === "funded" || milestone.status === "revision_requested";

  useEffect(() => {
    api
      .get<FileAsset[]>(`/api/v1/milestones/${milestone.id}/files`)
      .then(setFiles)
      .catch(() => setFiles([]));
  }, [milestone.id, milestone.status]);

  function refreshFiles() {
    api
      .get<FileAsset[]>(`/api/v1/milestones/${milestone.id}/files`)
      .then(setFiles)
      .catch(() => setFiles([]));
  }

  return (
    <Card>
      <div className="flex items-start justify-between gap-4">
        <div>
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
      </div>

      {milestone.client_decision_notes && (
        <div className="mt-3 rounded border border-milestone/30 bg-milestone/5 p-3 text-sm">
          <span className="font-medium text-text-primary">Client feedback: </span>
          <span className="text-text-muted">{milestone.client_decision_notes}</span>
        </div>
      )}

      {milestone.ai_analysis_summary && (
        <div className="mt-3 rounded border border-border bg-surface-raised p-3">
          <div className="mb-1 flex items-center gap-2 text-xs font-medium text-milestone">
            <Sparkles className="h-3.5 w-3.5" />
            AI progress check
            {milestone.ai_recommendation && (
              <Badge tone="milestone">{milestone.ai_recommendation.replace("_", " ")}</Badge>
            )}
          </div>
          <p className="text-sm text-text-muted">{milestone.ai_analysis_summary}</p>
        </div>
      )}

      {files.length > 0 && (
        <ul className="mt-3 space-y-1">
          {files.map((f) => (
            <li key={f.id} className="flex items-center gap-1.5 font-mono text-xs text-text-muted">
              <Paperclip className="h-3 w-3" />
              {f.file_name}
            </li>
          ))}
        </ul>
      )}

      {canWork && (
        <WorkPanel milestoneId={milestone.id} onChanged={onChanged} onFileUploaded={refreshFiles} />
      )}
    </Card>
  );
}

function WorkPanel({
  milestoneId,
  onChanged,
  onFileUploaded,
}: {
  milestoneId: string;
  onChanged: () => void;
  onFileUploaded: () => void;
}) {
  const [notes, setNotes] = useState("");
  const [repoUrl, setRepoUrl] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [uploading, setUploading] = useState(false);

  async function uploadFile(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      const formData = new FormData();
      formData.append("file", file);
      await api.upload(`/api/v1/milestones/${milestoneId}/files`, formData);
      onFileUploaded();
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Upload failed");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  async function submitWork(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await api.post(`/api/v1/milestones/${milestoneId}/submit`, {
        submission_notes: notes,
        repo_url: repoUrl || undefined,
      });
      onChanged();
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Could not submit");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={submitWork} className="mt-4 space-y-3 border-t border-border pt-4">
      <div>
        <Label htmlFor={`upload-${milestoneId}`}>Attach a file (optional)</Label>
        <Input
          id={`upload-${milestoneId}`}
          type="file"
          onChange={uploadFile}
          disabled={uploading}
        />
      </div>
      <div>
        <Label htmlFor={`repo-${milestoneId}`}>Repository / preview URL (optional)</Label>
        <Input
          id={`repo-${milestoneId}`}
          value={repoUrl}
          onChange={(e) => setRepoUrl(e.target.value)}
          placeholder="https://github.com/you/project"
        />
      </div>
      <div>
        <Label htmlFor={`notes-${milestoneId}`}>Submission notes</Label>
        <Textarea
          id={`notes-${milestoneId}`}
          required
          minLength={5}
          rows={3}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          placeholder="What did you complete for this milestone?"
        />
      </div>
      {error && <p className="text-sm text-alert">{error}</p>}
      <Button type="submit" size="sm" loading={submitting}>
        Submit for review
      </Button>
    </form>
  );
}
