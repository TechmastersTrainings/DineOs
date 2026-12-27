"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  BarChart3,
  Building2,
  Download,
  IndianRupee,
  Plus,
  Printer,
  Receipt,
  RefreshCw,
  TrendingUp,
  Users,
  UtensilsCrossed,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { CardModal, SquareActionCard } from "@/components/ui/square-card";
import { apiRequest } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { publicEnv } from "@/lib/env";

interface FinancialSummary {
  gross_revenue: string;
  discounts_total: string;
  refunds_total: string;
  net_revenue: string;
  tax_total: string;
  purchase_spend: string;
  operating_expenses: string;
  estimated_gross_profit: string;
  estimated_net_profit: string;
}

interface SalesReport {
  total_orders: number;
  completed_orders: number;
  cancelled_orders: number;
  net_revenue: string;
  average_order_value: string;
  table_occupancy_percent: number;
  total_customers: number;
  repeat_customers: number;
  best_selling_items: Array<{ item_name: string; quantity_sold: number; revenue: string }>;
  branch_comparison: Array<{
    branch_id: string;
    branch_name: string;
    orders_count: number;
    revenue: string;
  }>;
}

interface ExpenseRow {
  id: string;
  category: string;
  title: string;
  amount: string;
  expense_date: string;
}

