"use client";

import { use, useState } from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Download, ShieldAlert } from "lucide-react";
import { Badge, Card, EmptyState } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { useAuthStore } from "@/stores/auth";

interface RestaurantProfile {
  restaurant: {
    id: string;
    restaurant_code: string | null;
    name: string;
    email: string;
    phone: string | null;
    gstin: string | null;
    status: string;
    created_at: string;
    subscription: { plan_name: string; monthly_price: number; status: string } | null;
    branches: { id: string; name: string; code: string; city: string | null }[];
  };
  accounts: {
    id: string;
    staff_code: string | null;
    full_name: string;
    email: string;
    role: string;
    is_active: boolean;
    last_login_at: string | null;
    created_at: string;
  }[];
  account_history: { id: string; event_type: string; created_at: string }[];
  operations: {
    total_tables: number;
    active_sessions: number;
    qr_codes_generated: number;
    menu_items: number;
    active_orders: number;
    completed_orders: number;
    cancelled_orders: number;
    kitchen_tickets: number;
  };
  financials: {
    total_collected: number;
    payments: { id: string; method: string; amount: number; status: string; created_at: string }[];
    invoices: { id: string; invoice_number: string; total_amount: number; payment_status: string; created_at: string }[];
  };
  incidents: {
    id: string;
    incident_code: string;
    affected_module: string;
    description: string;
    severity: string;
    status: string;
    frequency: number;
    last_seen_at: string;
  }[];
  support_tickets: {
    id: string;
    ticket_code: string;
    subject: string;
    priority: string;
    status: string;
    created_at: string;
  }[];
  activity_timeline: {
    id: string;
    event_code: string;
    category: string;
    severity: string;
    description: string;
    actor_account_ref: string | null;
    related_ref: string | null;
    created_at: string;
  }[];
  audit_logs: { id: string; action: string; resource_type: string; created_at: string }[];
}

