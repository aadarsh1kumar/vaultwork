import { HTMLAttributes } from "react";
import { cn } from "@/lib/utils";

type Tone = "neutral" | "verify" | "milestone" | "alert";

const toneClasses: Record<Tone, string> = {
  neutral: "bg-surface-raised text-text-muted border-border",
  verify: "bg-verify/10 text-verify border-verify/30",
  milestone: "bg-milestone/10 text-milestone border-milestone/30",
  alert: "bg-alert/10 text-alert border-alert/30",
};

interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: Tone;
}

export function Badge({ className, tone = "neutral", ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize",
        toneClasses[tone],
        className,
      )}
      {...props}
    />
  );
}

const STATUS_TONE: Record<string, Tone> = {
  draft: "neutral",
  pending: "neutral",
  active: "verify",
  funded: "verify",
  submitted: "milestone",
  in_review: "milestone",
  approved: "verify",
  completed: "verify",
  revision_requested: "milestone",
  rejected: "alert",
  cancelled: "alert",
  disputed: "alert",
  held: "verify",
  released: "verify",
  refunded: "alert",
  open: "alert",
  under_review: "milestone",
  resolved_client: "verify",
  resolved_freelancer: "verify",
  closed: "neutral",
};

export function StatusBadge({ status }: { status: string }) {
  return <Badge tone={STATUS_TONE[status] ?? "neutral"}>{status.replace(/_/g, " ")}</Badge>;
}
