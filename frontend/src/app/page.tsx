import Link from "next/link";
import { Button } from "@/components/ui/button";
import { EscrowSeal } from "@/components/ui/escrow-seal";
import { ShieldCheck, Sparkles, Scale } from "lucide-react";

const TIMELINE = [
  {
    n: "01",
    title: "Scope it",
    body: "Describe the project. AI drafts milestones and a payment split you can edit before anything is funded.",
  },
  {
    n: "02",
    title: "Fund the milestone",
    body: "Money moves into escrow, not to the freelancer. It stays held until you say otherwise.",
  },
  {
    n: "03",
    title: "AI checks the work",
    body: "On submission, AI scores progress against the brief and flags complete, partial, or needs revision — advisory only.",
  },
  {
    n: "04",
    title: "You decide",
    body: "Approve and the held funds release immediately. Request changes, or reject — the call is always yours.",
  },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-6">
        <span className="font-display text-xl font-semibold tracking-tight text-text-primary">
          Vaultwork
        </span>
        <nav className="flex items-center gap-3">
          <Link href="/login">
            <Button variant="ghost" size="sm">
              Log in
            </Button>
          </Link>
          <Link href="/register">
            <Button variant="primary" size="sm">
              Get started
            </Button>
          </Link>
        </nav>
      </header>

      <section className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-12 px-6 pb-20 pt-12 md:grid-cols-2 md:pt-20">
        <div>
          <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-border bg-surface px-3 py-1 text-xs text-text-muted">
            <Sparkles className="h-3.5 w-3.5 text-milestone" />
            AI drafts milestones. You approve every release.
          </div>
          <h1 className="font-display text-4xl font-semibold leading-[1.1] text-text-primary md:text-5xl">
            Funds stay sealed until the work is actually done.
          </h1>
          <p className="mt-5 max-w-md text-base leading-relaxed text-text-muted">
            Vaultwork holds client payment in escrow, milestone by milestone. Freelancers stop
            chasing invoices. Clients stop paying for work that never lands.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Link href="/register">
              <Button size="lg">Start a project</Button>
            </Link>
            <Link href="/login">
              <Button variant="outline" size="lg">
                I have an account
              </Button>
            </Link>
          </div>
        </div>

        <div className="flex items-center justify-center">
          <div className="relative flex h-72 w-72 items-center justify-center rounded-full border border-border bg-surface md:h-80 md:w-80">
            <EscrowSeal progress={65} size={220} label="Rs. 42,500" sublabel="Held in escrow" />
            <span className="absolute -bottom-3 right-6 rounded-full border border-verify/40 bg-canvas px-3 py-1 text-xs font-medium text-verify">
              2 of 3 milestones released
            </span>
          </div>
        </div>
      </section>

      <section className="border-y border-border bg-surface/40">
        <div className="mx-auto max-w-6xl px-6 py-16">
          <h2 className="font-display text-2xl text-text-primary">How the seal breaks</h2>
          <p className="mt-2 max-w-xl text-sm text-text-muted">
            Four steps, always in this order — every milestone goes through the same sequence,
            client to freelancer and back.
          </p>
          <div className="mt-10 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {TIMELINE.map((step, i) => (
              <div key={step.n} className="relative">
                <div className="mb-3 font-mono text-sm text-milestone">{step.n}</div>
                <h3 className="font-display text-lg text-text-primary">{step.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-text-muted">{step.body}</p>
                {i < TIMELINE.length - 1 && (
                  <div className="absolute right-[-1.5rem] top-2 hidden h-px w-6 bg-border lg:block" />
                )}
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 py-16">
        <div className="grid grid-cols-1 gap-8 md:grid-cols-3">
          <div className="flex gap-3">
            <ShieldCheck className="h-5 w-5 shrink-0 text-verify" />
            <div>
              <h3 className="font-display text-base text-text-primary">Escrow, not a promise</h3>
              <p className="mt-1 text-sm text-text-muted">
                Payment sits in a Razorpay-backed escrow per milestone — never sent until you
                approve it.
              </p>
            </div>
          </div>
          <div className="flex gap-3">
            <Sparkles className="h-5 w-5 shrink-0 text-milestone" />
            <div>
              <h3 className="font-display text-base text-text-primary">
                AI that advises, not decides
              </h3>
              <p className="mt-1 text-sm text-text-muted">
                Progress scoring and dispute summaries are read-only signals. Every release still
                needs a human to say yes.
              </p>
            </div>
          </div>
          <div className="flex gap-3">
            <Scale className="h-5 w-5 shrink-0 text-text-muted" />
            <div>
              <h3 className="font-display text-base text-text-primary">A neutral third party</h3>
              <p className="mt-1 text-sm text-text-muted">
                If a milestone is disputed, an admin reviews the AI summary and resolves it — not
                either side unilaterally.
              </p>
            </div>
          </div>
        </div>
      </section>

      <footer className="border-t border-border px-6 py-8 text-center text-xs text-text-muted">
        Vaultwork — an AI-assisted milestone escrow platform.
      </footer>
    </div>
  );
}
