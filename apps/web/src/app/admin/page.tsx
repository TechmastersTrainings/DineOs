"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  Building2,
  CreditCard,
  Database,
  ExternalLink,
  LifeBuoy,
  LogOut,
  Search,
  ShieldAlert,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { Alert, Badge, Button, Card, EmptyState } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { useAuthStore } from "@/stores/auth";

interface AdminOverview {
  total_restaurants: number;
  active_restaurants: number;
  suspended_restaurants: number;
  pending_restaurants: number;
  total_staff: number;
  staff_by_role: Record<string, number>;
  total_orders: number;
  total_payments: number;
  open_support_tickets: number;
  open_incidents: number;
  critical_incidents: number;
  affected_restaurants: number;
  platform_mrr: number;
  restaurants: {
    id: string;
    restaurant_code: string | null;
    name: string;
    email: string;
    status: string;
    branch_count: number;
    created_at: string;
  }[];
  plans: { id: string; name: string; monthly_price: number; max_branches: number; max_tables: number }[];
  audit_logs: { id: string; action: string; resource_type: string; created_at: string }[];
}

interface IncidentRow {
  id: string;
  incident_code: string;
  restaurant_id: string | null;
  restaurant_code: string | null;
  restaurant_name: string;
  affected_module: string;
  error_category: string;
  description: string;
  severity: string;
  status: string;
  frequency: number;
  assigned_to: string | null;
  resolution_notes: string | null;
  last_seen_at: string;
}

interface SupportTicketRow {
  id: string;
  ticket_code: string;
  restaurant_id: string;
  restaurant_code: string | null;
  restaurant_name: string;
  subject: string;
  category: string;
  priority: string;
  status: string;
  created_at: string;
}

