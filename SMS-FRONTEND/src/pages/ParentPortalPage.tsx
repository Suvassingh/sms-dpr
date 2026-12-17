import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { DashboardLayout } from "@/components/DashboardLayout";
import api from "@/lib/api";
import { toast } from "sonner";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { BookOpen, CalendarClock, Bus, CalendarX2 } from "lucide-react";

export default function ParentPortalPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab = searchParams.get("tab") || "homework";

  const [children, setChildren] = useState<any[]>([]);
  const [childId, setChildId] = useState<string>("");
  const [homework, setHomework] = useState<any[]>([]);
  const [timetable, setTimetable] = useState<any[]>([]);
  const [busData, setBusData] = useState<{ routes: any[]; trips: any[] }>({ routes: [], trips: [] });
  const [leaves, setLeaves] = useState<any[]>([]);
  const [leaveForm, setLeaveForm] = useState({ startDate: "", endDate: "", reason: "" });

  const loadChildren = async () => {
    try {
      const res = await api.get("/parent/children");
      const list = res.data.data || [];
      setChildren(list);
      if (list.length > 0 && !childId) setChildId(list[0]._id);
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to load children");
    }
  };

  const loadChildData = async (cid: string) => {
    if (!cid) return;
    try {
      const [hw, tt, bus, lv] = await Promise.all([
        api.get(`/parent/homework?childId=${cid}`),
        api.get(`/parent/timetable?childId=${cid}`),
        api.get(`/parent/bus-tracking?childId=${cid}`),
        api.get(`/parent/leave-requests?childId=${cid}`),
      ]);
      setHomework(hw.data.data || []);
      setTimetable(tt.data.data || []);
      setBusData(bus.data.data || { routes: [], trips: [] });
      setLeaves(lv.data.data || []);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadChildren();
  }, []);

  useEffect(() => {
    if (childId) loadChildData(childId);
  }, [childId]);

  const submitLeave = async () => {
    if (!childId || !leaveForm.startDate || !leaveForm.endDate || !leaveForm.reason) {
      return toast.error("Fill start date, end date, and reason");
    }
    await api.post("/parent/leave-requests", { ...leaveForm, childId });
    setLeaveForm({ startDate: "", endDate: "", reason: "" });
    toast.success("Leave request submitted");
    loadChildData(childId);
  };

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Parent Portal</h1>
            <p className="text-sm text-muted-foreground">View your child&apos;s homework, timetable, live bus tracking, and leave requests.</p>
          </div>
          {children.length > 0 && (
            <select
              className="border rounded-md px-3 py-2 text-sm bg-background"
              value={childId}
              onChange={(e) => setChildId(e.target.value)}
            >
              {children.map((c) => (
                <option key={c._id} value={c._id}>{c.name} ({c.className})</option>
              ))}
            </select>
          )}
        </div>

        <Tabs value={activeTab} onValueChange={(v) => setSearchParams({ tab: v })} className="space-y-4">
          <TabsList>
            <TabsTrigger value="homework" className="gap-2"><BookOpen className="h-4 w-4" /> Homework</TabsTrigger>
            <TabsTrigger value="timetable" className="gap-2"><CalendarClock className="h-4 w-4" /> Timetable</TabsTrigger>
            <TabsTrigger value="bus" className="gap-2"><Bus className="h-4 w-4" /> Live Bus</TabsTrigger>
            <TabsTrigger value="leave" className="gap-2"><CalendarX2 className="h-4 w-4" /> Leave Request</TabsTrigger>
          </TabsList>

          <TabsContent value="homework">
            <Card>
              <CardHeader><CardTitle className="text-base">Child&apos;s Homework ({homework.length})</CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {homework.map((h) => (
                  <div key={h._id} className="border rounded-lg p-3 text-sm">
                    <div className="font-medium">{h.title} · <span className="text-muted-foreground">{h.subject}</span></div>
                    <div className="text-xs text-muted-foreground">Due: {h.dueDate || "N/A"} · {h.description}</div>
                  </div>
                ))}
                {homework.length === 0 && <p className="text-sm text-muted-foreground">No homework assigned.</p>}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="timetable">
            <Card>
              <CardHeader><CardTitle className="text-base">Weekly Class Timetable</CardTitle></CardHeader>
              <CardContent>
                {timetable.length === 0 ? (
                  <p className="text-sm text-muted-foreground">No timetable entries found.</p>
                ) : (
                  <div className="overflow-x-auto">
                    {(() => {
                      const days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"].filter((d) =>
                        timetable.some((t) => t.day === d)
                      );
                      const slots = Array.from(new Set(timetable.map((t) => `${t.startTime} - ${t.endTime}`)));
                      return (
                        <table className="w-full border-collapse text-sm">
                          <thead>
                            <tr className="bg-muted/50">
                              <th className="border p-2 text-left font-medium">Time</th>
                              {days.map((d) => (
                                <th key={d} className="border p-2 text-left font-medium">{d}</th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {slots.map((slot) => (
                              <tr key={slot}>
                                <td className="border p-2 font-mono text-xs text-muted-foreground whitespace-nowrap">{slot}</td>
                                {days.map((d) => {
                                  const entry = timetable.find((t) => t.day === d && `${t.startTime} - ${t.endTime}` === slot);
                                  return (
                                    <td key={d} className="border p-2">
                                      {entry ? <span className="font-medium">{entry.subject}</span> : <span className="text-muted-foreground">—</span>}
                                    </td>
                                  );
                                })}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      );
                    })()}
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="bus">
            <Card>
              <CardHeader><CardTitle className="text-base">Live Bus Tracking</CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {busData.trips.map((t) => (
                  <div key={t._id} className="flex items-center justify-between border rounded-lg p-3 text-sm">
                    <div>
                      <div className="font-medium">{t.routeName} · {t.vehiclePlate || "Bus"}</div>
                      <div className="text-xs text-muted-foreground">Driver: {t.driverName || "N/A"} · Current Stop: {t.currentStop || "Departed"}</div>
                    </div>
                    <Badge variant={t.status === "in_progress" ? "default" : "secondary"}>{t.status}</Badge>
                  </div>
                ))}
                {busData.trips.length === 0 && <p className="text-sm text-muted-foreground">No active bus trips for your child&apos;s route.</p>}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="leave" className="space-y-4">
            <Card>
              <CardHeader><CardTitle className="text-base">Request Child Absence / Leave</CardTitle></CardHeader>
              <CardContent className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <Input type="date" value={leaveForm.startDate} onChange={(e) => setLeaveForm({ ...leaveForm, startDate: e.target.value })} />
                <Input type="date" value={leaveForm.endDate} onChange={(e) => setLeaveForm({ ...leaveForm, endDate: e.target.value })} />
                <Input placeholder="Reason" value={leaveForm.reason} onChange={(e) => setLeaveForm({ ...leaveForm, reason: e.target.value })} />
                <Button onClick={submitLeave} className="w-fit">Submit Request</Button>
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-base">Submitted Requests ({leaves.length})</CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {leaves.map((l) => (
                  <div key={l._id} className="flex justify-between border rounded p-3 text-sm">
                    <span>{l.startDate} to {l.endDate} — {l.reason}</span>
                    <Badge variant="secondary">{l.status}</Badge>
                  </div>
                ))}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </DashboardLayout>
  );
}
