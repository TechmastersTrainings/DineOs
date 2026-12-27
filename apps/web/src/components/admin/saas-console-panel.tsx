"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Building2,
  IndianRupee,
  Layers,
  MessageSquare,
  Plus,
  RefreshCw,
  ShieldAlert,
  TrendingUp,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { CardModal, SquareActionCard } from "@/components/ui/square-card";
import { apiRequest } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";

interface PlatformMetrics {
  total_restaurants: number;
  active_restaurants: number;
  suspended_restaurants: number;
  trial_subscriptions: number;
  active_subscriptions: number;
  expired_subscriptions: number;
  mrr: string;
  arr: string;
  total_platform_revenue: string;
  open_support_tickets: number;
}

interface PlanRecord {
  id: string;
  code: string;
  name: string;
  monthly_price: string;
  annual_price: string;
  max_branches: number;
  max_users: number;
  trial_days: number;
  is_active: boolean;
}

interface TicketRecord {
  id: string;
  ticket_number: string;
  subject: string;
  priority: string;
  status: string;
  created_at: string;
}

interface AuditLogRecord {
  id: string;
  action: string;
  resource_type: string;
  actor_role: string | null;
  ip_address: string | null;
  created_at: string;
}

export function SaasConsolePanel() {
  const { accessToken } = useAuth();
  const [metrics, setMetrics] = useState<PlatformMetrics | null>(null);
  const [plans, setPlans] = useState<PlanRecord[]>([]);
  const [tickets, setTickets] = useState<TicketRecord[]>([]);
  const [logs, setLogs] = useState<AuditLogRecord[]>([]);
  const [notice, setNotice] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [modal, setModal] = useState<null | "add_plan" | "plans" | "tickets" | "logs">(null);

  // Create Plan form
  const [planCode, setPlanCode] = useState("");
  const [planName, setPlanName] = useState("");
  const [monthlyPrice, setMonthlyPrice] = useState("2499");
  const [annualPrice, setAnnualPrice] = useState("24990");
  const [maxBranches, setMaxBranches] = useState("3");
  const [maxUsers, setMaxUsers] = useState("25");

  const loadAll = useCallback(async () => {
    if (!accessToken) return;
    try {
      const [m, p, t, l] = await Promise.all([
        apiRequest<PlatformMetrics>("/admin/saas/metrics", { accessToken }),
        apiRequest<PlanRecord[]>("/admin/saas/plans", { accessToken }),
        apiRequest<TicketRecord[]>("/admin/saas/tickets", { accessToken }),
        apiRequest<AuditLogRecord[]>("/admin/saas/audit-logs?limit=25", { accessToken }),
      ]);
      setMetrics(m);
      setPlans(p);
      setTickets(t);
      setLogs(l);
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to load SaaS metrics.",
      });
    }
  }, [accessToken]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleCreatePlan = async (e: FormEvent) => {
    e.preventDefault();
    if (!accessToken) return;
    setNotice(null);
    try {
      await apiRequest<PlanRecord>("/admin/saas/plans", {
        method: "POST",
        accessToken,
        body: JSON.stringify({
          code: planCode.trim().toUpperCase(),
          name: planName.trim(),
          monthly_price: monthlyPrice,
          annual_price: annualPrice,
          max_branches: Number(maxBranches),
          max_users: Number(maxUsers),
          trial_days: 14,
          feature_flags: { ai_assistant: true, automation_engine: true },
        }),
      });
      setPlanCode("");
      setPlanName("");
      setModal(null);
      setNotice({ type: "success", text: "Subscription plan created." });
      await loadAll();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Could not create plan.",
      });
    }
  };

  const handleResolveTicket = async (ticketId: string) => {
    if (!accessToken) return;
    setNotice(null);
    try {
      await apiRequest(`/admin/saas/tickets/${ticketId}`, {
        method: "PATCH",
        accessToken,
        body: JSON.stringify({
          status: "RESOLVED",
          resolution_note: "Resolved by Techmasters Super Admin.",
        }),
      });
      setNotice({ type: "success", text: "Ticket marked resolved." });
      await loadAll();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to resolve ticket.",
      });
    }
  };

  return (
    <div className="space-y-5">
      {notice ? (
        <div
          role={notice.type === "error" ? "alert" : "status"}
          className={`rounded-md border px-4 py-3 text-sm ${
            notice.type === "error"
              ? "border-red-200 bg-red-50 text-red-700"
              : "border-green-200 bg-green-50 text-green-800"
          }`}
        >
          {notice.text}
        </div>
      ) : null}

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
        <SquareActionCard
          icon={Plus}
          title="Add Plan"
          subtitle="Create pricing tier"
          dashed
          onClick={() => setModal("add_plan")}
        />
        <SquareActionCard
          icon={TrendingUp}
          title="MRR / ARR"
          subtitle={metrics ? `₹${metrics.mrr}/mo` : "Loading..."}
          badge={metrics ? `ARR ₹${metrics.arr}` : undefined}
          onClick={() => void loadAll()}
        />
        <SquareActionCard
          icon={IndianRupee}
          title="Revenue"
          subtitle={metrics ? `₹${metrics.total_platform_revenue}` : "Loading..."}
          onClick={() => void loadAll()}
        />
        <SquareActionCard
          icon={Building2}
          title="Restaurants"
          subtitle={
            metrics
              ? `${metrics.active_restaurants} / ${metrics.total_restaurants} active`
              : "Loading..."
          }
          onClick={() => void loadAll()}
        />
        <SquareActionCard
          icon={Layers}
          title="Plans"
          subtitle={`${plans.length} configured`}
          onClick={() => setModal("plans")}
        />
        <SquareActionCard
          icon={MessageSquare}
          title="Support Tickets"
          subtitle={`${metrics?.open_support_tickets ?? 0} open`}
          onClick={() => setModal("tickets")}
        />
        <SquareActionCard
          icon={ShieldAlert}
          title="Audit Logs"
          subtitle={`${logs.length} recent events`}
          onClick={() => setModal("logs")}
        />
        <SquareActionCard
          icon={RefreshCw}
          title="Refresh"
          subtitle="Reload live KPIs"
          onClick={() => void loadAll()}
        />
      </div>

      <CardModal
        open={modal === "add_plan"}
        title="Create Subscription Plan"
        onClose={() => setModal(null)}
      >
        <form onSubmit={handleCreatePlan} className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <input
              required
              placeholder="Code (e.g. GROWTH)"
              value={planCode}
              onChange={(e) => setPlanCode(e.target.value)}
              className="h-10 rounded-md border border-brand-border bg-white px-3 text-sm"
            />
            <input
              required
              placeholder="Plan Name"
              value={planName}
              onChange={(e) => setPlanName(e.target.value)}
              className="h-10 rounded-md border border-brand-border bg-white px-3 text-sm"
            />
            <input
              required
              type="number"
              min="0"
              placeholder="Monthly Price (₹)"
              value={monthlyPrice}
              onChange={(e) => setMonthlyPrice(e.target.value)}
              className="h-10 rounded-md border border-brand-border bg-white px-3 text-sm"
            />
            <input
              required
              type="number"
              min="0"
              placeholder="Annual Price (₹)"
              value={annualPrice}
              onChange={(e) => setAnnualPrice(e.target.value)}
              className="h-10 rounded-md border border-brand-border bg-white px-3 text-sm"
            />
            <input
              required
              type="number"
              min="1"
              placeholder="Max Branches"
              value={maxBranches}
              onChange={(e) => setMaxBranches(e.target.value)}
              className="h-10 rounded-md border border-brand-border bg-white px-3 text-sm"
            />
            <input
              required
              type="number"
              min="1"
              placeholder="Max Users"
              value={maxUsers}
              onChange={(e) => setMaxUsers(e.target.value)}
              className="h-10 rounded-md border border-brand-border bg-white px-3 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setModal(null)}>
              Cancel
            </Button>
            <Button type="submit">Add Plan</Button>
          </div>
        </form>
      </CardModal>

      <CardModal
        open={modal === "plans"}
        title={`Subscription Plans (${plans.length})`}
        onClose={() => setModal(null)}
      >
        {plans.length === 0 ? (
          <p className="text-sm text-brand-muted">No plans created yet.</p>
        ) : (
          <div className="space-y-2">
            {plans.map((p) => (
              <div
                key={p.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-brand-border bg-brand-surface px-3 py-2 text-sm"
              >
                <div>
                  <span className="font-semibold text-brand-navy">{p.name}</span>{" "}
                  <span className="text-xs text-brand-muted">({p.code})</span>
                </div>
                <span className="text-xs text-brand-muted">
                  ₹{p.monthly_price}/mo • {p.max_branches} branches • {p.max_users} users
                </span>
              </div>
            ))}
          </div>
        )}
      </CardModal>

      <CardModal
        open={modal === "tickets"}
        title={`Support Tickets (${tickets.length})`}
        onClose={() => setModal(null)}
        maxWidthClass="max-w-2xl"
      >
        {tickets.length === 0 ? (
          <p className="text-sm text-brand-muted">No support tickets filed.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[480px] text-left text-sm">
              <thead className="border-b border-brand-border text-xs uppercase text-brand-muted">
                <tr>
                  <th className="py-2 pr-3">Ticket</th>
                  <th className="py-2 pr-3">Subject</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-brand-border">
                {tickets.map((t) => (
                  <tr key={t.id}>
                    <td className="py-2 pr-3 font-medium text-brand-navy">{t.ticket_number}</td>
                    <td className="py-2 pr-3 text-brand-navy">{t.subject}</td>
                    <td className="py-2 pr-3 text-xs font-medium text-brand-navy">{t.status}</td>
                    <td className="py-2 text-right">
                      {t.status !== "RESOLVED" && t.status !== "CLOSED" ? (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => void handleResolveTicket(t.id)}
                        >
                          Resolve
                        </Button>
                      ) : (
                        <span className="text-xs text-brand-muted">Closed</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardModal>

      <CardModal
        open={modal === "logs"}
        title="Recent Security & Audit Logs"
        onClose={() => setModal(null)}
        maxWidthClass="max-w-2xl"
      >
        {logs.length === 0 ? (
          <p className="text-sm text-brand-muted">No audit events recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[500px] text-left text-xs">
              <thead className="border-b border-brand-border uppercase text-brand-muted">
                <tr>
                  <th className="py-2 pr-3">Action</th>
                  <th className="py-2 pr-3">Resource</th>
                  <th className="py-2 pr-3">Role</th>
                  <th className="py-2">Time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-brand-border">
                {logs.map((l) => (
                  <tr key={l.id}>
                    <td className="py-2 pr-3 font-medium text-brand-navy">{l.action}</td>
                    <td className="py-2 pr-3 text-brand-muted">{l.resource_type}</td>
                    <td className="py-2 pr-3 text-brand-muted">{l.actor_role ?? "SYSTEM"}</td>
                    <td className="py-2 text-brand-muted">
                      {new Date(l.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardModal>
    </div>
  );
}
