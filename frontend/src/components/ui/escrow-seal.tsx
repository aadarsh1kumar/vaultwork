import { cn } from "@/lib/utils";

interface EscrowSealProps {
  progress: number;
  size?: number;
  label?: string;
  sublabel?: string;
  className?: string;
}

export function EscrowSeal({ progress, size = 96, label, sublabel, className }: EscrowSealProps) {
  const radius = (size - 10) / 2;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference * (1 - Math.min(Math.max(progress, 0), 100) / 100);

  return (
    <div className={cn("relative inline-flex items-center justify-center", className)}>
      <svg width={size} height={size} className="-rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="currentColor"
          className="text-border"
          strokeWidth={5}
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="currentColor"
          className="text-verify transition-[stroke-dashoffset] duration-700 ease-out"
          strokeWidth={5}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
        />
      </svg>
      <div className="absolute flex flex-col items-center justify-center text-center">
        {label && (
          <span className="font-mono text-sm font-semibold text-text-primary">{label}</span>
        )}
        {sublabel && (
          <span className="text-[10px] uppercase tracking-wide text-text-muted">{sublabel}</span>
        )}
      </div>
    </div>
  );
}
