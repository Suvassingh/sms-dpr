import React, { useEffect, useState } from "react";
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
  Bus,
  CheckCircle2,
  Edit,
  FastForward,
  IndianRupee,
  MapPin,
  Navigation,
  Plus,
  Trash2,
  UserCheck,
  Users,
} from "lucide-react";

interface StopDraft {
  stopName: string;
  timing: string;
  fare: string;
}

const EMPTY_VEH = {
  id: "",
  plateNumber: "",
  vehicleType: "bus",
  model: "",
  capacity: "40",
  fuelType: "diesel",
  insuranceExpiry: "",
  fitnessExpiry: "",
  gpsDeviceId: "",
  status: "active",
  notes: "",
};

const EMPTY_DRV = {
  id: "",
  name: "",
  roleType: "driver",
  phone: "",
  licenseNumber: "",
  licenseExpiry: "",
  attendantName: "",
  attendantPhone: "",
  emergencyContact: "",
  vehicleId: "",
  address: "",
  status: "active",
};

const EMPTY_ROUTE = {
  id: "",
  routeName: "",
  routeNumber: "",
  startPoint: "",
  endPoint: "",
  morningDeparture: "07:30",
  afternoonDeparture: "15:30",
  monthlyFare: "1500",
  vehicleId: "",
  driverId: "",
  stops: [{ stopName: "", timing: "07:30", fare: "1500" }] as StopDraft[],
};

