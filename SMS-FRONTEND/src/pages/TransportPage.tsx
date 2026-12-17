import React, { useEffect, useState } from "react";
import { DashboardLayout } from "@/components/DashboardLayout";
import api from "@/lib/api";
import { toast } from "sonner";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Bus, MapPin, UserCheck, Navigation, Trash2 } from "lucide-react";

export default function TransportPage() {
  const [routes, setRoutes] = useState<any[]>([]);
  const [vehicles, setVehicles] = useState<any[]>([]);
  const [drivers, setDrivers] = useState<any[]>([]);
  const [trips, setTrips] = useState<any[]>([]);

  const [vehForm, setVehForm] = useState({ plateNumber: "", model: "", capacity: "40" });
  const [drvForm, setDrvForm] = useState({ name: "", phone: "", licenseNumber: "", vehicleId: "" });
  const [tripForm, setTripForm] = useState({ routeId: "", vehicleId: "", driverId: "", currentStop: "" });
  const [routeForm, setRouteForm] = useState({ routeName: "", routeNumber: "", vehicleNo: "", driverName: "" });

  const loadAll = async () => {
    try {
      const [r, v, d, t] = await Promise.all([
        api.get("/transport"),
        api.get("/transport/vehicles"),
        api.get("/transport/drivers"),
        api.get("/transport/trips"),
      ]);
      setRoutes(r.data.data || []);
      setVehicles(v.data.data || []);
      setDrivers(d.data.data || []);
      setTrips(t.data.data || []);
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to load transport data");
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const addVehicle = async () => {
    if (!vehForm.plateNumber) return toast.error("Plate number required");
    await api.post("/transport/vehicles", vehForm);
    setVehForm({ plateNumber: "", model: "", capacity: "40" });
    toast.success("Vehicle added");
    loadAll();
  };

  const addDriver = async () => {
    if (!drvForm.name || !drvForm.licenseNumber) return toast.error("Name & license required");
    await api.post("/transport/drivers", drvForm);
    setDrvForm({ name: "", phone: "", licenseNumber: "", vehicleId: "" });
    toast.success("Driver added");
    loadAll();
  };

  const startTrip = async () => {
    if (!tripForm.routeId) return toast.error("Select a route");
    await api.post("/transport/trips", { ...tripForm, status: "in_progress" });
    setTripForm({ routeId: "", vehicleId: "", driverId: "", currentStop: "" });
    toast.success("Trip started");
    loadAll();
  };

  const completeTrip = async (id: string) => {
    await api.patch(`/transport/trips/${id}/location`, { status: "completed" });
    toast.success("Trip marked completed");
    loadAll();
  };

  const addRoute = async () => {
    if (!routeForm.routeName || !routeForm.routeNumber) return toast.error("Route name & number required");
    await api.post("/transport", routeForm);
    setRouteForm({ routeName: "", routeNumber: "", vehicleNo: "", driverName: "" });
    toast.success("Route created");
    loadAll();
  };

  const deleteVehicle = async (id: string) => {
    await api.delete(`/transport/vehicles/${id}`);
    toast.success("Vehicle deleted");
    loadAll();
  };

  const deleteDriver = async (id: string) => {
    await api.delete(`/transport/drivers/${id}`);
    toast.success("Driver deleted");
    loadAll();
  };

  const deleteTrip = async (id: string) => {
    await api.delete(`/transport/trips/${id}`);
    toast.success("Trip deleted");
    loadAll();
  };

  const deleteRoute = async (id: string) => {
    await api.delete(`/transport/routes/${id}`);
    toast.success("Route deleted");
    loadAll();
  };

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Transport & Live Tracking</h1>
            <p className="text-sm text-muted-foreground">Manage school vehicles, drivers, routes, and live bus trips.</p>
          </div>
          <Button
            variant="outline"
            onClick={async () => {
              const res = await api.post("/transport/sync-fees", {});
              toast.success(res.data?.message || "Transport fees synced.");
            }}
          >
            Sync Transport Fees
          </Button>
        </div>

        <Tabs defaultValue="trips" className="space-y-4">
          <TabsList>
            <TabsTrigger value="trips" className="gap-2"><Navigation className="h-4 w-4" /> Live Trips ({trips.length})</TabsTrigger>
            <TabsTrigger value="vehicles" className="gap-2"><Bus className="h-4 w-4" /> Vehicles ({vehicles.length})</TabsTrigger>
            <TabsTrigger value="drivers" className="gap-2"><UserCheck className="h-4 w-4" /> Drivers ({drivers.length})</TabsTrigger>
            <TabsTrigger value="routes" className="gap-2"><MapPin className="h-4 w-4" /> Routes ({routes.length})</TabsTrigger>
          </TabsList>

          <TabsContent value="trips" className="space-y-4">
            <Card>
              <CardHeader><CardTitle className="text-base">Start Bus Trip</CardTitle></CardHeader>
              <CardContent className="grid grid-cols-1 md:grid-cols-4 gap-3">
                <select className="border rounded-md px-3 py-2 text-sm bg-background" value={tripForm.routeId} onChange={(e) => setTripForm({ ...tripForm, routeId: e.target.value })}>
                  <option value="">Select Route</option>
                  {routes.map((r) => <option key={r._id} value={r._id}>{r.routeName}</option>)}
                </select>
                <select className="border rounded-md px-3 py-2 text-sm bg-background" value={tripForm.vehicleId} onChange={(e) => setTripForm({ ...tripForm, vehicleId: e.target.value })}>
                  <option value="">Select Vehicle</option>
                  {vehicles.map((v) => <option key={v._id} value={v._id}>{v.plateNumber}</option>)}
                </select>
                <select
                  className="border rounded-md px-3 py-2 text-sm bg-background"
                  value={tripForm.driverId}
                  onChange={(e) => {
                    const d = drivers.find((x) => x._id === e.target.value);
                    const v = d?.vehiclePlate ? vehicles.find((x) => x.plateNumber === d.vehiclePlate) : null;
                    setTripForm({ ...tripForm, driverId: e.target.value, vehicleId: v ? v._id : tripForm.vehicleId });
                  }}
                >
                  <option value="">Select Driver</option>
                  {drivers.map((d) => <option key={d._id} value={d._id}>{d.name}{d.vehiclePlate ? ` (${d.vehiclePlate})` : ""}</option>)}
                </select>
                <Input placeholder="Current Stop" value={tripForm.currentStop} onChange={(e) => setTripForm({ ...tripForm, currentStop: e.target.value })} />
                <Button onClick={startTrip} className="w-fit">Start Trip</Button>
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle className="text-base">Active & Recent Trips</CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {trips.map((t) => (
                  <div key={t._id} className="flex items-center justify-between border rounded-lg p-3 text-sm">
                    <div>
                      <div className="font-medium">{t.routeName} · {t.vehiclePlate || "No Vehicle"}</div>
                      <div className="text-xs text-muted-foreground">Driver: {t.driverName || "N/A"} · Stop: {t.currentStop || "Departed"}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant={t.status === "in_progress" ? "default" : "secondary"}>{t.status}</Badge>
                      {t.status === "in_progress" && <Button size="sm" variant="outline" onClick={() => completeTrip(t._id)}>Complete</Button>}
                      <Button size="sm" variant="ghost" onClick={() => deleteTrip(t._id)}><Trash2 className="h-4 w-4 text-destructive" /></Button>
                    </div>
                  </div>
                ))}
                {trips.length === 0 && <p className="text-sm text-muted-foreground">No trips recorded yet.</p>}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="vehicles" className="space-y-4">
            <Card>
              <CardHeader><CardTitle className="text-base">Add Vehicle</CardTitle></CardHeader>
              <CardContent className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <Input placeholder="Plate Number" value={vehForm.plateNumber} onChange={(e) => setVehForm({ ...vehForm, plateNumber: e.target.value })} />
                <Input placeholder="Model" value={vehForm.model} onChange={(e) => setVehForm({ ...vehForm, model: e.target.value })} />
                <Input type="number" placeholder="Capacity" value={vehForm.capacity} onChange={(e) => setVehForm({ ...vehForm, capacity: e.target.value })} />
                <Button onClick={addVehicle} className="w-fit">Add Vehicle</Button>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="pt-6 space-y-2">
                {vehicles.map((v) => (
                  <div key={v._id} className="flex justify-between items-center border rounded p-3 text-sm">
                    <span>{v.plateNumber} ({v.model || "Bus"})</span>
                    <div className="flex items-center gap-2">
                      <Badge variant="secondary">Cap: {v.capacity}</Badge>
                      <Button size="sm" variant="ghost" onClick={() => deleteVehicle(v._id)}><Trash2 className="h-4 w-4 text-destructive" /></Button>
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="drivers" className="space-y-4">
            <Card>
              <CardHeader><CardTitle className="text-base">Add Driver</CardTitle></CardHeader>
              <CardContent className="grid grid-cols-1 md:grid-cols-4 gap-3">
                <Input placeholder="Driver Name" value={drvForm.name} onChange={(e) => setDrvForm({ ...drvForm, name: e.target.value })} />
                <Input placeholder="Phone" value={drvForm.phone} onChange={(e) => setDrvForm({ ...drvForm, phone: e.target.value })} />
                <Input placeholder="License Number" value={drvForm.licenseNumber} onChange={(e) => setDrvForm({ ...drvForm, licenseNumber: e.target.value })} />
                <select className="border rounded-md px-3 py-2 text-sm bg-background" value={drvForm.vehicleId} onChange={(e) => setDrvForm({ ...drvForm, vehicleId: e.target.value })}>
                  <option value="">Assign Vehicle</option>
                  {vehicles.map((v) => <option key={v._id} value={v._id}>{v.plateNumber}</option>)}
                </select>
                <Button onClick={addDriver} className="w-fit">Add Driver</Button>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="pt-6 space-y-2">
                {drivers.map((d) => (
                  <div key={d._id} className="flex justify-between items-center border rounded p-3 text-sm">
                    <span>{d.name} ({d.phone || "No phone"})</span>
                    <div className="flex items-center gap-2">
                      <span className="text-xs text-muted-foreground">Lic: {d.licenseNumber} · {d.vehiclePlate || "Unassigned"}</span>
                      <Button size="sm" variant="ghost" onClick={() => deleteDriver(d._id)}><Trash2 className="h-4 w-4 text-destructive" /></Button>
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="routes" className="space-y-4">
            <Card>
              <CardHeader><CardTitle className="text-base">Add Bus Route</CardTitle></CardHeader>
              <CardContent className="grid grid-cols-1 md:grid-cols-4 gap-3">
                <Input placeholder="Route Name (e.g. Ring Road)" value={routeForm.routeName} onChange={(e) => setRouteForm({ ...routeForm, routeName: e.target.value })} />
                <Input placeholder="Route # (e.g. R-01)" value={routeForm.routeNumber} onChange={(e) => setRouteForm({ ...routeForm, routeNumber: e.target.value })} />
                <select
                  className="border rounded-md px-3 py-2 text-sm bg-background"
                  value={routeForm.driverName}
                  onChange={(e) => {
                    const d = drivers.find((x) => x.name === e.target.value);
                    setRouteForm({
                      ...routeForm,
                      driverName: e.target.value,
                      vehicleNo: d?.vehiclePlate ? d.vehiclePlate : routeForm.vehicleNo,
                    });
                  }}
                >
                  <option value="">Select Driver</option>
                  {drivers.map((d) => <option key={d._id} value={d.name}>{d.name}{d.vehiclePlate ? ` (${d.vehiclePlate})` : ""}</option>)}
                </select>
                <select
                  className="border rounded-md px-3 py-2 text-sm bg-background"
                  value={routeForm.vehicleNo}
                  onChange={(e) => setRouteForm({ ...routeForm, vehicleNo: e.target.value })}
                >
                  <option value="">Select Vehicle</option>
                  {vehicles.map((v) => <option key={v._id} value={v.plateNumber}>{v.plateNumber}{v.model ? ` (${v.model})` : ""}</option>)}
                </select>
                <Button onClick={addRoute} className="w-fit">Add Route</Button>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="pt-6 space-y-2">
                {routes.map((r) => (
                  <div key={r._id} className="flex justify-between items-center border rounded p-3 text-sm">
                    <span>{r.routeName} (#{r.routeNumber})</span>
                    <div className="flex items-center gap-2">
                      <span className="text-xs text-muted-foreground">{(r.stops || []).length} stops</span>
                      <Button size="sm" variant="ghost" onClick={() => deleteRoute(r._id)}><Trash2 className="h-4 w-4 text-destructive" /></Button>
                    </div>
                  </div>
                ))}
                {routes.length === 0 && <p className="text-sm text-muted-foreground">No routes yet.</p>}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </DashboardLayout>
  );
}
