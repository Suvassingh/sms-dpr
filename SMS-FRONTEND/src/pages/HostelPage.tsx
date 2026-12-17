import React, { useEffect, useState } from "react";
import { DashboardLayout } from "@/components/DashboardLayout";
import api from "@/lib/api";
import { toast } from "sonner";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { BedDouble, Building } from "lucide-react";

export default function HostelPage() {
  const [hostels, setHostels] = useState<any[]>([]);
  const [rooms, setRooms] = useState<any[]>([]);
  const [allocations, setAllocations] = useState<any[]>([]);
  const [hostelName, setHostelName] = useState("");
  const [roomForm, setRoomForm] = useState({ hostelId: "", roomNumber: "", capacity: "2", monthlyFee: "5000" });

  const loadAll = async () => {
    try {
      const [h, r, a] = await Promise.all([
        api.get("/hostel/hostels"),
        api.get("/hostel/rooms"),
        api.get("/hostel/allocations"),
      ]);
      setHostels(h.data.data || []);
      setRooms(r.data.data || []);
      setAllocations(a.data.data || []);
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to load hostel data");
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const addHostel = async () => {
    if (!hostelName.trim()) return;
    await api.post("/hostel/hostels", { name: hostelName });
    setHostelName("");
    toast.success("Hostel added");
    loadAll();
  };

  const addRoom = async () => {
    if (!roomForm.hostelId || !roomForm.roomNumber) return toast.error("Select hostel & room number");
    await api.post("/hostel/rooms", roomForm);
    setRoomForm({ hostelId: "", roomNumber: "", capacity: "2", monthlyFee: "5000" });
    toast.success("Room added");
    loadAll();
  };

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Hostel Management</h1>
            <p className="text-sm text-muted-foreground">Manage hostels, rooms, and student bed allocations.</p>
          </div>
          <div className="flex gap-2">
            <Button
              variant="outline"
              onClick={async () => {
                const res = await api.get("/hostel/reports");
                const d = res.data?.data || {};
                toast.success(`Occupancy: ${d.totalOccupied ?? 0}/${d.totalCapacity ?? 0} beds (${d.occupancyRate ?? 0}%)`);
              }}
            >
              Occupancy Report
            </Button>
            <Button
              variant="outline"
              onClick={async () => {
                const res = await api.post("/hostel/sync-fees", {});
                toast.success(res.data?.message || "Hostel fees synced.");
              }}
            >
              Sync Hostel Fees
            </Button>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <Card>
            <CardHeader><CardTitle className="text-base flex items-center gap-2"><Building className="h-4 w-4" /> Hostels ({hostels.length})</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <div className="flex gap-2">
                <Input placeholder="Hostel name" value={hostelName} onChange={(e) => setHostelName(e.target.value)} />
                <Button onClick={addHostel}>Add</Button>
              </div>
              {hostels.map((h) => (
                <div key={h._id} className="flex justify-between border rounded p-2 text-sm">
                  <span>{h.name}</span>
                  <Badge variant="secondary">{h.hostelType}</Badge>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="text-base flex items-center gap-2"><BedDouble className="h-4 w-4" /> Rooms ({rooms.length})</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <div className="grid grid-cols-2 gap-2">
                <select className="border rounded-md px-2 py-2 text-sm bg-background" value={roomForm.hostelId} onChange={(e) => setRoomForm({ ...roomForm, hostelId: e.target.value })}>
                  <option value="">Select Hostel</option>
                  {hostels.map((h) => <option key={h._id} value={h._id}>{h.name}</option>)}
                </select>
                <Input placeholder="Room #" value={roomForm.roomNumber} onChange={(e) => setRoomForm({ ...roomForm, roomNumber: e.target.value })} />
                <Input type="number" placeholder="Capacity" value={roomForm.capacity} onChange={(e) => setRoomForm({ ...roomForm, capacity: e.target.value })} />
                <Input type="number" placeholder="Monthly Fee" value={roomForm.monthlyFee} onChange={(e) => setRoomForm({ ...roomForm, monthlyFee: e.target.value })} />
              </div>
              <Button onClick={addRoom} size="sm">Add Room</Button>
              {rooms.map((r) => (
                <div key={r._id} className="flex justify-between border rounded p-2 text-sm">
                  <span>{r.hostelName} — Room {r.roomNumber}</span>
                  <span className="text-xs text-muted-foreground">{r.occupied}/{r.capacity} beds · Rs. {r.monthlyFee}</span>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader><CardTitle className="text-base">Active Allocations ({allocations.length})</CardTitle></CardHeader>
          <CardContent className="space-y-2">
            {allocations.map((a) => (
              <div key={a._id} className="flex justify-between border rounded p-3 text-sm">
                <span>{a.studentName}</span>
                <span className="text-muted-foreground">{a.hostelName} · Room {a.roomNumber} (Bed {a.bedNumber || "-"})</span>
              </div>
            ))}
            {allocations.length === 0 && <p className="text-sm text-muted-foreground">No active hostel allocations.</p>}
          </CardContent>
        </Card>
      </div>
    </DashboardLayout>
  );
}