export default function TransportPage() {
  const [routes, setRoutes] = useState<any[]>([]);
  const [vehicles, setVehicles] = useState<any[]>([]);
  const [drivers, setDrivers] = useState<any[]>([]);
  const [trips, setTrips] = useState<any[]>([]);
  const [assignments, setAssignments] = useState<any[]>([]);
  const [students, setStudents] = useState<any[]>([]);
  const [transportFees, setTransportFees] = useState<any[]>([]);
  const [feeSummary, setFeeSummary] = useState<any>({});

  // Vehicle Modal (TR-01)
  const [vehModalOpen, setVehModalOpen] = useState(false);
  const [vehForm, setVehForm] = useState(EMPTY_VEH);

  // Route Modal (TR-02)
  const [routeModalOpen, setRouteModalOpen] = useState(false);
  const [routeForm, setRouteForm] = useState(EMPTY_ROUTE);

  // Assignment Form (TR-03)
  const [studentSearch, setStudentSearch] = useState("");
  const [assignForm, setAssignForm] = useState({
    studentId: "",
    routeId: "",
    vehicleId: "",
    pickupStop: "",
    dropStop: "",
    monthlyFee: "",
  });

  // Fee Billing Form (TR-04)
  const [billingMonth, setBillingMonth] = useState(() => new Date().toISOString().slice(0, 7));
  const [billingDueDate, setBillingDueDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [billingRouteId, setBillingRouteId] = useState("");

  // Driver & Attendant Modal (TR-05)
  const [drvModalOpen, setDrvModalOpen] = useState(false);
  const [drvForm, setDrvForm] = useState(EMPTY_DRV);

  // Live Bus Tracking & Update Modal (TR-05)
  const [tripForm, setTripForm] = useState({
    routeId: "",
    tripType: "morning_pickup",
    vehicleId: "",
    driverId: "",
    attendantName: "",
    currentStop: "",
    etaMinutes: "20",
  });
  const [trackTarget, setTrackTarget] = useState<any | null>(null);
  const [trackForm, setTrackForm] = useState({
    currentStop: "",
    status: "in_progress",
    etaMinutes: "",
    speedKmh: "",
    latitude: "",
    longitude: "",
    delayNote: "",
  });

  const loadAll = async () => {
    try {
      const [r, v, d, t, a, f, s] = await Promise.all([
        api.get("/transport"),
        api.get("/transport/vehicles"),
        api.get("/transport/drivers"),
        api.get("/transport/trips"),
        api.get("/transport/assignments").catch(() => ({ data: { data: [] } })),
        api.get("/transport/fees").catch(() => ({ data: { data: [], summary: {} } })),
        api.get("/admin/students").catch(() => ({ data: { data: [] } })),
      ]);
      setRoutes(r.data?.data || []);
      setVehicles(v.data?.data || []);
      setDrivers(d.data?.data || []);
      setTrips(t.data?.data || []);
      setAssignments(a.data?.data || []);
      setTransportFees(f.data?.data || []);
      setFeeSummary(f.data?.summary || {});
      setStudents(s.data?.data || []);
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to load transport data");
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  // ── TR-01: Vehicles ──
  const saveVehicle = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!vehForm.plateNumber.trim()) return toast.error("Plate number is required.");
    try {
      const payload = {
        plateNumber: vehForm.plateNumber.trim(),
        vehicleType: vehForm.vehicleType,
        model: vehForm.model.trim(),
        capacity: Number(vehForm.capacity) || 40,
        fuelType: vehForm.fuelType,
        insuranceExpiry: vehForm.insuranceExpiry || null,
        fitnessExpiry: vehForm.fitnessExpiry || null,
        gpsDeviceId: vehForm.gpsDeviceId.trim(),
        status: vehForm.status,
        notes: vehForm.notes.trim(),
      };
      if (vehForm.id) {
        await api.put(`/transport/vehicles/${vehForm.id}`, payload);
        toast.success("Vehicle updated.");
      } else {
        await api.post("/transport/vehicles", payload);
        toast.success("Vehicle registered.");
      }
      setVehModalOpen(false);
      loadAll();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Could not save vehicle.");
    }
  };

  const deleteVehicle = async (id: string) => {
    await api.delete(`/transport/vehicles/${id}`);
    toast.success("Vehicle deleted.");
    loadAll();
  };

  // ── TR-02: Routes & Stops ──
  const openEditRoute = (r: any) => {
    setRouteForm({
      id: r._id,
      routeName: r.routeName || "",
      routeNumber: r.routeNumber || "",
      startPoint: r.startPoint || "",
      endPoint: r.endPoint || "",
      morningDeparture: r.morningDeparture || "07:30",
      afternoonDeparture: r.afternoonDeparture || "15:30",
      monthlyFare: String(r.monthlyFare ?? 0),
      vehicleId: r.vehicleId || "",
      driverId: r.driverId || "",
      stops:
        Array.isArray(r.stops) && r.stops.length > 0
          ? r.stops.map((st: any) => ({
              stopName: st.stopName || "",
              timing: st.timing || "",
              fare: String(st.fare ?? 0),
            }))
          : [{ stopName: "", timing: "", fare: String(r.monthlyFare ?? 0) }],
    });
    setRouteModalOpen(true);
  };

  const saveRoute = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!routeForm.routeName.trim() || !routeForm.routeNumber.trim()) {
      return toast.error("Route name and route number are required.");
    }
    try {
      const payload = {
        routeName: routeForm.routeName.trim(),
        routeNumber: routeForm.routeNumber.trim(),
        startPoint: routeForm.startPoint.trim(),
        endPoint: routeForm.endPoint.trim(),
        morningDeparture: routeForm.morningDeparture.trim(),
        afternoonDeparture: routeForm.afternoonDeparture.trim(),
        monthlyFare: Number(routeForm.monthlyFare) || 0,
        vehicleId: routeForm.vehicleId || null,
        driverId: routeForm.driverId || null,
        stops: routeForm.stops
          .filter((s) => s.stopName.trim())
          .map((s) => ({
            stopName: s.stopName.trim(),
            timing: s.timing.trim(),
            fare: Number(s.fare) || 0,
          })),
      };
      if (routeForm.id) {
        await api.put(`/transport/${routeForm.id}`, payload);
        toast.success("Route updated.");
      } else {
        await api.post("/transport", payload);
        toast.success("Route created.");
      }
      setRouteModalOpen(false);
      loadAll();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to save route.");
    }
  };

  const deleteRoute = async (id: string) => {
    await api.delete(`/transport/routes/${id}`);
    toast.success("Route deleted.");
    loadAll();
  };

  // ── TR-03: Student Assignment ──
  const selectedAssignRoute = routes.find((r) => r._id === assignForm.routeId);

  const handleAssignRouteSelect = (routeId: string) => {
    const rt = routes.find((x) => x._id === routeId);
    const firstStop = rt?.stops?.[0];
    setAssignForm({
      ...assignForm,
      routeId,
      vehicleId: rt?.vehicleId || "",
      pickupStop: firstStop?.stopName || "",
      dropStop: firstStop?.stopName || "",
      monthlyFee: String(firstStop?.fare || rt?.monthlyFare || 0),
    });
  };

  const handleAssignStudent = async () => {
    if (!assignForm.studentId || !assignForm.routeId) {
      return toast.error("Select both a student and a route.");
    }
    try {
      await api.post("/transport/assignments", {
        studentId: assignForm.studentId,
        routeId: assignForm.routeId,
        vehicleId: assignForm.vehicleId || null,
        pickupStop: assignForm.pickupStop,
        dropStop: assignForm.dropStop || assignForm.pickupStop,
        monthlyFee: assignForm.monthlyFee !== "" ? Number(assignForm.monthlyFee) : undefined,
      });
      toast.success("Student assigned to route & vehicle.");
      setAssignForm({ studentId: "", routeId: "", vehicleId: "", pickupStop: "", dropStop: "", monthlyFee: "" });
      loadAll();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to assign student.");
    }
  };

  const unassignStudent = async (id: string) => {
    await api.delete(`/transport/assignments/${id}`);
    toast.success("Student unassigned.");
    loadAll();
  };

  // ── TR-04: Transport Fees ──
  const generateTransportFees = async () => {
    try {
      const res = await api.post("/transport/sync-fees", {
        billingMonth,
        dueDate: billingDueDate,
        routeId: billingRouteId || undefined,
      });
      toast.success(res.data?.message || "Transport fee invoices generated.");
      loadAll();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to generate transport fees.");
    }
  };

  const collectTransportFee = async (fee: any) => {
    try {
      const res = await api.post(`/transport/fees/${fee._id}/collect`, {
        paidAmount: fee.balance,
        paymentMode: "cash",
      });
      toast.success(res.data?.message || "Payment collected.");
      loadAll();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to record payment.");
    }
  };

  // ── TR-05: Drivers & Attendants ──
  const saveDriver = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!drvForm.name.trim()) return toast.error("Name is required.");
    if (drvForm.roleType === "driver" && !drvForm.licenseNumber.trim()) {
      return toast.error("License number is required for drivers.");
    }
    try {
      const payload = {
        name: drvForm.name.trim(),
        roleType: drvForm.roleType,
        phone: drvForm.phone.trim(),
        licenseNumber: drvForm.licenseNumber.trim(),
        licenseExpiry: drvForm.licenseExpiry || null,
        attendantName: drvForm.attendantName.trim(),
        attendantPhone: drvForm.attendantPhone.trim(),
        emergencyContact: drvForm.emergencyContact.trim(),
        vehicleId: drvForm.vehicleId || null,
        address: drvForm.address.trim(),
        status: drvForm.status,
      };
      if (drvForm.id) {
        await api.put(`/transport/drivers/${drvForm.id}`, payload);
        toast.success("Staff record updated.");
      } else {
        await api.post("/transport/drivers", payload);
        toast.success("Transport staff added.");
      }
      setDrvModalOpen(false);
      loadAll();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to save driver/attendant.");
    }
  };

  const deleteDriver = async (id: string) => {
    await api.delete(`/transport/drivers/${id}`);
    toast.success("Staff removed.");
    loadAll();
  };

  // ── TR-05: Bus Tracking ──
  const startTrip = async () => {
    if (!tripForm.routeId) return toast.error("Select a route to start a trip.");
    try {
      await api.post("/transport/trips", {
        ...tripForm,
        status: "in_progress",
        etaMinutes: tripForm.etaMinutes ? Number(tripForm.etaMinutes) : undefined,
      });
      setTripForm({
        routeId: "",
        tripType: "morning_pickup",
        vehicleId: "",
        driverId: "",
        attendantName: "",
        currentStop: "",
        etaMinutes: "20",
      });
      toast.success("Live bus trip started.");
      loadAll();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to start trip.");
    }
  };

  const advanceTripStop = async (id: string) => {
    await api.patch(`/transport/trips/${id}/location`, { advanceStop: true });
    toast.success("Advanced bus to next stop.");
    loadAll();
  };

  const completeTrip = async (id: string) => {
    await api.patch(`/transport/trips/${id}/location`, { status: "completed", etaMinutes: 0 });
    toast.success("Trip marked completed.");
    loadAll();
  };

  const saveTrackUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!trackTarget) return;
    try {
      await api.patch(`/transport/trips/${trackTarget._id}/location`, {
        currentStop: trackForm.currentStop,
        status: trackForm.status,
        etaMinutes: trackForm.etaMinutes !== "" ? Number(trackForm.etaMinutes) : null,
        speedKmh: trackForm.speedKmh !== "" ? Number(trackForm.speedKmh) : null,
        latitude: trackForm.latitude !== "" ? Number(trackForm.latitude) : null,
        longitude: trackForm.longitude !== "" ? Number(trackForm.longitude) : null,
        delayNote: trackForm.delayNote,
      });
      toast.success("Live bus tracking updated.");
      setTrackTarget(null);
      loadAll();
    } catch {
      toast.error("Failed to update bus location.");
    }
  };

  const deleteTrip = async (id: string) => {
    await api.delete(`/transport/trips/${id}`);
    toast.success("Trip deleted.");
    loadAll();
  };

  const filteredStudents = students.filter((s) => {
    if (!studentSearch.trim()) return true;
    const q = studentSearch.toLowerCase();
    return (
      (s.name || "").toLowerCase().includes(q) ||
      (s.studentId || "").toLowerCase().includes(q) ||
      (s.class || "").toLowerCase().includes(q)
    );
  });

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Transport & Fleet Management</h1>
            <p className="text-sm text-muted-foreground">
              Manage vehicles, routes & stops, student assignments, transport fees, drivers/attendants, and live bus tracking.
            </p>
          </div>
          <div className="flex gap-2">
            <Button
              variant="outline"
              onClick={() => {
                setVehForm(EMPTY_VEH);
                setVehModalOpen(true);
              }}
              className="gap-1.5"
            >
              <Plus className="h-4 w-4" /> Vehicle
            </Button>
            <Button
              onClick={() => {
                setRouteForm(EMPTY_ROUTE);
                setRouteModalOpen(true);
              }}
              className="gap-1.5"
            >
              <Plus className="h-4 w-4" /> New Route
            </Button>
          </div>
        </div>

        <Tabs defaultValue="tracking" className="space-y-4">
          <TabsList className="flex-wrap h-auto">
            <TabsTrigger value="tracking" className="gap-1.5"><Navigation className="h-4 w-4" /> Bus Tracking ({trips.length})</TabsTrigger>
            <TabsTrigger value="vehicles" className="gap-1.5"><Bus className="h-4 w-4" /> Vehicles ({vehicles.length})</TabsTrigger>
            <TabsTrigger value="routes" className="gap-1.5"><MapPin className="h-4 w-4" /> Routes & Stops ({routes.length})</TabsTrigger>
            <TabsTrigger value="assignments" className="gap-1.5"><Users className="h-4 w-4" /> Assignments ({assignments.length})</TabsTrigger>
            <TabsTrigger value="fees" className="gap-1.5"><IndianRupee className="h-4 w-4" /> Transport Fees ({transportFees.length})</TabsTrigger>
            <TabsTrigger value="drivers" className="gap-1.5"><UserCheck className="h-4 w-4" /> Drivers & Attendants ({drivers.length})</TabsTrigger>
          </TabsList>

          {/* ── TAB 1: TR-05 BUS TRACKING ── */}
          <TabsContent value="tracking" className="space-y-4">
            <Card>
              <CardHeader><CardTitle className="text-base">Dispatch / Start Live Bus Trip</CardTitle></CardHeader>
              <CardContent className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-6 gap-3">
                <select
                  className="border rounded-md px-3 py-2 text-sm bg-background"
                  value={tripForm.routeId}
                  onChange={(e) => {
                    const rt = routes.find((x) => x._id === e.target.value);
                    setTripForm({
                      ...tripForm,
                      routeId: e.target.value,
                      vehicleId: rt?.vehicleId || tripForm.vehicleId,
                      driverId: rt?.driverId || tripForm.driverId,
                      attendantName: rt?.attendantName || tripForm.attendantName,
                      currentStop: rt?.stops?.[0]?.stopName || rt?.startPoint || "",
                    });
                  }}
                >
                  <option value="">Select Route *</option>
                  {routes.map((r) => (
                    <option key={r._id} value={r._id}>{r.routeName} (#{r.routeNumber})</option>
                  ))}
                </select>
                <select
                  className="border rounded-md px-3 py-2 text-sm bg-background"
                  value={tripForm.tripType}
                  onChange={(e) => setTripForm({ ...tripForm, tripType: e.target.value })}
                >
                  <option value="morning_pickup">Morning Pickup</option>
                  <option value="afternoon_drop">Afternoon Drop</option>
                  <option value="special">Special Trip</option>
                </select>
                <select
                  className="border rounded-md px-3 py-2 text-sm bg-background"
                  value={tripForm.vehicleId}
                  onChange={(e) => setTripForm({ ...tripForm, vehicleId: e.target.value })}
                >
                  <option value="">Select Vehicle</option>
                  {vehicles.map((v) => (
                    <option key={v._id} value={v._id}>{v.plateNumber}</option>
                  ))}
                </select>
                <select
                  className="border rounded-md px-3 py-2 text-sm bg-background"
                  value={tripForm.driverId}
                  onChange={(e) => setTripForm({ ...tripForm, driverId: e.target.value })}
                >
                  <option value="">Select Driver</option>
                  {drivers.filter((d) => d.roleType !== "attendant").map((d) => (
                    <option key={d._id} value={d._id}>{d.name}</option>
                  ))}
                </select>
                <Input
                  placeholder="Initial Stop"
                  value={tripForm.currentStop}
                  onChange={(e) => setTripForm({ ...tripForm, currentStop: e.target.value })}
                />
                <Button onClick={startTrip}>Start Live Trip</Button>
              </CardContent>
            </Card>

            <div className="space-y-3">
              {trips.length === 0 ? (
                <Card><CardContent className="py-8 text-center text-sm text-muted-foreground">No bus trips recorded yet.</CardContent></Card>
              ) : (
                trips.map((t) => (
                  <Card key={t._id}>
                    <CardContent className="p-4 space-y-3">
                      <div className="flex flex-col md:flex-row md:items-center justify-between gap-2">
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-semibold text-base">{t.routeName} (#{t.routeNumber})</span>
                            <Badge variant={t.status === "in_progress" ? "default" : "secondary"}>{t.status}</Badge>
                            <Badge variant="outline" className="capitalize text-xs">{String(t.tripType || "trip").replace("_", " ")}</Badge>
                            {t.vehiclePlate && <Badge variant="outline" className="font-mono text-xs">{t.vehiclePlate}</Badge>}
                          </div>
                          <div className="text-xs text-muted-foreground flex flex-wrap gap-x-4 gap-y-1 mt-1">
                            <span>Driver: <strong>{t.driverName || "Unassigned"}</strong>{t.driverPhone ? ` (${t.driverPhone})` : ""}</span>
                            {t.attendantName && <span>Attendant: <strong>{t.attendantName}</strong></span>}
                            <span>Current Stop: <strong>{t.currentStop || "Departed"}</strong></span>
                            {t.nextStop && <span>Next: {t.nextStop}</span>}
                            {t.etaMinutes != null && <span>ETA: {t.etaMinutes} min</span>}
                            {t.speedKmh != null && <span>Speed: {t.speedKmh} km/h</span>}
                            {t.latitude != null && t.longitude != null && (
                              <span className="font-mono">GPS: {t.latitude}, {t.longitude}</span>
                            )}
                          </div>
                          {t.delayNote && <div className="text-xs text-amber-600 mt-1">Status Note: {t.delayNote}</div>}
                        </div>

                        <div className="flex flex-wrap items-center gap-1.5">
                          {t.status === "in_progress" && (
                            <>
                              <Button size="sm" variant="outline" className="gap-1 h-8 text-xs" onClick={() => advanceTripStop(t._id)}>
                                <FastForward className="h-3.5 w-3.5" /> Next Stop
                              </Button>
                              <Button
                                size="sm"
                                variant="outline"
                                className="h-8 text-xs"
                                onClick={() => {
                                  setTrackTarget(t);
                                  setTrackForm({
                                    currentStop: t.currentStop || "",
                                    status: t.status || "in_progress",
                                    etaMinutes: t.etaMinutes != null ? String(t.etaMinutes) : "",
                                    speedKmh: t.speedKmh != null ? String(t.speedKmh) : "",
                                    latitude: t.latitude != null ? String(t.latitude) : "",
                                    longitude: t.longitude != null ? String(t.longitude) : "",
                                    delayNote: t.delayNote || "",
                                  });
                                }}
                              >
                                Update GPS / ETA
                              </Button>
                              <Button size="sm" className="h-8 text-xs" onClick={() => completeTrip(t._id)}>
                                Complete
                              </Button>
                            </>
                          )}
                          <Button size="icon" variant="ghost" className="h-8 w-8" onClick={() => deleteTrip(t._id)}>
                            <Trash2 className="h-4 w-4 text-destructive" />
                          </Button>
                        </div>
                      </div>

                      {Array.isArray(t.routeStops) && t.routeStops.length > 0 && (
                        <div className="pt-2 border-t">
                          <div className="flex flex-wrap items-center gap-2 text-xs">
                            {t.routeStops.map((st: any, idx: number) => {
                              const isCurrent = st.stopName === t.currentStop;
                              return (
                                <span
                                  key={idx}
                                  className={`px-2.5 py-1 rounded-full border ${
                                    isCurrent
                                      ? "bg-primary text-primary-foreground border-primary font-semibold"
                                      : "bg-muted/40 text-muted-foreground"
                                  }`}
                                >
                                  {idx + 1}. {st.stopName} {st.timing ? `(${st.timing})` : ""}
                                </span>
                              );
                            })}
                          </div>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                ))
              )}
            </div>
          </TabsContent>

          {/* ── TAB 2: TR-01 VEHICLE MANAGEMENT ── */}
          <TabsContent value="vehicles" className="space-y-4">
            <div className="flex justify-end">
              <Button onClick={() => { setVehForm(EMPTY_VEH); setVehModalOpen(true); }} className="gap-1.5">
                <Plus className="h-4 w-4" /> Register Vehicle
              </Button>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {vehicles.map((v) => (
                <Card key={v._id}>
                  <CardContent className="p-4 space-y-2">
                    <div className="flex items-start justify-between">
                      <div>
                        <div className="font-bold font-mono text-base">{v.plateNumber}</div>
                        <div className="text-xs text-muted-foreground capitalize">
                          {v.vehicleType || "bus"} · {v.model || "Standard"} · {v.fuelType || "diesel"}
                        </div>
                      </div>
                      <Badge variant={v.status === "active" ? "default" : "destructive"} className="capitalize">
                        {v.status}
                      </Badge>
                    </div>
                    <div className="text-xs space-y-1 text-muted-foreground">
                      <div>Seats Occupied: <strong>{v.assignedStudents || 0} / {v.capacity}</strong> ({v.availableSeats ?? v.capacity} free)</div>
                      {v.driverName && <div>Driver: {v.driverName}</div>}
                      {v.gpsDeviceId && <div>GPS Device: <span className="font-mono">{v.gpsDeviceId}</span></div>}
                      {v.insuranceExpiry && <div>Insurance Exp: {v.insuranceExpiry}</div>}
                      {v.fitnessExpiry && <div>Fitness Exp: {v.fitnessExpiry}</div>}
                    </div>
                    <div className="flex justify-end gap-1 pt-2 border-t">
                      <Button
                        size="sm"
                        variant="outline"
                        className="h-7 text-xs gap-1"
                        onClick={() => {
                          setVehForm({
                            id: v._id,
                            plateNumber: v.plateNumber || "",
                            vehicleType: v.vehicleType || "bus",
                            model: v.model || "",
                            capacity: String(v.capacity ?? 40),
                            fuelType: v.fuelType || "diesel",
                            insuranceExpiry: v.insuranceExpiry || "",
                            fitnessExpiry: v.fitnessExpiry || "",
                            gpsDeviceId: v.gpsDeviceId || "",
                            status: v.status || "active",
                            notes: v.notes || "",
                          });
                          setVehModalOpen(true);
                        }}
                      >
                        <Edit className="h-3 w-3" /> Edit
                      </Button>
                      <Button size="sm" variant="ghost" className="h-7 text-xs text-destructive" onClick={() => deleteVehicle(v._id)}>
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ))}
              {vehicles.length === 0 && (
                <p className="text-sm text-muted-foreground col-span-full py-8 text-center">No vehicles registered yet.</p>
              )}
            </div>
          </TabsContent>

          {/* ── TAB 3: TR-02 ROUTE MANAGEMENT ── */}
          <TabsContent value="routes" className="space-y-4">
            <div className="flex justify-end">
              <Button onClick={() => { setRouteForm(EMPTY_ROUTE); setRouteModalOpen(true); }} className="gap-1.5">
                <Plus className="h-4 w-4" /> Create Route
              </Button>
            </div>
            <div className="space-y-3">
              {routes.map((r) => (
                <Card key={r._id}>
                  <CardContent className="p-4 space-y-2.5">
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-base">{r.routeName}</span>
                          <Badge variant="outline" className="font-mono">#{r.routeNumber}</Badge>
                          <Badge variant="secondary">Rs. {r.monthlyFare || 0}/mo</Badge>
                          <Badge variant="outline">{r.studentCount ?? (r.students || []).length} students</Badge>
                        </div>
                        <div className="text-xs text-muted-foreground mt-1 flex flex-wrap gap-x-4">
                          {(r.startPoint || r.endPoint) && <span>Path: {r.startPoint || "Start"} → {r.endPoint || "School"}</span>}
                          {r.vehicleNo && <span>Vehicle: <strong>{r.vehicleNo}</strong></span>}
                          {r.driverName && <span>Driver: <strong>{r.driverName}</strong>{r.driverPhone ? ` (${r.driverPhone})` : ""}</span>}
                          {r.morningDeparture && <span>AM: {r.morningDeparture}</span>}
                          {r.afternoonDeparture && <span>PM: {r.afternoonDeparture}</span>}
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <Button size="sm" variant="outline" className="h-8 text-xs gap-1" onClick={() => openEditRoute(r)}>
                          <Edit className="h-3.5 w-3.5" /> Edit Stops & Route
                        </Button>
                        <Button size="icon" variant="ghost" className="h-8 w-8" onClick={() => deleteRoute(r._id)}>
                          <Trash2 className="h-4 w-4 text-destructive" />
                        </Button>
                      </div>
                    </div>
                    {Array.isArray(r.stops) && r.stops.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {r.stops.map((s: any, idx: number) => (
                          <Badge key={s._id || idx} variant="outline" className="text-xs font-normal">
                            {idx + 1}. {s.stopName} {s.timing ? `@ ${s.timing}` : ""} (Rs. {s.fare})
                          </Badge>
                        ))}
                      </div>
                    )}
                  </CardContent>
                </Card>
              ))}
              {routes.length === 0 && <p className="text-sm text-muted-foreground py-8 text-center">No routes configured yet.</p>}
            </div>
          </TabsContent>

          {/* ── TAB 4: TR-03 TRANSPORT ASSIGNMENT ── */}
          <TabsContent value="assignments" className="space-y-4">
            <Card>
              <CardHeader><CardTitle className="text-base">Assign Student to Route & Vehicle</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
                  <div className="space-y-1">
                    <Label className="text-xs">Filter & Select Student *</Label>
                    <Input
                      placeholder="Filter student by name / ID..."
                      value={studentSearch}
                      onChange={(e) => setStudentSearch(e.target.value)}
                      className="h-8 text-xs mb-1"
                    />
                    <select
                      className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                      value={assignForm.studentId}
                      onChange={(e) => setAssignForm({ ...assignForm, studentId: e.target.value })}
                    >
                      <option value="">Choose Student ({filteredStudents.length})</option>
                      {filteredStudents.map((s) => (
                        <option key={s._id || s.id} value={s._id || s.id}>
                          {s.name} ({s.studentId}) — Class {s.class}-{s.section}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="space-y-1">
                    <Label className="text-xs">Route & Vehicle *</Label>
                    <select
                      className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                      value={assignForm.routeId}
                      onChange={(e) => handleAssignRouteSelect(e.target.value)}
                    >
                      <option value="">Select Route</option>
                      {routes.map((r) => (
                        <option key={r._id} value={r._id}>
                          {r.routeName} (#{r.routeNumber}) {r.vehicleNo ? `· ${r.vehicleNo}` : ""}
                        </option>
                      ))}
                    </select>
                    <select
                      className="w-full border rounded-md px-3 py-2 text-sm bg-background mt-1"
                      value={assignForm.vehicleId}
                      onChange={(e) => setAssignForm({ ...assignForm, vehicleId: e.target.value })}
                    >
                      <option value="">Auto Vehicle from Route</option>
                      {vehicles.map((v) => (
                        <option key={v._id} value={v._id}>
                          {v.plateNumber} ({v.availableSeats ?? v.capacity} seats free)
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="space-y-1">
                    <Label className="text-xs">Pickup Stop & Monthly Fee</Label>
                    {selectedAssignRoute?.stops?.length > 0 ? (
                      <select
                        className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                        value={assignForm.pickupStop}
                        onChange={(e) => {
                          const st = selectedAssignRoute.stops.find((x: any) => x.stopName === e.target.value);
                          setAssignForm({
                            ...assignForm,
                            pickupStop: e.target.value,
                            dropStop: e.target.value,
                            monthlyFee: st ? String(st.fare) : assignForm.monthlyFee,
                          });
                        }}
                      >
                        <option value="">Select Stop</option>
                        {selectedAssignRoute.stops.map((st: any, i: number) => (
                          <option key={i} value={st.stopName}>
                            {st.stopName} (Rs. {st.fare})
                          </option>
                        ))}
                      </select>
                    ) : (
                      <Input
                        placeholder="Pickup Stop Name"
                        value={assignForm.pickupStop}
                        onChange={(e) => setAssignForm({ ...assignForm, pickupStop: e.target.value })}
                      />
                    )}
                    <div className="flex gap-2 pt-1">
                      <Input
                        type="number"
                        placeholder="Monthly Fee (Rs.)"
                        value={assignForm.monthlyFee}
                        onChange={(e) => setAssignForm({ ...assignForm, monthlyFee: e.target.value })}
                      />
                      <Button onClick={handleAssignStudent} className="shrink-0">Assign</Button>
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle className="text-base">Assigned Transport Students ({assignments.length})</CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {assignments.map((a) => (
                  <div key={a._id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border rounded-lg p-3 text-sm">
                    <div>
                      <div className="font-medium">
                        {a.studentName} <span className="font-mono text-xs text-muted-foreground">({a.studentCode})</span> · Class {a.className}-{a.section}
                      </div>
                      <div className="text-xs text-muted-foreground">
                        Route: <strong>{a.routeName}</strong> (#{a.routeNumber}) · Vehicle: {a.vehiclePlate || "—"} · Stop: {a.pickupStop || "—"} · Fee: <strong>Rs. {a.monthlyFee}/mo</strong>
                      </div>
                    </div>
                    <Button size="sm" variant="ghost" className="text-destructive" onClick={() => unassignStudent(a._id)}>
                      <Trash2 className="h-4 w-4 mr-1" /> Unassign
                    </Button>
                  </div>
                ))}
                {assignments.length === 0 && <p className="text-sm text-muted-foreground">No students assigned to transport yet.</p>}
              </CardContent>
            </Card>
          </TabsContent>

          {/* ── TAB 5: TR-04 TRANSPORT FEE MANAGEMENT ── */}
          <TabsContent value="fees" className="space-y-4">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <Card><CardContent className="pt-4"><p className="text-xs text-muted-foreground">Expected Monthly</p><p className="text-lg font-bold">Rs. {(feeSummary.expectedMonthlyRevenue || 0).toLocaleString()}</p></CardContent></Card>
              <Card><CardContent className="pt-4"><p className="text-xs text-muted-foreground">Total Billed</p><p className="text-lg font-bold">Rs. {(feeSummary.totalBilled || 0).toLocaleString()}</p></CardContent></Card>
              <Card><CardContent className="pt-4"><p className="text-xs text-muted-foreground">Collected</p><p className="text-lg font-bold text-emerald-600">Rs. {(feeSummary.totalCollected || 0).toLocaleString()}</p></CardContent></Card>
              <Card><CardContent className="pt-4"><p className="text-xs text-muted-foreground">Pending</p><p className="text-lg font-bold text-amber-600">Rs. {(feeSummary.totalPending || 0).toLocaleString()}</p></CardContent></Card>
            </div>

            <Card>
              <CardHeader><CardTitle className="text-base">Generate Transport Fee Invoices</CardTitle></CardHeader>
              <CardContent className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
                <div className="space-y-1">
                  <Label className="text-xs">Billing Month</Label>
                  <Input type="month" value={billingMonth} onChange={(e) => setBillingMonth(e.target.value)} />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Due Date</Label>
                  <Input type="date" value={billingDueDate} onChange={(e) => setBillingDueDate(e.target.value)} />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Route Filter</Label>
                  <select
                    className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                    value={billingRouteId}
                    onChange={(e) => setBillingRouteId(e.target.value)}
                  >
                    <option value="">All Routes</option>
                    {routes.map((r) => <option key={r._id} value={r._id}>{r.routeName}</option>)}
                  </select>
                </div>
                <Button onClick={generateTransportFees}>Generate Invoices</Button>
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle className="text-base">Transport Fee Ledger ({transportFees.length})</CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {transportFees.map((f) => (
                  <div key={f._id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border rounded-lg p-3 text-sm">
                    <div>
                      <div className="font-medium flex items-center gap-2">
                        <span>{f.studentName} ({f.studentCode})</span>
                        <Badge variant={f.status === "paid" ? "secondary" : "default"} className="capitalize">{f.status}</Badge>
                      </div>
                      <div className="text-xs text-muted-foreground">
                        {f.title} · Amount: Rs. {f.amount} · Paid: Rs. {f.paidAmount} · Due: {f.dueDate || "—"}
                        {f.receiptNo ? ` · Receipt: ${f.receiptNo}` : ""}
                      </div>
                    </div>
                    {f.status !== "paid" ? (
                      <Button size="sm" onClick={() => collectTransportFee(f)}>
                        Collect Rs. {f.balance}
                      </Button>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-600">
                        <CheckCircle2 className="h-4 w-4" /> Paid
                      </span>
                    )}
                  </div>
                ))}
                {transportFees.length === 0 && <p className="text-sm text-muted-foreground">No transport fee invoices generated yet.</p>}
              </CardContent>
            </Card>
          </TabsContent>

          {/* ── TAB 6: TR-05 DRIVERS & ATTENDANTS ── */}
          <TabsContent value="drivers" className="space-y-4">
            <div className="flex justify-end">
              <Button onClick={() => { setDrvForm(EMPTY_DRV); setDrvModalOpen(true); }} className="gap-1.5">
                <Plus className="h-4 w-4" /> Add Driver / Attendant
              </Button>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {drivers.map((d) => (
                <Card key={d._id}>
                  <CardContent className="p-4 space-y-2">
                    <div className="flex items-start justify-between">
                      <div>
                        <div className="font-semibold flex items-center gap-2">
                          <span>{d.name}</span>
                          <Badge variant="outline" className="capitalize text-[10px]">{d.roleType || "driver"}</Badge>
                        </div>
                        <div className="text-xs text-muted-foreground">{d.phone || "No phone"}</div>
                      </div>
                      <Badge variant={d.isLicenseExpired ? "destructive" : "secondary"}>
                        {d.isLicenseExpired ? "License Expired" : d.status || "active"}
                      </Badge>
                    </div>
                    <div className="text-xs text-muted-foreground space-y-0.5">
                      {d.licenseNumber && <div>License: <span className="font-mono">{d.licenseNumber}</span> {d.licenseExpiry ? `(Exp: ${d.licenseExpiry})` : ""}</div>}
                      <div>Assigned Vehicle: <strong>{d.vehiclePlate || "Unassigned"}</strong></div>
                      {d.attendantName && <div>Bus Attendant: {d.attendantName} {d.attendantPhone ? `(${d.attendantPhone})` : ""}</div>}
                      {d.emergencyContact && <div>Emergency Contact: {d.emergencyContact}</div>}
                    </div>
                    <div className="flex justify-end gap-1 pt-2 border-t">
                      <Button
                        size="sm"
                        variant="outline"
                        className="h-7 text-xs"
                        onClick={() => {
                          setDrvForm({
                            id: d._id,
                            name: d.name || "",
                            roleType: d.roleType || "driver",
                            phone: d.phone || "",
                            licenseNumber: d.licenseNumber || "",
                            licenseExpiry: d.licenseExpiry || "",
                            attendantName: d.attendantName || "",
                            attendantPhone: d.attendantPhone || "",
                            emergencyContact: d.emergencyContact || "",
                            vehicleId: d.vehicleId || "",
                            address: d.address || "",
                            status: d.status || "active",
                          });
                          setDrvModalOpen(true);
                        }}
                      >
                        Edit
                      </Button>
                      <Button size="sm" variant="ghost" className="h-7 text-xs text-destructive" onClick={() => deleteDriver(d._id)}>
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ))}
              {drivers.length === 0 && <p className="text-sm text-muted-foreground col-span-full py-8 text-center">No drivers or attendants added yet.</p>}
            </div>
          </TabsContent>
        </Tabs>
      </div>

      {/* Vehicle Modal */}
      <Dialog open={vehModalOpen} onOpenChange={setVehModalOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader><DialogTitle>{vehForm.id ? "Edit Vehicle" : "Register Vehicle"}</DialogTitle></DialogHeader>
          <form onSubmit={saveVehicle} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label className="text-xs">Plate Number *</Label>
                <Input placeholder="BA 2 KHA 4512" value={vehForm.plateNumber} onChange={(e) => setVehForm({ ...vehForm, plateNumber: e.target.value })} required />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Vehicle Type</Label>
                <select className="w-full border rounded-md px-3 py-2 text-sm bg-background" value={vehForm.vehicleType} onChange={(e) => setVehForm({ ...vehForm, vehicleType: e.target.value })}>
                  <option value="bus">School Bus</option>
                  <option value="minibus">Mini Bus</option>
                  <option value="van">School Van</option>
                </select>
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Model</Label>
                <Input placeholder="Tata Marcopolo" value={vehForm.model} onChange={(e) => setVehForm({ ...vehForm, model: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Seat Capacity</Label>
                <Input type="number" min={1} value={vehForm.capacity} onChange={(e) => setVehForm({ ...vehForm, capacity: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Insurance Expiry</Label>
                <Input type="date" value={vehForm.insuranceExpiry} onChange={(e) => setVehForm({ ...vehForm, insuranceExpiry: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Fitness Expiry</Label>
                <Input type="date" value={vehForm.fitnessExpiry} onChange={(e) => setVehForm({ ...vehForm, fitnessExpiry: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">GPS Tracker ID</Label>
                <Input placeholder="GPS-001" value={vehForm.gpsDeviceId} onChange={(e) => setVehForm({ ...vehForm, gpsDeviceId: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Status</Label>
                <select className="w-full border rounded-md px-3 py-2 text-sm bg-background" value={vehForm.status} onChange={(e) => setVehForm({ ...vehForm, status: e.target.value })}>
                  <option value="active">Active</option>
                  <option value="maintenance">Maintenance</option>
                  <option value="inactive">Inactive</option>
                </select>
              </div>
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setVehModalOpen(false)}>Cancel</Button>
              <Button type="submit">{vehForm.id ? "Save Changes" : "Register"}</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Route & Stops Modal */}
      <Dialog open={routeModalOpen} onOpenChange={setRouteModalOpen}>
        <DialogContent className="max-w-xl max-h-[90vh] overflow-y-auto">
          <DialogHeader><DialogTitle>{routeForm.id ? "Edit Transport Route & Stops" : "Create Transport Route"}</DialogTitle></DialogHeader>
          <form onSubmit={saveRoute} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label className="text-xs">Route Name *</Label>
                <Input placeholder="Ring Road North" value={routeForm.routeName} onChange={(e) => setRouteForm({ ...routeForm, routeName: e.target.value })} required />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Route Number *</Label>
                <Input placeholder="R-01" value={routeForm.routeNumber} onChange={(e) => setRouteForm({ ...routeForm, routeNumber: e.target.value })} required />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Start Point</Label>
                <Input placeholder="Kalanki" value={routeForm.startPoint} onChange={(e) => setRouteForm({ ...routeForm, startPoint: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">End Point</Label>
                <Input placeholder="Main School Gate" value={routeForm.endPoint} onChange={(e) => setRouteForm({ ...routeForm, endPoint: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Default Monthly Fare (Rs.)</Label>
                <Input type="number" value={routeForm.monthlyFare} onChange={(e) => setRouteForm({ ...routeForm, monthlyFare: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Assigned Vehicle</Label>
                <select className="w-full border rounded-md px-3 py-2 text-sm bg-background" value={routeForm.vehicleId} onChange={(e) => setRouteForm({ ...routeForm, vehicleId: e.target.value })}>
                  <option value="">Select Vehicle</option>
                  {vehicles.map((v) => <option key={v._id} value={v._id}>{v.plateNumber} ({v.capacity} seats)</option>)}
                </select>
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Assigned Driver</Label>
                <select className="w-full border rounded-md px-3 py-2 text-sm bg-background" value={routeForm.driverId} onChange={(e) => setRouteForm({ ...routeForm, driverId: e.target.value })}>
                  <option value="">Select Driver</option>
                  {drivers.filter((d) => d.roleType !== "attendant").map((d) => <option key={d._id} value={d._id}>{d.name}</option>)}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div className="space-y-1">
                  <Label className="text-xs">AM Departure</Label>
                  <Input placeholder="07:30" value={routeForm.morningDeparture} onChange={(e) => setRouteForm({ ...routeForm, morningDeparture: e.target.value })} />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">PM Departure</Label>
                  <Input placeholder="15:30" value={routeForm.afternoonDeparture} onChange={(e) => setRouteForm({ ...routeForm, afternoonDeparture: e.target.value })} />
                </div>
              </div>
            </div>

            <div className="space-y-2 pt-2 border-t">
              <div className="flex items-center justify-between">
                <Label className="text-xs font-semibold">Route Stops, Pickup Timings & Stop Fares</Label>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  className="h-7 text-xs"
                  onClick={() =>
                    setRouteForm({
                      ...routeForm,
                      stops: [...routeForm.stops, { stopName: "", timing: "", fare: routeForm.monthlyFare }],
                    })
                  }
                >
                  + Add Stop
                </Button>
              </div>
              {routeForm.stops.map((st, idx) => (
                <div key={idx} className="grid grid-cols-12 gap-2 items-center">
                  <Input
                    className="col-span-5 h-8 text-xs"
                    placeholder={`Stop ${idx + 1} Name`}
                    value={st.stopName}
                    onChange={(e) => {
                      const next = [...routeForm.stops];
                      next[idx] = { ...next[idx], stopName: e.target.value };
                      setRouteForm({ ...routeForm, stops: next });
                    }}
                  />
                  <Input
                    className="col-span-3 h-8 text-xs"
                    placeholder="07:45 AM"
                    value={st.timing}
                    onChange={(e) => {
                      const next = [...routeForm.stops];
                      next[idx] = { ...next[idx], timing: e.target.value };
                      setRouteForm({ ...routeForm, stops: next });
                    }}
                  />
                  <Input
                    type="number"
                    className="col-span-3 h-8 text-xs"
                    placeholder="Fare"
                    value={st.fare}
                    onChange={(e) => {
                      const next = [...routeForm.stops];
                      next[idx] = { ...next[idx], fare: e.target.value };
                      setRouteForm({ ...routeForm, stops: next });
                    }}
                  />
                  <Button
                    type="button"
                    size="icon"
                    variant="ghost"
                    className="col-span-1 h-8 w-8 text-destructive"
                    onClick={() =>
                      setRouteForm({
                        ...routeForm,
                        stops: routeForm.stops.filter((_, i) => i !== idx),
                      })
                    }
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              ))}
            </div>

            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setRouteModalOpen(false)}>Cancel</Button>
              <Button type="submit">{routeForm.id ? "Update Route" : "Create Route"}</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Driver & Attendant Modal */}
      <Dialog open={drvModalOpen} onOpenChange={setDrvModalOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader><DialogTitle>{drvForm.id ? "Edit Transport Staff" : "Add Driver / Attendant"}</DialogTitle></DialogHeader>
          <form onSubmit={saveDriver} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label className="text-xs">Staff Role</Label>
                <select className="w-full border rounded-md px-3 py-2 text-sm bg-background" value={drvForm.roleType} onChange={(e) => setDrvForm({ ...drvForm, roleType: e.target.value })}>
                  <option value="driver">Driver</option>
                  <option value="attendant">Bus Attendant / Helper</option>
                </select>
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Full Name *</Label>
                <Input value={drvForm.name} onChange={(e) => setDrvForm({ ...drvForm, name: e.target.value })} required />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Phone</Label>
                <Input value={drvForm.phone} onChange={(e) => setDrvForm({ ...drvForm, phone: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Emergency Contact</Label>
                <Input value={drvForm.emergencyContact} onChange={(e) => setDrvForm({ ...drvForm, emergencyContact: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">License Number {drvForm.roleType === "driver" ? "*" : ""}</Label>
                <Input value={drvForm.licenseNumber} onChange={(e) => setDrvForm({ ...drvForm, licenseNumber: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">License Expiry</Label>
                <Input type="date" value={drvForm.licenseExpiry} onChange={(e) => setDrvForm({ ...drvForm, licenseExpiry: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Companion Attendant Name</Label>
                <Input placeholder="Optional helper on bus" value={drvForm.attendantName} onChange={(e) => setDrvForm({ ...drvForm, attendantName: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Attendant Phone</Label>
                <Input value={drvForm.attendantPhone} onChange={(e) => setDrvForm({ ...drvForm, attendantPhone: e.target.value })} />
              </div>
              <div className="col-span-2 space-y-1">
                <Label className="text-xs">Assigned Vehicle</Label>
                <select className="w-full border rounded-md px-3 py-2 text-sm bg-background" value={drvForm.vehicleId} onChange={(e) => setDrvForm({ ...drvForm, vehicleId: e.target.value })}>
                  <option value="">Unassigned</option>
                  {vehicles.map((v) => <option key={v._id} value={v._id}>{v.plateNumber} ({v.model || "Bus"})</option>)}
                </select>
              </div>
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setDrvModalOpen(false)}>Cancel</Button>
              <Button type="submit">Save</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Live Tracking Update Modal */}
      <Dialog open={!!trackTarget} onOpenChange={(o) => !o && setTrackTarget(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader><DialogTitle>Update Live Bus Details</DialogTitle></DialogHeader>
          <form onSubmit={saveTrackUpdate} className="space-y-3">
            <div className="space-y-1">
              <Label className="text-xs">Current Stop</Label>
              {trackTarget?.routeStops?.length > 0 ? (
                <select
                  className="w-full border rounded-md px-3 py-2 text-sm bg-background"
                  value={trackForm.currentStop}
                  onChange={(e) => setTrackForm({ ...trackForm, currentStop: e.target.value })}
                >
                  {trackTarget.routeStops.map((st: any, idx: number) => (
                    <option key={idx} value={st.stopName}>{st.stopName}</option>
                  ))}
                </select>
              ) : (
                <Input value={trackForm.currentStop} onChange={(e) => setTrackForm({ ...trackForm, currentStop: e.target.value })} />
              )}
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label className="text-xs">ETA (Minutes)</Label>
                <Input type="number" value={trackForm.etaMinutes} onChange={(e) => setTrackForm({ ...trackForm, etaMinutes: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Speed (km/h)</Label>
                <Input type="number" step="0.1" value={trackForm.speedKmh} onChange={(e) => setTrackForm({ ...trackForm, speedKmh: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Latitude</Label>
                <Input placeholder="27.7172" value={trackForm.latitude} onChange={(e) => setTrackForm({ ...trackForm, latitude: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Longitude</Label>
                <Input placeholder="85.3240" value={trackForm.longitude} onChange={(e) => setTrackForm({ ...trackForm, longitude: e.target.value })} />
              </div>
            </div>
            <div className="space-y-1">
              <Label className="text-xs">Traffic / Delay Note</Label>
              <Input placeholder="e.g. 5 min delay due to traffic at Chowk" value={trackForm.delayNote} onChange={(e) => setTrackForm({ ...trackForm, delayNote: e.target.value })} />
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setTrackTarget(null)}>Cancel</Button>
              <Button type="submit">Update Tracking</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </DashboardLayout>
  );
}
