import React, { useEffect, useState } from "react";
import { DashboardLayout } from "@/components/DashboardLayout";
import api from "@/lib/api";
import { toast } from "sonner";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Package } from "lucide-react";

export default function InventoryPage() {
  const [items, setItems] = useState<any[]>([]);
  const [allocations, setAllocations] = useState<any[]>([]);
  const [itemForm, setItemForm] = useState({ name: "", sku: "", quantity: "10", minStockLevel: "5" });

  const loadAll = async () => {
    try {
      const [i, a] = await Promise.all([api.get("/inventory/items"), api.get("/inventory/allocations")]);
      setItems(i.data.data || []);
      setAllocations(a.data.data || []);
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to load inventory");
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const addItem = async () => {
    if (!itemForm.name) return toast.error("Item name required");
    await api.post("/inventory/items", itemForm);
    setItemForm({ name: "", sku: "", quantity: "10", minStockLevel: "5" });
    toast.success("Inventory item added");
    loadAll();
  };

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Inventory & Assets</h1>
            <p className="text-sm text-muted-foreground">Track school stock, low-stock alerts, and asset allocations.</p>
          </div>
          <Button
            variant="outline"
            onClick={async () => {
              const res = await api.get("/inventory/reports");
              const d = res.data?.data || {};
              toast.success(`Items: ${d.totalItems ?? 0} · Total Qty: ${d.totalQuantity ?? 0} · Low Stock: ${d.lowStockCount ?? 0}`);
            }}
          >
            Stock Report
          </Button>
        </div>

        <Card>
          <CardHeader><CardTitle className="text-base flex items-center gap-2"><Package className="h-4 w-4" /> Add Inventory Item</CardTitle></CardHeader>
          <CardContent className="grid grid-cols-1 md:grid-cols-4 gap-3">
            <Input placeholder="Item Name" value={itemForm.name} onChange={(e) => setItemForm({ ...itemForm, name: e.target.value })} />
            <Input placeholder="SKU" value={itemForm.sku} onChange={(e) => setItemForm({ ...itemForm, sku: e.target.value })} />
            <Input type="number" placeholder="Quantity" value={itemForm.quantity} onChange={(e) => setItemForm({ ...itemForm, quantity: e.target.value })} />
            <Input type="number" placeholder="Min Stock" value={itemForm.minStockLevel} onChange={(e) => setItemForm({ ...itemForm, minStockLevel: e.target.value })} />
            <Button onClick={addItem} className="w-fit">Add Item</Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle className="text-base">Stock Items ({items.length})</CardTitle></CardHeader>
          <CardContent className="space-y-2">
            {items.map((i) => (
              <div key={i._id} className="flex items-center justify-between border rounded-lg p-3 text-sm">
                <div>
                  <div className="font-medium">{i.name} {i.sku ? `(${i.sku})` : ""}</div>
                  <div className="text-xs text-muted-foreground">Qty: {i.quantity} · Min: {i.minStockLevel}</div>
                </div>
                <Badge variant={i.isLowStock ? "destructive" : "default"}>{i.isLowStock ? "Low Stock" : "In Stock"}</Badge>
              </div>
            ))}
            {items.length === 0 && <p className="text-sm text-muted-foreground">No inventory items yet.</p>}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle className="text-base">Recent Allocations ({allocations.length})</CardTitle></CardHeader>
          <CardContent className="space-y-2">
            {allocations.map((a) => (
              <div key={a._id} className="flex justify-between border rounded p-3 text-sm">
                <span>{a.itemName} (x{a.quantity})</span>
                <span className="text-muted-foreground">Assigned to: {a.assignedTo}</span>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </DashboardLayout>
  );
}
