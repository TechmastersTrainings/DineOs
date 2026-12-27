"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  IndianRupee,
  Package,
  Plus,
  ShieldAlert,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { CardModal, SquareActionCard } from "@/components/ui/square-card";
import {
  apiRequest,
  type BranchRecord,
  type IngredientRecord,
  type InventoryValuationRecord,
} from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";

export function InventoryPanel() {
  const { accessToken, user } = useAuth();
  const restaurantId = user?.restaurant_id ?? null;

  const [branches, setBranches] = useState<BranchRecord[]>([]);
  const [branchId, setBranchId] = useState("");
  const [ingredients, setIngredients] = useState<IngredientRecord[]>([]);
  const [valuation, setValuation] = useState<InventoryValuationRecord | null>(null);
  const [notice, setNotice] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [showAddModal, setShowAddModal] = useState(false);
  const [selectedIng, setSelectedIng] = useState<IngredientRecord | null>(null);

  const [name, setName] = useState("");
  const [category, setCategory] = useState("General");
  const [unit, setUnit] = useState("kg");
  const [openingStock, setOpeningStock] = useState("0");
  const [minStock, setMinStock] = useState("5");
  const [unitCost, setUnitCost] = useState("0");

  const loadBranches = useCallback(async () => {
    if (!accessToken || !restaurantId) return;
    const rows = await apiRequest<BranchRecord[]>(`/restaurants/${restaurantId}/branches`, {
      accessToken,
    });
    setBranches(rows);
    setBranchId((prev) => prev || rows[0]?.id || "");
  }, [accessToken, restaurantId]);

  const loadInventory = useCallback(async () => {
    if (!accessToken || !restaurantId || !branchId) return;
    try {
      const [rows, val] = await Promise.all([
        apiRequest<IngredientRecord[]>(
          `/restaurants/${restaurantId}/branches/${branchId}/inventory/ingredients`,
          { accessToken },
        ),
        apiRequest<InventoryValuationRecord>(
          `/restaurants/${restaurantId}/branches/${branchId}/inventory/valuation`,
          { accessToken },
        ),
      ]);
      setIngredients(rows);
      setValuation(val);
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to load inventory.",
      });
    }
  }, [accessToken, restaurantId, branchId]);

  useEffect(() => {
    void loadBranches();
  }, [loadBranches]);

  useEffect(() => {
    void loadInventory();
  }, [loadInventory]);

  const handleAddIngredient = async (event: FormEvent) => {
    event.preventDefault();
    if (!accessToken || !restaurantId || !branchId) return;
    setNotice(null);
    try {
      await apiRequest(
        `/restaurants/${restaurantId}/branches/${branchId}/inventory/ingredients`,
        {
          method: "POST",
          accessToken,
          body: JSON.stringify({
            name,
            category,
            unit,
            opening_stock: openingStock || "0",
            min_stock_level: minStock || "0",
            unit_cost: unitCost || "0",
          }),
        },
      );
      setName("");
      setOpeningStock("0");
      setShowAddModal(false);
      setNotice({ type: "success", text: "Ingredient added to inventory ledger." });
      await loadInventory();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to add ingredient.",
      });
    }
  };

  const handleQuickMove = async (ing: IngredientRecord, movementType: "STOCK_IN" | "WASTAGE") => {
    if (!accessToken || !restaurantId || !branchId) return;
    const raw = window.prompt(
      `Enter ${movementType === "STOCK_IN" ? "restock" : "wastage"} quantity (${ing.unit}) for ${ing.name}:`,
    );
    if (!raw || Number(raw) <= 0) return;
    setNotice(null);
    try {
      await apiRequest(
        `/restaurants/${restaurantId}/branches/${branchId}/inventory/ingredients/${ing.id}/movements`,
        {
          method: "POST",
          accessToken,
          body: JSON.stringify({
            movement_type: movementType,
            quantity: raw,
            reason: movementType === "WASTAGE" ? "Logged wastage" : "Manual restock",
          }),
        },
      );
      setNotice({ type: "success", text: `Updated stock for ${ing.name}.` });
      await loadInventory();
      setSelectedIng(null);
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to update stock.",
      });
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

      {branches.length > 0 ? (
        <div className="flex flex-wrap items-center gap-3">
          <label htmlFor="inv-branch-select" className="text-sm font-medium text-brand-navy">
            Branch:
          </label>
          <select
            id="inv-branch-select"
            value={branchId}
            onChange={(e) => setBranchId(e.target.value)}
            className="h-10 rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy"
          >
            {branches.map((branch) => (
              <option key={branch.id} value={branch.id}>
                {branch.name} ({branch.code})
              </option>
            ))}
          </select>
        </div>
      ) : null}

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
        <SquareActionCard
          icon={Plus}
          title="Add Ingredient"
          subtitle="Track new stock item"
          dashed
          onClick={() => setShowAddModal(true)}
        />
        <SquareActionCard
          icon={IndianRupee}
          title="Stock Value"
          subtitle={valuation ? `₹${valuation.total_stock_value}` : "Loading..."}
          onClick={() => void loadInventory()}
        />
        <SquareActionCard
          icon={AlertTriangle}
          title="Low Stock"
          subtitle={`${valuation?.low_stock_count ?? 0} item(s)`}
          badge={
            (valuation?.low_stock_count ?? 0) > 0 ? "Action needed" : "Healthy"
          }
          badgeClassName={
            (valuation?.low_stock_count ?? 0) > 0
              ? "border-amber-200 bg-amber-50 text-amber-800"
              : "border-green-200 bg-green-50 text-green-800"
          }
          onClick={() => void loadInventory()}
        />

        {ingredients.map((ing) => (
          <SquareActionCard
            key={ing.id}
            icon={Package}
            title={ing.name}
            subtitle={`${ing.current_stock} ${ing.unit}`}
            badge={ing.is_low_stock ? "Low" : ing.category}
            badgeClassName={
              ing.is_low_stock
                ? "border-amber-200 bg-amber-50 text-amber-800"
                : undefined
            }
            onClick={() => setSelectedIng(ing)}
          />
        ))}
      </div>

      <CardModal
        open={showAddModal}
        title="Add Ingredient"
        onClose={() => setShowAddModal(false)}
      >
        <form onSubmit={(e) => void handleAddIngredient(e)} className="space-y-3">
          <input
            required
            placeholder="Ingredient name (e.g. Paneer)"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="h-10 w-full rounded-md border border-brand-border px-3 text-sm"
          />
          <div className="grid grid-cols-2 gap-3">
            <input
              placeholder="Category"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="h-10 rounded-md border border-brand-border px-3 text-sm"
            />
            <input
              placeholder="Unit (kg, L, pcs)"
              value={unit}
              onChange={(e) => setUnit(e.target.value)}
              className="h-10 rounded-md border border-brand-border px-3 text-sm"
            />
            <input
              type="number"
              step="0.001"
              min="0"
              placeholder="Opening stock"
              value={openingStock}
              onChange={(e) => setOpeningStock(e.target.value)}
              className="h-10 rounded-md border border-brand-border px-3 text-sm"
            />
            <input
              type="number"
              step="0.001"
              min="0"
              placeholder="Min stock level"
              value={minStock}
              onChange={(e) => setMinStock(e.target.value)}
              className="h-10 rounded-md border border-brand-border px-3 text-sm"
            />
          </div>
          <input
            type="number"
            step="0.01"
            min="0"
            placeholder="Unit cost (₹)"
            value={unitCost}
            onChange={(e) => setUnitCost(e.target.value)}
            className="h-10 w-full rounded-md border border-brand-border px-3 text-sm"
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setShowAddModal(false)}>
              Cancel
            </Button>
            <Button type="submit">Add Ingredient</Button>
          </div>
        </form>
      </CardModal>

      <CardModal
        open={Boolean(selectedIng)}
        title={selectedIng?.name ?? "Ingredient"}
        subtitle={
          selectedIng
            ? `Stock: ${selectedIng.current_stock} ${selectedIng.unit} • Min: ${selectedIng.min_stock_level} ${selectedIng.unit}`
            : undefined
        }
        onClose={() => setSelectedIng(null)}
      >
        {selectedIng ? (
          <div className="flex flex-wrap gap-2">
            <Button
              size="sm"
              onClick={() => void handleQuickMove(selectedIng, "STOCK_IN")}
            >
              + Stock In
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => void handleQuickMove(selectedIng, "WASTAGE")}
            >
              Log Wastage
            </Button>
          </div>
        ) : null}
      </CardModal>
    </div>
  );
}
