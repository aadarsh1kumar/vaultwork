export type UserRole = "client" | "freelancer" | "admin";

export type ProjectStatus = "draft" | "active" | "completed" | "cancelled" | "disputed";

export type MilestoneStatus =
  | "pending"
  | "funded"
  | "submitted"
  | "in_review"
  | "approved"
  | "revision_requested"
  | "rejected"
  | "disputed";

export type AIRecommendation = "complete" | "partial" | "needs_revision";

export type EscrowStatus = "held" | "released" | "refunded";

export type DisputeStatus =
  | "open"
  | "under_review"
  | "resolved_client"
  | "resolved_freelancer"
  | "closed";

export interface User {
  id: string;
  full_name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  is_verified: boolean;
  avatar_url: string | null;
}

export interface Milestone {
  id: string;
  project_id: string;
  title: string;
  description: string;
  order_index: number;
  amount: string;
  payment_percentage: string;
  due_date: string | null;
  status: MilestoneStatus;
  submission_notes: string | null;
  submitted_at: string | null;
  repo_url: string | null;
  ai_progress_score: string | null;
  ai_recommendation: AIRecommendation | null;
  ai_analysis_summary: string | null;
  client_decision_notes: string | null;
  decided_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface Project {
  id: string;
  title: string;
  description: string;
  status: ProjectStatus;
  total_budget: string;
  currency: string;
  client_id: string;
  freelancer_id: string | null;
  ai_estimated_duration_days: number | null;
  created_at: string;
  updated_at: string;
}

export interface ProjectDetail extends Project {
  milestones: Milestone[];
}

export interface FileAsset {
  id: string;
  milestone_id: string | null;
  uploaded_by_id: string;
  file_name: string;
  file_url: string;
  content_type: string | null;
  size_bytes: number | null;
  created_at: string;
}

export interface FundOrder {
  payment_id: string;
  milestone_id: string;
  order_id: string;
  amount: string;
  currency: string;
  key_id: string;
  is_mock: boolean;
}

export interface Escrow {
  id: string;
  milestone_id: string;
  amount_held: string;
  status: EscrowStatus;
  funded_at: string | null;
  released_at: string | null;
}

export interface Dispute {
  id: string;
  project_id: string;
  milestone_id: string | null;
  raised_by_id: string;
  reason: string;
  status: DisputeStatus;
  ai_dispute_summary: string | null;
  admin_resolution_notes: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface NotificationItem {
  id: string;
  type: string;
  message: string;
  is_read: boolean;
  link: string | null;
  created_at: string;
}

export interface AdminUser {
  id: string;
  full_name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  is_verified: boolean;
  created_at: string;
}

export interface AdminProject {
  id: string;
  title: string;
  status: ProjectStatus;
  total_budget: string;
  currency: string;
  client_id: string;
  freelancer_id: string | null;
  created_at: string;
}

export interface ApiError {
  detail: string;
}
