"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ShieldAlert } from "lucide-react";
import { Alert, Badge, Button, Card, EmptyState } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { useAuthStore } from "@/stores/auth";

interface AdminOverview {
  total_restaurants: number;
  active_restaurants: number;
  platform_mrr: number;
  restaurants: { id: string; name: string; email: string; status: string; branch_count: number }[];
  plans: { id: string; name: string; monthly_price: number; max_branches: number; max_tables: number }[];
  audit_logs: { id: string; action: string; resource_type: string; created_at: string }[];
}

export default function SuperAdminPage() {
  const queryClient = useQueryClient();
  const { user } = useAuthStore();
  const [planName, setPlanName] = useState("");
  const [planPrice, setPlanPrice] = useState("");
  const [notice, setNotice] = useState<{ type: "success" | "error"; message: string } | null>(null);

  const overviewQuery = useQuery({
    queryKey: ["admin-overview"],
    queryFn: () => apiFetch<AdminOverview>("/admin/overview"),
    enabled: Boolean(user && user.role === "SUPER_ADMIN"),
  });

  const updateStatus = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      apiFetch(`/admin/restaurants/${id}/status`, { method: "PATCH", body: JSON.stringify({ status }) }),
    onSuccess: () => {
      setNotice({ type: "success", message: "Restaurant status updated & audited." });
      queryClient.invalidateQueries({ queryKey: ["admin-overview"] });
    },
    onError: (err) => setNotice({ type: "error", message: err instanceof Error ? err.message : "Failed" }),
  });

  const createPlan = useMutation({
    mutationFn: () =>
      apiFetch("/admin/plans", {
        method: "POST",
        body: JSON.stringify({ name: planName, monthly_price: planPrice, max_branches: 5, max_tables: 50 }),
      }),
    onSuccess: () => {
      setPlanName("");
      setPlanPrice("");
      setNotice({ type: "success", message: "Subscription plan created." });
      queryClient.invalidateQueries({ queryKey: ["admin-overview"] });
    },
  });

  if (!user || user.role !== "SUPER_ADMIN") {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F8F6F1] p-6">
        <Card className="max-w-md text-center">
          <ShieldAlert className="mx-auto h-8 w-8 text-[#C6534B]" />
          <h1 className="mt-3 text-lg font-semibold">Platform Super Admin Only</h1>
          <p className="mt-1 text-sm text-[#747A75]">Sign in with a Super Admin account to access platform governance.</p>
          <Link href="/login" className="mt-4 inline-block rounded-md bg-[#202321] px-4 py-2 text-sm font-semibold text-white">
            Sign In
          </Link>
        </Card>
      </div>
    );
  }

  const data = overviewQuery.data;

  return (
    <div className="min-h-screen bg-[#F8F6F1] text-[#202321]">
      <header className="border-b border-[#E9E5DC] bg-[#202321] px-6 py-4 text-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between">
          <div>
            <h1 className="text-lg font-bold">DineOS Platform Super Admin</h1>
            <p className="text-xs text-[#87968A]">Techmasters Innovations Pvt Ltd • Tenant Governance</p>
          </div>
          <Link href="/" className="rounded-md border border-[#3A3F3B] px-3 py-1.5 text-xs font-semibold">Home</Link>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-6 p-6">
        {notice && <Alert type={notice.type} message={notice.message} />}

        <div className="grid gap-4 sm:grid-cols-3">
          <Card><div className="text-xs text-[#747A75]">Total Restaurants</div><strong className="text-2xl tabular-nums">{data?.total_restaurants ?? 0}</strong></Card>
          <Card><div className="text-xs text-[#747A75]">Active Accounts</div><strong className="text-2xl tabular-nums">{data?.active_restaurants ?? 0}</strong></Card>
          <Card><div className="text-xs text-[#747A75]">Platform MRR</div><strong className="text-2xl tabular-nums">₹{(data?.platform_mrr ?? 0).toFixed(2)}</strong></Card>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <h2 className="mb-3 text-base font-semibold">Restaurants</h2>
            {!data?.restaurants.length ? <EmptyState title="No restaurants" description="Onboarded restaurants appear here." /> : (
              <div className="space-y-2.5">
                {data.restaurants.map((r) => (
                  <div key={r.id} className="flex items-center justify-between rounded-md border border-[#E9E5DC] p-3 text-sm">
                    <div>
                      <div className="font-semibold">{r.name}</div>
                      <div className="text-xs text-[#747A75]">{r.email} • {r.branch_count} branches</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone={r.status === "ACTIVE" ? "success" : r.status === "SUSPENDED" ? "error" : "warning"}>{r.status}</Badge>
                      {r.status !== "ACTIVE" && (
                        <Button variant="olive" size="sm" onClick={() => updateStatus.mutate({ id: r.id, status: "ACTIVE" })}>Approve</Button>
                      )}
                      {r.status !== "SUSPENDED" && (
                        <Button variant="danger" size="sm" onClick={() => updateStatus.mutate({ id: r.id, status: "SUSPENDED" })}>Suspend</Button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card>
            <h2 className="mb-3 text-base font-semibold">Subscription Plans &amp; Audit Logs</h2>
            <form onSubmit={(e) => { e.preventDefault(); createPlan.mutate(); }} className="mb-4 flex gap-2">
              <input value={planName} onChange={(e) => setPlanName(e.target.value)} placeholder="Plan name (e.g. Growth)" required className="h-9 flex-1 rounded-md border border-[#D5CFC4] px-3 text-sm" />
              <input type="number" value={planPrice} onChange={(e) => setPlanPrice(e.target.value)} placeholder="₹/mo" required className="h-9 w-28 rounded-md border border-[#D5CFC4] px-3 text-sm" />
              <Button type="submit" size="sm" loading={createPlan.isPending}>Add Plan</Button>
            </form>
            <div className="mb-4 space-y-1.5 text-sm">
              {data?.plans.map((p) => (
                <div key={p.id} className="flex justify-between rounded bg-[#F8F6F1] px-3 py-2">
                  <strong>{p.name}</strong>
                  <span className="tabular-nums">₹{p.monthly_price.toFixed(2)}/mo</span>
                </div>
              ))}
            </div>
            <h3 className="mb-2 text-xs font-semibold uppercase text-[#747A75]">Recent Platform Audit Logs</h3>
            <ul className="max-h-40 space-y-1 overflow-y-auto text-xs font-mono text-[#747A75]">
              {data?.audit_logs.map((a) => (
                <li key={a.id}>{a.action} • {a.resource_type}</li>
              ))}
            </ul>
          </Card>
        </div>
      </main>
    </div>
  );
}