export default function AdminRestaurantProfilePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const queryClient = useQueryClient();
  const { user, accessToken } = useAuthStore();
  const [section, setSection] = useState<"overview" | "accounts" | "financials" | "timeline" | "incidents" | "audit">("overview");
  const [catFilter, setCatFilter] = useState("ALL");

  const cachedOverview = queryClient.getQueryData<{
    restaurants?: { id: string; name: string; restaurant_code: string | null; status: string }[];
  }>(["admin-overview"]);
  const cachedRest = cachedOverview?.restaurants?.find((r) => r.id === id);

  const profileQuery = useQuery({
    queryKey: ["admin-restaurant-profile", id],
    queryFn: () => apiFetch<RestaurantProfile>(`/admin/restaurants/${id}/profile`),
    enabled: Boolean(user && user.role === "SUPER_ADMIN"),
  });

  if (!user || user.role !== "SUPER_ADMIN") {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F7F4EE] p-6">
        <Card className="max-w-md text-center">
          <ShieldAlert className="mx-auto h-8 w-8 text-[#DC2626]" />
          <h1 className="mt-3 text-lg font-semibold">Super Admin Access Required</h1>
          <Link href="/login" className="mt-4 inline-block rounded-md bg-[#171614] px-4 py-2 text-sm font-semibold text-white">
            Sign In
          </Link>
        </Card>
      </div>
    );
  }

  const p = profileQuery.data;
  const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

  const exportCsv = async () => {
    const res = await fetch(`${apiUrl}/admin/restaurants/${id}/activity/export.csv`, {
      headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${p?.restaurant.restaurant_code || id}-activity.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const filteredTimeline = (p?.activity_timeline ?? []).filter(
    (e) => catFilter === "ALL" || e.category === catFilter,
  );

  return (
    <div className="min-h-screen bg-[#F7F4EE] text-[#171614]">
      <header className="border-b border-[#1E293B] bg-[#171614] px-6 py-4 text-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
          <div>
            <Link href="/admin" className="inline-flex items-center gap-1 text-xs text-[#94A3B8] hover:text-white">
              <ArrowLeft className="h-3.5 w-3.5" /> Back to Platform Super Admin
            </Link>
            <div className="mt-1 flex items-center gap-2.5">
              <h1 className="text-xl font-bold">{p?.restaurant.name ?? cachedRest?.name ?? "Loading Restaurant..."}</h1>
              {(p?.restaurant.restaurant_code ?? cachedRest?.restaurant_code) && (
                <span className="rounded bg-[#C84B31] px-2 py-0.5 font-mono text-xs font-bold text-white">
                  {p?.restaurant.restaurant_code ?? cachedRest?.restaurant_code}
                </span>
              )}
              {(p?.restaurant.status ?? cachedRest?.status) && (
                <Badge tone={(p?.restaurant.status ?? cachedRest?.status) === "ACTIVE" ? "success" : (p?.restaurant.status ?? cachedRest?.status) === "SUSPENDED" ? "error" : "warning"}>
                  {p?.restaurant.status ?? cachedRest?.status}
                </Badge>
              )}
            </div>
          </div>
          <button
            onClick={exportCsv}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#1E293B] bg-[#2E332F] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#1E293B]"
          >
            <Download className="h-3.5 w-3.5" /> Export Activity CSV
          </button>
        </div>
      </header>

      <div className="border-b border-[#E4DFD5] bg-white px-6">
        <div className="mx-auto flex max-w-7xl gap-2 overflow-x-auto py-2.5 text-xs font-semibold">
          {[
            { id: "overview", label: "Overview & Operations" },
            { id: "accounts", label: `Accounts (${p?.accounts.length ?? 0})` },
            { id: "financials", label: "Financial Records" },
            { id: "timeline", label: "Activity Timeline (Day 1 → Now)" },
            { id: "incidents", label: `Incidents & Support (${(p?.incidents.length ?? 0) + (p?.support_tickets.length ?? 0)})` },
            { id: "audit", label: "Audit Logs" },
          ].map((t) => (
            <button
              key={t.id}
              onClick={() => setSection(t.id as typeof section)}
              className={`shrink-0 rounded-md px-3 py-1.5 ${
                section === t.id ? "bg-[#171614] text-white" : "text-[#615D56] hover:bg-[#F7F4EE]"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      <main className="mx-auto max-w-7xl space-y-6 p-6 animate-fade-up">
        {p && section === "overview" && (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Card><div className="text-xs text-[#615D56]">Tables / Active Sessions</div><strong className="text-2xl tabular-nums">{p.operations.total_tables} / {p.operations.active_sessions}</strong></Card>
              <Card><div className="text-xs text-[#615D56]">Menu Items / QRs</div><strong className="text-2xl tabular-nums">{p.operations.menu_items} / {p.operations.qr_codes_generated}</strong></Card>
              <Card><div className="text-xs text-[#615D56]">Completed / Active Orders</div><strong className="text-2xl tabular-nums">{p.operations.completed_orders} / {p.operations.active_orders}</strong></Card>
              <Card><div className="text-xs text-[#615D56]">Total Revenue Collected</div><strong className="text-2xl tabular-nums text-[#059669]">₹{p.financials.total_collected.toFixed(2)}</strong></Card>
            </div>
            <Card>
              <h2 className="mb-3 text-base font-semibold">Restaurant Information</h2>
              <div className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
                <div><span className="text-xs text-[#615D56]">Permanent ID</span><div className="font-mono font-bold">{p.restaurant.restaurant_code}</div></div>
                <div><span className="text-xs text-[#615D56]">Email</span><div>{p.restaurant.email}</div></div>
                <div><span className="text-xs text-[#615D56]">Registered</span><div>{new Date(p.restaurant.created_at).toLocaleString()}</div></div>
                <div><span className="text-xs text-[#615D56]">Branches</span><div>{p.restaurant.branches.map((b) => `${b.name} (${b.code})`).join(", ")}</div></div>
                <div><span className="text-xs text-[#615D56]">Subscription</span><div>{p.restaurant.subscription ? `${p.restaurant.subscription.plan_name} (₹${p.restaurant.subscription.monthly_price}/mo)` : "Trial / Unassigned"}</div></div>
              </div>
            </Card>
          </div>
        )}

        {p && section === "accounts" && (
          <Card>
            <h2 className="mb-3 text-base font-semibold">Staff Accounts (Secrets &amp; Passwords Never Exposed)</h2>
            <div className="space-y-2">
              {p.accounts.map((a) => (
                <div key={a.id} className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#E4DFD5] p-3 text-sm">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="rounded bg-[#E4DFD5] px-2 py-0.5 font-mono text-xs font-bold">{a.staff_code || "STF"}</span>
                      <strong>{a.full_name}</strong>
                      <Badge tone="info">{a.role}</Badge>
                      <Badge tone={a.is_active ? "success" : "error"}>{a.is_active ? "Active" : "Suspended"}</Badge>
                    </div>
                    <div className="mt-1 text-xs text-[#615D56]">
                      {a.email} • Created {new Date(a.created_at).toLocaleDateString()} • Last login: {a.last_login_at ? new Date(a.last_login_at).toLocaleString() : "Never"}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </Card>
        )}

        {p && section === "financials" && (
          <Card>
            <h2 className="mb-3 text-base font-semibold">Invoices &amp; Payments (Total Collected: ₹{p.financials.total_collected.toFixed(2)})</h2>
            {!p.financials.invoices.length ? (
              <EmptyState title="No invoices yet" description="Bills generated by Waiter or POS appear here." />
            ) : (
              <div className="space-y-2 text-sm">
                {p.financials.invoices.map((inv) => (
                  <div key={inv.id} className="flex justify-between rounded border border-[#E4DFD5] px-3 py-2">
                    <span className="font-mono font-semibold">{inv.invoice_number}</span>
                    <span>{inv.payment_status} • ₹{inv.total_amount.toFixed(2)}</span>
                  </div>
                ))}
              </div>
            )}
          </Card>
        )}

        {p && section === "timeline" && (
          <Card>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-base font-semibold">Complete Restaurant Activity Timeline</h2>
              <select
                value={catFilter}
                onChange={(e) => setCatFilter(e.target.value)}
                className="h-9 rounded-md border border-[#CBD5E1] bg-white px-2.5 text-xs font-semibold"
              >
                <option value="ALL">All Categories</option>
                <option value="REGISTRATION">Registration</option>
                <option value="STAFF">Staff</option>
                <option value="TECHNICAL">Technical</option>
                <option value="RESOLUTION">Resolution</option>
                <option value="SUPPORT">Support</option>
                <option value="ADMIN">Admin</option>
              </select>
            </div>
            {!filteredTimeline.length ? (
              <EmptyState title="No timeline events" description="Lifecycle events from Day 1 appear here." />
            ) : (
              <div className="space-y-2.5">
                {filteredTimeline.map((e) => (
                  <div key={e.id} className="rounded-md border border-[#E4DFD5] bg-[#F7F4EE] p-3 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono font-bold text-[#C84B31]">{e.event_code}</span>
                        <Badge tone={e.severity === "CRITICAL" ? "error" : "info"}>{e.category}</Badge>
                      </div>
                      <span className="text-[#615D56]">{new Date(e.created_at).toLocaleString()}</span>
                    </div>
                    <p className="mt-1 text-sm text-[#171614]">{e.description}</p>
                  </div>
                ))}
              </div>
            )}
          </Card>
        )}

        {p && section === "incidents" && (
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <h2 className="mb-3 text-base font-semibold">Technical Incidents</h2>
              {!p.incidents.length ? (
                <EmptyState title="No technical incidents" description="Detected failures for this restaurant appear here." />
              ) : (
                <div className="space-y-2 text-xs">
                  {p.incidents.map((inc) => (
                    <div key={inc.id} className="rounded border border-[#E4DFD5] p-3">
                      <div className="flex justify-between font-semibold">
                        <span>{inc.incident_code} • {inc.affected_module}</span>
                        <Badge tone={inc.status === "RESOLVED" ? "success" : "error"}>{inc.status}</Badge>
                      </div>
                      <p className="mt-1 text-[#615D56]">{inc.description} (x{inc.frequency})</p>
                    </div>
                  ))}
                </div>
              )}
            </Card>
            <Card>
              <h2 className="mb-3 text-base font-semibold">Support Tickets</h2>
              {!p.support_tickets.length ? (
                <EmptyState title="No support tickets" description="Support requests from this restaurant appear here." />
              ) : (
                <div className="space-y-2 text-xs">
                  {p.support_tickets.map((t) => (
                    <div key={t.id} className="rounded border border-[#E4DFD5] p-3">
                      <div className="flex justify-between font-semibold">
                        <span>{t.ticket_code} • {t.subject}</span>
                        <Badge tone="info">{t.status}</Badge>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>
        )}

        {p && section === "audit" && (
          <Card>
            <h2 className="mb-3 text-base font-semibold">Immutable Audit Logs</h2>
            <ul className="divide-y divide-[#E4DFD5] font-mono text-xs text-[#615D56]">
              {p.audit_logs.map((lg) => (
                <li key={lg.id} className="flex justify-between py-2">
                  <span>{lg.action} • {lg.resource_type}</span>
                  <span>{new Date(lg.created_at).toLocaleString()}</span>
                </li>
              ))}
            </ul>
          </Card>
        )}
      </main>
    </div>
  );
}
