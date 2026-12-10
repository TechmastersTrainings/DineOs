"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BarChart3,
  Building2,
  Download,
  ExternalLink,
  LifeBuoy,
  LogOut,
  Pencil,
  Plus,
  QrCode,
  RefreshCw,
  Trash2,
  Users,
  Utensils,
  X,
} from "lucide-react";
import { PortalGuard } from "@/components/portal-guard";
import { Alert, Badge, Button, Card, EmptyState } from "@/components/ui";
import { apiFetch, apiRawFetch } from "@/lib/api";
import { useAuthStore } from "@/stores/auth";

interface Branch { id: string; name: string; code: string; city: string | null; is_active: boolean; }
interface StaffMember { id: string; staff_code?: string | null; full_name: string; email: string; role: string; is_active: boolean; }
interface DiningTable { id: string; branch_id: string; table_number: string; zone: string | null; capacity: number; status: string; qr_token: string | null; }
interface Category { id: string; name: string; }
interface MenuItem { id: string; category_id: string; name: string; base_price: number; is_available: boolean; }

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export default function DashboardPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { user, accessToken, clearSession } = useAuthStore();
  const [section, setSection] = useState<"tables" | "staff" | "branches" | "menu" | "analytics" | "support">("tables");
  const [supportSubject, setSupportSubject] = useState("");
  const [supportMessage, setSupportMessage] = useState("");
  const [supportPriority, setSupportPriority] = useState("MEDIUM");
  const [analyticsPeriod, setAnalyticsPeriod] = useState<"today" | "7d" | "30d" | "all">("all");
  const [qrModalTable, setQrModalTable] = useState<DiningTable | null>(null);
  const [qrSvgMarkup, setQrSvgMarkup] = useState<string | null>(null);

  const [branchName, setBranchName] = useState("");
  const [branchCode, setBranchCode] = useState("");
  const [staffName, setStaffName] = useState("");
  const [staffEmail, setStaffEmail] = useState("");
  const [staffPassword, setStaffPassword] = useState("");
  const [staffRole, setStaffRole] = useState("WAITER");
  const [tableNum, setTableNum] = useState("");
  const [tableZone, setTableZone] = useState("");
  const [catName, setCatName] = useState("");
  const [itemName, setItemName] = useState("");
  const [itemPrice, setItemPrice] = useState("");
  const [itemCatId, setItemCatId] = useState("");
  const [selectedBranchId, setSelectedBranchId] = useState("");
  const [editingItemId, setEditingItemId] = useState<string | null>(null);
  const [editItemName, setEditItemName] = useState("");
  const [editItemPrice, setEditItemPrice] = useState("");
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; message: string } | null>(null);

  const currentRestQuery = useQuery({
    queryKey: ["current-restaurant"],
    queryFn: () => apiFetch<{ id: string; restaurant_code: string | null; name: string; status: string }>("/restaurants/current"),
    enabled: Boolean(user),
    staleTime: 30_000,
    refetchOnWindowFocus: false,
  });
  const supportTicketsQuery = useQuery({
    queryKey: ["my-support-tickets"],
    queryFn: () => apiFetch<{ id: string; ticket_code: string; subject: string; priority: string; status: string; created_at: string }[]>("/restaurants/support-tickets"),
    enabled: Boolean(user && section === "support"),
    staleTime: 15_000,
    refetchOnWindowFocus: false,
  });
  const branchesQuery = useQuery({
    queryKey: ["branches"],
    queryFn: () => apiFetch<Branch[]>("/restaurants/branches"),
    enabled: Boolean(user && (section === "branches" || section === "staff" || section === "tables")),
    staleTime: 30_000,
    refetchOnWindowFocus: false,
  });
  const staffQuery = useQuery({
    queryKey: ["staff"],
    queryFn: () => apiFetch<StaffMember[]>("/staff"),
    enabled: Boolean(user && section === "staff"),
    staleTime: 15_000,
    refetchOnWindowFocus: false,
  });
  const tablesQuery = useQuery({
    queryKey: ["tables"],
    queryFn: () => apiFetch<DiningTable[]>("/tables"),
    enabled: Boolean(user && section === "tables"),
    staleTime: 15_000,
    refetchOnWindowFocus: false,
  });
  const catsQuery = useQuery({
    queryKey: ["menu-cats"],
    queryFn: () => apiFetch<Category[]>("/menu/categories"),
    enabled: Boolean(user && section === "menu"),
    staleTime: 15_000,
    refetchOnWindowFocus: false,
  });
  const itemsQuery = useQuery({
    queryKey: ["menu-items"],
    queryFn: () => apiFetch<MenuItem[]>("/menu/items"),
    enabled: Boolean(user && section === "menu"),
    staleTime: 15_000,
    refetchOnWindowFocus: false,
  });
  const analyticsQuery = useQuery({
    queryKey: ["owner-analytics", analyticsPeriod],
    queryFn: () =>
      apiFetch<{
        total_sales: number;
        total_orders: number;
        average_order_value: number;
        active_tables: number;
        total_tables: number;
        total_collected: number;
        total_bills: number;
        payment_summary: Record<string, number>;
        recent_bills: { id: string; invoice_number: string; total_amount: number; cgst_amount: number; sgst_amount: number; created_at: string }[];
        popular_dishes: { item_name: string; quantity: number }[];
        waiter_performance: { waiter_id: string; waiter_name: string; tables_served: number; orders_served: number; total_amount_made: number }[];
        reviews: { id: string; rating: number; comment: string | null }[];
      }>(`/analytics/overview?period=${analyticsPeriod}`),
    enabled: Boolean(user && section === "analytics"),
    staleTime: 15_000,
    refetchOnWindowFocus: false,
  });

  const activeBranchId = selectedBranchId || branchesQuery.data?.[0]?.id || "";

  const createBranch = useMutation({
    mutationFn: () => apiFetch("/restaurants/branches", { method: "POST", body: JSON.stringify({ name: branchName, code: branchCode }) }),
    onSuccess: () => { setBranchName(""); setBranchCode(""); setFeedback({ type: "success", message: "Branch created." }); queryClient.invalidateQueries({ queryKey: ["branches"] }); },
    onError: (err) => setFeedback({ type: "error", message: err instanceof Error ? err.message : "Failed" }),
  });

  const createStaff = useMutation({
    mutationFn: () =>
      apiFetch("/staff", {
        method: "POST",
        body: JSON.stringify({
          full_name: staffName,
          email: staffEmail,
          password: staffPassword,
          role_name: staffRole,
          branch_ids: activeBranchId ? [activeBranchId] : [],
        }),
      }),
    onSuccess: () => {
      setStaffName("");
      setStaffEmail("");
      setStaffPassword("");
      setFeedback({ type: "success", message: `${staffRole} account created. They can now sign in at /login.` });
      queryClient.invalidateQueries({ queryKey: ["staff"] });
    },
    onError: (err) => setFeedback({ type: "error", message: err instanceof Error ? err.message : "Failed" }),
  });

  const toggleStaffActive = useMutation({
    mutationFn: ({ id, is_active }: { id: string; is_active: boolean }) =>
      apiFetch(`/staff/${id}`, { method: "PATCH", body: JSON.stringify({ is_active }) }),
    onSuccess: (_res, vars) => {
      setFeedback({ type: "success", message: vars.is_active ? "Staff account activated." : "Staff account deactivated." });
      queryClient.invalidateQueries({ queryKey: ["staff"] });
    },
    onError: (err) => setFeedback({ type: "error", message: err instanceof Error ? err.message : "Failed to update staff" }),
  });

  const createTable = useMutation({
    mutationFn: () => apiFetch("/tables", { method: "POST", body: JSON.stringify({ branch_id: activeBranchId, table_number: tableNum, zone: tableZone || null, capacity: 4 }) }),
    onSuccess: () => { setTableNum(""); setTableZone(""); setFeedback({ type: "success", message: "Table & live QR created." }); queryClient.invalidateQueries({ queryKey: ["tables"] }); },
    onError: (err) => setFeedback({ type: "error", message: err instanceof Error ? err.message : "Failed" }),
  });

  const regenQr = useMutation({
    mutationFn: (tableId: string) => apiFetch<{ qr_token: string }>(`/tables/${tableId}/regenerate-qr`, { method: "POST" }),
    onSuccess: async (res, tableId) => {
      setFeedback({ type: "success", message: "Live QR regenerated (previous QR revoked)." });
      queryClient.invalidateQueries({ queryKey: ["tables"] });
      if (qrModalTable && qrModalTable.id === tableId) {
        setQrModalTable({ ...qrModalTable, qr_token: res.qr_token });
        await loadQrPreview({ ...qrModalTable, qr_token: res.qr_token });
      }
    },
  });

  const createCat = useMutation({
    mutationFn: () => apiFetch("/menu/categories", { method: "POST", body: JSON.stringify({ name: catName }) }),
    onSuccess: () => { setCatName(""); setFeedback({ type: "success", message: "Category added." }); queryClient.invalidateQueries({ queryKey: ["menu-cats"] }); },
    onError: (err) => setFeedback({ type: "error", message: err instanceof Error ? err.message : "Failed to add category" }),
  });

  const createItem = useMutation({
    mutationFn: () => apiFetch("/menu/items", { method: "POST", body: JSON.stringify({ category_id: itemCatId || catsQuery.data?.[0]?.id, name: itemName, base_price: itemPrice }) }),
    onSuccess: () => { setItemName(""); setItemPrice(""); setFeedback({ type: "success", message: "Menu item added." }); queryClient.invalidateQueries({ queryKey: ["menu-items"] }); },
    onError: (err) => setFeedback({ type: "error", message: err instanceof Error ? err.message : "Failed" }),
  });

  const toggleItem = useMutation({
    mutationFn: ({ id, is_available }: { id: string; is_available: boolean }) =>
      apiFetch(`/menu/items/${id}/availability`, { method: "PATCH", body: JSON.stringify({ is_available }) }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["menu-items"] }),
    onError: (err) => setFeedback({ type: "error", message: err instanceof Error ? err.message : "Failed to update availability" }),
  });

  const updateItem = useMutation({
    mutationFn: ({ id, name, base_price }: { id: string; name: string; base_price: number }) =>
      apiFetch(`/menu/items/${id}`, { method: "PATCH", body: JSON.stringify({ name, base_price }) }),
    onSuccess: () => {
      setEditingItemId(null);
      setFeedback({ type: "success", message: "Menu item updated." });
      queryClient.invalidateQueries({ queryKey: ["menu-items"] });
    },
    onError: (err) => setFeedback({ type: "error", message: err instanceof Error ? err.message : "Failed to update item" }),
  });

  const deleteItem = useMutation({
    mutationFn: (id: string) => apiFetch(`/menu/items/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      setFeedback({ type: "success", message: "Menu item removed." });
      queryClient.invalidateQueries({ queryKey: ["menu-items"] });
    },
    onError: (err) => setFeedback({ type: "error", message: err instanceof Error ? err.message : "Failed to delete item" }),
  });

  const exportOrdersCsv = async () => {
    const res = await apiRawFetch("/analytics/export/orders.csv");
    if (!res.ok) {
      setFeedback({ type: "error", message: "Could not export orders CSV." });
      return;
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "dineos-orders-report.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const createSupportTicket = useMutation({
    mutationFn: () =>
      apiFetch("/restaurants/support-tickets", {
        method: "POST",
        body: JSON.stringify({ subject: supportSubject, priority: supportPriority, message: supportMessage }),
      }),
    onSuccess: () => {
      setSupportSubject("");
      setSupportMessage("");
      setFeedback({ type: "success", message: "Support ticket submitted to DineOS Platform Admin." });
      queryClient.invalidateQueries({ queryKey: ["my-support-tickets"] });
    },
    onError: (err) => setFeedback({ type: "error", message: err instanceof Error ? err.message : "Failed" }),
  });

  const loadQrPreview = async (table: DiningTable) => {
    setQrModalTable(table);
    setQrSvgMarkup(null);
    const origin = typeof window !== "undefined" ? window.location.origin : "http://localhost:3000";
    const res = await apiRawFetch(`/tables/${table.id}/qr-svg?origin=${encodeURIComponent(origin)}`);
    if (res.ok) {
      setQrSvgMarkup(await res.text());
    }
  };

  const downloadQrSvg = async (table: DiningTable) => {
    const origin = typeof window !== "undefined" ? window.location.origin : "http://localhost:3000";
    const res = await apiRawFetch(`/tables/${table.id}/qr-svg?origin=${encodeURIComponent(origin)}&download=true`);
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `DineOS-Table-${table.table_number}-QR.svg`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleLogout = async () => {
    await apiFetch("/auth/logout", { method: "POST" }).catch(() => undefined);
    clearSession();
    router.push("/login");
  };

  const navItems: { id: typeof section; label: string; icon: React.ReactNode }[] = [
    { id: "tables", label: "Tables & Live QR", icon: <QrCode className="h-4 w-4" /> },
    { id: "staff", label: "Staff Accounts", icon: <Users className="h-4 w-4" /> },
    { id: "menu", label: "Menu", icon: <Utensils className="h-4 w-4" /> },
    { id: "branches", label: "Branches", icon: <Building2 className="h-4 w-4" /> },
    { id: "analytics", label: "Analytics", icon: <BarChart3 className="h-4 w-4" /> },
    { id: "support", label: "Support", icon: <LifeBuoy className="h-4 w-4" /> },
  ];

  return (
    <PortalGuard allowedRoles={["OWNER", "MANAGER"]} portalName="Restaurant Admin Portal">
      <div className="min-h-screen flex flex-col md:flex-row bg-[#F4F5F7] text-zinc-900">
        <aside className="w-full md:w-64 shrink-0 border-b md:border-b-0 md:border-r border-white/10 bg-[#171614] p-5 text-white flex flex-col justify-between">
          <div>
            <div className="mb-6 flex items-center gap-2.5">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#C84B31] to-[#9E4E2E]">
                <Utensils className="h-4 w-4 text-white" />
              </span>
              <div>
                <div className="text-sm font-bold text-white">DineOS Admin</div>
                <div className="text-xs text-zinc-400">{user?.full_name}</div>
                {currentRestQuery.data?.restaurant_code && (
                  <span className="mt-1 inline-block rounded-md bg-white/10 px-2 py-0.5 font-mono text-[11px] font-bold text-emerald-300">
                    {currentRestQuery.data.restaurant_code}
                  </span>
                )}
              </div>
            </div>

            <nav className="space-y-1">
              {navItems.map((n) => (
                <button
                  key={n.id}
                  onClick={() => setSection(n.id)}
                  className={`flex w-full items-center gap-2.5 rounded-xl px-3 py-2.5 text-sm font-medium transition-all ${
                    section === n.id
                      ? "bg-[#C84B31] text-white shadow-[0_0_20px_rgba(79,70,229,0.3)]"
                      : "text-zinc-400 hover:bg-white/5 hover:text-white"
                  }`}
                >
                  {n.icon}
                  {n.label}
                </button>
              ))}
            </nav>
          </div>

          <div className="mt-6 border-t border-[#E4DFD5] pt-4">
            <Button variant="outline" size="sm" className="w-full" onClick={handleLogout}>
              <LogOut className="h-4 w-4" /> Sign Out
            </Button>
          </div>
        </aside>

        <main className="flex-1 p-6 md:p-8 space-y-6">
          {feedback && <Alert type={feedback.type} message={feedback.message} />}

          {section === "tables" && (
            <Card>
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h1 className="text-lg font-bold">Tables &amp; Live QR Codes</h1>
                  <p className="text-xs text-[#615D56]">Generate, preview live scannable QR codes, or download printable QR cards.</p>
                </div>
                <Badge tone="neutral">{tablesQuery.data?.length ?? 0} tables</Badge>
              </div>

              <form onSubmit={(e) => { e.preventDefault(); createTable.mutate(); }} className="mb-5 flex flex-wrap gap-2">
                {(branchesQuery.data?.length ?? 0) > 1 && (
                  <select
                    value={activeBranchId}
                    onChange={(e) => setSelectedBranchId(e.target.value)}
                    className="h-9 rounded-md border border-[#CBD5E1] bg-white px-2 text-sm"
                  >
                    {branchesQuery.data?.map((b) => (
                      <option key={b.id} value={b.id}>{b.name}</option>
                    ))}
                  </select>
                )}
                <input value={tableNum} onChange={(e) => setTableNum(e.target.value)} placeholder="Table # (e.g. 03)" required className="h-9 rounded-md border border-[#CBD5E1] px-3 text-sm" />
                <input value={tableZone} onChange={(e) => setTableZone(e.target.value)} placeholder="Zone (e.g. Patio)" className="h-9 rounded-md border border-[#CBD5E1] px-3 text-sm" />
                <Button type="submit" size="sm" loading={createTable.isPending}><Plus className="h-4 w-4" /> Create Table &amp; QR</Button>
              </form>

              {tablesQuery.isLoading ? (
                <div className="rounded-xl border border-[#E4DFD5] bg-[#F7F4EE] px-6 py-10 text-center text-sm text-[#615D56]">
                  Loading tables...
                </div>
              ) : !tablesQuery.data?.length ? (
                <EmptyState title="No tables configured" description="Create your first dining table to generate a live customer QR code." />
              ) : (
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  {tablesQuery.data.map((t) => (
                    <div key={t.id} className="rounded-lg border border-[#E4DFD5] bg-[#F7F4EE] p-4">
                      <div className="flex items-center justify-between">
                        <strong className="text-base">Table {t.table_number}</strong>
                        <Badge tone={t.status === "AVAILABLE" ? "success" : "warning"}>{t.status}</Badge>
                      </div>
                      <p className="mt-1 text-xs text-[#615D56]">{t.zone || "Main Dining"} • {t.capacity} seats</p>
                      {t.qr_token && (
                        <div className="mt-4 flex flex-wrap gap-2">
                          <Button size="sm" onClick={() => loadQrPreview(t)}>
                            <QrCode className="h-3.5 w-3.5" /> Live QR
                          </Button>
                          <Button variant="outline" size="sm" onClick={() => downloadQrSvg(t)}>
                            <Download className="h-3.5 w-3.5" /> Download
                          </Button>
                          <Button variant="outline" size="sm" onClick={() => regenQr.mutate(t.id)}>
                            <RefreshCw className="h-3.5 w-3.5" /> Rotate
                          </Button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </Card>
          )}

          {section === "staff" && (
            <Card>
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h1 className="text-lg font-bold">Staff Accounts (Separate Portals)</h1>
                  <p className="text-xs text-[#615D56]">Create separate login credentials for Waiters, Kitchen Staff, and Cashiers.</p>
                </div>
                <Badge tone="neutral">{staffQuery.data?.length ?? 0} accounts</Badge>
              </div>
              <form onSubmit={(e) => { e.preventDefault(); createStaff.mutate(); }} className="mb-5 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
                <input value={staffName} onChange={(e) => setStaffName(e.target.value)} placeholder="Full name" required className="h-9 rounded-md border border-[#CBD5E1] px-3 text-sm" />
                <input type="email" value={staffEmail} onChange={(e) => setStaffEmail(e.target.value)} placeholder="Staff email" required className="h-9 rounded-md border border-[#CBD5E1] px-3 text-sm" />
                <input type="password" value={staffPassword} onChange={(e) => setStaffPassword(e.target.value)} placeholder="Password (8+)" required minLength={8} className="h-9 rounded-md border border-[#CBD5E1] px-3 text-sm" />
                <div className="flex gap-2">
                  {(branchesQuery.data?.length ?? 0) > 1 && (
                    <select value={activeBranchId} onChange={(e) => setSelectedBranchId(e.target.value)} className="h-9 rounded-md border border-[#CBD5E1] bg-white px-2 text-sm">
                      {branchesQuery.data?.map((b) => (
                        <option key={b.id} value={b.id}>{b.name}</option>
                      ))}
                    </select>
                  )}
                  <select value={staffRole} onChange={(e) => setStaffRole(e.target.value)} className="h-9 flex-1 rounded-md border border-[#CBD5E1] bg-white px-2 text-sm">
                    <option value="WAITER">Waiter</option>
                    <option value="KITCHEN">Kitchen</option>
                    <option value="MANAGER">Manager</option>
                    <option value="ADMIN">Admin</option>
                    <option value="ACCOUNTANT">Accountant</option>
                  </select>
                  <Button type="submit" size="sm" loading={createStaff.isPending}>Create</Button>
                </div>
              </form>
              <ul className="divide-y divide-[#E4DFD5]">
                {staffQuery.data?.map((s) => (
                  <li key={s.id} className="flex items-center justify-between py-3 text-sm">
                    <div>
                      <div className="flex items-center gap-2 font-semibold">
                        {s.staff_code && <span className="rounded bg-[#E4DFD5] px-1.5 py-0.5 font-mono text-xs">{s.staff_code}</span>}
                        {s.full_name}
                      </div>
                      <div className="text-xs text-[#615D56]">{s.email}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone={s.is_active ? "info" : "neutral"}>{s.role}</Badge>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={toggleStaffActive.isPending}
                        onClick={() => toggleStaffActive.mutate({ id: s.id, is_active: !s.is_active })}
                      >
                        {s.is_active ? "Deactivate" : "Activate"}
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            </Card>
          )}

          {section === "branches" && (
            <Card>
              <h1 className="mb-4 text-lg font-bold">Branches</h1>
              <form onSubmit={(e) => { e.preventDefault(); createBranch.mutate(); }} className="mb-4 flex gap-2">
                <input value={branchName} onChange={(e) => setBranchName(e.target.value)} placeholder="Branch name" required className="h-9 flex-1 rounded-md border border-[#CBD5E1] px-3 text-sm" />
                <input value={branchCode} onChange={(e) => setBranchCode(e.target.value)} placeholder="Code" required className="h-9 w-24 rounded-md border border-[#CBD5E1] px-3 text-sm uppercase" />
                <Button type="submit" size="sm" loading={createBranch.isPending}><Plus className="h-4 w-4" /> Add</Button>
              </form>
              <ul className="divide-y divide-[#E4DFD5]">
                {branchesQuery.data?.map((b) => (
                  <li key={b.id} className="flex items-center justify-between py-2.5 text-sm">
                    <span><strong>{b.name}</strong> <span className="font-mono text-xs text-[#615D56]">({b.code})</span></span>
                    <Badge tone={b.is_active ? "success" : "neutral"}>{b.is_active ? "Active" : "Inactive"}</Badge>
                  </li>
                ))}
              </ul>
            </Card>
          )}

          {section === "menu" && (
            <div className="grid gap-6 lg:grid-cols-2">
              <Card>
                <h2 className="mb-4 text-base font-semibold">Categories</h2>
                <form onSubmit={(e) => { e.preventDefault(); createCat.mutate(); }} className="mb-4 flex gap-2">
                  <input value={catName} onChange={(e) => setCatName(e.target.value)} placeholder="Category name" required className="h-9 flex-1 rounded-md border border-[#CBD5E1] px-3 text-sm" />
                  <Button type="submit" size="sm" loading={createCat.isPending}>Add</Button>
                </form>
                <ul className="divide-y divide-[#E4DFD5]">
                  {catsQuery.data?.map((c) => <li key={c.id} className="py-2 text-sm font-medium">{c.name}</li>)}
                </ul>
              </Card>
              <Card>
                <h2 className="mb-4 text-base font-semibold">Menu Items</h2>
                <form onSubmit={(e) => { e.preventDefault(); createItem.mutate(); }} className="mb-4 grid gap-2 sm:grid-cols-2">
                  <input value={itemName} onChange={(e) => setItemName(e.target.value)} placeholder="Dish name" required className="h-9 rounded-md border border-[#CBD5E1] px-3 text-sm" />
                  <input type="number" step="0.01" value={itemPrice} onChange={(e) => setItemPrice(e.target.value)} placeholder="Price (₹)" required className="h-9 rounded-md border border-[#CBD5E1] px-3 text-sm" />
                  <select value={itemCatId} onChange={(e) => setItemCatId(e.target.value)} className="h-9 rounded-md border border-[#CBD5E1] bg-white px-2 text-sm">
                    <option value="">Select category</option>
                    {catsQuery.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                  </select>
                  <Button type="submit" size="sm" loading={createItem.isPending}>Add Dish</Button>
                </form>
                <ul className="divide-y divide-[#E4DFD5]">
                  {itemsQuery.data?.map((i) => (
                    <li key={i.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm">
                      {editingItemId === i.id ? (
                        <form
                          onSubmit={(e) => {
                            e.preventDefault();
                            updateItem.mutate({ id: i.id, name: editItemName, base_price: Number(editItemPrice) });
                          }}
                          className="flex flex-1 flex-wrap items-center gap-2"
                        >
                          <input value={editItemName} onChange={(e) => setEditItemName(e.target.value)} required className="h-8 flex-1 rounded border border-[#CBD5E1] px-2 text-xs" />
                          <input type="number" step="0.01" value={editItemPrice} onChange={(e) => setEditItemPrice(e.target.value)} required className="h-8 w-24 rounded border border-[#CBD5E1] px-2 text-xs" />
                          <Button type="submit" size="sm" loading={updateItem.isPending}>Save</Button>
                          <Button type="button" variant="outline" size="sm" onClick={() => setEditingItemId(null)}>Cancel</Button>
                        </form>
                      ) : (
                        <>
                          <div><span className="font-semibold">{i.name}</span> <span className="tabular-nums text-[#615D56]">₹{i.base_price.toFixed(2)}</span></div>
                          <div className="flex items-center gap-1.5">
                            <Button variant="outline" size="sm" onClick={() => toggleItem.mutate({ id: i.id, is_available: !i.is_available })}>
                              {i.is_available ? "Available" : "Sold Out"}
                            </Button>
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => {
                                setEditingItemId(i.id);
                                setEditItemName(i.name);
                                setEditItemPrice(String(i.base_price));
                              }}
                            >
                              <Pencil className="h-3.5 w-3.5" />
                            </Button>
                            <Button
                              variant="outline"
                              size="sm"
                              className="text-rose-600 hover:bg-rose-50"
                              onClick={() => deleteItem.mutate(i.id)}
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </Button>
                          </div>
                        </>
                      )}
                    </li>
                  ))}
                </ul>
              </Card>
            </div>
          )}

          {section === "analytics" && (
            <div className="space-y-6 animate-fade-up">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h1 className="text-lg font-bold">Revenue &amp; Operational Analytics</h1>
                <div className="flex flex-wrap items-center gap-2">
                  <Button variant="outline" size="sm" onClick={exportOrdersCsv}>
                    <Download className="h-3.5 w-3.5" /> Export CSV
                  </Button>
                  <div className="flex gap-1.5 rounded-lg border border-[#E4DFD5] bg-white p-1 text-xs font-semibold">
                  {[
                    { id: "today", label: "Today" },
                    { id: "7d", label: "7 Days" },
                    { id: "30d", label: "30 Days" },
                    { id: "all", label: "All Time" },
                  ].map((p) => (
                    <button
                      key={p.id}
                      onClick={() => setAnalyticsPeriod(p.id as typeof analyticsPeriod)}
                      className={`rounded-md px-3 py-1 transition-colors ${
                        analyticsPeriod === p.id ? "bg-[#171614] text-white" : "text-[#615D56] hover:bg-[#F7F4EE]"
                      }`}
                    >
                      {p.label}
                    </button>
                  ))}
                </div>
                </div>
              </div>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
                <Card className="border-t-4 border-t-[#059669] hover:-translate-y-0.5 hover:shadow-md"><div className="text-xs text-[#615D56]">Total Collected</div><strong className="text-2xl tabular-nums text-[#059669]">₹{(analyticsQuery.data?.total_collected ?? 0).toFixed(2)}</strong></Card>
                <Card className="border-t-4 border-t-[#059669] hover:-translate-y-0.5 hover:shadow-md"><div className="text-xs text-[#615D56]">Bills Settled</div><strong className="text-2xl tabular-nums">{analyticsQuery.data?.total_bills ?? 0}</strong></Card>
                <Card className="border-t-4 border-t-[#C84B31] hover:-translate-y-0.5 hover:shadow-md"><div className="text-xs text-[#615D56]">Total Sales</div><strong className="text-2xl tabular-nums">₹{(analyticsQuery.data?.total_sales ?? 0).toFixed(2)}</strong></Card>
                <Card className="hover:-translate-y-0.5 hover:shadow-md"><div className="text-xs text-[#615D56]">Total Orders</div><strong className="text-2xl tabular-nums">{analyticsQuery.data?.total_orders ?? 0}</strong></Card>
                <Card className="hover:-translate-y-0.5 hover:shadow-md"><div className="text-xs text-[#615D56]">Active Tables</div><strong className="text-2xl tabular-nums">{analyticsQuery.data?.active_tables ?? 0} / {analyticsQuery.data?.total_tables ?? 0}</strong></Card>
              </div>
              <div className="grid gap-6 lg:grid-cols-2">
                <Card>
                  <h2 className="mb-3 text-base font-semibold">Payment Collection (Waiter &amp; Counter)</h2>
                  {!analyticsQuery.data?.payment_summary || !Object.keys(analyticsQuery.data.payment_summary).length ? (
                    <EmptyState title="No payments yet" description="Collected UPI and Cash payments appear here automatically." />
                  ) : (
                    <ul className="divide-y divide-[#E4DFD5] text-sm">
                      {Object.entries(analyticsQuery.data.payment_summary).map(([method, amount]) => (
                        <li key={method} className="flex items-center justify-between py-2.5">
                          <span className="font-medium">{method.replace("_", " ")}</span>
                          <strong className="tabular-nums text-[#059669]">₹{amount.toFixed(2)}</strong>
                        </li>
                      ))}
                    </ul>
                  )}
                </Card>
                <Card>
                  <h2 className="mb-3 text-base font-semibold">Recent Settled Bills</h2>
                  {!analyticsQuery.data?.recent_bills?.length ? (
                    <EmptyState title="No settled bills yet" description="Bills generated when waiters collect payment appear here." />
                  ) : (
                    <ul className="divide-y divide-[#E4DFD5] text-sm">
                      {analyticsQuery.data.recent_bills.map((b) => (
                        <li key={b.id} className="flex items-center justify-between py-2">
                          <div>
                            <div className="font-mono text-xs font-semibold">{b.invoice_number}</div>
                            <div className="text-[11px] text-[#615D56]">
                              GST ₹{(b.cgst_amount + b.sgst_amount).toFixed(2)} • {new Date(b.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                            </div>
                          </div>
                          <strong className="tabular-nums">₹{b.total_amount.toFixed(2)}</strong>
                        </li>
                      ))}
                    </ul>
                  )}
                </Card>
                <Card>
                  <h2 className="mb-3 text-base font-semibold">Waiter Performance (Tables Served &amp; Revenue)</h2>
                  {!analyticsQuery.data?.waiter_performance?.length ? (
                    <EmptyState title="No waiters yet" description="Create waiter accounts in Staff Accounts to track performance." />
                  ) : (
                    <ul className="divide-y divide-[#E4DFD5] text-sm">
                      {analyticsQuery.data.waiter_performance.map((w) => (
                        <li key={w.waiter_id} className="flex items-center justify-between py-2.5">
                          <div>
                            <div className="font-semibold">{w.waiter_name}</div>
                            <div className="text-xs text-[#615D56]">{w.tables_served} table(s) served • {w.orders_served} order(s)</div>
                          </div>
                          <strong className="tabular-nums text-[#059669]">₹{w.total_amount_made.toFixed(2)}</strong>
                        </li>
                      ))}
                    </ul>
                  )}
                </Card>
                <Card>
                  <h2 className="mb-3 text-base font-semibold">Popular Dishes</h2>
                  {!analyticsQuery.data?.popular_dishes.length ? <EmptyState title="No orders yet" description="Top dishes appear once orders are placed." /> : (
                    <ul className="divide-y divide-[#E4DFD5] text-sm">
                      {analyticsQuery.data.popular_dishes.map((d) => (
                        <li key={d.item_name} className="flex justify-between py-2"><span>{d.item_name}</span><strong className="tabular-nums">{d.quantity} sold</strong></li>
                      ))}
                    </ul>
                  )}
                </Card>
                <Card>
                  <h2 className="mb-3 text-base font-semibold">Customer Reviews</h2>
                  {!analyticsQuery.data?.reviews.length ? <EmptyState title="No reviews yet" description="Customer feedback appears here." /> : (
                    <ul className="divide-y divide-[#E4DFD5] text-sm">
                      {analyticsQuery.data.reviews.map((r) => (
                        <li key={r.id} className="py-2"><Badge tone="success">{r.rating} / 5</Badge> <span className="ml-2 text-[#615D56]">{r.comment || "No comment"}</span></li>
                      ))}
                    </ul>
                  )}
                </Card>
              </div>
            </div>
          )}

          {section === "support" && (
            <div className="space-y-6 animate-fade-up">
              <Card>
                <h2 className="mb-1 text-base font-semibold">Contact DineOS Platform Support</h2>
                <p className="mb-4 text-xs text-[#615D56]">
                  Report a technical issue or request assistance. Your Restaurant ID ({currentRestQuery.data?.restaurant_code || "Pending"}) is attached automatically.
                </p>
                <form onSubmit={(e) => { e.preventDefault(); createSupportTicket.mutate(); }} className="space-y-3">
                  <div className="grid gap-2 sm:grid-cols-3">
                    <input value={supportSubject} onChange={(e) => setSupportSubject(e.target.value)} placeholder="Subject (e.g. Kitchen ticket delay)" required className="sm:col-span-2 h-9 rounded-md border border-[#CBD5E1] px-3 text-sm" />
                    <select value={supportPriority} onChange={(e) => setSupportPriority(e.target.value)} className="h-9 rounded-md border border-[#CBD5E1] bg-white px-2 text-sm">
                      <option value="LOW">Low Priority</option>
                      <option value="MEDIUM">Medium Priority</option>
                      <option value="HIGH">High Priority</option>
                      <option value="CRITICAL">Critical</option>
                    </select>
                  </div>
                  <textarea value={supportMessage} onChange={(e) => setSupportMessage(e.target.value)} placeholder="Describe the issue..." required rows={3} className="w-full rounded-md border border-[#CBD5E1] p-3 text-sm" />
                  <Button type="submit" size="sm" loading={createSupportTicket.isPending}>Submit Support Ticket</Button>
                </form>
              </Card>
              <Card>
                <h2 className="mb-3 text-base font-semibold">Your Support Tickets</h2>
                {!supportTicketsQuery.data?.length ? (
                  <EmptyState title="No support tickets" description="Submitted tickets and platform admin status updates appear here." />
                ) : (
                  <ul className="divide-y divide-[#E4DFD5] text-sm">
                    {supportTicketsQuery.data.map((t) => (
                      <li key={t.id} className="flex items-center justify-between py-2.5">
                        <div>
                          <span className="mr-2 font-mono text-xs font-bold text-[#C84B31]">{t.ticket_code}</span>
                          <span className="font-semibold">{t.subject}</span>
                        </div>
                        <Badge tone={t.status === "RESOLVED" || t.status === "CLOSED" ? "success" : "info"}>{t.status}</Badge>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
            </div>
          )}
        </main>
      </div>

      {qrModalTable && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <Card className="w-full max-w-sm text-center">
            <div className="mb-3 flex items-center justify-between">
              <strong className="text-base">Table {qrModalTable.table_number} — Live QR</strong>
              <button onClick={() => setQrModalTable(null)}><X className="h-5 w-5" /></button>
            </div>
            <div className="mx-auto flex h-56 w-56 items-center justify-center rounded-lg border border-[#E4DFD5] bg-white p-3">
              {qrSvgMarkup ? (
                <div className="h-full w-full [&>svg]:h-full [&>svg]:w-full" dangerouslySetInnerHTML={{ __html: qrSvgMarkup }} />
              ) : (
                <div className="h-44 w-44 animate-pulse rounded bg-[#E4DFD5]" />
              )}
            </div>
            <p className="mt-3 text-xs text-[#615D56]">Scan to join Table {qrModalTable.table_number} shared cart</p>
            <div className="mt-4 flex flex-col gap-2">
              <Button onClick={() => downloadQrSvg(qrModalTable)}>
                <Download className="h-4 w-4" /> Download Printable QR (.svg)
              </Button>
              {qrModalTable.qr_token && (
                <Link
                  href={`/t/${qrModalTable.qr_token}`}
                  target="_blank"
                  className="inline-flex items-center justify-center gap-2 rounded-md border border-[#E4DFD5] bg-white px-4 py-2 text-sm font-semibold hover:bg-[#F7F4EE]"
                >
                  Open Live Customer QR <ExternalLink className="h-4 w-4" />
                </Link>
              )}
            </div>
          </Card>
        </div>
      )}
    </PortalGuard>
  );
}