export function FinanceReportsPanel({ branchId }: { branchId: string }) {
  const { accessToken, user } = useAuth();
  const restaurantId = user?.restaurant_id ?? null;

  const [summary, setSummary] = useState<FinancialSummary | null>(null);
  const [report, setReport] = useState<SalesReport | null>(null);
  const [expenses, setExpenses] = useState<ExpenseRow[]>([]);
  const [notice, setNotice] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [modal, setModal] = useState<null | "add_expense" | "expenses">(null);

  const [category, setCategory] = useState("RENT");
  const [title, setTitle] = useState("");
  const [amount, setAmount] = useState("");
  const [expenseDate, setExpenseDate] = useState(() => new Date().toISOString().slice(0, 10));

  const loadData = useCallback(async () => {
    if (!accessToken || !restaurantId || !branchId) return;
    try {
      const [sum, rep, exp] = await Promise.all([
        apiRequest<FinancialSummary>(
          `/restaurants/${restaurantId}/branches/${branchId}/finance/summary`,
          { accessToken },
        ),
        apiRequest<SalesReport>(`/restaurants/${restaurantId}/reports/sales`, { accessToken }),
        apiRequest<ExpenseRow[]>(
          `/restaurants/${restaurantId}/branches/${branchId}/finance/expenses`,
          { accessToken },
        ),
      ]);
      setSummary(sum);
      setReport(rep);
      setExpenses(exp);
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to load finance & reports.",
      });
    }
  }, [accessToken, restaurantId, branchId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleAddExpense = async (e: FormEvent) => {
    e.preventDefault();
    if (!accessToken || !restaurantId || !branchId) return;
    setNotice(null);
    try {
      await apiRequest(`/restaurants/${restaurantId}/branches/${branchId}/finance/expenses`, {
        method: "POST",
        accessToken,
        body: JSON.stringify({
          category,
          title: title.trim(),
          amount,
          expense_date: expenseDate,
          payment_method: "BANK_TRANSFER",
        }),
      });
      setTitle("");
      setAmount("");
      setModal(null);
      setNotice({ type: "success", text: "Expense recorded." });
      await loadData();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to record expense.",
      });
    }
  };

  const handleDownloadCsv = async () => {
    if (!accessToken || !restaurantId) return;
    try {
      const res = await fetch(
        `${publicEnv.NEXT_PUBLIC_API_URL}/restaurants/${restaurantId}/reports/sales/export-csv`,
        {
          headers: { Authorization: `Bearer ${accessToken}` },
          credentials: "include",
        },
      );
      if (!res.ok) throw new Error("Export failed.");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "dineos-sales-report.csv";
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Could not export CSV.",
      });
    }
  };

  if (!branchId) {
    return (
      <div className="border border-brand-border bg-brand-surface p-5 text-sm text-brand-muted">
        Select a branch first to view finance and sales analytics.
      </div>
    );
  }

  const finBars = summary
    ? [
        { label: "Gross Revenue", value: Math.max(0, Number(summary.gross_revenue)), color: "bg-brand-blue" },
        { label: "Net Revenue", value: Math.max(0, Number(summary.net_revenue)), color: "bg-green-600" },
        { label: "Taxes (GST)", value: Math.max(0, Number(summary.tax_total)), color: "bg-amber-500" },
        { label: "Expenses", value: Math.max(0, Number(summary.operating_expenses)), color: "bg-red-500" },
        { label: "Est. Profit", value: Math.max(0, Number(summary.estimated_net_profit)), color: "bg-brand-navy" },
      ]
    : [];
  const maxFin = Math.max(1, ...finBars.map((b) => b.value));
  const maxDishQty = Math.max(1, ...(report?.best_selling_items.map((i) => i.quantity_sold) ?? [1]));
  const maxBranchRev = Math.max(
    1,
    ...(report?.branch_comparison.map((b) => Number(b.revenue)) ?? [1]),
  );

  return (
    <div className="space-y-6">
      {notice ? (
        <div
          role={notice.type === "error" ? "alert" : "status"}
          className={`border px-4 py-3 text-sm ${
            notice.type === "error"
              ? "border-red-200 bg-red-50 text-red-700"
              : "border-green-200 bg-green-50 text-green-800"
          }`}
        >
          {notice.text}
        </div>
      ) : null}

      {/* Top Square Action & KPI Cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
        <SquareActionCard
          icon={Plus}
          title="Add Expense"
          subtitle="Record cost"
          dashed
          onClick={() => setModal("add_expense")}
        />
        <SquareActionCard
          icon={IndianRupee}
          title="Net Revenue"
          subtitle={summary ? `₹${summary.net_revenue}` : "Loading..."}
          onClick={() => void loadData()}
        />
        <SquareActionCard
          icon={TrendingUp}
          title="Est. Profit"
          subtitle={summary ? `₹${summary.estimated_net_profit}` : "Loading..."}
          onClick={() => void loadData()}
        />
        <SquareActionCard
          icon={BarChart3}
          title="Avg Order"
          subtitle={report ? `₹${report.average_order_value}` : "Loading..."}
          badge={report ? `${report.table_occupancy_percent}% full` : undefined}
          onClick={() => void loadData()}
        />
        <SquareActionCard
          icon={Users}
          title="Customers"
          subtitle={report ? `${report.total_customers} total` : "Loading..."}
          badge={report ? `${report.repeat_customers} repeat` : undefined}
          onClick={() => void loadData()}
        />
        <SquareActionCard
          icon={Receipt}
          title="Expenses"
          subtitle={summary ? `₹${summary.operating_expenses}` : `${expenses.length} entries`}
          onClick={() => setModal("expenses")}
        />
        <SquareActionCard
          icon={Download}
          title="Export CSV"
          subtitle="Download report"
          onClick={() => void handleDownloadCsv()}
        />
        <SquareActionCard
          icon={Printer}
          title="Print Report"
          subtitle="Save PDF / print"
          onClick={() => window.print()}
        />
        <SquareActionCard
          icon={RefreshCw}
          title="Refresh"
          subtitle="Sync analytics"
          onClick={() => void loadData()}
        />
      </div>

      {/* Live Visual Analytics Charts */}
      <div className="grid gap-4 lg:grid-cols-3">
        {/* Financial Breakdown Bar Chart */}
        <section className="border border-brand-border bg-white p-5">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-brand-navy">
            <BarChart3 className="h-4 w-4 text-brand-blue" aria-hidden="true" />
            Financial Breakdown
          </h3>
          <div className="mt-4 space-y-3">
            {finBars.map((bar) => (
              <div key={bar.label}>
                <div className="flex justify-between text-xs">
                  <span className="text-brand-muted">{bar.label}</span>
                  <span className="font-semibold text-brand-navy">₹{bar.value.toFixed(2)}</span>
                </div>
                <div className="mt-1 h-2.5 w-full bg-brand-surface">
                  <div
                    className={`h-full ${bar.color}`}
                    style={{ width: `${Math.max(2, Math.round((bar.value / maxFin) * 100))}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Best-Selling Dishes Chart */}
        <section className="border border-brand-border bg-white p-5">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-brand-navy">
            <UtensilsCrossed className="h-4 w-4 text-brand-blue" aria-hidden="true" />
            Top Selling Dishes
          </h3>
          {!report || report.best_selling_items.length === 0 ? (
            <p className="mt-4 text-xs text-brand-muted">No completed sales yet.</p>
          ) : (
            <div className="mt-4 space-y-3">
              {report.best_selling_items.slice(0, 5).map((item) => (
                <div key={item.item_name}>
                  <div className="flex justify-between text-xs">
                    <span className="truncate pr-2 text-brand-navy">{item.item_name}</span>
                    <span className="shrink-0 text-brand-muted">
                      {item.quantity_sold} • ₹{item.revenue}
                    </span>
                  </div>
                  <div className="mt-1 h-2.5 w-full bg-brand-surface">
                    <div
                      className="h-full bg-brand-blue"
                      style={{
                        width: `${Math.max(6, Math.round((item.quantity_sold / maxDishQty) * 100))}%`,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Branch Comparison Chart */}
        <section className="border border-brand-border bg-white p-5">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-brand-navy">
            <Building2 className="h-4 w-4 text-brand-blue" aria-hidden="true" />
            Branch Performance
          </h3>
          {!report || report.branch_comparison.length === 0 ? (
            <p className="mt-4 text-xs text-brand-muted">No branch data yet.</p>
          ) : (
            <div className="mt-4 space-y-3">
              {report.branch_comparison.map((b) => (
                <div key={b.branch_id}>
                  <div className="flex justify-between text-xs">
                    <span className="truncate pr-2 text-brand-navy">{b.branch_name}</span>
                    <span className="shrink-0 text-brand-muted">
                      {b.orders_count} orders • ₹{b.revenue}
                    </span>
                  </div>
                  <div className="mt-1 h-2.5 w-full bg-brand-surface">
                    <div
                      className="h-full bg-brand-navy"
                      style={{
                        width: `${Math.max(4, Math.round((Number(b.revenue) / maxBranchRev) * 100))}%`,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      <CardModal
        open={modal === "add_expense"}
        title="Record Operating Expense"
        onClose={() => setModal(null)}
      >
        <form onSubmit={handleAddExpense} className="space-y-3">
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="h-10 w-full border border-brand-border bg-white px-3 text-sm"
          >
            <option value="RENT">Rent</option>
            <option value="ELECTRICITY">Electricity</option>
            <option value="SALARIES">Salaries</option>
            <option value="MAINTENANCE">Maintenance</option>
            <option value="MARKETING">Marketing</option>
            <option value="OTHER">Other</option>
          </select>
          <input
            required
            placeholder="Title (e.g. Electricity Bill)"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="h-10 w-full border border-brand-border bg-white px-3 text-sm"
          />
          <div className="grid grid-cols-2 gap-3">
            <input
              required
              type="number"
              min="1"
              step="0.01"
              placeholder="Amount (₹)"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              className="h-10 border border-brand-border bg-white px-3 text-sm"
            />
            <input
              required
              type="date"
              value={expenseDate}
              onChange={(e) => setExpenseDate(e.target.value)}
              className="h-10 border border-brand-border bg-white px-3 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setModal(null)}>
              Cancel
            </Button>
            <Button type="submit">Save Expense</Button>
          </div>
        </form>
      </CardModal>

      <CardModal open={modal === "expenses"} title="Recent Expenses" onClose={() => setModal(null)}>
        {expenses.length === 0 ? (
          <p className="text-sm text-brand-muted">No expenses recorded for this branch.</p>
        ) : (
          <ul className="divide-y divide-brand-border text-sm">
            {expenses.map((exp) => (
              <li key={exp.id} className="flex justify-between py-2">
                <div>
                  <p className="font-medium text-brand-navy">{exp.title}</p>
                  <p className="text-xs text-brand-muted">
                    {exp.category} • {exp.expense_date}
                  </p>
                </div>
                <span className="font-medium text-brand-navy">₹{exp.amount}</span>
              </li>
            ))}
          </ul>
        )}
      </CardModal>
    </div>
  );
}