export default function SuperAdminPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { user, clearSession } = useAuthStore();
  const [tab, setTab] = useState<"overview" | "incidents" | "support" | "plans" | "health" | "audit">("overview");
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [planName, setPlanName] = useState("");
  const [planPrice, setPlanPrice] = useState("");
  const [confirmDelete, setConfirmDelete] = useState<{ id: string; name: string; restaurant_code: string | null } | null>(null);
  const [notice, setNotice] = useState<{ type: "success" | "error"; message: string } | null>(null);

  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(search), 300);
    return () => clearTimeout(t);
  }, [search]);

  const isSuperAdmin = Boolean(user && user.role === "SUPER_ADMIN");
  const overviewKey = ["admin-overview", debouncedSearch, statusFilter] as const;

  const overviewQuery = useQuery({
    queryKey: overviewKey,
    queryFn: () => {
      const params = new URLSearchParams();
      if (debouncedSearch.trim()) params.set("q", debouncedSearch.trim());
      if (statusFilter !== "ALL") params.set("status_filter", statusFilter);
      const qs = params.toString();
      return apiFetch<AdminOverview>(`/admin/overview${qs ? `?${qs}` : ""}`);
    },
    enabled: isSuperAdmin,
    staleTime: 15_000,
    refetchOnWindowFocus: false,
  });

  const incidentsQuery = useQuery({
    queryKey: ["admin-incidents"],
    queryFn: () => apiFetch<IncidentRow[]>("/admin/incidents"),
    enabled: isSuperAdmin && (tab === "incidents" || tab === "overview"),
    staleTime: 15_000,
    refetchOnWindowFocus: false,
  });

  const ticketsQuery = useQuery({
    queryKey: ["admin-support-tickets"],
    queryFn: () => apiFetch<SupportTicketRow[]>("/admin/support-tickets"),
    enabled: isSuperAdmin && tab === "support",
    staleTime: 15_000,
    refetchOnWindowFocus: false,
  });

  const healthQuery = useQuery({
    queryKey: ["admin-health"],
    queryFn: () =>
      apiFetch<{ database: { status: string; latency_ms: number }; api: { status: string }; open_incidents: number }>(
        "/admin/health",
      ),
    enabled: isSuperAdmin && tab === "health",
    staleTime: 15_000,
    refetchOnWindowFocus: false,
  });

  const updateStatus = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      apiFetch(`/admin/restaurants/${id}/status`, { method: "PATCH", body: JSON.stringify({ status }) }),
    onMutate: async ({ id, status }) => {
      await queryClient.cancelQueries({ queryKey: ["admin-overview"] });
      const prev = queryClient.getQueryData<AdminOverview>(overviewKey);
      if (prev) {
        queryClient.setQueryData<AdminOverview>(overviewKey, {
          ...prev,
          restaurants: prev.restaurants.map((r) => (r.id === id ? { ...r, status } : r)),
        });
      }
      return { prev };
    },
    onError: (err, _vars, ctx) => {
      if (ctx?.prev) queryClient.setQueryData(overviewKey, ctx.prev);
      setNotice({ type: "error", message: err instanceof Error ? err.message : "Failed" });
    },
    onSuccess: () => {
      setNotice({ type: "success", message: "Restaurant status updated & audited." });
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["admin-overview"] }),
  });

  const deleteRestaurant = useMutation({
    mutationFn: (id: string) => apiFetch(`/admin/restaurants/${id}`, { method: "DELETE" }),
    onMutate: async (id) => {
      setConfirmDelete(null);
      await queryClient.cancelQueries({ queryKey: ["admin-overview"] });
      const prev = queryClient.getQueryData<AdminOverview>(overviewKey);
      if (prev) {
        queryClient.setQueryData<AdminOverview>(overviewKey, {
          ...prev,
          total_restaurants: Math.max(0, prev.total_restaurants - 1),
          restaurants: prev.restaurants.filter((r) => r.id !== id),
        });
      }
      return { prev };
    },
    onSuccess: () => {
      setNotice({ type: "success", message: "Restaurant deleted and audited." });
    },
    onError: (err, _id, ctx) => {
      if (ctx?.prev) queryClient.setQueryData(overviewKey, ctx.prev);
      setNotice({ type: "error", message: err instanceof Error ? err.message : "Delete failed" });
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["admin-overview"] }),
  });

  const assignPlan = useMutation({
    mutationFn: ({ restaurantId, planId }: { restaurantId: string; planId: string }) =>
      apiFetch(`/admin/restaurants/${restaurantId}/subscription`, {
        method: "PATCH",
        body: JSON.stringify({ plan_id: planId, status: "ACTIVE", duration_days: 30 }),
      }),
    onSuccess: () => {
      setNotice({ type: "success", message: "Subscription plan assigned (30 days) & activated." });
      queryClient.invalidateQueries({ queryKey: ["admin-overview"] });
    },
    onError: (err) => setNotice({ type: "error", message: err instanceof Error ? err.message : "Failed" }),
  });

  const resolveIncident = useMutation({
    mutationFn: ({ id, status, resolution_notes }: { id: string; status: string; resolution_notes?: string }) =>
      apiFetch(`/admin/incidents/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ status, resolution_notes }),
      }),
    onSuccess: () => {
      setNotice({ type: "success", message: "Incident updated and logged to restaurant activity timeline." });
      queryClient.invalidateQueries({ queryKey: ["admin-incidents"] });
      queryClient.invalidateQueries({ queryKey: ["admin-overview"] });
    },
    onError: (err) => setNotice({ type: "error", message: err instanceof Error ? err.message : "Failed to update incident" }),
  });

  const updateTicketStatus = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      apiFetch(`/admin/support-tickets/${id}`, { method: "PATCH", body: JSON.stringify({ status }) }),
    onSuccess: () => {
      setNotice({ type: "success", message: "Support ticket updated." });
      queryClient.invalidateQueries({ queryKey: ["admin-support-tickets"] });
      queryClient.invalidateQueries({ queryKey: ["admin-overview"] });
    },
    onError: (err) => setNotice({ type: "error", message: err instanceof Error ? err.message : "Failed to update ticket" }),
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
    onError: (err) => setNotice({ type: "error", message: err instanceof Error ? err.message : "Failed to create plan" }),
  });

  const handleLogout = async () => {
    await apiFetch("/auth/logout", { method: "POST" }).catch(() => undefined);
    clearSession();
    router.push("/login");
  };

  if (!isSuperAdmin) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F7F4EE] p-6">
        <Card className="max-w-md text-center animate-pop-in">
          <ShieldAlert className="mx-auto h-8 w-8 text-[#DC2626]" />
          <h1 className="mt-3 text-lg font-semibold">Platform Super Admin Only</h1>
          <p className="mt-1 text-sm text-[#615D56]">Sign in with a Super Admin account to access platform governance.</p>
          <Link href="/login" className="mt-4 inline-block rounded-md bg-[#171614] px-4 py-2 text-sm font-semibold text-white">
            Sign In
          </Link>
        </Card>
      </div>
    );
  }

  const data = overviewQuery.data;

  return (
    <div className="min-h-screen bg-[#F4F5F7] text-zinc-900">
      <header className="border-b border-white/10 bg-[#171614] px-6 py-4 text-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="flex h-9 w-9 items-center justify-center rounded-md bg-[#2E332F]">
              <ShieldCheck className="h-5 w-5 text-[#C84B31]" />
            </span>
            <div>
              <h1 className="text-lg font-bold">DineOS Platform Super Admin</h1>
              <p className="text-xs text-[#94A3B8]">Techmasters Innovations Pvt Ltd • Tenant Governance &amp; Monitoring</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Link
              href="/admin/database"
              className="inline-flex items-center gap-1.5 rounded-md border border-[#C84B31]/50 bg-[#C84B31]/15 px-3 py-1.5 text-xs font-semibold text-[#FDBA74] hover:bg-[#C84B31]/25"
            >
              <Database className="h-3.5 w-3.5" /> Database Portal
            </Link>
            <Link href="/" className="rounded-md border border-[#1E293B] px-3 py-1.5 text-xs font-semibold hover:bg-[#2E332F]">
              Home
            </Link>
            <Button variant="outline" size="sm" onClick={handleLogout}>
              <LogOut className="h-4 w-4" /> Sign Out
            </Button>
          </div>
        </div>
      </header>

      <div className="border-b border-[#E4DFD5] bg-white px-6">
        <div className="mx-auto flex max-w-7xl gap-2 overflow-x-auto py-2.5 text-xs font-semibold">
          {[
            { id: "overview", label: "Overview & Restaurants", icon: Building2 },
            { id: "incidents", label: `Technical Incidents (${data?.open_incidents ?? 0})`, icon: AlertTriangle },
            { id: "support", label: `Support Tickets (${data?.open_support_tickets ?? 0})`, icon: LifeBuoy },
            { id: "plans", label: "Subscriptions", icon: CreditCard },
            { id: "health", label: "System Health", icon: Activity },
            { id: "audit", label: "Audit Logs", icon: ShieldCheck },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                onClick={() => setTab(item.id as typeof tab)}
                className={`inline-flex shrink-0 items-center gap-1.5 rounded-md px-3 py-1.5 transition-colors ${
                  tab === item.id ? "bg-[#171614] text-white" : "text-[#615D56] hover:bg-[#F7F4EE] hover:text-[#171614]"
                }`}
              >
                <Icon className="h-3.5 w-3.5" /> {item.label}
              </button>
            );
          })}
        </div>
      </div>

      <main className="mx-auto max-w-7xl space-y-6 p-6 animate-fade-up">
        {notice && <Alert type={notice.type} message={notice.message} />}

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-6">
          <Card className="p-4 border-t-4 border-t-[#171614]">
            <div className="text-xs text-[#615D56]">Restaurants</div>
            <strong className="text-2xl tabular-nums">{data?.total_restaurants ?? 0}</strong>
            <div className="mt-1 text-[11px] text-[#615D56]">
              {data?.active_restaurants ?? 0} Active • {data?.pending_restaurants ?? 0} Trial • {data?.suspended_restaurants ?? 0} Susp.
            </div>
          </Card>
          <Card className="p-4 border-t-4 border-t-[#059669]">
            <div className="text-xs text-[#615D56]">Staff Accounts</div>
            <strong className="text-2xl tabular-nums">{data?.total_staff ?? 0}</strong>
            <div className="mt-1 text-[11px] text-[#615D56]">
              {data?.staff_by_role?.WAITER ?? 0} Waiter • {data?.staff_by_role?.KITCHEN ?? 0} Kitchen
            </div>
          </Card>
          <Card className="p-4 border-t-4 border-t-[#C84B31]">
            <div className="text-xs text-[#615D56]">Total Orders</div>
            <strong className="text-2xl tabular-nums">{data?.total_orders ?? 0}</strong>
            <div className="mt-1 text-[11px] text-[#615D56]">{data?.total_payments ?? 0} captured payments</div>
          </Card>
          <Card className="p-4 border-t-4 border-t-[#059669]">
            <div className="text-xs text-[#615D56]">Platform MRR</div>
            <strong className="text-2xl tabular-nums text-[#059669]">₹{(data?.platform_mrr ?? 0).toFixed(2)}</strong>
          </Card>
          <Card className={`p-4 border-t-4 ${(data?.critical_incidents ?? 0) > 0 ? "border-t-[#DC2626]" : "border-t-[#0284C7]"}`}>
            <div className="text-xs text-[#615D56]">Open Incidents</div>
            <strong className="text-2xl tabular-nums">{data?.open_incidents ?? 0}</strong>
            <div className="mt-1 text-[11px] text-[#DC2626]">{data?.critical_incidents ?? 0} Critical</div>
          </Card>
          <Card className="p-4 border-t-4 border-t-[#D49A42]">
            <div className="text-xs text-[#615D56]">Support Tickets</div>
            <strong className="text-2xl tabular-nums">{data?.open_support_tickets ?? 0}</strong>
            <div className="mt-1 text-[11px] text-[#615D56]">{data?.affected_restaurants ?? 0} affected tenants</div>
          </Card>
        </div>

        {tab === "overview" && (
          <Card>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold">Registered Restaurants</h2>
                <p className="text-xs text-[#615D56]">Search by permanent Restaurant ID (e.g. DINE-REST-000001), name, or email.</p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <div className="relative">
                  <Search className="absolute left-3 top-2.5 h-4 w-4 text-[#615D56]" />
                  <input
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Search DINE-REST-000001 or name..."
                    className="h-9 w-64 rounded-md border border-[#CBD5E1] pl-9 pr-3 text-sm"
                  />
                </div>
                <select
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                  className="h-9 rounded-md border border-[#CBD5E1] bg-white px-2.5 text-sm"
                >
                  <option value="ALL">All Statuses</option>
                  <option value="ACTIVE">Active</option>
                  <option value="TRIAL">Trial</option>
                  <option value="SUSPENDED">Suspended</option>
                </select>
              </div>
            </div>
            {!data?.restaurants.length ? (
              <EmptyState title="No restaurants found" description="Try clearing your search or onboarding a restaurant." />
            ) : (
              <div className="space-y-2.5">
                {data.restaurants.map((r) => (
                  <div key={r.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#E4DFD5] p-3.5 text-sm hover:border-[#C84B31]/40">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-[#171614] px-2 py-0.5 font-mono text-xs font-semibold text-white">
                          {r.restaurant_code || "PENDING-ID"}
                        </span>
                        <span className="font-semibold">{r.name}</span>
                        <Badge tone={r.status === "ACTIVE" ? "success" : r.status === "SUSPENDED" ? "error" : "warning"}>
                          {r.status}
                        </Badge>
                      </div>
                      <div className="mt-1 text-xs text-[#615D56]">
                        {r.email} • {r.branch_count} branches • Registered {new Date(r.created_at).toLocaleDateString()}
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      {data.plans.length > 0 && (
                        <select
                          defaultValue=""
                          onChange={(e) => {
                            if (e.target.value) {
                              assignPlan.mutate({ restaurantId: r.id, planId: e.target.value });
                              e.target.value = "";
                            }
                          }}
                          className="h-8 rounded-md border border-[#CBD5E1] bg-white px-2 text-xs font-medium"
                        >
                          <option value="">Assign Plan...</option>
                          {data.plans.map((p) => (
                            <option key={p.id} value={p.id}>
                              {p.name} (₹{p.monthly_price}/mo)
                            </option>
                          ))}
                        </select>
                      )}
                      <Link
                        href={`/admin/${r.id}`}
                        className="inline-flex items-center gap-1 rounded-md border border-[#E4DFD5] bg-[#F7F4EE] px-3 py-1.5 text-xs font-semibold hover:bg-[#E4DFD5]"
                      >
                        360° Profile <ExternalLink className="h-3.5 w-3.5" />
                      </Link>
                      {r.status !== "ACTIVE" && (
                        <Button variant="olive" size="sm" onClick={() => updateStatus.mutate({ id: r.id, status: "ACTIVE" })}>
                          Approve
                        </Button>
                      )}
                      {r.status !== "SUSPENDED" && (
                        <Button variant="danger" size="sm" onClick={() => updateStatus.mutate({ id: r.id, status: "SUSPENDED" })}>
                          Suspend
                        </Button>
                      )}
                      <Button
                        variant="outline"
                        size="sm"
                        className="border-[#FECACA] text-[#DC2626] hover:bg-[#FEF2F2]"
                        onClick={() => setConfirmDelete({ id: r.id, name: r.name, restaurant_code: r.restaurant_code })}
                      >
                        <Trash2 className="h-3.5 w-3.5" /> Delete
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        )}

        {tab === "incidents" && (
          <Card>
            <h2 className="mb-3 text-base font-semibold">Technical Incidents &amp; Auto-Detected Failures</h2>
            {!incidentsQuery.data?.length ? (
              <EmptyState title="No incidents recorded" description="Automatic API, KDS, Waiter, and payment failures appear here grouped by fingerprint." />
            ) : (
              <div className="space-y-3">
                {incidentsQuery.data.map((inc) => (
                  <div key={inc.id} className="rounded-lg border border-[#E4DFD5] p-4 text-sm">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-bold text-[#DC2626]">{inc.incident_code}</span>
                        <strong>{inc.restaurant_name}</strong>
                        {inc.restaurant_code && <span className="font-mono text-xs text-[#615D56]">({inc.restaurant_code})</span>}
                        <Badge tone={inc.severity === "CRITICAL" ? "error" : "warning"}>{inc.severity}</Badge>
                        <Badge tone={inc.status === "RESOLVED" || inc.status === "CLOSED" ? "success" : "info"}>{inc.status}</Badge>
                      </div>
                      <span className="text-xs text-[#615D56]">Occurrences: <strong>{inc.frequency}</strong></span>
                    </div>
                    <p className="mt-1.5 text-xs text-[#171614]">[{inc.affected_module}] {inc.description}</p>
                    {inc.resolution_notes && <p className="mt-1 text-xs text-[#059669]">Resolution: {inc.resolution_notes}</p>}
                    {inc.status !== "RESOLVED" && inc.status !== "CLOSED" && (
                      <div className="mt-3 flex flex-wrap gap-2">
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => resolveIncident.mutate({ id: inc.id, status: "INVESTIGATING" })}
                        >
                          Mark Investigating
                        </Button>
                        <Button
                          size="sm"
                          variant="olive"
                          onClick={() =>
                            resolveIncident.mutate({
                              id: inc.id,
                              status: "RESOLVED",
                              resolution_notes: "Verified and resolved by Platform Engineering.",
                            })
                          }
                        >
                          Mark Resolved
                        </Button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </Card>
        )}

        {tab === "support" && (
          <Card>
            <h2 className="mb-3 text-base font-semibold">Restaurant Support Tickets</h2>
            {!ticketsQuery.data?.length ? (
              <EmptyState title="No support tickets" description="Tickets opened by restaurant owners appear here." />
            ) : (
              <div className="space-y-3">
                {ticketsQuery.data.map((t) => (
                  <div key={t.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#E4DFD5] p-3.5 text-sm">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-bold">{t.ticket_code}</span>
                        <strong>{t.subject}</strong>
                        <Badge tone={t.status === "RESOLVED" || t.status === "CLOSED" ? "success" : "warning"}>{t.status}</Badge>
                      </div>
                      <div className="mt-1 text-xs text-[#615D56]">
                        {t.restaurant_name} ({t.restaurant_code || "N/A"}) • {t.category} • Priority {t.priority}
                      </div>
                    </div>
                    <div className="flex gap-2">
                      {t.status !== "IN_PROGRESS" && t.status !== "RESOLVED" && (
                        <Button size="sm" variant="outline" onClick={() => updateTicketStatus.mutate({ id: t.id, status: "IN_PROGRESS" })}>
                          In Progress
                        </Button>
                      )}
                      {t.status !== "RESOLVED" && (
                        <Button size="sm" variant="olive" onClick={() => updateTicketStatus.mutate({ id: t.id, status: "RESOLVED" })}>
                          Resolve
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        )}

        {tab === "plans" && (
          <Card>
            <h2 className="mb-3 text-base font-semibold">Subscription Plans</h2>
            <form onSubmit={(e) => { e.preventDefault(); createPlan.mutate(); }} className="mb-4 flex flex-wrap gap-2">
              <input value={planName} onChange={(e) => setPlanName(e.target.value)} placeholder="Plan name (e.g. DineOS All-Access)" required className="h-9 flex-1 rounded-md border border-[#CBD5E1] px-3 text-sm" />
              <input type="number" value={planPrice} onChange={(e) => setPlanPrice(e.target.value)} placeholder="₹/mo" required className="h-9 w-28 rounded-md border border-[#CBD5E1] px-3 text-sm" />
              <Button type="submit" size="sm" loading={createPlan.isPending}>Add Plan</Button>
            </form>
            <div className="space-y-2 text-sm">
              {data?.plans.map((p) => (
                <div key={p.id} className="flex justify-between rounded-md bg-[#F7F4EE] px-3.5 py-2.5">
                  <div>
                    <strong>{p.name}</strong>
                    <span className="ml-2 text-xs text-[#615D56]">Up to {p.max_branches} branches • {p.max_tables} tables</span>
                  </div>
                  <span className="font-semibold tabular-nums">₹{p.monthly_price.toFixed(2)}/mo</span>
                </div>
              ))}
            </div>
          </Card>
        )}

        {tab === "health" && (
          <div className="grid gap-4 sm:grid-cols-3">
            <Card>
              <div className="text-xs text-[#615D56]">Database Status</div>
              <strong className="mt-1 block text-xl text-[#059669]">{healthQuery.data?.database.status ?? "CHECKING"}</strong>
              <span className="text-xs text-[#615D56]">Latency: {healthQuery.data?.database.latency_ms ?? 0} ms</span>
            </Card>
            <Card>
              <div className="text-xs text-[#615D56]">API Gateway</div>
              <strong className="mt-1 block text-xl text-[#059669]">{healthQuery.data?.api.status ?? "CHECKING"}</strong>
            </Card>
            <Card>
              <div className="text-xs text-[#615D56]">Active Incidents</div>
              <strong className="mt-1 block text-xl">{healthQuery.data?.open_incidents ?? 0}</strong>
            </Card>
          </div>
        )}

        {tab === "audit" && (
          <Card>
            <h2 className="mb-3 text-base font-semibold">Recent Immutable Platform Audit Logs</h2>
            <ul className="divide-y divide-[#E4DFD5] text-xs font-mono text-[#615D56]">
              {data?.audit_logs.map((a) => (
                <li key={a.id} className="flex justify-between py-2">
                  <span>{a.action} • {a.resource_type}</span>
                  <span>{new Date(a.created_at).toLocaleString()}</span>
                </li>
              ))}
            </ul>
          </Card>
        )}
      </main>

      {confirmDelete && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-[2px] p-4">
          <Card className="w-full max-w-md animate-pop-in">
            <h3 className="text-base font-bold text-[#DC2626]">Delete Restaurant?</h3>
            <p className="mt-2 text-sm text-[#615D56]">
              Are you sure you want to permanently delete <strong>{confirmDelete.name}</strong>{" "}
              {confirmDelete.restaurant_code ? `(${confirmDelete.restaurant_code})` : ""}? This removes the restaurant from active tenants while preserving the deletion audit log.
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="outline" size="sm" onClick={() => setConfirmDelete(null)}>
                Cancel
              </Button>
              <Button
                variant="danger"
                size="sm"
                loading={deleteRestaurant.isPending}
                onClick={() => deleteRestaurant.mutate(confirmDelete.id)}
              >
                <Trash2 className="h-3.5 w-3.5" /> Confirm Delete
              </Button>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
