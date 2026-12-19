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
  ArrowRightLeft,
  BarChart3,
  BedDouble,
  Building,
  CheckCircle2,
  Download,
  Edit,
  FileSpreadsheet,
  IndianRupee,
  LogOut,
  Plus,
  Search,
  Trash2,
  UserCheck,
  Users,
} from "lucide-react";

const EMPTY_HOSTEL = {
  id: "",
  name: "",
  hostelType: "coed",
  wardenName: "",
  wardenPhone: "",
  address: "",
  isActive: true,
};

const EMPTY_ROOM = {
  id: "",
  hostelId: "",
  roomNumber: "",
  floor: "Ground",
  roomType: "standard",
  capacity: "4",
  monthlyFee: "5000",
  status: "available",
};

export default function HostelPage() {
  const [activeTab, setActiveTab] = useState("allocations");
  const [hostels, setHostels] = useState<any[]>([]);
  const [rooms, setRooms] = useState<any[]>([]);
  const [allocations, setAllocations] = useState<any[]>([]);
  const [eligibleStudents, setEligibleStudents] = useState<any[]>([]);
  const [fees, setFees] = useState<any[]>([]);
  const [feeSummary, setFeeSummary] = useState<any>({
    totalBilled: 0,
    totalCollected: 0,
    totalPending: 0,
    invoiceCount: 0,
    activeResidents: 0,
    projectedMonthlyRevenue: 0,
  });
  const [report, setReport] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  // HM-03: Guided Room Allocation Form
  const [allocHostelId, setAllocHostelId] = useState("");
  const [allocRoomId, setAllocRoomId] = useState("");
  const [allocStudentId, setAllocStudentId] = useState("");
  const [studentSearch, setStudentSearch] = useState("");
  const [allowTransfer, setAllowTransfer] = useState(false);
  const [allocBed, setAllocBed] = useState("");
  const [allocFeeOverride, setAllocFeeOverride] = useState("");
  const [allocDate, setAllocDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [allocNotes, setAllocNotes] = useState("");
  const [allocSearchFilter, setAllocSearchFilter] = useState("");
  const [submittingAlloc, setSubmittingAlloc] = useState(false);

  // Edit / Transfer Allocation Modal
  const [editAllocOpen, setEditAllocOpen] = useState(false);
  const [editAllocForm, setEditAllocForm] = useState({
    id: "",
    studentName: "",
    roomId: "",
    bedNumber: "",
    monthlyFeeOverride: "",
    notes: "",
  });

  // Hostel & Room Modals
  const [hostelDialogOpen, setHostelDialogOpen] = useState(false);
  const [hostelForm, setHostelForm] = useState(EMPTY_HOSTEL);
  const [roomDialogOpen, setRoomDialogOpen] = useState(false);
  const [roomForm, setRoomForm] = useState(EMPTY_ROOM);

  // HM-04: Hostel Fee Sync & Collection
  const [billingMonth, setBillingMonth] = useState(() => new Date().toISOString().slice(0, 7));
  const [feeDueDate, setFeeDueDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [feeHostelFilter, setFeeHostelFilter] = useState("");
  const [feeStatusFilter, setFeeStatusFilter] = useState("");
  const [collectOpen, setCollectOpen] = useState(false);
  const [collectTarget, setCollectTarget] = useState<any>(null);
  const [collectAmount, setCollectAmount] = useState("");
  const [collectMode, setCollectMode] = useState("cash");

  const loadAll = async () => {
    setLoading(true);
    try {
      const [hRes, rRes, aRes, sRes, fRes, repRes] = await Promise.all([
        api.get("/hostel/hostels"),
        api.get("/hostel/rooms"),
        api.get("/hostel/allocations"),
        api.get("/hostel/eligible-students").catch(() => ({ data: { data: [] } })),
        api.get("/hostel/fees").catch(() => ({ data: { data: [], summary: {} } })),
        api.get("/hostel/reports").catch(() => ({ data: { data: null } })),
      ]);
      const hostelList = hRes.data?.data || [];
      const roomList = rRes.data?.data || [];
      setHostels(hostelList);
      setRooms(roomList);
      setAllocations(aRes.data?.data || []);
      setEligibleStudents(sRes.data?.data || []);
      setFees(fRes.data?.data || []);
      if (fRes.data?.summary) setFeeSummary(fRes.data.summary);
      setReport(repRes.data?.data || null);

      if (!allocHostelId && hostelList.length > 0) {
        setAllocHostelId(hostelList[0]._id);
      }
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to load hostel management data");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const selectedHostel = useMemo(
    () => hostels.find((h) => h._id === allocHostelId) || null,
    [hostels, allocHostelId]
  );

  const hostelRoomsForAlloc = useMemo(
    () => rooms.filter((r) => !allocHostelId || r.hostelId === allocHostelId),
    [rooms, allocHostelId]
  );

  const selectedRoom = useMemo(
    () => rooms.find((r) => r._id === allocRoomId) || null,
    [rooms, allocRoomId]
  );

  // Suggest available beds B1..Bn for selected room
  const availableBedOptions = useMemo(() => {
    if (!selectedRoom) return [];
    const occupiedSet = new Set(
      (selectedRoom.occupiedBeds || []).map((b: string) => String(b).trim().toUpperCase())
    );
    const beds: string[] = [];
    for (let i = 1; i <= Number(selectedRoom.capacity || 0); i++) {
      const label = `B${i}`;
      if (!occupiedSet.has(label)) beds.push(label);
    }
    return beds;
  }, [selectedRoom]);

  useEffect(() => {
    if (availableBedOptions.length > 0 && (!allocBed || !availableBedOptions.includes(allocBed))) {
      setAllocBed(availableBedOptions[0]);
    } else if (!selectedRoom) {
      setAllocBed("");
    }
  }, [selectedRoom, availableBedOptions]);

  // Filter students by hostel gender compatibility, active allocation state, and search query
  const filteredEligibleStudents = useMemo(() => {
    const q = studentSearch.trim().toLowerCase();
    return eligibleStudents.filter((s) => {
      if (selectedHostel?.hostelType === "boys" && s.gender === "female") return false;
      if (selectedHostel?.hostelType === "girls" && s.gender === "male") return false;
      if (s.hasActiveAllocation && !allowTransfer) return false;
      if (!q) return true;
      return (
        (s.name || "").toLowerCase().includes(q) ||
        (s.studentId || "").toLowerCase().includes(q) ||
        (s.className || "").toLowerCase().includes(q)
      );
    });
  }, [eligibleStudents, selectedHostel, allowTransfer, studentSearch]);

  const selectedStudentObj = useMemo(
    () => eligibleStudents.find((s) => s._id === allocStudentId) || null,
    [eligibleStudents, allocStudentId]
  );

  // Reset invalid student/room selections when hostel or transfer toggle changes
  useEffect(() => {
    if (allocRoomId && !hostelRoomsForAlloc.some((r) => r._id === allocRoomId)) {
      setAllocRoomId("");
    }
  }, [allocHostelId, hostelRoomsForAlloc]);

  useEffect(() => {
    if (allocStudentId && !filteredEligibleStudents.some((s) => s._id === allocStudentId)) {
      setAllocStudentId("");
    }
  }, [filteredEligibleStudents]);

  // ── HM-03 Handlers ──────────────────────────────────────────────────────
  const handleAllocateStudent = async () => {
    if (!allocHostelId) return toast.error("Please select a hostel first.");
    if (!allocRoomId || !selectedRoom) return toast.error("Please select an available room.");
    if (selectedRoom.status === "maintenance") {
      return toast.error(`Room ${selectedRoom.roomNumber} is under maintenance.`);
    }
    if ((selectedRoom.availableBeds ?? 0) <= 0) {
      return toast.error(`Room ${selectedRoom.roomNumber} has no vacant beds.`);
    }
    if (!allocStudentId) return toast.error("Please select a student from the list.");
    if (allocFeeOverride !== "" && Number(allocFeeOverride) < 0) {
      return toast.error("Monthly fee override cannot be negative.");
    }

    setSubmittingAlloc(true);
    try {
      const payload: any = {
        roomId: allocRoomId,
        studentId: allocStudentId,
        bedNumber: allocBed.trim(),
        allocatedDate: allocDate,
        transfer: allowTransfer,
        notes: allocNotes.trim(),
      };
      if (allocFeeOverride !== "") {
        payload.monthlyFeeOverride = Number(allocFeeOverride);
      }
      const res = await api.post("/hostel/allocations", payload);
      toast.success(res.data?.message || "Student allocated to room.");
      setAllocStudentId("");
      setAllocFeeOverride("");
      setAllocNotes("");
      await loadAll();
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to allocate room.");
    } finally {
      setSubmittingAlloc(false);
    }
  };

  const openEditAlloc = (a: any) => {
    setEditAllocForm({
      id: a._id,
      studentName: a.studentName,
      roomId: a.roomId,
      bedNumber: a.bedNumber || "",
      monthlyFeeOverride:
        a.monthlyFeeOverride !== null && a.monthlyFeeOverride !== undefined
          ? String(a.monthlyFeeOverride)
          : "",
      notes: a.notes || "",
    });
    setEditAllocOpen(true);
  };

  const handleUpdateAllocation = async () => {
    if (!editAllocForm.id || !editAllocForm.roomId) return;
    try {
      await api.put(`/hostel/allocations/${editAllocForm.id}`, {
        roomId: editAllocForm.roomId,
        bedNumber: editAllocForm.bedNumber.trim(),
        monthlyFeeOverride:
          editAllocForm.monthlyFeeOverride === ""
            ? null
            : Number(editAllocForm.monthlyFeeOverride),
        notes: editAllocForm.notes.trim(),
      });
      toast.success("Room allocation updated.");
      setEditAllocOpen(false);
      await loadAll();
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to update allocation.");
    }
  };

  const handleVacateAllocation = async (a: any) => {
    try {
      await api.delete(`/hostel/allocations/${a._id}`);
      toast.success(`${a.studentName} vacated from Room ${a.roomNumber}.`);
      await loadAll();
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to vacate room.");
    }
  };

  // ── Hostels & Rooms CRUD Handlers ───────────────────────────────────────
  const saveHostel = async () => {
    if (!hostelForm.name.trim()) return toast.error("Hostel name is required.");
    try {
      if (hostelForm.id) {
        await api.put(`/hostel/hostels/${hostelForm.id}`, hostelForm);
        toast.success("Hostel updated.");
      } else {
        await api.post("/hostel/hostels", hostelForm);
        toast.success("Hostel created.");
      }
      setHostelDialogOpen(false);
      setHostelForm(EMPTY_HOSTEL);
      await loadAll();
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to save hostel.");
    }
  };

  const deleteHostel = async (id: string) => {
    try {
      await api.delete(`/hostel/hostels/${id}`);
      toast.success("Hostel deleted.");
      await loadAll();
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Cannot delete hostel.");
    }
  };

  const saveRoom = async () => {
    if (!roomForm.hostelId || !roomForm.roomNumber.trim()) {
      return toast.error("Hostel and Room Number are required.");
    }
    try {
      const payload = {
        ...roomForm,
        capacity: Number(roomForm.capacity || 1),
        monthlyFee: Number(roomForm.monthlyFee || 0),
      };
      if (roomForm.id) {
        await api.put(`/hostel/rooms/${roomForm.id}`, payload);
        toast.success("Room updated.");
      } else {
        await api.post("/hostel/rooms", payload);
        toast.success("Room created.");
      }
      setRoomDialogOpen(false);
      setRoomForm(EMPTY_ROOM);
      await loadAll();
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to save room.");
    }
  };

  const deleteRoom = async (id: string) => {
    try {
      await api.delete(`/hostel/rooms/${id}`);
      toast.success("Room deleted.");
      await loadAll();
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Cannot delete room.");
    }
  };

  // ── HM-04: Hostel Fees Handlers ─────────────────────────────────────────
  const handleSyncHostelFees = async () => {
    try {
      const res = await api.post("/hostel/sync-fees", {
        billingMonth,
        dueDate: feeDueDate,
        hostelId: feeHostelFilter || undefined,
      });
      toast.success(res.data?.message || "Hostel fee invoices generated.");
      await loadAll();
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to sync hostel fees.");
    }
  };

  const openCollectModal = (fee: any) => {
    setCollectTarget(fee);
    setCollectAmount(String(fee.balance ?? fee.amount ?? 0));
    setCollectMode("cash");
    setCollectOpen(true);
  };

  const handleCollectFee = async () => {
    if (!collectTarget) return;
    const amt = Number(collectAmount);
    if (!amt || amt <= 0) return toast.error("Enter a valid positive amount.");
    try {
      const res = await api.post(`/hostel/fees/${collectTarget._id}/collect`, {
        paidAmount: amt,
        paymentMode: collectMode,
      });
      toast.success(
        res.data?.data?.receiptNo
          ? `Payment collected · Receipt ${res.data.data.receiptNo}`
          : "Hostel fee payment recorded."
      );
      setCollectOpen(false);
      await loadAll();
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to record payment.");
    }
  };

  // ── HM-05: Downloadable Occupancy & Allocation Reports ──────────────────
  const downloadHostelReport = async (format: "csv" | "xlsx") => {
    try {
      const res = await api.get(`/hostel/reports/export?format=${format}`, {
        responseType: "blob",
      });
      const blob = new Blob([res.data], {
        type:
          format === "xlsx"
            ? "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            : "text/csv;charset=utf-8;",
      });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", `hostel_occupancy_report.${format}`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      toast.success(`Downloaded hostel_occupancy_report.${format}`);
    } catch (e: any) {
      toast.error("Failed to download hostel report.");
    }
  };

  const visibleAllocations = useMemo(() => {
    const q = allocSearchFilter.trim().toLowerCase();
    if (!q) return allocations;
    return allocations.filter(
      (a) =>
        (a.studentName || "").toLowerCase().includes(q) ||
        (a.studentCode || "").toLowerCase().includes(q) ||
        (a.hostelName || "").toLowerCase().includes(q) ||
        (a.roomNumber || "").toLowerCase().includes(q)
    );
  }, [allocations, allocSearchFilter]);

  const visibleFees = useMemo(() => {
    if (!feeStatusFilter) return fees;
    return fees.filter((f) => f.status === feeStatusFilter);
  }, [fees, feeStatusFilter]);

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex items-center justify-between gap-3 flex-wrap">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Hostel Management</h1>
            <p className="text-sm text-muted-foreground">
              Validated room &amp; bed allocation, hostel fee billing, and downloadable occupancy reports.
            </p>
          </div>
          <div className="flex items-center gap-2 flex-wrap">
            <Button variant="outline" size="sm" onClick={() => downloadHostelReport("csv")}>
              <Download className="h-4 w-4 mr-1.5" />
              Export CSV
            </Button>
            <Button variant="outline" size="sm" onClick={() => downloadHostelReport("xlsx")}>
              <FileSpreadsheet className="h-4 w-4 mr-1.5" />
              Export Excel
            </Button>
            <Button
              size="sm"
              onClick={() => {
                setHostelForm(EMPTY_HOSTEL);
                setHostelDialogOpen(true);
              }}
            >
              <Plus className="h-4 w-4 mr-1.5" />
              New Hostel
            </Button>
          </div>
        </div>

        {/* Top KPI Strip */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <Card>
            <CardContent className="pt-5">
              <div className="text-xs text-muted-foreground">Hostels &amp; Rooms</div>
              <div className="text-2xl font-bold mt-1">
                {hostels.length} / {rooms.length}
              </div>
              <div className="text-xs text-muted-foreground mt-1">Active buildings &amp; rooms</div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="pt-5">
              <div className="text-xs text-muted-foreground">Bed Occupancy</div>
              <div className="text-2xl font-bold mt-1">
                {report?.totalOccupied ?? allocations.length} / {report?.totalCapacity ?? 0}
              </div>
              <div className="text-xs text-muted-foreground mt-1">
                {report?.occupancyRate ?? 0}% occupied · {report?.vacantBeds ?? 0} vacant
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="pt-5">
              <div className="text-xs text-muted-foreground">Projected Monthly Fee</div>
              <div className="text-2xl font-bold mt-1">
                Rs. {(feeSummary.projectedMonthlyRevenue || 0).toLocaleString()}
              </div>
              <div className="text-xs text-muted-foreground mt-1">
                {allocations.length} active resident(s)
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="pt-5">
              <div className="text-xs text-muted-foreground">Hostel Fee Collected</div>
              <div className="text-2xl font-bold text-emerald-600 mt-1">
                Rs. {(feeSummary.totalCollected || 0).toLocaleString()}
              </div>
              <div className="text-xs text-muted-foreground mt-1">
                Pending: Rs. {(feeSummary.totalPending || 0).toLocaleString()}
              </div>
            </CardContent>
          </Card>
        </div>

        <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-4">
          <TabsList className="flex flex-wrap h-auto gap-1">
            <TabsTrigger value="allocations" className="gap-1.5">
              <UserCheck className="h-4 w-4" /> Room Allocation ({allocations.length})
            </TabsTrigger>
            <TabsTrigger value="buildings" className="gap-1.5">
              <Building className="h-4 w-4" /> Hostels &amp; Rooms ({rooms.length})
            </TabsTrigger>
            <TabsTrigger value="fees" className="gap-1.5">
              <IndianRupee className="h-4 w-4" /> Hostel Fees ({fees.length})
            </TabsTrigger>
            <TabsTrigger value="reports" className="gap-1.5">
              <BarChart3 className="h-4 w-4" /> Occupancy Reports
            </TabsTrigger>
          </TabsList>

          {/* ── TAB 1: HM-03 MODERNIZED ROOM ALLOCATION ─────────────────── */}
          <TabsContent value="allocations" className="space-y-4">
            <Card>
              <CardHeader className="pb-3">
                <div className="flex items-center justify-between flex-wrap gap-2">
                  <div>
                    <CardTitle className="text-base">Assign Student to Hostel Room</CardTitle>
                    <p className="text-xs text-muted-foreground mt-0.5">
                      Automatic gender compatibility, bed availability, and duplicate allocation safeguards.
                    </p>
                  </div>
                  <label className="flex items-center gap-2 text-xs cursor-pointer border rounded-md px-3 py-1.5 bg-muted/40">
                    <input
                      type="checkbox"
                      checked={allowTransfer}
                      onChange={(e) => setAllowTransfer(e.target.checked)}
                    />
                    <ArrowRightLeft className="h-3.5 w-3.5 text-primary" />
                    <span>Transfer existing resident</span>
                  </label>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                {hostels.length === 0 || rooms.length === 0 ? (
                  <div className="rounded-lg border border-dashed p-4 text-sm text-muted-foreground flex items-center justify-between flex-wrap gap-2">
                    <span>Create at least one Hostel and Room before assigning students.</span>
                    <Button size="sm" variant="outline" onClick={() => setActiveTab("buildings")}>
                      Go to Hostels &amp; Rooms
                    </Button>
                  </div>
                ) : (
                  <>
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                      <div className="space-y-1.5">
                        <Label>1. Select Hostel *</Label>
                        <select
                          className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                          value={allocHostelId}
                          onChange={(e) => setAllocHostelId(e.target.value)}
                        >
                          <option value="">Choose Hostel</option>
                          {hostels.map((h) => (
                            <option key={h._id} value={h._id}>
                              {h.name} ({String(h.hostelType || "coed").toUpperCase()}) · {h.totalOccupied}/{h.totalCapacity} beds
                            </option>
                          ))}
                        </select>
                      </div>

                      <div className="space-y-1.5">
                        <Label>2. Select Room *</Label>
                        <select
                          className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                          value={allocRoomId}
                          onChange={(e) => setAllocRoomId(e.target.value)}
                        >
                          <option value="">Choose Available Room</option>
                          {hostelRoomsForAlloc.map((r) => {
                            const disabled = r.availableBeds <= 0 || r.status === "maintenance";
                            return (
                              <option key={r._id} value={r._id} disabled={disabled}>
                                Room {r.roomNumber} ({r.floor}) · {r.availableBeds} vacant of {r.capacity} · Rs. {r.monthlyFee}
                                {r.status === "maintenance" ? " [MAINTENANCE]" : r.availableBeds <= 0 ? " [FULL]" : ""}
                              </option>
                            );
                          })}
                        </select>
                      </div>

                      <div className="space-y-1.5">
                        <Label>3. Bed Number</Label>
                        {availableBedOptions.length > 0 ? (
                          <select
                            className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                            value={allocBed}
                            onChange={(e) => setAllocBed(e.target.value)}
                          >
                            {availableBedOptions.map((b) => (
                              <option key={b} value={b}>
                                Bed {b} (Available)
                              </option>
                            ))}
                          </select>
                        ) : (
                          <Input
                            placeholder="Auto (e.g. B1)"
                            value={allocBed}
                            onChange={(e) => setAllocBed(e.target.value)}
                          />
                        )}
                      </div>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                      <div className="space-y-1.5 md:col-span-2">
                        <div className="flex items-center justify-between">
                          <Label>
                            4. Select Student *{" "}
                            {selectedHostel && selectedHostel.hostelType !== "coed" && (
                              <span className="text-xs text-muted-foreground font-normal">
                                (Filtered for {selectedHostel.hostelType} hostel)
                              </span>
                            )}
                          </Label>
                          <span className="text-xs text-muted-foreground">
                            {filteredEligibleStudents.length} eligible
                          </span>
                        </div>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                          <div className="relative">
                            <Search className="h-4 w-4 absolute left-2.5 top-2.5 text-muted-foreground" />
                            <Input
                              className="pl-8"
                              placeholder="Search name, ID, or class..."
                              value={studentSearch}
                              onChange={(e) => setStudentSearch(e.target.value)}
                            />
                          </div>
                          <select
                            className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                            value={allocStudentId}
                            onChange={(e) => setAllocStudentId(e.target.value)}
                          >
                            <option value="">Select Student</option>
                            {filteredEligibleStudents.map((s) => (
                              <option key={s._id} value={s._id}>
                                {s.name} ({s.studentId}) · Class {s.className}
                                {s.section ? `-${s.section}` : ""}
                                {s.hasActiveAllocation
                                  ? ` [Transfer from ${s.currentAllocation?.roomNumber}]`
                                  : ""}
                              </option>
                            ))}
                          </select>
                        </div>
                        {selectedStudentObj?.hasActiveAllocation && allowTransfer && (
                          <p className="text-xs text-amber-600">
                            Transferring {selectedStudentObj.name} will automatically vacate{" "}
                            {selectedStudentObj.currentAllocation?.hostelName} Room{" "}
                            {selectedStudentObj.currentAllocation?.roomNumber}.
                          </p>
                        )}
                      </div>

                      <div className="space-y-1.5">
                        <Label>
                          Monthly Fee Override (Optional)
                          {selectedRoom ? ` · Default Rs. ${selectedRoom.monthlyFee}` : ""}
                        </Label>
                        <Input
                          type="number"
                          min="0"
                          placeholder={selectedRoom ? `Default: ${selectedRoom.monthlyFee}` : "Rs."}
                          value={allocFeeOverride}
                          onChange={(e) => setAllocFeeOverride(e.target.value)}
                        />
                      </div>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-3 gap-3 items-end">
                      <div className="space-y-1.5">
                        <Label>Allocation Date</Label>
                        <Input
                          type="date"
                          value={allocDate}
                          onChange={(e) => setAllocDate(e.target.value)}
                        />
                      </div>
                      <div className="space-y-1.5">
                        <Label>Remarks / Medical or Warden Notes</Label>
                        <Input
                          placeholder="Optional notes"
                          value={allocNotes}
                          onChange={(e) => setAllocNotes(e.target.value)}
                        />
                      </div>
                      <Button
                        onClick={handleAllocateStudent}
                        disabled={submittingAlloc || !allocRoomId || !allocStudentId}
                        className="w-full"
                      >
                        <BedDouble className="h-4 w-4 mr-1.5" />
                        {submittingAlloc
                          ? "Assigning..."
                          : selectedStudentObj?.hasActiveAllocation
                          ? "Confirm Room Transfer"
                          : "Allocate Room & Bed"}
                      </Button>
                    </div>
                  </>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-3">
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <CardTitle className="text-base">
                    Active Residents ({visibleAllocations.length})
                  </CardTitle>
                  <div className="relative w-64">
                    <Search className="h-4 w-4 absolute left-2.5 top-2.5 text-muted-foreground" />
                    <Input
                      className="pl-8 h-9"
                      placeholder="Filter residents..."
                      value={allocSearchFilter}
                      onChange={(e) => setAllocSearchFilter(e.target.value)}
                    />
                  </div>
                </div>
              </CardHeader>
              <CardContent>
                {visibleAllocations.length === 0 ? (
                  <p className="text-sm text-muted-foreground py-4 text-center">
                    No active hostel room allocations found.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                      <thead>
                        <tr className="border-b text-left text-muted-foreground">
                          <th className="py-2 pr-3">Student</th>
                          <th className="py-2 px-3">Class</th>
                          <th className="py-2 px-3">Hostel &amp; Room</th>
                          <th className="py-2 px-3">Bed</th>
                          <th className="py-2 px-3">Monthly Fee</th>
                          <th className="py-2 px-3">Since</th>
                          <th className="py-2 pl-3 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {visibleAllocations.map((a) => (
                          <tr key={a._id} className="border-b last:border-0">
                            <td className="py-2.5 pr-3">
                              <div className="font-medium">{a.studentName}</div>
                              <div className="text-xs text-muted-foreground">{a.studentCode}</div>
                            </td>
                            <td className="py-2.5 px-3">
                              {a.className}
                              {a.section ? `-${a.section}` : ""}
                            </td>
                            <td className="py-2.5 px-3">
                              <div className="font-medium">{a.hostelName}</div>
                              <div className="text-xs text-muted-foreground">
                                Room {a.roomNumber} ({a.floor || "Ground"})
                              </div>
                            </td>
                            <td className="py-2.5 px-3">
                              <Badge variant="secondary">{a.bedNumber || "-"}</Badge>
                            </td>
                            <td className="py-2.5 px-3 font-medium">
                              Rs. {Number(a.monthlyFee || 0).toLocaleString()}
                            </td>
                            <td className="py-2.5 px-3 text-xs text-muted-foreground">
                              {a.allocatedDate || "-"}
                            </td>
                            <td className="py-2.5 pl-3 text-right space-x-1.5">
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={() => openEditAlloc(a)}
                              >
                                <Edit className="h-3.5 w-3.5 mr-1" /> Transfer / Edit
                              </Button>
                              <Button
                                size="sm"
                                variant="destructive"
                                onClick={() => handleVacateAllocation(a)}
                              >
                                <LogOut className="h-3.5 w-3.5 mr-1" /> Vacate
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

          {/* ── TAB 2: HOSTELS & ROOMS ──────────────────────────────────── */}
          <TabsContent value="buildings" className="space-y-4">
            <div className="grid grid-cols-1 lg:grid-cols-5 gap-4">
              <Card className="lg:col-span-2">
                <CardHeader className="pb-3 flex flex-row items-center justify-between">
                  <CardTitle className="text-base">Hostels ({hostels.length})</CardTitle>
                  <Button
                    size="sm"
                    onClick={() => {
                      setHostelForm(EMPTY_HOSTEL);
                      setHostelDialogOpen(true);
                    }}
                  >
                    <Plus className="h-4 w-4 mr-1" /> Add Hostel
                  </Button>
                </CardHeader>
                <CardContent className="space-y-2.5">
                  {hostels.map((h) => (
                    <div key={h._id} className="border rounded-lg p-3 space-y-1.5">
                      <div className="flex items-center justify-between">
                        <div className="font-semibold">{h.name}</div>
                        <Badge variant="secondary" className="uppercase text-[11px]">
                          {h.hostelType}
                        </Badge>
                      </div>
                      <div className="text-xs text-muted-foreground">
                        Warden: {h.wardenName || "Unassigned"}
                        {h.wardenPhone ? ` (${h.wardenPhone})` : ""}
                      </div>
                      <div className="flex items-center justify-between pt-1 text-xs">
                        <span>
                          {h.roomCount ?? 0} rooms · {h.totalOccupied ?? 0}/{h.totalCapacity ?? 0} beds
                        </span>
                        <div className="flex gap-1">
                          <Button
                            size="sm"
                            variant="ghost"
                            className="h-7 px-2"
                            onClick={() => {
                              setHostelForm({
                                id: h._id,
                                name: h.name || "",
                                hostelType: h.hostelType || "coed",
                                wardenName: h.wardenName || "",
                                wardenPhone: h.wardenPhone || "",
                                address: h.address || "",
                                isActive: h.isActive !== false,
                              });
                              setHostelDialogOpen(true);
                            }}
                          >
                            <Edit className="h-3.5 w-3.5" />
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            className="h-7 px-2 text-destructive"
                            onClick={() => deleteHostel(h._id)}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      </div>
                    </div>
                  ))}
                  {hostels.length === 0 && (
                    <p className="text-sm text-muted-foreground">No hostels created yet.</p>
                  )}
                </CardContent>
              </Card>

              <Card className="lg:col-span-3">
                <CardHeader className="pb-3 flex flex-row items-center justify-between">
                  <CardTitle className="text-base">Rooms ({rooms.length})</CardTitle>
                  <Button
                    size="sm"
                    disabled={hostels.length === 0}
                    onClick={() => {
                      setRoomForm({
                        ...EMPTY_ROOM,
                        hostelId: hostels[0]?._id || "",
                      });
                      setRoomDialogOpen(true);
                    }}
                  >
                    <Plus className="h-4 w-4 mr-1" /> Add Room
                  </Button>
                </CardHeader>
                <CardContent className="space-y-2">
                  {rooms.map((r) => (
                    <div
                      key={r._id}
                      className="border rounded-lg p-3 flex items-center justify-between gap-2 flex-wrap text-sm"
                    >
                      <div>
                        <div className="font-medium">
                          {r.hostelName} — Room {r.roomNumber}{" "}
                          <span className="text-xs text-muted-foreground">
                            ({r.floor} · {r.roomType})
                          </span>
                        </div>
                        <div className="text-xs text-muted-foreground">
                          Occupancy: {r.occupied}/{r.capacity} beds · Rs.{" "}
                          {Number(r.monthlyFee || 0).toLocaleString()}/month
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge
                          variant={
                            r.status === "maintenance"
                              ? "destructive"
                              : r.availableBeds === 0
                              ? "secondary"
                              : "default"
                          }
                        >
                          {r.status === "maintenance"
                            ? "Maintenance"
                            : r.availableBeds === 0
                            ? "Full"
                            : `${r.availableBeds} Vacant`}
                        </Badge>
                        <Button
                          size="sm"
                          variant="ghost"
                          className="h-7 px-2"
                          onClick={() => {
                            setRoomForm({
                              id: r._id,
                              hostelId: r.hostelId,
                              roomNumber: r.roomNumber,
                              floor: r.floor || "Ground",
                              roomType: r.roomType || "standard",
                              capacity: String(r.capacity ?? 2),
                              monthlyFee: String(r.monthlyFee ?? 0),
                              status: r.status || "available",
                            });
                            setRoomDialogOpen(true);
                          }}
                        >
                          <Edit className="h-3.5 w-3.5" />
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          className="h-7 px-2 text-destructive"
                          onClick={() => deleteRoom(r._id)}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </div>
                  ))}
                  {rooms.length === 0 && (
                    <p className="text-sm text-muted-foreground">No rooms configured yet.</p>
                  )}
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          {/* ── TAB 3: HM-04 HOSTEL FEE MANAGEMENT ──────────────────────── */}
          <TabsContent value="fees" className="space-y-4">
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-base">Generate Monthly Hostel Fee Invoices</CardTitle>
              </CardHeader>
              <CardContent className="grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
                <div className="space-y-1.5">
                  <Label>Billing Month</Label>
                  <Input
                    type="month"
                    value={billingMonth}
                    onChange={(e) => setBillingMonth(e.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>Due Date</Label>
                  <Input
                    type="date"
                    value={feeDueDate}
                    onChange={(e) => setFeeDueDate(e.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>Hostel Scope</Label>
                  <select
                    className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                    value={feeHostelFilter}
                    onChange={(e) => setFeeHostelFilter(e.target.value)}
                  >
                    <option value="">All Hostels</option>
                    {hostels.map((h) => (
                      <option key={h._id} value={h._id}>
                        {h.name}
                      </option>
                    ))}
                  </select>
                </div>
                <Button onClick={handleSyncHostelFees}>
                  <IndianRupee className="h-4 w-4 mr-1.5" />
                  Generate Hostel Invoices
                </Button>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-3 flex flex-row items-center justify-between flex-wrap gap-2">
                <CardTitle className="text-base">
                  Hostel Fee Ledger ({visibleFees.length})
                </CardTitle>
                <select
                  className="border rounded-md px-2.5 py-1.5 text-xs bg-background"
                  value={feeStatusFilter}
                  onChange={(e) => setFeeStatusFilter(e.target.value)}
                >
                  <option value="">All Statuses</option>
                  <option value="pending">Pending</option>
                  <option value="partial">Partial</option>
                  <option value="paid">Paid</option>
                </select>
              </CardHeader>
              <CardContent>
                {visibleFees.length === 0 ? (
                  <p className="text-sm text-muted-foreground py-4 text-center">
                    No hostel fee invoices generated yet. Click &ldquo;Generate Hostel Invoices&rdquo; above.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                      <thead>
                        <tr className="border-b text-left text-muted-foreground">
                          <th className="py-2 pr-3">Resident</th>
                          <th className="py-2 px-3">Invoice</th>
                          <th className="py-2 px-3">Billed</th>
                          <th className="py-2 px-3">Paid</th>
                          <th className="py-2 px-3">Balance</th>
                          <th className="py-2 px-3">Status</th>
                          <th className="py-2 pl-3 text-right">Action</th>
                        </tr>
                      </thead>
                      <tbody>
                        {visibleFees.map((f) => (
                          <tr key={f._id} className="border-b last:border-0">
                            <td className="py-2.5 pr-3">
                              <div className="font-medium">{f.studentName}</div>
                              <div className="text-xs text-muted-foreground">
                                {f.studentCode} · Class {f.className}
                              </div>
                            </td>
                            <td className="py-2.5 px-3">
                              <div>{f.title}</div>
                              <div className="text-xs text-muted-foreground">
                                Due: {f.dueDate || "-"}
                                {f.receiptNo ? ` · Receipt: ${f.receiptNo}` : ""}
                              </div>
                            </td>
                            <td className="py-2.5 px-3">Rs. {f.amount.toLocaleString()}</td>
                            <td className="py-2.5 px-3 text-emerald-600">
                              Rs. {f.paidAmount.toLocaleString()}
                            </td>
                            <td className="py-2.5 px-3 font-medium">
                              Rs. {f.balance.toLocaleString()}
                            </td>
                            <td className="py-2.5 px-3">
                              <Badge
                                variant={
                                  f.status === "paid"
                                    ? "default"
                                    : f.status === "partial"
                                    ? "secondary"
                                    : "destructive"
                                }
                              >
                                {f.status}
                              </Badge>
                            </td>
                            <td className="py-2.5 pl-3 text-right">
                              {f.status !== "paid" ? (
                                <Button size="sm" onClick={() => openCollectModal(f)}>
                                  <CheckCircle2 className="h-3.5 w-3.5 mr-1" /> Collect
                                </Button>
                              ) : (
                                <span className="text-xs text-muted-foreground">
                                  {f.receiptNo || "Paid"}
                                </span>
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

          {/* ── TAB 4: HM-05 HOSTEL OCCUPANCY & ALLOCATION REPORTS ──────── */}
          <TabsContent value="reports" className="space-y-4">
            <Card>
              <CardHeader className="pb-3 flex flex-row items-center justify-between flex-wrap gap-2">
                <div>
                  <CardTitle className="text-base">Building-Wise Occupancy Summary</CardTitle>
                  <p className="text-xs text-muted-foreground">
                    Live capacity, resident count, and vacancy breakdown across all hostels.
                  </p>
                </div>
                <div className="flex gap-2">
                  <Button size="sm" variant="outline" onClick={() => downloadHostelReport("csv")}>
                    <Download className="h-4 w-4 mr-1.5" /> Download CSV
                  </Button>
                  <Button size="sm" onClick={() => downloadHostelReport("xlsx")}>
                    <FileSpreadsheet className="h-4 w-4 mr-1.5" /> Download Excel (.xlsx)
                  </Button>
                </div>
              </CardHeader>
              <CardContent className="space-y-3">
                {(report?.byHostel || []).map((bh: any) => (
                  <div key={bh.hostelId} className="border rounded-lg p-3 space-y-2">
                    <div className="flex items-center justify-between text-sm">
                      <div>
                        <span className="font-semibold">{bh.name}</span>{" "}
                        <span className="text-xs text-muted-foreground uppercase">
                          ({bh.hostelType})
                        </span>
                      </div>
                      <span className="text-xs font-medium">
                        {bh.occupied}/{bh.capacity} beds ({bh.occupancyRate}%) · {bh.vacant} vacant
                      </span>
                    </div>
                    <div className="w-full h-2 rounded-full bg-muted overflow-hidden">
                      <div
                        className="h-full bg-primary transition-all"
                        style={{ width: `${Math.min(100, bh.occupancyRate || 0)}%` }}
                      />
                    </div>
                  </div>
                ))}
                {(!report?.byHostel || report.byHostel.length === 0) && (
                  <p className="text-sm text-muted-foreground">No hostel report data yet.</p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-base">Room-by-Room Allocation Breakdown</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b text-left text-muted-foreground">
                        <th className="py-2 pr-3">Hostel</th>
                        <th className="py-2 px-3">Room</th>
                        <th className="py-2 px-3">Occupied / Cap</th>
                        <th className="py-2 px-3">Vacant</th>
                        <th className="py-2 px-3">Residents</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(report?.roomBreakdown || []).map((rm: any) => (
                        <tr key={rm.roomId} className="border-b last:border-0">
                          <td className="py-2 pr-3 font-medium">{rm.hostelName}</td>
                          <td className="py-2 px-3">
                            Room {rm.roomNumber} ({rm.floor})
                          </td>
                          <td className="py-2 px-3">
                            {rm.occupied} / {rm.capacity}
                          </td>
                          <td className="py-2 px-3">{rm.vacant}</td>
                          <td className="py-2 px-3 text-xs text-muted-foreground">
                            {rm.residents?.length
                              ? rm.residents
                                  .map(
                                    (res: any) =>
                                      `${res.studentName} (${res.bedNumber || "-"})`
                                  )
                                  .join(", ")
                              : "Vacant"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>

      {/* Add / Edit Hostel Dialog */}
      <Dialog open={hostelDialogOpen} onOpenChange={setHostelDialogOpen}>
        <DialogContent aria-describedby={undefined}>
          <DialogHeader>
            <DialogTitle>{hostelForm.id ? "Edit Hostel" : "Add Hostel Building"}</DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <div className="space-y-1">
              <Label>Hostel Name *</Label>
              <Input
                placeholder="e.g. Everest Boys Hostel"
                value={hostelForm.name}
                onChange={(e) => setHostelForm({ ...hostelForm, name: e.target.value })}
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Hostel Type</Label>
                <select
                  className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                  value={hostelForm.hostelType}
                  onChange={(e) => setHostelForm({ ...hostelForm, hostelType: e.target.value })}
                >
                  <option value="boys">Boys Hostel</option>
                  <option value="girls">Girls Hostel</option>
                  <option value="coed">Co-Ed Hostel</option>
                </select>
              </div>
              <div className="space-y-1">
                <Label>Warden Name</Label>
                <Input
                  placeholder="Warden full name"
                  value={hostelForm.wardenName}
                  onChange={(e) => setHostelForm({ ...hostelForm, wardenName: e.target.value })}
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Warden Phone</Label>
                <Input
                  placeholder="98XXXXXXXX"
                  value={hostelForm.wardenPhone}
                  onChange={(e) => setHostelForm({ ...hostelForm, wardenPhone: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <Label>Address / Block</Label>
                <Input
                  placeholder="North Wing"
                  value={hostelForm.address}
                  onChange={(e) => setHostelForm({ ...hostelForm, address: e.target.value })}
                />
              </div>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setHostelDialogOpen(false)}>
              Cancel
            </Button>
            <Button onClick={saveHostel}>Save Hostel</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Add / Edit Room Dialog */}
      <Dialog open={roomDialogOpen} onOpenChange={setRoomDialogOpen}>
        <DialogContent aria-describedby={undefined}>
          <DialogHeader>
            <DialogTitle>{roomForm.id ? "Edit Hostel Room" : "Add Hostel Room"}</DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Hostel *</Label>
                <select
                  className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                  value={roomForm.hostelId}
                  onChange={(e) => setRoomForm({ ...roomForm, hostelId: e.target.value })}
                >
                  <option value="">Select Hostel</option>
                  {hostels.map((h) => (
                    <option key={h._id} value={h._id}>
                      {h.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1">
                <Label>Room Number *</Label>
                <Input
                  placeholder="e.g. 101"
                  value={roomForm.roomNumber}
                  onChange={(e) => setRoomForm({ ...roomForm, roomNumber: e.target.value })}
                />
              </div>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div className="space-y-1">
                <Label>Floor</Label>
                <Input
                  placeholder="Ground / 1st"
                  value={roomForm.floor}
                  onChange={(e) => setRoomForm({ ...roomForm, floor: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <Label>Room Type</Label>
                <select
                  className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                  value={roomForm.roomType}
                  onChange={(e) => setRoomForm({ ...roomForm, roomType: e.target.value })}
                >
                  <option value="standard">Standard</option>
                  <option value="dormitory">Dormitory</option>
                  <option value="deluxe">Deluxe / AC</option>
                </select>
              </div>
              <div className="space-y-1">
                <Label>Status</Label>
                <select
                  className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                  value={roomForm.status}
                  onChange={(e) => setRoomForm({ ...roomForm, status: e.target.value })}
                >
                  <option value="available">Available</option>
                  <option value="maintenance">Maintenance</option>
                </select>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Bed Capacity *</Label>
                <Input
                  type="number"
                  min="1"
                  value={roomForm.capacity}
                  onChange={(e) => setRoomForm({ ...roomForm, capacity: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <Label>Monthly Fee (Rs.) *</Label>
                <Input
                  type="number"
                  min="0"
                  value={roomForm.monthlyFee}
                  onChange={(e) => setRoomForm({ ...roomForm, monthlyFee: e.target.value })}
                />
              </div>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setRoomDialogOpen(false)}>
              Cancel
            </Button>
            <Button onClick={saveRoom}>Save Room</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Edit / Transfer Allocation Dialog */}
      <Dialog open={editAllocOpen} onOpenChange={setEditAllocOpen}>
        <DialogContent aria-describedby={undefined}>
          <DialogHeader>
            <DialogTitle>Transfer / Update Allocation — {editAllocForm.studentName}</DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <div className="space-y-1">
              <Label>Assigned Room</Label>
              <select
                className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                value={editAllocForm.roomId}
                onChange={(e) => setEditAllocForm({ ...editAllocForm, roomId: e.target.value })}
              >
                {rooms.map((r) => (
                  <option key={r._id} value={r._id}>
                    {r.hostelName} — Room {r.roomNumber} ({r.occupied}/{r.capacity} beds)
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Bed Number</Label>
                <Input
                  value={editAllocForm.bedNumber}
                  onChange={(e) => setEditAllocForm({ ...editAllocForm, bedNumber: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <Label>Monthly Fee Override (Rs.)</Label>
                <Input
                  type="number"
                  min="0"
                  placeholder="Leave blank for room rate"
                  value={editAllocForm.monthlyFeeOverride}
                  onChange={(e) =>
                    setEditAllocForm({ ...editAllocForm, monthlyFeeOverride: e.target.value })
                  }
                />
              </div>
            </div>
            <div className="space-y-1">
              <Label>Notes</Label>
              <Input
                value={editAllocForm.notes}
                onChange={(e) => setEditAllocForm({ ...editAllocForm, notes: e.target.value })}
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setEditAllocOpen(false)}>
              Cancel
            </Button>
            <Button onClick={handleUpdateAllocation}>Update Allocation</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Collect Hostel Fee Dialog */}
      <Dialog open={collectOpen} onOpenChange={setCollectOpen}>
        <DialogContent aria-describedby={undefined}>
          <DialogHeader>
            <DialogTitle>Collect Hostel Fee</DialogTitle>
          </DialogHeader>
          {collectTarget && (
            <div className="space-y-3">
              <div className="rounded-md bg-muted p-3 text-sm">
                <div className="font-medium">{collectTarget.studentName}</div>
                <div className="text-xs text-muted-foreground">{collectTarget.title}</div>
                <div className="text-xs mt-1">
                  Balance Due: <strong>Rs. {collectTarget.balance}</strong>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1">
                  <Label>Amount Received (Rs.)</Label>
                  <Input
                    type="number"
                    min="1"
                    value={collectAmount}
                    onChange={(e) => setCollectAmount(e.target.value)}
                  />
                </div>
                <div className="space-y-1">
                  <Label>Payment Mode</Label>
                  <select
                    className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                    value={collectMode}
                    onChange={(e) => setCollectMode(e.target.value)}
                  >
                    <option value="cash">Cash</option>
                    <option value="bank_transfer">Bank Transfer</option>
                    <option value="upi">QR / Digital Wallet</option>
                    <option value="cheque">Cheque</option>
                  </select>
                </div>
              </div>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setCollectOpen(false)}>
              Cancel
            </Button>
            <Button onClick={handleCollectFee}>Confirm Payment</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </DashboardLayout>
  );
}
