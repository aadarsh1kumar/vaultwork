import { RoleGuard } from "@/components/role-guard";
import { AppShell } from "@/components/app-shell";

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return (
    <RoleGuard role="admin">
      <AppShell navLinks={[{ href: "/admin", label: "Overview" }]}>{children}</AppShell>
    </RoleGuard>
  );
}
