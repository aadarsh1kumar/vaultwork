"use client";

import { useState } from "react";
import { api, ApiRequestError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import type { FundOrder } from "@/lib/types";

declare global {
  interface Window {
    Razorpay: new (options: Record<string, unknown>) => { open: () => void };
  }
}

function loadRazorpayScript(): Promise<boolean> {
  return new Promise((resolve) => {
    if (window.Razorpay) {
      resolve(true);
      return;
    }
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}

interface FundMilestoneButtonProps {
  milestoneId: string;
  milestoneTitle: string;
  onFunded: () => void;
}

export function FundMilestoneButton({
  milestoneId,
  milestoneTitle,
  onFunded,
}: FundMilestoneButtonProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [order, setOrder] = useState<FundOrder | null>(null);

  async function startFunding() {
    setError(null);
    setLoading(true);
    try {
      const created = await api.post<FundOrder>(`/api/v1/milestones/${milestoneId}/fund`);
      setOrder(created);

      if (created.is_mock) {
        setLoading(false);
        return;
      }

      const scriptLoaded = await loadRazorpayScript();
      if (!scriptLoaded) {
        setError("Couldn't load the payment widget. Check your connection and try again.");
        setLoading(false);
        return;
      }

      const razorpay = new window.Razorpay({
        key: created.key_id,
        amount: Math.round(parseFloat(created.amount) * 100),
        currency: created.currency,
        name: "Vaultwork",
        description: milestoneTitle,
        order_id: created.order_id,
        handler: async (response: {
          razorpay_order_id: string;
          razorpay_payment_id: string;
          razorpay_signature: string;
        }) => {
          try {
            await api.post(`/api/v1/milestones/${milestoneId}/fund/verify`, response);
            onFunded();
          } catch (err) {
            setError(
              err instanceof ApiRequestError ? err.message : "Payment could not be verified",
            );
          }
        },
        modal: {
          ondismiss: () => setLoading(false),
        },
      });
      razorpay.open();
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Could not start payment");
      setLoading(false);
    }
  }

  async function simulatePayment() {
    setError(null);
    setLoading(true);
    try {
      await api.post(`/api/v1/milestones/${milestoneId}/fund/dev-simulate`);
      onFunded();
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Simulation failed");
    } finally {
      setLoading(false);
    }
  }

  if (order?.is_mock) {
    return (
      <div className="flex flex-col items-end gap-1.5">
        <Button size="sm" variant="secondary" loading={loading} onClick={simulatePayment}>
          Simulate payment (dev mode)
        </Button>
        <p className="max-w-[220px] text-right text-[11px] text-text-muted">
          No live payment gateway is configured on this server.
        </p>
        {error && <p className="text-xs text-alert">{error}</p>}
      </div>
    );
  }

  return (
    <div className="flex flex-col items-end gap-1.5">
      <Button size="sm" loading={loading} onClick={startFunding}>
        Fund escrow
      </Button>
      {error && <p className="text-xs text-alert">{error}</p>}
    </div>
  );
}
