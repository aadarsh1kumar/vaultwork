"use client";

import { useState, FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { ApiRequestError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/textarea";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import type { UserRole } from "@/lib/types";

function roleHome(role: string) {
  if (role === "client") return "/client";
  if (role === "freelancer") return "/freelancer";
  return "/admin";
}

const ROLES: { value: UserRole; label: string; blurb: string }[] = [
  { value: "client", label: "Client", blurb: "I'm hiring and paying for work" },
  { value: "freelancer", label: "Freelancer", blurb: "I'm doing the work and getting paid" },
];

export default function RegisterPage() {
  const { register } = useAuth();
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<UserRole>("client");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const user = await register(fullName, email, password, role);
      router.push(roleHome(user.role));
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Something went wrong");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center px-6 py-12">
      <div className="w-full max-w-sm">
        <Link href="/" className="mb-8 block text-center font-display text-xl text-text-primary">
          Vaultwork
        </Link>
        <Card>
          <h1 className="mb-6 font-display text-xl text-text-primary">Create an account</h1>
          <form onSubmit={onSubmit} className="space-y-4">
            <div className="grid grid-cols-2 gap-2">
              {ROLES.map((r) => (
                <button
                  type="button"
                  key={r.value}
                  onClick={() => setRole(r.value)}
                  className={cn(
                    "rounded border px-3 py-2.5 text-left text-sm transition-colors",
                    role === r.value
                      ? "border-verify bg-verify/10 text-text-primary"
                      : "border-border bg-surface-raised text-text-muted hover:text-text-primary",
                  )}
                >
                  <div className="font-medium">{r.label}</div>
                  <div className="mt-0.5 text-xs">{r.blurb}</div>
                </button>
              ))}
            </div>
            <div>
              <Label htmlFor="fullName">Full name</Label>
              <Input
                id="fullName"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
              />
            </div>
            <div>
              <Label htmlFor="email">Email</Label>
              <Input
                id="email"
                type="email"
                required
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
            <div>
              <Label htmlFor="password">Password</Label>
              <Input
                id="password"
                type="password"
                required
                minLength={8}
                autoComplete="new-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              <p className="mt-1 text-xs text-text-muted">At least 8 characters.</p>
            </div>
            {error && <p className="text-sm text-alert">{error}</p>}
            <Button type="submit" className="w-full" loading={loading}>
              Create account
            </Button>
          </form>
        </Card>
        <p className="mt-6 text-center text-sm text-text-muted">
          Already have an account?{" "}
          <Link href="/login" className="text-verify hover:underline">
            Log in
          </Link>
        </p>
      </div>
    </div>
  );
}
