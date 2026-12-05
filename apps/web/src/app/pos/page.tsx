"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Banknote, CreditCard, LogOut, Printer, Receipt, Smartphone } from "lucide-react";
import { PortalGuard } from "@/components/portal-guard";
import { Alert, Badge, Button, Card, EmptyState } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { useAuthStore } from "@/stores/auth";

interface InvoiceData {
  id: string;
  invoice_number: string;
  subtotal_amount: number;
  discount_amount: number;
  cgst_amount: number;
  sgst_amount: number;
  total_amount: number;
  paid_amount: number;
  balance_due: number;
  payment_status: string;
  line_items: { order_number: string; item_name: string; quantity: number; line_total: number }[];
}

interface OpenSession {
  session_id: string;
  table_number: string;
  status: string;
  order_count: number;
  subtotal_amount: number;
  invoice: InvoiceData | null;
}

interface ClosingReport {
  total_collected: number;
  total_refunded: number;
  net_revenue: number;
  by_method: Record<string, number>;
}

export default function POSPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { user, clearSession } = useAuthStore();
  const [selectedSessionId, setSelectedSessionId] = useState<string | null>(null);
  const [discount, setDiscount] = useState("0");
  const [payAmount, setPayAmount] = useState("");
  const [payMethod, setPayMethod] = useState<"CASH" | "CARD_POS" | "UPI_COUNTER">("CASH");
  const [notice, setNotice] = useState<{ type: "success" | "error"; message: string } | null>(null);

  const sessionsQuery = useQuery({
    queryKey: ["pos-sessions"],
    queryFn: () => apiFetch<OpenSession[]>("/billing/open-sessions"),
    enabled: Boolean(user),
    refetchInterval: 20_000,
  });

  const reportQuery = useQuery({
    queryKey: ["pos-closing-report"],
    queryFn: () => apiFetch<ClosingReport>("/billing/closing-report"),
    enabled: Boolean(user),
  });

  const generateInvoice = useMutation({
    mutationFn: (sessionId: string) =>
      apiFetch<InvoiceData>("/billing/invoices", {
        method: "POST",
        body: JSON.stringify({ table_session_id: sessionId, discount_amount: discount || "0" }),
      }),
    onSuccess: (inv) => {
      setPayAmount(inv.balance_due.toFixed(2));
      setNotice({ type: "success", message: `Invoice ${inv.invoice_number} generated.` });
      queryClient.invalidateQueries({ queryKey: ["pos-sessions"] });
    },
    onError: (err) => setNotice({ type: "error", message: err instanceof Error ? err.message : "Failed" }),
  });

  const recordPayment = useMutation({
    mutationFn: ({ invoiceId, amount }: { invoiceId: string; amount: string }) =>
      apiFetch<{ invoice_status: string; balance_due: number }>(`/billing/invoices/${invoiceId}/payments`, {
        method: "POST",
        body: JSON.stringify({
          method: payMethod,
          amount,
          idempotency_key: `pos_${invoiceId}_${Date.now()}`,
        }),
      }),
    onSuccess: (res) => {
      setNotice({ type: "success", message: `Payment recorded. Status: ${res.invoice_status}` });
      setPayAmount(res.balance_due > 0 ? res.balance_due.toFixed(2) : "");
      queryClient.invalidateQueries({ queryKey: ["pos-sessions"] });
      queryClient.invalidateQueries({ queryKey: ["pos-closing-report"] });
    },
    onError: (err) => setNotice({ type: "error", message: err instanceof Error ? err.message : "Failed" }),
  });

  const activeSession = sessionsQuery.data?.find((s) => s.session_id === selectedSessionId) || sessionsQuery.data?.[0];
  const inv = activeSession?.invoice;

  const handleLogout = async () => {
    await apiFetch("/auth/logout", { method: "POST" }).catch(() => undefined);
    clearSession();
    router.push("/pos/login");
  };

  return (
    <PortalGuard allowedRoles={["CASHIER"]} portalName="Cashier & POS Portal" loginPath="/pos/login">
    <div className="min-h-screen bg-[#F7F4EE] text-[#171614]">
      <header className="border-b border-[#1E293B] bg-[#171614] px-6 py-4 text-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="flex h-9 w-9 items-center justify-center rounded-md bg-[#2E332F]">
              <Receipt className="h-4 w-4 text-[#C84B31]" />
            </span>
            <div>
              <h1 className="text-base font-bold">DineOS Cashier &amp; POS Terminal</h1>
              <p className="text-xs text-[#94A3B8]">
                {user?.full_name} • Net Collected Today: <strong className="text-white tabular-nums">₹{(reportQuery.data?.net_revenue ?? 0).toFixed(2)}</strong>
              </p>
            </div>
          </div>
          <Button variant="outline" size="sm" onClick={handleLogout}>
            <LogOut className="h-4 w-4" /> Sign Out
          </Button>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-4 p-6">
        {notice && <Alert type={notice.type} message={notice.message} />}

        <div className="grid gap-6 lg:grid-cols-3">
          <Card>
            <h2 className="mb-3 text-base font-semibold">Open Table Sessions</h2>
            {!sessionsQuery.data?.length ? (
              <EmptyState title="No open tables" description="Active table sessions appear here for billing." />
            ) : (
              <div className="space-y-2.5">
                {sessionsQuery.data.map((s) => (
                  <button
                    key={s.session_id}
                    onClick={() => {
                      setSelectedSessionId(s.session_id);
                      if (s.invoice) setPayAmount(s.invoice.balance_due.toFixed(2));
                    }}
                    className={`w-full rounded-md border p-3 text-left transition-colors ${
                      activeSession?.session_id === s.session_id
                        ? "border-[#C84B31] bg-[#F7F4EE]"
                        : "border-[#E4DFD5] bg-white hover:bg-[#F7F4EE]"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <strong>Table {s.table_number}</strong>
                      <Badge tone={s.status === "BILL_REQUESTED" ? "warning" : "neutral"}>{s.status}</Badge>
                    </div>
                    <div className="mt-1 text-xs text-[#615D56] tabular-nums">
                      {s.order_count} orders • Subtotal ₹{s.subtotal_amount.toFixed(2)}
                    </div>
                  </button>
                ))}
              </div>
            )}
          </Card>

          <Card>
            <div className="mb-3 flex items-center justify-between">
              <div className="flex items-center gap-2"><Receipt className="h-5 w-5 text-[#C84B31]" /><h2 className="text-base font-semibold">Itemized GST Bill</h2></div>
              {inv && <Button variant="outline" size="sm" onClick={() => window.print()}><Printer className="h-4 w-4" /> Print</Button>}
            </div>

            {!activeSession ? (
              <EmptyState title="Select a table" description="Choose an open table session on the left." />
            ) : !inv ? (
              <div className="space-y-4">
                <p className="text-sm text-[#615D56]">
                  Table <strong>{activeSession.table_number}</strong> has {activeSession.order_count} orders totaling{" "}
                  <strong className="tabular-nums">₹{activeSession.subtotal_amount.toFixed(2)}</strong> before GST.
                </p>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Discount (₹)</label>
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    value={discount}
                    onChange={(e) => setDiscount(e.target.value)}
                    className="h-9 w-full rounded-md border border-[#CBD5E1] px-3 text-sm"
                  />
                </div>
                <Button className="w-full" loading={generateInvoice.isPending} onClick={() => generateInvoice.mutate(activeSession.session_id)}>
                  Generate GST Invoice
                </Button>
              </div>
            ) : (
              <div>
                <div className="mb-2 flex justify-between font-mono text-xs text-[#615D56]">
                  <span>{inv.invoice_number}</span>
                  <Badge tone={inv.payment_status === "PAID" ? "success" : "warning"}>{inv.payment_status}</Badge>
                </div>
                <div className="max-h-56 divide-y divide-[#E4DFD5] overflow-y-auto text-sm">
                  {inv.line_items.map((it, idx) => (
                    <div key={idx} className="flex justify-between py-2">
                      <span>{it.quantity}x {it.item_name}</span>
                      <span className="tabular-nums">₹{it.line_total.toFixed(2)}</span>
                    </div>
                  ))}
                </div>
                <div className="mt-3 space-y-1 border-t border-[#E4DFD5] pt-3 text-sm tabular-nums">
                  <div className="flex justify-between"><span>Subtotal</span><span>₹{inv.subtotal_amount.toFixed(2)}</span></div>
                  <div className="flex justify-between text-[#615D56]"><span>CGST (2.5%) + SGST (2.5%)</span><span>₹{(inv.cgst_amount + inv.sgst_amount).toFixed(2)}</span></div>
                  <div className="flex justify-between font-bold text-base"><span>Grand Total</span><span>₹{inv.total_amount.toFixed(2)}</span></div>
                  <div className="flex justify-between text-[#C84B31] font-semibold"><span>Balance Due</span><span>₹{inv.balance_due.toFixed(2)}</span></div>
                </div>
              </div>
            )}
          </Card>

          <Card>
            <h2 className="mb-3 text-base font-semibold">Payment Settlement</h2>
            {!inv ? (
              <EmptyState title="No invoice yet" description="Generate the GST invoice to accept Cash, Card, or UPI." />
            ) : (
              <div className="space-y-4">
                <div className="grid grid-cols-3 gap-2">
                  <Button variant={payMethod === "CASH" ? "secondary" : "outline"} size="sm" onClick={() => setPayMethod("CASH")}>
                    <Banknote className="h-4 w-4" /> Cash
                  </Button>
                  <Button variant={payMethod === "CARD_POS" ? "secondary" : "outline"} size="sm" onClick={() => setPayMethod("CARD_POS")}>
                    <CreditCard className="h-4 w-4" /> Card
                  </Button>
                  <Button variant={payMethod === "UPI_COUNTER" ? "secondary" : "outline"} size="sm" onClick={() => setPayMethod("UPI_COUNTER")}>
                    <Smartphone className="h-4 w-4" /> UPI
                  </Button>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Amount to Collect (Split/Partial supported)</label>
                  <input
                    type="number"
                    step="0.01"
                    value={payAmount}
                    onChange={(e) => setPayAmount(e.target.value)}
                    className="h-10 w-full rounded-md border border-[#CBD5E1] px-3 text-sm tabular-nums"
                  />
                </div>
                <Button
                  className="w-full"
                  disabled={inv.balance_due <= 0 || !payAmount}
                  loading={recordPayment.isPending}
                  onClick={() => recordPayment.mutate({ invoiceId: inv.id, amount: payAmount })}
                >
                  Record {payMethod.replace("_", " ")} Payment
                </Button>
              </div>
            )}
          </Card>
        </div>
      </main>
    </div>
    </PortalGuard>
  );
}
