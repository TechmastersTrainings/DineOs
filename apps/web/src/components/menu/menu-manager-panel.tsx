"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Camera, CheckCircle2, FolderPlus, Plus, ShieldAlert, UtensilsCrossed } from "lucide-react";
import { Button } from "@/components/ui/button";
import { CardModal, SquareActionCard } from "@/components/ui/square-card";
import {
  apiRequest,
  type DietaryType,
  type MenuCategoryRecord,
  type MenuItemRecord,
} from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { publicEnv } from "@/lib/env";

const DIETARY_OPTIONS: DietaryType[] = ["VEG", "NON_VEG", "JAIN", "EGG", "VEGAN"];

interface ScannedDraftRow {
  include: boolean;
  category: string;
  name: string;
  price: string;
  dietary_type: DietaryType;
  description: string;
}

export function MenuManagerPanel() {
  const { accessToken, user } = useAuth();
  const restaurantId = user?.restaurant_id ?? null;

  const [categories, setCategories] = useState<MenuCategoryRecord[]>([]);
  const [items, setItems] = useState<MenuItemRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [modal, setModal] = useState<null | "add_category" | "add_item" | "scan_photo">(null);
  const [selectedItem, setSelectedItem] = useState<MenuItemRecord | null>(null);
  const [scanFile, setScanFile] = useState<File | null>(null);
  const [scanning, setScanning] = useState(false);
  const [importing, setImporting] = useState(false);
  const [scannedRows, setScannedRows] = useState<ScannedDraftRow[]>([]);

  const [catName, setCatName] = useState("");
  const [catDesc, setCatDesc] = useState("");

  const [itemCatId, setItemCatId] = useState("");
  const [itemName, setItemName] = useState("");
  const [itemDesc, setItemDesc] = useState("");
  const [itemPrice, setItemPrice] = useState("");
  const [dietaryType, setDietaryType] = useState<DietaryType>("VEG");
  const [isCombo, setIsCombo] = useState(false);

  const loadMenu = useCallback(async () => {
    if (!accessToken || !restaurantId) return;
    setLoading(true);
    try {
      const [cats, menuItems] = await Promise.all([
        apiRequest<MenuCategoryRecord[]>(`/restaurants/${restaurantId}/menu/categories`, {
          accessToken,
        }),
        apiRequest<MenuItemRecord[]>(`/restaurants/${restaurantId}/menu/items`, {
          accessToken,
        }),
      ]);
      setCategories(cats);
      setItems(menuItems);
      setItemCatId((prev) => prev || cats[0]?.id || "");
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to load menu.",
      });
    } finally {
      setLoading(false);
    }
  }, [accessToken, restaurantId]);

  useEffect(() => {
    void loadMenu();
  }, [loadMenu]);

  const handleCreateCategory = async (event: FormEvent) => {
    event.preventDefault();
    if (!accessToken || !restaurantId) return;
    setNotice(null);
    try {
      const created = await apiRequest<MenuCategoryRecord>(
        `/restaurants/${restaurantId}/menu/categories`,
        {
          method: "POST",
          accessToken,
          body: JSON.stringify({ name: catName, description: catDesc || null }),
        },
      );
      setCatName("");
      setCatDesc("");
      setItemCatId(created.id);
      setModal(null);
      setNotice({ type: "success", text: `Category "${created.name}" added.` });
      await loadMenu();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to add category.",
      });
    }
  };

  const handleCreateItem = async (event: FormEvent) => {
    event.preventDefault();
    if (!accessToken || !restaurantId || !itemCatId) return;
    setNotice(null);
    try {
      await apiRequest(`/restaurants/${restaurantId}/menu/items`, {
        method: "POST",
        accessToken,
        body: JSON.stringify({
          category_id: itemCatId,
          name: itemName,
          description: itemDesc || null,
          base_price: itemPrice,
          dietary_type: dietaryType,
          is_combo: isCombo,
        }),
      });
      setItemName("");
      setItemDesc("");
      setItemPrice("");
      setIsCombo(false);
      setModal(null);
      setNotice({ type: "success", text: "Menu item added successfully." });
      await loadMenu();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to create menu item.",
      });
    }
  };

  const handleScanPhoto = async () => {
    if (!accessToken || !restaurantId || !scanFile) return;
    setScanning(true);
    setNotice(null);
    try {
      const formData = new FormData();
      formData.append("file", scanFile);
      const res = await fetch(
        `${publicEnv.NEXT_PUBLIC_API_URL}/restaurants/${restaurantId}/menu/scan-photo`,
        {
          method: "POST",
          headers: { Authorization: `Bearer ${accessToken}` },
          body: formData,
          credentials: "include",
        },
      );
      if (!res.ok) {
        const errPayload = (await res.json().catch(() => null)) as {
          error?: { message?: string };
        } | null;
        throw new Error(errPayload?.error?.message ?? "Failed to scan menu photo.");
      }
      const data = (await res.json()) as {
        items: Array<{
          category: string;
          name: string;
          price: string | number;
          dietary_type: DietaryType;
          description: string | null;
        }>;
      };
      setScannedRows(
        data.items.map((item) => ({
          include: true,
          category: item.category,
          name: item.name,
          price: String(item.price),
          dietary_type: item.dietary_type,
          description: item.description ?? "",
        })),
      );
      if (data.items.length === 0) {
        setNotice({
          type: "error",
          text: "No dishes with prices were detected. Try a clearer, well-lit photo.",
        });
      }
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Could not analyze menu photo.",
      });
    } finally {
      setScanning(false);
    }
  };

  const handleBulkImport = async () => {
    if (!accessToken || !restaurantId) return;
    const chosen = scannedRows.filter((r) => r.include && r.name.trim() && Number(r.price) > 0);
    if (chosen.length === 0) return;
    setImporting(true);
    setNotice(null);
    try {
      const res = await apiRequest<{ categories_created: number; items_created: number }>(
        `/restaurants/${restaurantId}/menu/bulk-import`,
        {
          method: "POST",
          accessToken,
          body: JSON.stringify({
            items: chosen.map((r) => ({
              category: r.category.trim() || "General",
              name: r.name.trim(),
              price: r.price,
              dietary_type: r.dietary_type,
              description: r.description.trim() || null,
            })),
          }),
        },
      );
      setScannedRows([]);
      setScanFile(null);
      setModal(null);
      setNotice({
        type: "success",
        text: `Imported ${res.items_created} dish(es) and ${res.categories_created} new category(ies).`,
      });
      await loadMenu();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to import dishes.",
      });
    } finally {
      setImporting(false);
    }
  };

  const handleToggleAvailability = async (item: MenuItemRecord) => {
    if (!accessToken || !restaurantId) return;
    setNotice(null);
    try {
      await apiRequest(`/restaurants/${restaurantId}/menu/items/${item.id}`, {
        method: "PATCH",
        accessToken,
        body: JSON.stringify({ is_available: !item.is_available }),
      });
      const nextState = !item.is_available;
      setSelectedItem((prev) =>
        prev && prev.id === item.id ? { ...prev, is_available: nextState } : prev,
      );
      setNotice({
        type: "success",
        text: `${item.name} marked ${nextState ? "available" : "sold out"}.`,
      });
      await loadMenu();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to update availability.",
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

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
        <SquareActionCard
          icon={FolderPlus}
          title="Add Category"
          subtitle={`${categories.length} categories`}
          dashed
          onClick={() => setModal("add_category")}
        />
        <SquareActionCard
          icon={Camera}
          title="Scan Menu Photo"
          subtitle="Auto-fill dishes & prices"
          dashed
          onClick={() => {
            setScannedRows([]);
            setScanFile(null);
            setModal("scan_photo");
          }}
        />
        {categories.length > 0 ? (
          <SquareActionCard
            icon={Plus}
            title="Add Dish"
            subtitle="New menu item"
            dashed
            onClick={() => setModal("add_item")}
          />
        ) : null}

        {loading ? (
          <div className="flex aspect-square items-center justify-center rounded-md border border-brand-border bg-white p-3 text-xs text-brand-muted">
            Loading...
          </div>
        ) : (
          items.map((item) => (
            <SquareActionCard
              key={item.id}
              icon={UtensilsCrossed}
              title={item.name}
              subtitle={`₹${item.base_price} • ${item.dietary_type.replace("_", " ")}`}
              badge={item.is_available ? "Available" : "Sold Out"}
              badgeClassName={
                item.is_available
                  ? "border-green-200 bg-green-50 text-green-800"
                  : "border-red-200 bg-red-50 text-red-700"
              }
              onClick={() => setSelectedItem(item)}
            />
          ))
        )}
      </div>

      <CardModal
        open={modal === "add_category"}
        title="Add Menu Category"
        onClose={() => setModal(null)}
      >
        <form onSubmit={(e) => void handleCreateCategory(e)} className="space-y-3">
          <input
            required
            placeholder="Category name (e.g. Starters)"
            value={catName}
            onChange={(e) => setCatName(e.target.value)}
            className="h-10 w-full rounded-md border border-brand-border px-3 text-sm"
          />
          <input
            placeholder="Short description (optional)"
            value={catDesc}
            onChange={(e) => setCatDesc(e.target.value)}
            className="h-10 w-full rounded-md border border-brand-border px-3 text-sm"
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setModal(null)}>
              Cancel
            </Button>
            <Button type="submit">Add Category</Button>
          </div>
        </form>
      </CardModal>

      <CardModal
        open={modal === "add_item"}
        title="Add Menu Item (Text-Only)"
        onClose={() => setModal(null)}
      >
        <form onSubmit={(e) => void handleCreateItem(e)} className="space-y-3">
          <select
            required
            value={itemCatId}
            onChange={(e) => setItemCatId(e.target.value)}
            className="h-10 w-full rounded-md border border-brand-border bg-white px-3 text-sm"
          >
            {categories.map((cat) => (
              <option key={cat.id} value={cat.id}>
                {cat.name}
              </option>
            ))}
          </select>
          <input
            required
            placeholder="Dish name"
            value={itemName}
            onChange={(e) => setItemName(e.target.value)}
            className="h-10 w-full rounded-md border border-brand-border px-3 text-sm"
          />
          <div className="grid grid-cols-2 gap-3">
            <input
              type="number"
              step="0.01"
              min="1"
              required
              placeholder="Base price (₹)"
              value={itemPrice}
              onChange={(e) => setItemPrice(e.target.value)}
              className="h-10 rounded-md border border-brand-border px-3 text-sm"
            />
            <select
              value={dietaryType}
              onChange={(e) => setDietaryType(e.target.value as DietaryType)}
              className="h-10 rounded-md border border-brand-border bg-white px-3 text-sm"
            >
              {DIETARY_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>
                  {opt.replace("_", " ")}
                </option>
              ))}
            </select>
          </div>
          <input
            placeholder="Description (optional)"
            value={itemDesc}
            onChange={(e) => setItemDesc(e.target.value)}
            className="h-10 w-full rounded-md border border-brand-border px-3 text-sm"
          />
          <label className="inline-flex items-center gap-2 text-sm text-brand-navy">
            <input
              type="checkbox"
              checked={isCombo}
              onChange={(e) => setIsCombo(e.target.checked)}
            />
            Mark as Combo
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setModal(null)}>
              Cancel
            </Button>
            <Button type="submit">Add Menu Item</Button>
          </div>
        </form>
      </CardModal>

      <CardModal
        open={modal === "scan_photo"}
        title="Scan Menu Photo (AI Auto-Fill)"
        subtitle="Upload a clear photo of your printed menu. Review and edit before saving."
        onClose={() => setModal(null)}
        maxWidthClass="max-w-3xl"
      >
        <div className="space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={(e) => setScanFile(e.target.files?.[0] ?? null)}
              className="flex-1 border border-brand-border bg-brand-surface px-3 py-2 text-xs text-brand-navy"
            />
            <Button
              size="sm"
              disabled={!scanFile || scanning}
              onClick={() => void handleScanPhoto()}
            >
              {scanning ? "Analyzing Photo..." : "Analyze Photo"}
            </Button>
          </div>

          {scannedRows.length > 0 ? (
            <>
              <div className="max-h-[45vh] overflow-x-auto overflow-y-auto border border-brand-border">
                <table className="w-full min-w-[560px] text-left text-xs">
                  <thead className="sticky top-0 border-b border-brand-border bg-brand-surface uppercase text-brand-muted">
                    <tr>
                      <th className="p-2">Keep</th>
                      <th className="p-2">Category</th>
                      <th className="p-2">Dish Name</th>
                      <th className="p-2">Price (₹)</th>
                      <th className="p-2">Type</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-brand-border">
                    {scannedRows.map((row, idx) => (
                      <tr key={`${row.name}-${idx}`}>
                        <td className="p-2">
                          <input
                            type="checkbox"
                            checked={row.include}
                            onChange={(e) =>
                              setScannedRows((prev) =>
                                prev.map((r, i) =>
                                  i === idx ? { ...r, include: e.target.checked } : r,
                                ),
                              )
                            }
                          />
                        </td>
                        <td className="p-1.5">
                          <input
                            value={row.category}
                            onChange={(e) =>
                              setScannedRows((prev) =>
                                prev.map((r, i) =>
                                  i === idx ? { ...r, category: e.target.value } : r,
                                ),
                              )
                            }
                            className="h-8 w-full border border-brand-border px-2 text-xs"
                          />
                        </td>
                        <td className="p-1.5">
                          <input
                            value={row.name}
                            onChange={(e) =>
                              setScannedRows((prev) =>
                                prev.map((r, i) =>
                                  i === idx ? { ...r, name: e.target.value } : r,
                                ),
                              )
                            }
                            className="h-8 w-full border border-brand-border px-2 text-xs"
                          />
                        </td>
                        <td className="p-1.5">
                          <input
                            type="number"
                            min="1"
                            step="0.01"
                            value={row.price}
                            onChange={(e) =>
                              setScannedRows((prev) =>
                                prev.map((r, i) =>
                                  i === idx ? { ...r, price: e.target.value } : r,
                                ),
                              )
                            }
                            className="h-8 w-24 border border-brand-border px-2 text-xs"
                          />
                        </td>
                        <td className="p-1.5">
                          <select
                            value={row.dietary_type}
                            onChange={(e) =>
                              setScannedRows((prev) =>
                                prev.map((r, i) =>
                                  i === idx
                                    ? { ...r, dietary_type: e.target.value as DietaryType }
                                    : r,
                                ),
                              )
                            }
                            className="h-8 border border-brand-border bg-white px-2 text-xs"
                          >
                            {DIETARY_OPTIONS.map((opt) => (
                              <option key={opt} value={opt}>
                                {opt.replace("_", " ")}
                              </option>
                            ))}
                          </select>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="flex items-center justify-between gap-2 pt-2">
                <span className="text-xs text-brand-muted">
                  {scannedRows.filter((r) => r.include).length} of {scannedRows.length} selected
                </span>
                <div className="flex gap-2">
                  <Button variant="outline" size="sm" onClick={() => setModal(null)}>
                    Cancel
                  </Button>
                  <Button
                    size="sm"
                    disabled={importing || scannedRows.filter((r) => r.include).length === 0}
                    onClick={() => void handleBulkImport()}
                  >
                    {importing ? "Importing..." : "Import Selected Items"}
                  </Button>
                </div>
              </div>
            </>
          ) : (
            <p className="text-xs text-brand-muted">
              The photo is analyzed in memory and never permanently stored. Requires{" "}
              <code className="bg-brand-surface px-1 py-0.5 text-brand-navy">GEMINI_API_KEY</code>{" "}
              configured on Render.
            </p>
          )}
        </div>
      </CardModal>

      <CardModal
        open={Boolean(selectedItem)}
        title={selectedItem?.name ?? "Dish"}
        subtitle={
          selectedItem
            ? `₹${selectedItem.base_price} • ${selectedItem.dietary_type.replace("_", " ")}`
            : undefined
        }
        onClose={() => setSelectedItem(null)}
      >
        {selectedItem ? (
          <div className="space-y-4">
            {selectedItem.description ? (
              <p className="text-sm text-brand-muted">{selectedItem.description}</p>
            ) : null}
            <div className="flex items-center justify-between border-t border-brand-border pt-4">
              <span className="text-sm font-medium text-brand-navy">
                Status: {selectedItem.is_available ? "Available" : "Sold Out"}
              </span>
              <Button
                variant="outline"
                size="sm"
                onClick={() => void handleToggleAvailability(selectedItem)}
              >
                {selectedItem.is_available ? "Mark Sold Out" : "Mark Available"}
              </Button>
            </div>
          </div>
        ) : null}
      </CardModal>
    </div>
  );
}
