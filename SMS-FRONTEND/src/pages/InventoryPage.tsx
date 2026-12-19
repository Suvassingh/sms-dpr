import React, { useEffect, useMemo, useState } from "react";
import { DashboardLayout } from "@/components/DashboardLayout";
import api from "@/lib/api";
import { toast } from "sonner";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  AlertTriangle,
  BarChart3,
  Boxes,
  Building2,
  Download,
  Edit,
  FileSpreadsheet,
  Package,
  Plus,
  RotateCcw,
  Search,
  Trash2,
  Truck,
  UserCheck,
} from "lucide-react";

const EMPTY_ITEM = {
  id: "",
  name: "",
  sku: "",
  categoryId: "",
  supplierId: "",
  unit: "pcs",
  location: "",
  quantity: "10",
  minStockLevel: "5",
  unitPrice: "0",
};

const EMPTY_SUPPLIER = {
  id: "",
  name: "",
  contactPerson: "",
  phone: "",
  email: "",
  gstOrPan: "",
  categorySupplied: "",
  address: "",
  isActive: true,
};

export default function InventoryPage() {
  const [activeTab, setActiveTab] = useState("stock");
  const [items, setItems] = useState<any[]>([]);
  const [categories, setCategories] = useState<any[]>([]);
  const [suppliers, setSuppliers] = useState<any[]>([]);
  const [allocations, setAllocations] = useState<any[]>([]);
  const [assignees, setAssignees] = useState<{ staff: any[]; departments: string[] }>({
    staff: [],
    departments: [],
  });
  const [report, setReport] = useState<any>(null);

  // Stock & Category state
  const [stockSearch, setStockSearch] = useState("");
  const [lowStockOnly, setLowStockOnly] = useState(false);
  const [newCategoryName, setNewCategoryName] = useState("");
  const [itemDialogOpen, setItemDialogOpen] = useState(false);
  const [itemForm, setItemForm] = useState(EMPTY_ITEM);

  // IM-02: Supplier modal state
  const [supplierDialogOpen, setSupplierDialogOpen] = useState(false);
  const [supplierForm, setSupplierForm] = useState(EMPTY_SUPPLIER);
  const [supplierSearch, setSupplierSearch] = useState("");

  // IM-04: Asset / Item Allocation state
  const [allocItemId, setAllocItemId] = useState("");
  const [assigneeType, setAssigneeType] = useState<"staff" | "department" | "classroom">("staff");
  const [staffUserId, setStaffUserId] = useState("");
  const [department, setDepartment] = useState("");
  const [customRecipient, setCustomRecipient] = useState("");
  const [allocQty, setAllocQty] = useState("1");
  const [allocDate, setAllocDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [allocNotes, setAllocNotes] = useState("");
  const [allocStatusFilter, setAllocStatusFilter] = useState("");
  const [submittingAlloc, setSubmittingAlloc] = useState(false);

  const loadAll = async () => {
    try {
      const [iRes, cRes, sRes, aRes, dirRes, repRes] = await Promise.all([
        api.get("/inventory/items"),
        api.get("/inventory/categories").catch(() => ({ data: { data: [] } })),
        api.get("/inventory/suppliers").catch(() => ({ data: { data: [] } })),
        api.get("/inventory/allocations"),
        api.get("/inventory/assignees").catch(() => ({ data: { data: { staff: [], departments: [] } } })),
        api.get("/inventory/reports").catch(() => ({ data: { data: null } })),
      ]);
      setItems(iRes.data?.data || []);
      setCategories(cRes.data?.data || []);
      setSuppliers(sRes.data?.data || []);
      setAllocations(aRes.data?.data || []);
      setAssignees(dirRes.data?.data || { staff: [], departments: [] });
      setReport(repRes.data?.data || null);
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to load inventory data");
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  // ── Stock & Categories Handlers ─────────────────────────────────────────
  const handleAddCategory = async () => {
    if (!newCategoryName.trim()) return;
    try {
      await api.post("/inventory/categories", { name: newCategoryName.trim() });
      setNewCategoryName("");
      toast.success("Category saved.");
      await loadAll();
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to create category.");
    }
  };

  const handleSaveItem = async () => {
    if (!itemForm.name.trim()) return toast.error("Item name is required.");
    try {
      const payload = {
        name: itemForm.name.trim(),
        sku: itemForm.sku.trim(),
        categoryId: itemForm.categoryId || null,
        supplierId: itemForm.supplierId || null,
        unit: itemForm.unit.trim() || "pcs",
        location: itemForm.location.trim(),
        quantity: Number(itemForm.quantity || 0),
        minStockLevel: Number(itemForm.minStockLevel || 0),
        unitPrice: Number(itemForm.unitPrice || 0),
      };
      if (itemForm.id) {
        await api.put(`/inventory/items/${itemForm.id}`, payload);
        toast.success("Inventory item updated.");
      } else {
        await api.post("/inventory/items", payload);
        toast.success("Inventory item added.");
      }
      setItemDialogOpen(false);
      setItemForm(EMPTY_ITEM);
      await loadAll();
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to save item.");
    }
  };

  const handleQuickRestock = async (item: any, delta: number) => {
    try {
      await api.patch(`/inventory/items/${item._id}`, { restockBy: delta });
      toast.success(`Restocked ${item.name} (+${delta} ${item.unit || "pcs"}).`);
      await loadAll();
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to restock item.");
    }
  };

  const handleDeleteItem = async (id: string) => {
    try {
      await api.delete(`/inventory/items/${id}`);
      toast.success("Item deleted.");
      await loadAll();
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to delete item.");
    }
  };

  // ── IM-02: Supplier Management Handlers ─────────────────────────────────
  const handleSaveSupplier = async () => {
    if (!supplierForm.name.trim()) return toast.error("Supplier name is required.");
    try {
      if (supplierForm.id) {
        await api.put(`/inventory/suppliers/${supplierForm.id}`, supplierForm);
        toast.success("Supplier updated.");
      } else {
        await api.post("/inventory/suppliers", supplierForm);
        toast.success("Supplier registered.");
      }
      setSupplierDialogOpen(false);
      setSupplierForm(EMPTY_SUPPLIER);
      await loadAll();
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to save supplier.");
    }
  };

  const handleDeleteSupplier = async (id: string) => {
    try {
      await api.delete(`/inventory/suppliers/${id}`);
      toast.success("Supplier deleted.");
      await loadAll();
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to delete supplier.");
    }
  };

  // ── IM-04: Asset / Item Allocation Handlers ─────────────────────────────
  const selectedAllocItem = useMemo(
    () => items.find((i) => i._id === allocItemId) || null,
    [items, allocItemId]
  );

  const handleAllocateItem = async () => {
    if (!allocItemId || !selectedAllocItem) {
      return toast.error("Select an inventory item to allocate.");
    }
    const qty = Number(allocQty || 0);
    if (!qty || qty < 1) return toast.error("Quantity must be at least 1.");
    if (qty > selectedAllocItem.quantity) {
      return toast.error(
        `Insufficient stock: only ${selectedAllocItem.quantity} ${selectedAllocItem.unit || "pcs"} available.`
      );
    }

    const payload: any = {
      itemId: allocItemId,
      assigneeType,
      quantity: qty,
      allocatedDate: allocDate,
      notes: allocNotes.trim(),
    };

    if (assigneeType === "staff") {
      if (!staffUserId) return toast.error("Please select a staff member.");
      const st = assignees.staff.find((u) => u._id === staffUserId);
      payload.staffUserId = staffUserId;
      payload.department = department.trim();
      payload.assignedTo = st ? `${st.name} (${st.role})` : "";
    } else if (assigneeType === "department") {
      const dept = (department || customRecipient).trim();
      if (!dept) return toast.error("Please select or enter a department.");
      payload.department = dept;
      payload.assignedTo = dept;
    } else {
      if (!customRecipient.trim()) {
        return toast.error("Enter the classroom, lab, or facility name.");
      }
      payload.assignedTo = customRecipient.trim();
      payload.department = department.trim();
    }

    setSubmittingAlloc(true);
    try {
      const res = await api.post("/inventory/allocations", payload);
      toast.success(res.data?.message || "Item allocated.");
      setAllocQty("1");
      setAllocNotes("");
      setCustomRecipient("");
      await loadAll();
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to allocate item.");
    } finally {
      setSubmittingAlloc(false);
    }
  };

  const handleReturnToStock = async (alloc: any) => {
    try {
      await api.post(`/inventory/allocations/${alloc._id}/return`, {});
      toast.success(`Returned ${alloc.quantity} × ${alloc.itemName} to inventory stock.`);
      await loadAll();
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to return item.");
    }
  };

  // ── IM-05: Downloadable Stock & Asset Reports ───────────────────────────
  const downloadInventoryReport = async (
    reportType: "stock" | "allocations" | "suppliers",
    format: "csv" | "xlsx"
  ) => {
    try {
      const res = await api.get(
        `/inventory/reports/export?report=${reportType}&format=${format}`,
        { responseType: "blob" }
      );
      const filenameMap = {
        stock: "inventory_stock_report",
        allocations: "inventory_asset_allocations",
        suppliers: "inventory_suppliers",
      };
      const blob = new Blob([res.data], {
        type:
          format === "xlsx"
            ? "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            : "text/csv;charset=utf-8;",
      });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", `${filenameMap[reportType]}.${format}`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      toast.success(`Downloaded ${filenameMap[reportType]}.${format}`);
    } catch (e: any) {
      toast.error("Failed to download inventory report.");
    }
  };

  const visibleItems = useMemo(() => {
    const q = stockSearch.trim().toLowerCase();
    return items.filter((i) => {
      if (lowStockOnly && !i.isLowStock) return false;
      if (!q) return true;
      return (
        (i.name || "").toLowerCase().includes(q) ||
        (i.sku || "").toLowerCase().includes(q) ||
        (i.categoryName || "").toLowerCase().includes(q) ||
        (i.supplierName || "").toLowerCase().includes(q)
      );
    });
  }, [items, stockSearch, lowStockOnly]);

  const visibleSuppliers = useMemo(() => {
    const q = supplierSearch.trim().toLowerCase();
    if (!q) return suppliers;
    return suppliers.filter(
      (s) =>
        (s.name || "").toLowerCase().includes(q) ||
        (s.contactPerson || "").toLowerCase().includes(q) ||
        (s.categorySupplied || "").toLowerCase().includes(q)
    );
  }, [suppliers, supplierSearch]);

  const visibleAllocations = useMemo(() => {
    if (!allocStatusFilter) return allocations;
    return allocations.filter((a) => a.status === allocStatusFilter);
  }, [allocations, allocStatusFilter]);

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex items-center justify-between gap-3 flex-wrap">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Inventory &amp; Asset Management</h1>
            <p className="text-sm text-muted-foreground">
              Manage stock items, suppliers, staff/department asset allocations, and downloadable reports.
            </p>
          </div>
          <div className="flex items-center gap-2 flex-wrap">
            <Button
              variant="outline"
              size="sm"
              onClick={() => downloadInventoryReport("stock", "csv")}
            >
              <Download className="h-4 w-4 mr-1.5" /> Stock CSV
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => downloadInventoryReport("stock", "xlsx")}
            >
              <FileSpreadsheet className="h-4 w-4 mr-1.5" /> Stock Excel
            </Button>
            <Button
              size="sm"
              onClick={() => {
                setItemForm(EMPTY_ITEM);
                setItemDialogOpen(true);
              }}
            >
              <Plus className="h-4 w-4 mr-1.5" /> Add Item
            </Button>
          </div>
        </div>

        {/* KPI Cards */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <Card>
            <CardContent className="pt-5">
              <div className="text-xs text-muted-foreground">Stock Catalog</div>
              <div className="text-2xl font-bold mt-1">{items.length} items</div>
              <div className="text-xs text-muted-foreground mt-1">
                {report?.totalQuantity ?? 0} total units in store
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="pt-5">
              <div className="text-xs text-muted-foreground">Stock Valuation</div>
              <div className="text-2xl font-bold mt-1">
                Rs. {(report?.totalStockValue ?? 0).toLocaleString()}
              </div>
              <div className="text-xs text-muted-foreground mt-1">
                Across {categories.length} categories
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="pt-5">
              <div className="text-xs text-muted-foreground">Registered Suppliers</div>
              <div className="text-2xl font-bold mt-1">{suppliers.length}</div>
              <div className="text-xs text-muted-foreground mt-1">Active vendors &amp; dealers</div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="pt-5">
              <div className="text-xs text-muted-foreground">Low Stock &amp; Allocated</div>
              <div className="text-2xl font-bold text-amber-600 mt-1">
                {report?.lowStockCount ?? items.filter((i) => i.isLowStock).length} low
              </div>
              <div className="text-xs text-muted-foreground mt-1">
                {report?.allocatedUnits ?? 0} unit(s) currently allocated
              </div>
            </CardContent>
          </Card>
        </div>

        <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-4">
          <TabsList className="flex flex-wrap h-auto gap-1">
            <TabsTrigger value="stock" className="gap-1.5">
              <Package className="h-4 w-4" /> Stock &amp; Items ({items.length})
            </TabsTrigger>
            <TabsTrigger value="suppliers" className="gap-1.5">
              <Truck className="h-4 w-4" /> Suppliers ({suppliers.length})
            </TabsTrigger>
            <TabsTrigger value="allocations" className="gap-1.5">
              <UserCheck className="h-4 w-4" /> Item Allocations ({allocations.length})
            </TabsTrigger>
            <TabsTrigger value="reports" className="gap-1.5">
              <BarChart3 className="h-4 w-4" /> Reports &amp; Exports
            </TabsTrigger>
          </TabsList>

          {/* ── TAB 1: STOCK & ITEMS ────────────────────────────────────── */}
          <TabsContent value="stock" className="space-y-4">
            <Card>
              <CardContent className="pt-5 flex items-center justify-between gap-3 flex-wrap">
                <div className="flex items-center gap-2 flex-1 min-w-[240px]">
                  <div className="relative flex-1 max-w-sm">
                    <Search className="h-4 w-4 absolute left-2.5 top-2.5 text-muted-foreground" />
                    <Input
                      className="pl-8"
                      placeholder="Search item, SKU, category, supplier..."
                      value={stockSearch}
                      onChange={(e) => setStockSearch(e.target.value)}
                    />
                  </div>
                  <label className="flex items-center gap-1.5 text-xs cursor-pointer border rounded-md px-3 py-2">
                    <input
                      type="checkbox"
                      checked={lowStockOnly}
                      onChange={(e) => setLowStockOnly(e.target.checked)}
                    />
                    <span>Low stock only</span>
                  </label>
                </div>

                <div className="flex items-center gap-2">
                  <Input
                    className="w-44 h-9"
                    placeholder="New category..."
                    value={newCategoryName}
                    onChange={(e) => setNewCategoryName(e.target.value)}
                  />
                  <Button size="sm" variant="outline" onClick={handleAddCategory}>
                    + Category
                  </Button>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-base">Inventory Items ({visibleItems.length})</CardTitle>
              </CardHeader>
              <CardContent>
                {visibleItems.length === 0 ? (
                  <p className="text-sm text-muted-foreground py-4 text-center">
                    No inventory items match your filter.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                      <thead>
                        <tr className="border-b text-left text-muted-foreground">
                          <th className="py-2 pr-3">Item</th>
                          <th className="py-2 px-3">Category / Supplier</th>
                          <th className="py-2 px-3">Quantity</th>
                          <th className="py-2 px-3">Unit Price</th>
                          <th className="py-2 px-3">Status</th>
                          <th className="py-2 pl-3 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {visibleItems.map((i) => (
                          <tr key={i._id} className="border-b last:border-0">
                            <td className="py-2.5 pr-3">
                              <div className="font-medium">
                                {i.name} {i.sku ? <span className="text-xs text-muted-foreground">({i.sku})</span> : null}
                              </div>
                              {i.location && (
                                <div className="text-xs text-muted-foreground">
                                  Location: {i.location}
                                </div>
                              )}
                            </td>
                            <td className="py-2.5 px-3 text-xs">
                              <div>{i.categoryName || "Uncategorized"}</div>
                              <div className="text-muted-foreground">
                                {i.supplierName ? `Supplier: ${i.supplierName}` : "No supplier"}
                              </div>
                            </td>
                            <td className="py-2.5 px-3">
                              <span className="font-semibold">
                                {i.quantity} {i.unit || "pcs"}
                              </span>
                              <div className="text-xs text-muted-foreground">
                                Min: {i.minStockLevel}
                              </div>
                            </td>
                            <td className="py-2.5 px-3">
                              <div>Rs. {Number(i.unitPrice || 0).toLocaleString()}</div>
                              <div className="text-xs text-muted-foreground">
                                Total: Rs. {Number(i.totalValue || 0).toLocaleString()}
                              </div>
                            </td>
                            <td className="py-2.5 px-3">
                              <Badge variant={i.isLowStock ? "destructive" : "default"}>
                                {i.isLowStock ? "Low Stock" : "In Stock"}
                              </Badge>
                            </td>
                            <td className="py-2.5 pl-3 text-right space-x-1">
                              <Button
                                size="sm"
                                variant="outline"
                                className="h-7 px-2 text-xs"
                                onClick={() => handleQuickRestock(i, 10)}
                              >
                                +10
                              </Button>
                              <Button
                                size="sm"
                                variant="ghost"
                                className="h-7 px-2"
                                onClick={() => {
                                  setItemForm({
                                    id: i._id,
                                    name: i.name || "",
                                    sku: i.sku || "",
                                    categoryId: i.categoryId || "",
                                    supplierId: i.supplierId || "",
                                    unit: i.unit || "pcs",
                                    location: i.location || "",
                                    quantity: String(i.quantity ?? 0),
                                    minStockLevel: String(i.minStockLevel ?? 5),
                                    unitPrice: String(i.unitPrice ?? 0),
                                  });
                                  setItemDialogOpen(true);
                                }}
                              >
                                <Edit className="h-3.5 w-3.5" />
                              </Button>
                              <Button
                                size="sm"
                                variant="ghost"
                                className="h-7 px-2 text-destructive"
                                onClick={() => handleDeleteItem(i._id)}
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </Button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* ── TAB 2: IM-02 SUPPLIER MANAGEMENT ────────────────────────── */}
          <TabsContent value="suppliers" className="space-y-4">
            <Card>
              <CardHeader className="pb-3 flex flex-row items-center justify-between flex-wrap gap-2">
                <div>
                  <CardTitle className="text-base">Suppliers &amp; Vendors ({visibleSuppliers.length})</CardTitle>
                  <p className="text-xs text-muted-foreground">
                    Maintain vendor contacts, GST/PAN registration, and supplied categories.
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <div className="relative w-56">
                    <Search className="h-4 w-4 absolute left-2.5 top-2.5 text-muted-foreground" />
                    <Input
                      className="pl-8 h-9"
                      placeholder="Search suppliers..."
                      value={supplierSearch}
                      onChange={(e) => setSupplierSearch(e.target.value)}
                    />
                  </div>
                  <Button
                    size="sm"
                    onClick={() => {
                      setSupplierForm(EMPTY_SUPPLIER);
                      setSupplierDialogOpen(true);
                    }}
                  >
                    <Plus className="h-4 w-4 mr-1" /> Add Supplier
                  </Button>
                </div>
              </CardHeader>
              <CardContent>
                {visibleSuppliers.length === 0 ? (
                  <p className="text-sm text-muted-foreground py-6 text-center">
                    No suppliers registered yet. Click &ldquo;Add Supplier&rdquo; to add your first vendor.
                  </p>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {visibleSuppliers.map((s) => (
                      <div key={s._id} className="border rounded-lg p-3.5 space-y-2">
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <div className="font-semibold text-sm">{s.name}</div>
                            <div className="text-xs text-muted-foreground">
                              {s.contactPerson ? `Contact: ${s.contactPerson}` : "No contact person"}
                              {s.categorySupplied ? ` · ${s.categorySupplied}` : ""}
                            </div>
                          </div>
                          <Badge variant={s.isActive ? "default" : "secondary"}>
                            {s.isActive ? "Active" : "Inactive"}
                          </Badge>
                        </div>
                        <div className="text-xs text-muted-foreground space-y-0.5">
                          <div>
                            Phone: {s.phone || "-"} · Email: {s.email || "-"}
                          </div>
                          <div>
                            PAN/GST: {s.gstOrPan || "-"} · Items Linked: {s.itemsCount ?? 0}
                          </div>
                          {s.address && <div>Address: {s.address}</div>}
                        </div>
                        <div className="flex justify-end gap-1 pt-1">
                          <Button
                            size="sm"
                            variant="outline"
                            className="h-7 px-2.5 text-xs"
                            onClick={() => {
                              setSupplierForm({
                                id: s._id,
                                name: s.name || "",
                                contactPerson: s.contactPerson || "",
                                phone: s.phone || "",
                                email: s.email || "",
                                gstOrPan: s.gstOrPan || "",
                                categorySupplied: s.categorySupplied || "",
                                address: s.address || "",
                                isActive: s.isActive !== false,
                              });
                              setSupplierDialogOpen(true);
                            }}
                          >
                            <Edit className="h-3.5 w-3.5 mr-1" /> Edit
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            className="h-7 px-2 text-destructive"
                            onClick={() => handleDeleteSupplier(s._id)}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* ── TAB 3: IM-04 ITEM ALLOCATION TO STAFF & DEPARTMENTS ─────── */}
          <TabsContent value="allocations" className="space-y-4">
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-base">Allocate Asset or Stock Item</CardTitle>
                <p className="text-xs text-muted-foreground">
                  Assign equipment or supplies to staff members, academic departments, or classrooms with automatic stock deduction.
                </p>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <div className="space-y-1.5">
                    <Label>1. Select Item *</Label>
                    <select
                      className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                      value={allocItemId}
                      onChange={(e) => setAllocItemId(e.target.value)}
                    >
                      <option value="">Choose Item in Stock</option>
                      {items.map((i) => (
                        <option key={i._id} value={i._id} disabled={i.quantity <= 0}>
                          {i.name} ({i.quantity} {i.unit || "pcs"} available)
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="space-y-1.5">
                    <Label>2. Assignee Type *</Label>
                    <select
                      className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                      value={assigneeType}
                      onChange={(e) => setAssigneeType(e.target.value as any)}
                    >
                      <option value="staff">Staff Member (Teacher / Admin / Staff)</option>
                      <option value="department">School Department</option>
                      <option value="classroom">Classroom / Lab / Facility</option>
                    </select>
                  </div>

                  {assigneeType === "staff" && (
                    <div className="space-y-1.5">
                      <Label>3. Staff Member *</Label>
                      <select
                        className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                        value={staffUserId}
                        onChange={(e) => setStaffUserId(e.target.value)}
                      >
                        <option value="">Select Staff Member</option>
                        {assignees.staff.map((u) => (
                          <option key={u._id} value={u._id}>
                            {u.name} ({u.role} · {u.code})
                          </option>
                        ))}
                      </select>
                    </div>
                  )}

                  {assigneeType === "department" && (
                    <div className="space-y-1.5">
                      <Label>3. Department *</Label>
                      <select
                        className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                        value={department}
                        onChange={(e) => setDepartment(e.target.value)}
                      >
                        <option value="">Select Department</option>
                        {assignees.departments.map((d) => (
                          <option key={d} value={d}>
                            {d}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}

                  {assigneeType === "classroom" && (
                    <div className="space-y-1.5">
                      <Label>3. Classroom / Facility *</Label>
                      <Input
                        placeholder="e.g. Room 204 / Physics Lab"
                        value={customRecipient}
                        onChange={(e) => setCustomRecipient(e.target.value)}
                      />
                    </div>
                  )}
                </div>

                <div className="grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
                  <div className="space-y-1.5">
                    <Label>
                      Quantity *{" "}
                      {selectedAllocItem ? `(Max ${selectedAllocItem.quantity})` : ""}
                    </Label>
                    <Input
                      type="number"
                      min="1"
                      max={selectedAllocItem?.quantity || undefined}
                      value={allocQty}
                      onChange={(e) => setAllocQty(e.target.value)}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label>Department Tag (Optional)</Label>
                    <Input
                      placeholder="e.g. Science Department"
                      value={department}
                      onChange={(e) => setDepartment(e.target.value)}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label>Notes / Serial Number</Label>
                    <Input
                      placeholder="Asset tag or purpose"
                      value={allocNotes}
                      onChange={(e) => setAllocNotes(e.target.value)}
                    />
                  </div>
                  <Button
                    onClick={handleAllocateItem}
                    disabled={submittingAlloc || !allocItemId}
                  >
                    <Boxes className="h-4 w-4 mr-1.5" />
                    {submittingAlloc ? "Allocating..." : "Allocate Item"}
                  </Button>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-3 flex flex-row items-center justify-between flex-wrap gap-2">
                <CardTitle className="text-base">
                  Allocation History ({visibleAllocations.length})
                </CardTitle>
                <select
                  className="border rounded-md px-2.5 py-1.5 text-xs bg-background"
                  value={allocStatusFilter}
                  onChange={(e) => setAllocStatusFilter(e.target.value)}
                >
                  <option value="">All Statuses</option>
                  <option value="allocated">Currently Allocated</option>
                  <option value="returned">Returned to Stock</option>
                </select>
              </CardHeader>
              <CardContent>
                {visibleAllocations.length === 0 ? (
                  <p className="text-sm text-muted-foreground py-4 text-center">
                    No item allocations recorded yet.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                      <thead>
                        <tr className="border-b text-left text-muted-foreground">
                          <th className="py-2 pr-3">Item</th>
                          <th className="py-2 px-3">Assigned To</th>
                          <th className="py-2 px-3">Type</th>
                          <th className="py-2 px-3">Qty</th>
                          <th className="py-2 px-3">Date</th>
                          <th className="py-2 px-3">Status</th>
                          <th className="py-2 pl-3 text-right">Action</th>
                        </tr>
                      </thead>
                      <tbody>
                        {visibleAllocations.map((a) => (
                          <tr key={a._id} className="border-b last:border-0">
                            <td className="py-2.5 pr-3">
                              <div className="font-medium">{a.itemName}</div>
                              {a.notes && (
                                <div className="text-xs text-muted-foreground">{a.notes}</div>
                              )}
                            </td>
                            <td className="py-2.5 px-3">
                              <div>{a.assignedTo}</div>
                              {a.department && a.department !== a.assignedTo && (
                                <div className="text-xs text-muted-foreground">
                                  Dept: {a.department}
                                </div>
                              )}
                            </td>
                            <td className="py-2.5 px-3">
                              <Badge variant="secondary" className="capitalize">
                                {a.assigneeType || "staff"}
                              </Badge>
                            </td>
                            <td className="py-2.5 px-3 font-medium">
                              {a.quantity} {a.itemUnit || "pcs"}
                            </td>
                            <td className="py-2.5 px-3 text-xs text-muted-foreground">
                              {a.allocatedDate || "-"}
                              {a.returnDate ? ` → ${a.returnDate}` : ""}
                            </td>
                            <td className="py-2.5 px-3">
                              <Badge variant={a.status === "returned" ? "secondary" : "default"}>
                                {a.status}
                              </Badge>
                            </td>
                            <td className="py-2.5 pl-3 text-right">
                              {a.status === "allocated" ? (
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() => handleReturnToStock(a)}
                                >
                                  <RotateCcw className="h-3.5 w-3.5 mr-1" /> Return
                                </Button>
                              ) : (
                                <span className="text-xs text-muted-foreground">Restored</span>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* ── TAB 4: IM-05 DOWNLOADABLE INVENTORY & ASSET REPORTS ─────── */}
          <TabsContent value="reports" className="space-y-4">
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-base">Download Stock, Asset &amp; Supplier Reports</CardTitle>
                <p className="text-xs text-muted-foreground">
                  Export complete audit-ready spreadsheets in CSV or Excel (.xlsx) format.
                </p>
              </CardHeader>
              <CardContent className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <div className="border rounded-lg p-4 space-y-2.5">
                  <div className="font-semibold text-sm flex items-center gap-2">
                    <Package className="h-4 w-4 text-primary" /> Stock Valuation Report
                  </div>
                  <p className="text-xs text-muted-foreground">
                    All stock items, SKUs, locations, quantities, unit prices, total valuation, and low-stock flags.
                  </p>
                  <div className="flex gap-2 pt-1">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => downloadInventoryReport("stock", "csv")}
                    >
                      <Download className="h-3.5 w-3.5 mr-1" /> CSV
                    </Button>
                    <Button
                      size="sm"
                      onClick={() => downloadInventoryReport("stock", "xlsx")}
                    >
                      <FileSpreadsheet className="h-3.5 w-3.5 mr-1" /> Excel (.xlsx)
                    </Button>
                  </div>
                </div>

                <div className="border rounded-lg p-4 space-y-2.5">
                  <div className="font-semibold text-sm flex items-center gap-2">
                    <UserCheck className="h-4 w-4 text-primary" /> Asset Allocation Report
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Complete log of items issued to staff members, departments, and classrooms with return dates.
                  </p>
                  <div className="flex gap-2 pt-1">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => downloadInventoryReport("allocations", "csv")}
                    >
                      <Download className="h-3.5 w-3.5 mr-1" /> CSV
                    </Button>
                    <Button
                      size="sm"
                      onClick={() => downloadInventoryReport("allocations", "xlsx")}
                    >
                      <FileSpreadsheet className="h-3.5 w-3.5 mr-1" /> Excel (.xlsx)
                    </Button>
                  </div>
                </div>

                <div className="border rounded-lg p-4 space-y-2.5">
                  <div className="font-semibold text-sm flex items-center gap-2">
                    <Building2 className="h-4 w-4 text-primary" /> Suppliers Directory
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Registered suppliers with contact persons, phones, emails, GST/PAN numbers, and categories.
                  </p>
                  <div className="flex gap-2 pt-1">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => downloadInventoryReport("suppliers", "csv")}
                    >
                      <Download className="h-3.5 w-3.5 mr-1" /> CSV
                    </Button>
                    <Button
                      size="sm"
                      onClick={() => downloadInventoryReport("suppliers", "xlsx")}
                    >
                      <FileSpreadsheet className="h-3.5 w-3.5 mr-1" /> Excel (.xlsx)
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-base">Valuation by Category</CardTitle>
                </CardHeader>
                <CardContent className="space-y-2">
                  {(report?.byCategory || []).map((c: any) => (
                    <div
                      key={c.category}
                      className="flex items-center justify-between border rounded-md p-2.5 text-sm"
                    >
                      <div>
                        <div className="font-medium">{c.category}</div>
                        <div className="text-xs text-muted-foreground">
                          {c.items} item(s) · {c.quantity} units
                        </div>
                      </div>
                      <div className="font-semibold">Rs. {Number(c.value || 0).toLocaleString()}</div>
                    </div>
                  ))}
                  {(!report?.byCategory || report.byCategory.length === 0) && (
                    <p className="text-sm text-muted-foreground">No category breakdown yet.</p>
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-base flex items-center gap-2">
                    <AlertTriangle className="h-4 w-4 text-amber-500" /> Low Stock Reorder Alerts
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-2">
                  {(report?.lowStockItems || []).map((item: any) => (
                    <div
                      key={item._id}
                      className="flex items-center justify-between border rounded-md p-2.5 text-sm"
                    >
                      <div>
                        <div className="font-medium">{item.name}</div>
                        <div className="text-xs text-muted-foreground">
                          Remaining: {item.quantity} {item.unit} (Min: {item.minStockLevel})
                          {item.supplierName ? ` · ${item.supplierName}` : ""}
                        </div>
                      </div>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => handleQuickRestock(item, 10)}
                      >
                        Restock +10
                      </Button>
                    </div>
                  ))}
                  {(!report?.lowStockItems || report.lowStockItems.length === 0) && (
                    <p className="text-sm text-muted-foreground">
                      All items are above minimum stock levels.
                    </p>
                  )}
                </CardContent>
              </Card>
            </div>
          </TabsContent>
        </Tabs>
      </div>

      {/* Add / Edit Item Dialog */}
      <Dialog open={itemDialogOpen} onOpenChange={setItemDialogOpen}>
        <DialogContent aria-describedby={undefined}>
          <DialogHeader>
            <DialogTitle>{itemForm.id ? "Edit Inventory Item" : "Add Inventory Item"}</DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Item Name *</Label>
                <Input
                  placeholder="e.g. Lab Microscope"
                  value={itemForm.name}
                  onChange={(e) => setItemForm({ ...itemForm, name: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <Label>SKU / Asset Code</Label>
                <Input
                  placeholder="e.g. LAB-MIC-01"
                  value={itemForm.sku}
                  onChange={(e) => setItemForm({ ...itemForm, sku: e.target.value })}
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Category</Label>
                <select
                  className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                  value={itemForm.categoryId}
                  onChange={(e) => setItemForm({ ...itemForm, categoryId: e.target.value })}
                >
                  <option value="">Uncategorized</option>
                  {categories.map((c) => (
                    <option key={c._id} value={c._id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1">
                <Label>Supplier</Label>
                <select
                  className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                  value={itemForm.supplierId}
                  onChange={(e) => setItemForm({ ...itemForm, supplierId: e.target.value })}
                >
                  <option value="">None</option>
                  {suppliers.map((s) => (
                    <option key={s._id} value={s._id}>
                      {s.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div className="space-y-1">
                <Label>Quantity</Label>
                <Input
                  type="number"
                  min="0"
                  value={itemForm.quantity}
                  onChange={(e) => setItemForm({ ...itemForm, quantity: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <Label>Unit</Label>
                <Input
                  placeholder="pcs / box / set"
                  value={itemForm.unit}
                  onChange={(e) => setItemForm({ ...itemForm, unit: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <Label>Min Stock Alert</Label>
                <Input
                  type="number"
                  min="0"
                  value={itemForm.minStockLevel}
                  onChange={(e) => setItemForm({ ...itemForm, minStockLevel: e.target.value })}
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Unit Price (Rs.)</Label>
                <Input
                  type="number"
                  min="0"
                  value={itemForm.unitPrice}
                  onChange={(e) => setItemForm({ ...itemForm, unitPrice: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <Label>Storage Location</Label>
                <Input
                  placeholder="e.g. Store Room B"
                  value={itemForm.location}
                  onChange={(e) => setItemForm({ ...itemForm, location: e.target.value })}
                />
              </div>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setItemDialogOpen(false)}>
              Cancel
            </Button>
            <Button onClick={handleSaveItem}>Save Item</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Add / Edit Supplier Dialog */}
      <Dialog open={supplierDialogOpen} onOpenChange={setSupplierDialogOpen}>
        <DialogContent aria-describedby={undefined}>
          <DialogHeader>
            <DialogTitle>{supplierForm.id ? "Edit Supplier" : "Register New Supplier"}</DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Company / Supplier Name *</Label>
                <Input
                  placeholder="e.g. Himalayan Scientific Co."
                  value={supplierForm.name}
                  onChange={(e) => setSupplierForm({ ...supplierForm, name: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <Label>Contact Person</Label>
                <Input
                  placeholder="Representative name"
                  value={supplierForm.contactPerson}
                  onChange={(e) =>
                    setSupplierForm({ ...supplierForm, contactPerson: e.target.value })
                  }
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Phone</Label>
                <Input
                  placeholder="98XXXXXXXX"
                  value={supplierForm.phone}
                  onChange={(e) => setSupplierForm({ ...supplierForm, phone: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <Label>Email</Label>
                <Input
                  type="email"
                  placeholder="vendor@example.com"
                  value={supplierForm.email}
                  onChange={(e) => setSupplierForm({ ...supplierForm, email: e.target.value })}
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>PAN / GST Number</Label>
                <Input
                  placeholder="Tax registration ID"
                  value={supplierForm.gstOrPan}
                  onChange={(e) => setSupplierForm({ ...supplierForm, gstOrPan: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <Label>Category Supplied</Label>
                <Input
                  placeholder="e.g. Lab Equipment, Stationery"
                  value={supplierForm.categorySupplied}
                  onChange={(e) =>
                    setSupplierForm({ ...supplierForm, categorySupplied: e.target.value })
                  }
                />
              </div>
            </div>
            <div className="space-y-1">
              <Label>Address</Label>
              <Input
                placeholder="Street, City"
                value={supplierForm.address}
                onChange={(e) => setSupplierForm({ ...supplierForm, address: e.target.value })}
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setSupplierDialogOpen(false)}>
              Cancel
            </Button>
            <Button onClick={handleSaveSupplier}>Save Supplier</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </DashboardLayout>
  );
}
