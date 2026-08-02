import { RoleGuard } from "@/components/role-guard";
import { AppShell } from "@/components/app-shell";

export default function FreelancerLayout({ children }: { children: React.ReactNode }) {
  return (
    <RoleGuard role="freelancer">
      <AppShell navLinks={[{ href: "/freelancer", label: "My projects" }]}>{children}</AppShell>
    </RoleGuard>
  );
}
