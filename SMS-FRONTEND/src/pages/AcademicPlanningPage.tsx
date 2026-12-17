import { useEffect, useState } from "react";
import { DashboardLayout } from "@/components/DashboardLayout";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  BookOpen,
  Calendar,
  CheckCircle2,
  DoorOpen,
  FileText,
  Loader2,
  Plus,
  Trash2,
} from "lucide-react";
import { toast } from "sonner";
import api from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";

export default function AcademicPlanningPage() {
  const { user } = useAuth();
  const canEdit = user?.role === "school_admin" || user?.role === "teacher";
  const isAdmin = user?.role === "school_admin";

  const [loading, setLoading] = useState(true);
  const [classrooms, setClassrooms] = useState<any[]>([]);
  const [events, setEvents] = useState<any[]>([]);
  const [lessonPlans, setLessonPlans] = useState<any[]>([]);
  const [syllabi, setSyllabi] = useState<any[]>([]);

  // Classroom form
  const [roomForm, setRoomForm] = useState({
    roomNumber: "",
    building: "",
    capacity: "40",
    roomType: "classroom",
  });

  // Event form
  const [eventForm, setEventForm] = useState({
    title: "",
    eventType: "other",
    startDate: "",
    endDate: "",
    venue: "",
  });

  // Lesson Plan form
  const [lpForm, setLpForm] = useState({
    subject: "",
    className: "",
    title: "",
    content: "",
    status: "draft",
  });

  // Syllabus form
  const [sylForm, setSylForm] = useState({
    subject: "",
    className: "",
    title: "",
    topicsText: "",
  });

  const loadAll = async () => {
    setLoading(true);
    try {
      const [cr, ev, lp, sy] = await Promise.all([
        api.get("/classrooms").catch(() => ({ data: { data: [] } })),
        api.get("/events").catch(() => ({ data: { data: [] } })),
        api.get("/lesson-plans").catch(() => ({ data: { data: [] } })),
        api.get("/syllabus").catch(() => ({ data: { data: [] } })),
      ]);
      setClassrooms(cr.data?.data || []);
      setEvents(ev.data?.data || []);
      setLessonPlans(lp.data?.data || []);
      setSyllabi(sy.data?.data || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const addClassroom = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!roomForm.roomNumber.trim()) return;
    try {
      await api.post("/classrooms", {
        roomNumber: roomForm.roomNumber.trim(),
        building: roomForm.building.trim(),
        capacity: Number(roomForm.capacity) || 40,
        roomType: roomForm.roomType,
      });
      toast.success("Classroom added.");
      setRoomForm({ roomNumber: "", building: "", capacity: "40", roomType: "classroom" });
      loadAll();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to add classroom.");
    }
  };

  const addEvent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!eventForm.title.trim() || !eventForm.startDate) return;
    try {
      await api.post("/events", {
        title: eventForm.title.trim(),
        eventType: eventForm.eventType,
        startDate: eventForm.startDate,
        endDate: eventForm.endDate || eventForm.startDate,
        venue: eventForm.venue.trim(),
      });
      toast.success("Event added to Academic Calendar.");
      setEventForm({ title: "", eventType: "other", startDate: "", endDate: "", venue: "" });
      loadAll();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to add event.");
    }
  };

  const deleteEvent = async (id: string) => {
    try {
      await api.delete(`/events/${id}`);
      toast.success("Event deleted.");
      loadAll();
    } catch {
      toast.error("Failed to delete event.");
    }
  };

  const addLessonPlan = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!lpForm.subject.trim() || !lpForm.title.trim()) return;
    try {
      await api.post("/lesson-plans", lpForm);
      toast.success("Lesson plan saved.");
      setLpForm({ subject: "", className: "", title: "", content: "", status: "draft" });
      loadAll();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to save lesson plan.");
    }
  };

  const addSyllabus = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!sylForm.subject.trim() || !sylForm.title.trim()) return;
    const topics = sylForm.topicsText
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean)
      .map((title) => ({ title, completed: false }));
    try {
      await api.post("/syllabus", {
        subject: sylForm.subject.trim(),
        className: sylForm.className.trim(),
        title: sylForm.title.trim(),
        topics,
      });
      toast.success("Syllabus created.");
      setSylForm({ subject: "", className: "", title: "", topicsText: "" });
      loadAll();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to create syllabus.");
    }
  };

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold font-heading">Academic Planning</h1>
          <p className="text-sm text-muted-foreground">
            Manage classrooms, academic calendar, lesson plans, and syllabus progress.
          </p>
        </div>

        <Tabs defaultValue="classrooms" className="space-y-4">
          <TabsList className="flex-wrap h-auto">
            <TabsTrigger value="classrooms" className="gap-1.5">
              <DoorOpen className="h-4 w-4" /> Classrooms ({classrooms.length})
            </TabsTrigger>
            <TabsTrigger value="calendar" className="gap-1.5">
              <Calendar className="h-4 w-4" /> Academic Calendar ({events.length})
            </TabsTrigger>
            <TabsTrigger value="lessons" className="gap-1.5">
              <FileText className="h-4 w-4" /> Lesson Plans ({lessonPlans.length})
            </TabsTrigger>
            <TabsTrigger value="syllabus" className="gap-1.5">
              <BookOpen className="h-4 w-4" /> Syllabus ({syllabi.length})
            </TabsTrigger>
          </TabsList>

          {/* Classrooms */}
          <TabsContent value="classrooms" className="space-y-4">
            {isAdmin && (
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Add Classroom / Lab</CardTitle>
                </CardHeader>
                <CardContent>
                  <form onSubmit={addClassroom} className="grid grid-cols-1 sm:grid-cols-5 gap-3 items-end">
                    <div className="space-y-1">
                      <Label className="text-xs">Room Number *</Label>
                      <Input
                        placeholder="e.g. 101"
                        value={roomForm.roomNumber}
                        onChange={(e) => setRoomForm({ ...roomForm, roomNumber: e.target.value })}
                        required
                      />
                    </div>
                    <div className="space-y-1">
                      <Label className="text-xs">Building</Label>
                      <Input
                        placeholder="e.g. Main Block"
                        value={roomForm.building}
                        onChange={(e) => setRoomForm({ ...roomForm, building: e.target.value })}
                      />
                    </div>
                    <div className="space-y-1">
                      <Label className="text-xs">Capacity</Label>
                      <Input
                        type="number"
                        value={roomForm.capacity}
                        onChange={(e) => setRoomForm({ ...roomForm, capacity: e.target.value })}
                      />
                    </div>
                    <div className="space-y-1">
                      <Label className="text-xs">Type</Label>
                      <Select
                        value={roomForm.roomType}
                        onValueChange={(v) => setRoomForm({ ...roomForm, roomType: v })}
                      >
                        <SelectTrigger><SelectValue /></SelectTrigger>
                        <SelectContent>
                          <SelectItem value="classroom">Classroom</SelectItem>
                          <SelectItem value="lab">Lab</SelectItem>
                          <SelectItem value="hall">Hall</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    <Button type="submit" className="gap-1.5">
                      <Plus className="h-4 w-4" /> Add Room
                    </Button>
                  </form>
                </CardContent>
              </Card>
            )}

            <Card>
              <CardContent className="pt-6">
                {loading ? (
                  <div className="flex justify-center py-8"><Loader2 className="h-5 w-5 animate-spin" /></div>
                ) : classrooms.length === 0 ? (
                  <p className="text-sm text-muted-foreground text-center py-8">No classrooms configured.</p>
                ) : (
                  <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
                    {classrooms.map((c) => (
                      <div key={c._id} className="p-3.5 rounded-lg border space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-sm">Room {c.roomNumber}</span>
                          <Badge variant="secondary" className="text-xs capitalize">{c.roomType || "classroom"}</Badge>
                        </div>
                        <p className="text-xs text-muted-foreground">
                          {c.building || "Main"} · Capacity: {c.capacity ?? 40}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* Academic Calendar */}
          <TabsContent value="calendar" className="space-y-4">
            {isAdmin && (
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Add Academic Event / Holiday</CardTitle>
                </CardHeader>
                <CardContent>
                  <form onSubmit={addEvent} className="grid grid-cols-1 sm:grid-cols-5 gap-3 items-end">
                    <div className="space-y-1">
                      <Label className="text-xs">Event Title *</Label>
                      <Input
                        placeholder="e.g. Annual Sports Day"
                        value={eventForm.title}
                        onChange={(e) => setEventForm({ ...eventForm, title: e.target.value })}
                        required
                      />
                    </div>
                    <div className="space-y-1">
                      <Label className="text-xs">Type</Label>
                      <Select
                        value={eventForm.eventType}
                        onValueChange={(v) => setEventForm({ ...eventForm, eventType: v })}
                      >
                        <SelectTrigger><SelectValue /></SelectTrigger>
                        <SelectContent>
                          <SelectItem value="holiday">Holiday</SelectItem>
                          <SelectItem value="exam">Exam</SelectItem>
                          <SelectItem value="sports">Sports</SelectItem>
                          <SelectItem value="cultural">Cultural</SelectItem>
                          <SelectItem value="meeting">Meeting</SelectItem>
                          <SelectItem value="other">Other</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="space-y-1">
                      <Label className="text-xs">Start Date *</Label>
                      <Input
                        type="date"
                        value={eventForm.startDate}
                        onChange={(e) => setEventForm({ ...eventForm, startDate: e.target.value })}
                        required
                      />
                    </div>
                    <div className="space-y-1">
                      <Label className="text-xs">End Date</Label>
                      <Input
                        type="date"
                        value={eventForm.endDate}
                        onChange={(e) => setEventForm({ ...eventForm, endDate: e.target.value })}
                      />
                    </div>
                    <Button type="submit" className="gap-1.5">
                      <Plus className="h-4 w-4" /> Add Event
                    </Button>
                  </form>
                </CardContent>
              </Card>
            )}

            <Card>
              <CardContent className="pt-6 space-y-2">
                {events.length === 0 ? (
                  <p className="text-sm text-muted-foreground text-center py-8">No academic events scheduled.</p>
                ) : (
                  events.map((ev) => (
                    <div key={ev._id} className="flex items-center justify-between p-3 rounded-lg border text-sm">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-medium">{ev.title}</span>
                          <Badge variant="outline" className="text-xs capitalize">{ev.eventType}</Badge>
                        </div>
                        <p className="text-xs text-muted-foreground">
                          {ev.startDate ? new Date(ev.startDate).toLocaleDateString() : ""}
                          {ev.endDate ? ` → ${new Date(ev.endDate).toLocaleDateString()}` : ""}
                          {ev.venue ? ` · ${ev.venue}` : ""}
                        </p>
                      </div>
                      {isAdmin && (
                        <Button size="icon" variant="ghost" onClick={() => deleteEvent(ev._id)}>
                          <Trash2 className="h-4 w-4 text-destructive" />
                        </Button>
                      )}
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* Lesson Plans */}
          <TabsContent value="lessons" className="space-y-4">
            {canEdit && (
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Create Lesson Plan</CardTitle>
                </CardHeader>
                <CardContent>
                  <form onSubmit={addLessonPlan} className="space-y-3">
                    <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
                      <Input
                        placeholder="Subject (e.g. Mathematics) *"
                        value={lpForm.subject}
                        onChange={(e) => setLpForm({ ...lpForm, subject: e.target.value })}
                        required
                      />
                      <Input
                        placeholder="Class (e.g. 10)"
                        value={lpForm.className}
                        onChange={(e) => setLpForm({ ...lpForm, className: e.target.value })}
                      />
                      <Input
                        placeholder="Lesson Title *"
                        value={lpForm.title}
                        onChange={(e) => setLpForm({ ...lpForm, title: e.target.value })}
                        required
                      />
                      <Select
                        value={lpForm.status}
                        onValueChange={(v) => setLpForm({ ...lpForm, status: v })}
                      >
                        <SelectTrigger><SelectValue /></SelectTrigger>
                        <SelectContent>
                          <SelectItem value="draft">Draft</SelectItem>
                          <SelectItem value="in_progress">In Progress</SelectItem>
                          <SelectItem value="completed">Completed</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    <Textarea
                      rows={2}
                      placeholder="Lesson objectives & plan content..."
                      value={lpForm.content}
                      onChange={(e) => setLpForm({ ...lpForm, content: e.target.value })}
                    />
                    <Button type="submit" size="sm" className="gap-1.5">
                      <Plus className="h-4 w-4" /> Save Lesson Plan
                    </Button>
                  </form>
                </CardContent>
              </Card>
            )}

            <Card>
              <CardContent className="pt-6 space-y-2">
                {lessonPlans.length === 0 ? (
                  <p className="text-sm text-muted-foreground text-center py-8">No lesson plans yet.</p>
                ) : (
                  lessonPlans.map((lp) => (
                    <div key={lp._id} className="p-3 rounded-lg border space-y-1 text-sm">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold">{lp.title}</span>
                        <Badge variant="secondary" className="text-xs capitalize">{lp.status}</Badge>
                      </div>
                      <p className="text-xs text-muted-foreground">
                        {lp.subject}{lp.className ? ` · Class ${lp.className}` : ""}
                      </p>
                      {lp.content && <p className="text-xs text-foreground/80">{lp.content}</p>}
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* Syllabus */}
          <TabsContent value="syllabus" className="space-y-4">
            {canEdit && (
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Add Subject Syllabus</CardTitle>
                </CardHeader>
                <CardContent>
                  <form onSubmit={addSyllabus} className="space-y-3">
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                      <Input
                        placeholder="Subject *"
                        value={sylForm.subject}
                        onChange={(e) => setSylForm({ ...sylForm, subject: e.target.value })}
                        required
                      />
                      <Input
                        placeholder="Class (e.g. 10)"
                        value={sylForm.className}
                        onChange={(e) => setSylForm({ ...sylForm, className: e.target.value })}
                      />
                      <Input
                        placeholder="Syllabus Title *"
                        value={sylForm.title}
                        onChange={(e) => setSylForm({ ...sylForm, title: e.target.value })}
                        required
                      />
                    </div>
                    <Textarea
                      rows={3}
                      placeholder="Enter topics (one per line)..."
                      value={sylForm.topicsText}
                      onChange={(e) => setSylForm({ ...sylForm, topicsText: e.target.value })}
                    />
                    <Button type="submit" size="sm" className="gap-1.5">
                      <Plus className="h-4 w-4" /> Create Syllabus
                    </Button>
                  </form>
                </CardContent>
              </Card>
            )}

            <Card>
              <CardContent className="pt-6 space-y-3">
                {syllabi.length === 0 ? (
                  <p className="text-sm text-muted-foreground text-center py-8">No syllabi created yet.</p>
                ) : (
                  syllabi.map((sy) => {
                    const topics = Array.isArray(sy.topics) ? sy.topics : [];
                    const done = topics.filter((t: any) => t.completed).length;
                    const pct = topics.length > 0 ? Math.round((done / topics.length) * 100) : 0;
                    return (
                      <div key={sy._id} className="p-3.5 rounded-lg border space-y-2 text-sm">
                        <div className="flex items-center justify-between">
                          <div>
                            <span className="font-semibold">{sy.title}</span>
                            <span className="text-xs text-muted-foreground ml-2">
                              {sy.subject}{sy.className ? ` · Class ${sy.className}` : ""}
                            </span>
                          </div>
                          <Badge variant="outline" className="gap-1 text-xs">
                            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" /> {pct}% ({done}/{topics.length})
                          </Badge>
                        </div>
                        {topics.length > 0 && (
                          <div className="flex flex-wrap gap-1.5">
                            {topics.map((t: any, idx: number) => (
                              <Badge key={idx} variant={t.completed ? "default" : "secondary"} className="text-xs">
                                {t.title}
                              </Badge>
                            ))}
                          </div>
                        )}
                      </div>
                    );
                  })
                )}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </DashboardLayout>
  );
}
