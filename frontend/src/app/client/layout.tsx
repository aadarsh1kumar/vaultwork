import { RoleGuard } from "@/components/role-guard";
import { AppShell } from "@/components/app-shell";

export default function ClientLayout({ children }: { children: React.ReactNode }) {
  return (
    <RoleGuard role="client">
      <AppShell navLinks={[{ href: "/client", label: "Projects" }]}>{children}</AppShell>
    </RoleGuard>
  );
}
