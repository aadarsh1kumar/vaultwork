"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { PageSpinner } from "@/components/ui/spinner";
import type { UserRole } from "@/lib/types";

function homeFor(role: UserRole) {
  if (role === "client") return "/client";
  if (role === "freelancer") return "/freelancer";
  return "/admin";
}

export function RoleGuard({ role, children }: { role: UserRole; children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (loading) return;
    if (!user) {
      router.replace("/login");
      return;
    }
    if (user.role !== role) {
      router.replace(homeFor(user.role));
    }
  }, [user, loading, role, router]);

  if (loading || !user || user.role !== role) return <PageSpinner />;

  return <>{children}</>;
}
