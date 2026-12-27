"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  CheckCircle2,
  History,
  MonitorSmartphone,
  RefreshCw,
  ShieldAlert,
  UserPlus,
  Users,
} from "lucide-react";
import type { UserRole } from "@dineos/shared";
import { Button } from "@/components/ui/button";
import { CardModal, SquareActionCard } from "@/components/ui/square-card";
import {
  apiRequest,
  type BranchRecord,
  type LoginHistoryRecord,
  type SessionRecord,
  type UserProfile,
} from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";

export function SecurityPanels({ showUserManagement }: { showUserManagement: boolean }) {
  const { accessToken, user } = useAuth();
  const [sessions, setSessions] = useState<SessionRecord[]>([]);
  const [history, setHistory] = useState<LoginHistoryRecord[]>([]);
  const [users, setUsers] = useState<UserProfile[]>([]);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [modal, setModal] = useState<null | "add_user" | "users" | "sessions" | "history">(null);

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [targetRole, setTargetRole] = useState<UserRole>(
    user?.role === "SUPER_ADMIN" ? "OWNER" : "WAITER",
  );
  const [restaurantId, setRestaurantId] = useState("");
  const [branches, setBranches] = useState<BranchRecord[]>([]);
  const [selectedBranchId, setSelectedBranchId] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const allowedCreateRoles: UserRole[] =
    user?.role === "SUPER_ADMIN"
      ? ["SUPER_ADMIN", "OWNER", "MANAGER", "WAITER"]
      : user?.role === "OWNER"
        ? ["MANAGER", "WAITER"]
        : user?.role === "MANAGER"
          ? ["WAITER"]
          : [];

  const loadData = useCallback(async () => {
    if (!accessToken) return;
    setLoading(true);
    try {
      const [sessionRows, historyRows] = await Promise.all([
        apiRequest<SessionRecord[]>("/auth/sessions", { accessToken }),
        apiRequest<LoginHistoryRecord[]>("/auth/login-history?limit=25", { accessToken }),
      ]);
      setSessions(sessionRows);
      setHistory(historyRows);

      if (showUserManagement && user?.role !== "WAITER") {
        const userRows = await apiRequest<UserProfile[]>("/users", { accessToken });
        setUsers(userRows);
        if (user?.restaurant_id) {
          const branchRows = await apiRequest<BranchRecord[]>(
            `/restaurants/${user.restaurant_id}/branches`,
            { accessToken },
          );
          setBranches(branchRows);
          setSelectedBranchId((prev) => prev || branchRows[0]?.id || "");
        }
      }
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to load security records.",
      });
    } finally {
      setLoading(false);
    }
  }, [accessToken, showUserManagement, user?.role, user?.restaurant_id]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleRevokeSession = async (sessionId: string) => {
    if (!accessToken) return;
    setNotice(null);
    try {
      await apiRequest(`/auth/sessions/${sessionId}`, {
        method: "DELETE",
        accessToken,
      });
      setNotice({ type: "success", text: "Session revoked." });
      await loadData();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to revoke session.",
      });
    }
  };

  const handleToggleUserStatus = async (target: UserProfile) => {
    if (!accessToken) return;
    setNotice(null);
    const endpoint = target.is_active ? "suspend" : "activate";
    try {
      await apiRequest(`/users/${target.id}/${endpoint}`, {
        method: "POST",
        accessToken,
      });
      setNotice({
        type: "success",
        text: target.is_active
          ? `${target.full_name} has been suspended and signed out.`
          : `${target.full_name} has been activated.`,
      });
      await loadData();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to update account status.",
      });
    }
  };

  const handleCreateUser = async (event: FormEvent) => {
    event.preventDefault();
    if (!accessToken) return;
    setSubmitting(true);
    setNotice(null);
    try {
      await apiRequest<UserProfile>("/users", {
        method: "POST",
        accessToken,
        body: JSON.stringify({
          full_name: fullName,
          email,
          phone: phone || null,
          password,
          role: targetRole,
          branch_ids:
            selectedBranchId && targetRole !== "SUPER_ADMIN" ? [selectedBranchId] : undefined,
          restaurant_id:
            user?.role === "SUPER_ADMIN" && targetRole !== "SUPER_ADMIN"
              ? restaurantId || null
              : undefined,
        }),
      });
      setFullName("");
      setEmail("");
      setPhone("");
      setPassword("");
      setRestaurantId("");
      setModal(null);
      setNotice({ type: "success", text: "User account created." });
      await loadData();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to create user account.",
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-5">
      {notice ? (
        <div
          role={notice.type === "error" ? "alert" : "status"}
          className={`flex items-start gap-2.5 rounded-md border px-4 py-3 text-sm ${
            notice.type === "error"
              ? "border-red-200 bg-red-50 text-red-800"
              : "border-green-200 bg-green-50 text-green-800"
          }`}
        >
          {notice.type === "error" ? (
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-brand-error" />
          ) : (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-brand-success" />
          )}
          <span>{notice.text}</span>
        </div>
      ) : null}

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
        {showUserManagement && allowedCreateRoles.length > 0 ? (
          <SquareActionCard
            icon={UserPlus}
            title="Add Account"
            subtitle="Waiter / Manager"
            dashed
            onClick={() => setModal("add_user")}
          />
        ) : null}

        {showUserManagement && user?.role !== "WAITER" ? (
          <SquareActionCard
            icon={Users}
            title="Team Accounts"
            subtitle={loading ? "Loading..." : `${users.length} account(s)`}
            onClick={() => setModal("users")}
          />
        ) : null}

        <SquareActionCard
          icon={MonitorSmartphone}
          title="Active Sessions"
          subtitle={loading ? "Loading..." : `${sessions.length} device(s)`}
          onClick={() => setModal("sessions")}
        />
        <SquareActionCard
          icon={History}
          title="Login History"
          subtitle={loading ? "Loading..." : `${history.length} event(s)`}
          onClick={() => setModal("history")}
        />
        <SquareActionCard
          icon={RefreshCw}
          title="Refresh"
          subtitle="Reload security"
          onClick={() => void loadData()}
        />
      </div>

      <CardModal
        open={modal === "add_user"}
        title="Add Team Account"
        subtitle="Create a new Waiter or Manager login."
        onClose={() => setModal(null)}
      >
        <form onSubmit={(e) => void handleCreateUser(e)} className="space-y-3">
          <div>
            <label htmlFor="new-full-name" className="block text-xs font-medium text-brand-navy">
              Full Name
            </label>
            <input
              id="new-full-name"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="mt-1 h-10 w-full rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
            />
          </div>
          <div>
            <label htmlFor="new-email" className="block text-xs font-medium text-brand-navy">
              Work Email
            </label>
            <input
              id="new-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-1 h-10 w-full rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="new-phone" className="block text-xs font-medium text-brand-navy">
                Phone (Optional)
              </label>
              <input
                id="new-phone"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="mt-1 h-10 w-full rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="new-role" className="block text-xs font-medium text-brand-navy">
                Role
              </label>
              <select
                id="new-role"
                value={targetRole}
                onChange={(e) => setTargetRole(e.target.value as UserRole)}
                className="mt-1 h-10 w-full rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
              >
                {allowedCreateRoles.map((roleOption) => (
                  <option key={roleOption} value={roleOption}>
                    {roleOption.replace("_", " ")}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div>
            <label htmlFor="new-password" className="block text-xs font-medium text-brand-navy">
              Temporary Password (min 10 chars, upper/lower/number)
            </label>
            <input
              id="new-password"
              type="password"
              required
              minLength={10}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 h-10 w-full rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
            />
          </div>
          {branches.length > 0 && (targetRole === "WAITER" || targetRole === "MANAGER") ? (
            <div>
              <label htmlFor="new-branch-id" className="block text-xs font-medium text-brand-navy">
                Assigned Branch
              </label>
              <select
                id="new-branch-id"
                value={selectedBranchId}
                onChange={(e) => setSelectedBranchId(e.target.value)}
                className="mt-1 h-10 w-full rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
              >
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name} ({b.code})
                  </option>
                ))}
              </select>
            </div>
          ) : null}
          {user?.role === "SUPER_ADMIN" && targetRole !== "SUPER_ADMIN" ? (
            <div>
              <label
                htmlFor="new-restaurant-id"
                className="block text-xs font-medium text-brand-navy"
              >
                Restaurant ID (UUID)
              </label>
              <input
                id="new-restaurant-id"
                required
                value={restaurantId}
                onChange={(e) => setRestaurantId(e.target.value)}
                className="mt-1 h-10 w-full rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
              />
            </div>
          ) : null}
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setModal(null)}>
              Cancel
            </Button>
            <Button type="submit" disabled={submitting}>
              {submitting ? "Creating..." : "Create Account"}
            </Button>
          </div>
        </form>
      </CardModal>

      <CardModal
        open={modal === "users"}
        title={`Authorized Accounts (${users.length})`}
        onClose={() => setModal(null)}
        maxWidthClass="max-w-2xl"
      >
        {users.length === 0 ? (
          <p className="text-sm text-brand-muted">No accounts found in your scope.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[520px] text-left text-sm">
              <thead className="border-b border-brand-border text-xs uppercase text-brand-muted">
                <tr>
                  <th className="py-2 pr-3 font-medium">Name</th>
                  <th className="py-2 pr-3 font-medium">Email</th>
                  <th className="py-2 pr-3 font-medium">Role</th>
                  <th className="py-2 pr-3 font-medium">Status</th>
                  <th className="py-2 font-medium">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-brand-border">
                {users.map((row) => (
                  <tr key={row.id}>
                    <td className="py-2.5 pr-3 font-medium text-brand-navy">{row.full_name}</td>
                    <td className="py-2.5 pr-3 text-brand-muted">{row.email}</td>
                    <td className="py-2.5 pr-3 text-brand-navy">{row.role.replace("_", " ")}</td>
                    <td className="py-2.5 pr-3">
                      <span
                        className={`text-xs font-semibold ${
                          row.is_active ? "text-brand-success" : "text-brand-error"
                        }`}
                      >
                        {row.is_active ? "Active" : "Suspended"}
                      </span>
                    </td>
                    <td className="py-2.5">
                      {row.id === user?.id ? (
                        <span className="text-xs text-brand-muted">Current</span>
                      ) : (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => void handleToggleUserStatus(row)}
                        >
                          {row.is_active ? "Suspend" : "Activate"}
                        </Button>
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
        open={modal === "sessions"}
        title={`Active Sessions (${sessions.length})`}
        onClose={() => setModal(null)}
        maxWidthClass="max-w-2xl"
      >
        {sessions.length === 0 ? (
          <p className="text-sm text-brand-muted">No active sessions found.</p>
        ) : (
          <div className="space-y-2.5">
            {sessions.map((session) => (
              <div
                key={session.id}
                className="flex flex-col gap-2 rounded-md border border-brand-border bg-brand-surface p-3 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-brand-navy">
                    {session.user_agent || "Browser session"}
                    {session.is_current ? (
                      <span className="ml-2 text-xs font-semibold text-brand-teal">(Current)</span>
                    ) : null}
                  </p>
                  <p className="mt-0.5 text-xs text-brand-muted">
                    IP: {session.ip_address || "Unknown"} •{" "}
                    {new Date(session.created_at).toLocaleString()}
                  </p>
                </div>
                {!session.is_current ? (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => void handleRevokeSession(session.id)}
                  >
                    Revoke
                  </Button>
                ) : null}
              </div>
            ))}
          </div>
        )}
      </CardModal>

      <CardModal
        open={modal === "history"}
        title="Recent Login History"
        onClose={() => setModal(null)}
        maxWidthClass="max-w-2xl"
      >
        {history.length === 0 ? (
          <p className="text-sm text-brand-muted">No login attempts recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[520px] text-left text-sm">
              <thead className="border-b border-brand-border text-xs uppercase text-brand-muted">
                <tr>
                  <th className="py-2 pr-3 font-medium">Email</th>
                  <th className="py-2 pr-3 font-medium">Outcome</th>
                  <th className="py-2 pr-3 font-medium">IP</th>
                  <th className="py-2 font-medium">Time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-brand-border">
                {history.map((entry) => (
                  <tr key={entry.id}>
                    <td className="py-2.5 pr-3 text-brand-navy">{entry.email_attempted}</td>
                    <td className="py-2.5 pr-3">
                      <span
                        className={`text-xs font-semibold ${
                          entry.success ? "text-brand-success" : "text-brand-error"
                        }`}
                      >
                        {entry.success ? "Success" : entry.failure_reason || "Failed"}
                      </span>
                    </td>
                    <td className="py-2.5 pr-3 text-brand-muted">{entry.ip_address || "Unknown"}</td>
                    <td className="py-2.5 text-brand-muted">
                      {new Date(entry.created_at).toLocaleString()}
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
