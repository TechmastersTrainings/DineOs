"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  ArrowLeft,
  Database,
  Download,
  FileSpreadsheet,
  Lock,
  Play,
  Search,
  ShieldAlert,
  Table2,
  Terminal,
} from "lucide-react";
import { Alert, Badge, Button, Card, EmptyState } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { useAuthStore } from "@/stores/auth";

interface TableColumnMeta {
  name: string;
  type: string;
  nullable: boolean;
  primary_key: boolean;
  masked: boolean;
}

interface TableMeta {
  name: string;
  row_count: number;
  columns: TableColumnMeta[];
}

interface TablesResponse {
  dialect: string;
  alembic_version: string | null;
  total_tables: number;
  tables: TableMeta[];
}

interface RowsResponse {
  table: string;
  total: number;
  columns: string[];
  rows: Record<string, unknown>[];
}

interface QueryResult {
  columns: string[];
  rows: Record<string, unknown>[];
  row_count: number;
  execution_ms: number;
}

export default function DatabasePortalPage() {
  const { user, accessToken } = useAuthStore();
  const isSuperAdmin = Boolean(user && user.role === "SUPER_ADMIN");

  const [mode, setMode] = useState<"browser" | "sql" | "backup">("browser");
  const [tableSearch, setTableSearch] = useState("");
  const [selectedTable, setSelectedTable] = useState<string>("restaurants");
  const [rowSearch, setRowSearch] = useState("");
  const [restCodeFilter, setRestCodeFilter] = useState("");
  const [offset, setOffset] = useState(0);
  const [sqlText, setSqlText] = useState(
    "SELECT restaurant_code, name, status, email, created_at FROM restaurants ORDER BY created_at DESC",
  );
  const [backupCode, setBackupCode] = useState("DINE-REST-000001");
  const [notice, setNotice] = useState<{ type: "success" | "error"; message: string } | null>(null);

  const tablesQuery = useQuery({
    queryKey: ["db-tables"],
    queryFn: () => apiFetch<TablesResponse>("/admin/database/tables"),
    enabled: isSuperAdmin,
  });

  const rowsQuery = useQuery({
    queryKey: ["db-rows", selectedTable, offset, rowSearch, restCodeFilter],
    queryFn: () => {
      const p = new URLSearchParams({ limit: "50", offset: String(offset) });
      if (rowSearch.trim()) p.set("q", rowSearch.trim());
      if (restCodeFilter.trim()) p.set("restaurant_code", restCodeFilter.trim());
      return apiFetch<RowsResponse>(`/admin/database/tables/${selectedTable}/rows?${p.toString()}`);
    },
    enabled: isSuperAdmin && mode === "browser" && Boolean(selectedTable),
  });

  const runSql = useMutation({
    mutationFn: () =>
      apiFetch<QueryResult>("/admin/database/query", {
        method: "POST",
        body: JSON.stringify({ sql: sqlText }),
      }),
    onError: (err) => setNotice({ type: "error", message: err instanceof Error ? err.message : "Query failed" }),
  });

  if (!isSuperAdmin) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F7F4EE] p-6">
        <Card className="max-w-md text-center animate-pop-in">
          <ShieldAlert className="mx-auto h-8 w-8 text-[#DC2626]" />
          <h1 className="mt-3 text-lg font-semibold">Super Admin Database Access Only</h1>
          <p className="mt-1 text-sm text-[#615D56]">Sign in with a Platform Super Admin account to inspect database tables.</p>
          <Link href="/login" className="mt-4 inline-block rounded-md bg-[#171614] px-4 py-2 text-sm font-semibold text-white">
            Sign In
          </Link>
        </Card>
      </div>
    );
  }

  const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
  const currentTableMeta = tablesQuery.data?.tables.find((t) => t.name === selectedTable);
  const filteredTables = (tablesQuery.data?.tables ?? []).filter((t) =>
    t.name.toLowerCase().includes(tableSearch.trim().toLowerCase()),
  );

  const exportTableCsv = async () => {
    const p = new URLSearchParams();
    if (restCodeFilter.trim()) p.set("restaurant_code", restCodeFilter.trim());
    const qs = p.toString();
    const res = await fetch(`${apiUrl}/admin/database/tables/${selectedTable}/export.csv${qs ? `?${qs}` : ""}`, {
      headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
    });
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${selectedTable}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const downloadTenantBackup = async () => {
    setNotice(null);
    const res = await fetch(`${apiUrl}/admin/database/restaurants/${encodeURIComponent(backupCode.trim())}/backup.json`, {
      headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
    });
    if (!res.ok) {
      setNotice({ type: "error", message: `Restaurant ID "${backupCode}" not found.` });
      return;
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${backupCode.trim()}-backup.json`;
    a.click();
    URL.revokeObjectURL(url);
    setNotice({ type: "success", message: `Downloaded full JSON backup for ${backupCode.trim()}.` });
  };

  return (
    <div className="min-h-screen bg-[#F7F4EE] text-[#171614]">
      <header className="border-b border-[#1E293B] bg-[#171614] px-6 py-4 text-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
          <div>
            <Link href="/admin" className="inline-flex items-center gap-1 text-xs text-[#94A3B8] hover:text-white">
              <ArrowLeft className="h-3.5 w-3.5" /> Back to Platform Super Admin
            </Link>
            <div className="mt-1 flex items-center gap-2.5">
              <Database className="h-5 w-5 text-[#C84B31]" />
              <h1 className="text-lg font-bold">DineOS Database &amp; Data Explorer Portal</h1>
              {tablesQuery.data && (
                <Badge tone="info">
                  {tablesQuery.data.dialect.toUpperCase()} • {tablesQuery.data.total_tables} tables
                </Badge>
              )}
              {tablesQuery.data?.alembic_version && (
                <span className="rounded bg-[#2E332F] px-2 py-0.5 font-mono text-[11px] text-[#6EE7B7]">
                  {tablesQuery.data.alembic_version}
                </span>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2 text-xs">
            <span className="inline-flex items-center gap-1 rounded-full bg-[#059669]/20 px-3 py-1 font-semibold text-[#6EE7B7]">
              <Lock className="h-3.5 w-3.5" /> Secrets Masked &amp; Audited
            </span>
          </div>
        </div>
      </header>

      <div className="border-b border-[#E4DFD5] bg-white px-6">
        <div className="mx-auto flex max-w-7xl gap-2 py-2.5 text-xs font-semibold">
          <button
            onClick={() => setMode("browser")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 ${
              mode === "browser" ? "bg-[#171614] text-white" : "text-[#615D56] hover:bg-[#F7F4EE]"
            }`}
          >
            <Table2 className="h-3.5 w-3.5" /> Table Data Browser
          </button>
          <button
            onClick={() => setMode("sql")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 ${
              mode === "sql" ? "bg-[#171614] text-white" : "text-[#615D56] hover:bg-[#F7F4EE]"
            }`}
          >
            <Terminal className="h-3.5 w-3.5" /> Read-Only SQL Console
          </button>
          <button
            onClick={() => setMode("backup")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 ${
              mode === "backup" ? "bg-[#171614] text-white" : "text-[#615D56] hover:bg-[#F7F4EE]"
            }`}
          >
            <Download className="h-3.5 w-3.5" /> Tenant Backup Export
          </button>
        </div>
      </div>

      <main className="mx-auto max-w-7xl p-6 animate-fade-up">
        {notice && <div className="mb-4"><Alert type={notice.type} message={notice.message} /></div>}

        {mode === "browser" && (
          <div className="grid gap-6 lg:grid-cols-[260px_1fr]">
            <Card className="p-3 h-fit">
              <div className="relative mb-3">
                <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[#615D56]" />
                <input
                  value={tableSearch}
                  onChange={(e) => setTableSearch(e.target.value)}
                  placeholder="Filter tables..."
                  className="h-8 w-full rounded-md border border-[#CBD5E1] pl-8 pr-2 text-xs"
                />
              </div>
              <div className="max-h-[70vh] space-y-1 overflow-y-auto pr-1">
                {filteredTables.map((t) => (
                  <button
                    key={t.name}
                    onClick={() => {
                      setSelectedTable(t.name);
                      setOffset(0);
                    }}
                    className={`flex w-full items-center justify-between rounded-md px-2.5 py-1.5 text-left text-xs transition-colors ${
                      selectedTable === t.name
                        ? "bg-[#171614] font-semibold text-white"
                        : "text-[#171614] hover:bg-[#F7F4EE]"
                    }`}
                  >
                    <span className="truncate font-mono">{t.name}</span>
                    <span className={`ml-2 shrink-0 tabular-nums text-[11px] ${selectedTable === t.name ? "text-[#E4DFD5]" : "text-[#615D56]"}`}>
                      {t.row_count}
                    </span>
                  </button>
                ))}
              </div>
            </Card>

            <div className="space-y-4 min-w-0">
              <Card className="p-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="font-mono text-base font-bold">{selectedTable}</h2>
                    <p className="text-xs text-[#615D56]">
                      {rowsQuery.data?.total ?? 0} total rows • {currentTableMeta?.columns.length ?? 0} columns
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <input
                      value={restCodeFilter}
                      onChange={(e) => {
                        setRestCodeFilter(e.target.value);
                        setOffset(0);
                      }}
                      placeholder="Filter DINE-REST-000001"
                      className="h-8 w-44 rounded-md border border-[#CBD5E1] px-2.5 text-xs font-mono"
                    />
                    <input
                      value={rowSearch}
                      onChange={(e) => {
                        setRowSearch(e.target.value);
                        setOffset(0);
                      }}
                      placeholder="Search text columns..."
                      className="h-8 w-44 rounded-md border border-[#CBD5E1] px-2.5 text-xs"
                    />
                    <Button variant="outline" size="sm" onClick={exportTableCsv}>
                      <FileSpreadsheet className="h-3.5 w-3.5" /> CSV
                    </Button>
                  </div>
                </div>

                {currentTableMeta && (
                  <div className="mt-3 flex flex-wrap gap-1.5 border-t border-[#E4DFD5] pt-3">
                    {currentTableMeta.columns.map((c) => (
                      <span
                        key={c.name}
                        className={`rounded px-2 py-0.5 font-mono text-[11px] ${
                          c.masked
                            ? "bg-[#FEF2F2] text-[#DC2626]"
                            : c.primary_key
                              ? "bg-[#FFF5EF] text-[#C2410C]"
                              : "bg-[#F7F4EE] text-[#615D56]"
                        }`}
                      >
                        {c.name} ({c.type.split("(")[0]})
                        {c.masked ? " • masked" : ""}
                      </span>
                    ))}
                  </div>
                )}
              </Card>

              <Card className="p-0 overflow-hidden">
                {!rowsQuery.data?.rows.length ? (
                  <div className="p-8">
                    <EmptyState title="No rows found" description="Try clearing filters or selecting another table." />
                  </div>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-[#E4DFD5] bg-[#F7F4EE] font-mono text-[#615D56]">
                        <tr>
                          {rowsQuery.data.columns.map((col) => (
                            <th key={col} className="whitespace-nowrap px-3 py-2.5 font-semibold">{col}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#E4DFD5]">
                        {rowsQuery.data.rows.map((row, idx) => (
                          <tr key={idx} className="hover:bg-[#F7F4EE]/70">
                            {rowsQuery.data!.columns.map((col) => (
                              <td key={col} className="max-w-[240px] truncate whitespace-nowrap px-3 py-2 font-mono">
                                {row[col] === null || row[col] === undefined
                                  ? "—"
                                  : typeof row[col] === "object"
                                    ? JSON.stringify(row[col])
                                    : String(row[col])}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
                {rowsQuery.data && rowsQuery.data.total > 50 && (
                  <div className="flex items-center justify-between border-t border-[#E4DFD5] px-4 py-2.5 text-xs">
                    <span className="text-[#615D56]">
                      Showing {offset + 1}–{Math.min(offset + 50, rowsQuery.data.total)} of {rowsQuery.data.total}
                    </span>
                    <div className="flex gap-2">
                      <Button variant="outline" size="sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 50))}>
                        Prev
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={offset + 50 >= rowsQuery.data.total}
                        onClick={() => setOffset(offset + 50)}
                      >
                        Next
                      </Button>
                    </div>
                  </div>
                )}
              </Card>
            </div>
          </div>
        )}

        {mode === "sql" && (
          <div className="space-y-4">
            <Card>
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold">Read-Only SQL Console (Max 100 rows)</h2>
                  <p className="text-xs text-[#615D56]">Only SELECT / WITH queries are permitted. Destructive statements are blocked and all runs are audited.</p>
                </div>
                <div className="flex flex-wrap gap-1.5 text-xs">
                  {[
                    { label: "Restaurants", sql: "SELECT restaurant_code, name, status, email FROM restaurants ORDER BY created_at DESC" },
                    { label: "Recent Orders", sql: "SELECT order_number, status, total_amount, created_at FROM orders ORDER BY created_at DESC" },
                    { label: "Open Incidents", sql: "SELECT incident_code, affected_module, severity, status, frequency FROM system_incidents ORDER BY last_seen_at DESC" },
                  ].map((preset) => (
                    <button
                      key={preset.label}
                      onClick={() => setSqlText(preset.sql)}
                      className="rounded border border-[#E4DFD5] bg-[#F7F4EE] px-2.5 py-1 font-semibold hover:bg-[#E4DFD5]"
                    >
                      {preset.label}
                    </button>
                  ))}
                </div>
              </div>
              <textarea
                value={sqlText}
                onChange={(e) => setSqlText(e.target.value)}
                rows={4}
                className="w-full rounded-md border border-[#CBD5E1] bg-[#070B14] p-3 font-mono text-xs text-[#F7F4EE] focus:border-[#C84B31] focus:outline-none"
              />
              <div className="mt-3 flex items-center justify-between">
                <span className="text-xs text-[#615D56]">
                  {runSql.data ? `${runSql.data.row_count} rows in ${runSql.data.execution_ms} ms` : "Ready"}
                </span>
                <Button size="sm" loading={runSql.isPending} onClick={() => { setNotice(null); runSql.mutate(); }}>
                  <Play className="h-3.5 w-3.5" /> Run SELECT Query
                </Button>
              </div>
            </Card>

            {runSql.data && (
              <Card className="p-0 overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-[#E4DFD5] bg-[#F7F4EE] font-mono text-[#615D56]">
                      <tr>
                        {runSql.data.columns.map((c) => (
                          <th key={c} className="whitespace-nowrap px-3 py-2.5 font-semibold">{c}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#E4DFD5]">
                      {runSql.data.rows.map((r, i) => (
                        <tr key={i}>
                          {runSql.data!.columns.map((c) => (
                            <td key={c} className="whitespace-nowrap px-3 py-2 font-mono">
                              {r[c] === null || r[c] === undefined ? "—" : String(r[c])}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            )}
          </div>
        )}

        {mode === "backup" && (
          <Card className="max-w-xl">
            <h2 className="text-base font-semibold">Per-Restaurant JSON Archive Backup</h2>
            <p className="mt-1 text-xs text-[#615D56]">
              Export a complete tenant backup bundle (branches, staff metadata, tables, menu, orders, invoices, payments, incidents, support tickets, and timeline) with secrets redacted.
            </p>
            <div className="mt-4 flex gap-2">
              <input
                value={backupCode}
                onChange={(e) => setBackupCode(e.target.value)}
                placeholder="DINE-REST-000001"
                className="h-9 flex-1 rounded-md border border-[#CBD5E1] px-3 font-mono text-sm"
              />
              <Button onClick={downloadTenantBackup}>
                <Download className="h-4 w-4" /> Download Backup (.json)
              </Button>
            </div>
          </Card>
        )}
      </main>
    </div>
  );
}
