import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  AlertTriangle,
  Building2,
  Check,
  CreditCard,
  LayoutTemplate,
  LifeBuoy,
  LogOut,
  Plus,
  X,
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/hooks/use-toast";
import api from "@/lib/api";

const ALL_MODULES = [
  "attendance",
  "fees",
  "exams",
  "homework",
  "materials",
  "library",
  "timetable",
  "notices",
  "chat",
  "hr",
  "frontoffice",
  "transport",
  "hostel",
  "inventory",
  "ai",
  "gamification",
];

export default function PlatformAdminPage() {
  const { user, logout } = useAuth();
  const { toast } = useToast();
  const [stats, setStats] = useState<any>({});
  const [tenants, setTenants] = useState<any[]>([]);
  const [registrations, setRegistrations] = useState<any[]>([]);
  const [plans, setPlans] = useState<any[]>([]);
  const [templates, setTemplates] = useState<any[]>([]);
  const [tickets, setTickets] = useState<any[]>([]);
  const [announcements, setAnnouncements] = useState<any[]>([]);
  const [newTpl, setNewTpl] = useState({ name: "", description: "", defaultGrading: "percentage" });
  const [newAnn, setNewAnn] = useState({ title: "", message: "" });
  const [selectedPlans, setSelectedPlans] = useState<Record<string, string>>({});

  const [newSchool, setNewSchool] = useState({ schoolName: "", adminName: "", adminEmail: "" });
  const [newPlan, setNewPlan] = useState({
    name: "",
    code: "",
    priceMonthly: "0",
    maxStudents: "500",
    maxStaff: "50",
    maxStorageMb: "1024",
    includedModules: [...ALL_MODULES],
  });

  const loadAll = () => {
    Promise.all([
      api.get("/platform/dashboard"),
      api.get("/platform/tenants"),
      api.get("/platform/registration-requests"),
      api.get("/platform/plans"),
      api.get("/platform/templates"),
      api.get("/platform/tickets"),
      api.get("/platform/announcements").catch(() => ({ data: { data: [] } })),
    ])
      .then(([d, t, r, p, tp, tk, an]) => {
        setStats(d.data?.data?.stats || {});
        const tenantList = t.data?.data || [];
        setTenants(tenantList);
        const planMap: Record<string, string> = {};
        tenantList.forEach((tn: any) => {
          if (tn.subscription?.planId) planMap[tn._id] = tn.subscription.planId;
        });
        setSelectedPlans((prev) => ({ ...planMap, ...prev }));
        setRegistrations(r.data?.data || []);
        setPlans(p.data?.data || []);
        setTemplates(tp.data?.data || []);
        setTickets(tk.data?.data || []);
        setAnnouncements(an?.data?.data || []);
      })
      .catch(() => {});
  };

  useEffect(() => {
    loadAll();
  }, []);

  const createTenant = async () => {
    if (!newSchool.schoolName || !newSchool.adminEmail) return;
    try {
      await api.post("/platform/tenants", newSchool);
      setNewSchool({ schoolName: "", adminName: "", adminEmail: "" });
      toast({ title: "School Created" });
      loadAll();
    } catch (err: any) {
      toast({ title: "Error", description: err?.response?.data?.message || "Failed", variant: "destructive" });
    }
  };

  const setTenantStatus = async (id: string, status: string) => {
    await api.patch(`/platform/tenants/${id}/status`, { status });
    toast({ title: `Tenant ${status}` });
    loadAll();
  };

  const assignPlan = async (tenantId: string) => {
    const planId = selectedPlans[tenantId];
    if (!planId) {
      toast({ title: "Select a plan first", variant: "destructive" });
      return;
    }
    try {
      await api.post(`/platform/tenants/${tenantId}/assign-plan`, { planId, status: "active" });
      toast({ title: "Plan Assigned", description: "Tenant subscription and modules updated." });
      loadAll();
    } catch (err: any) {
      toast({ title: "Error", description: err?.response?.data?.message || "Failed to assign plan", variant: "destructive" });
    }
  };

  const handleRegistration = async (id: string, action: "approve" | "reject") => {
    await api.post(`/platform/registration-requests/${id}/${action}`, {});
    toast({ title: `Registration ${action}d` });
    loadAll();
  };

  const createPlan = async () => {
    if (!newPlan.name || !newPlan.code) return;
    try {
      await api.post("/platform/plans", {
        name: newPlan.name,
        code: newPlan.code,
        priceMonthly: Number(newPlan.priceMonthly) || 0,
        maxStudents: Number(newPlan.maxStudents) || 500,
        maxStaff: Number(newPlan.maxStaff) || 50,
        maxStorageMb: Number(newPlan.maxStorageMb) || 1024,
        includedModules: newPlan.includedModules,
      });
      setNewPlan({
        name: "",
        code: "",
        priceMonthly: "0",
        maxStudents: "500",
        maxStaff: "50",
        maxStorageMb: "1024",
        includedModules: [...ALL_MODULES],
      });
      toast({ title: "Plan Created" });
      loadAll();
    } catch (err: any) {
      toast({ title: "Error", description: err?.response?.data?.message || "Could not create plan", variant: "destructive" });
    }
  };

  const resolveTicket = async (id: string) => {
    await api.patch(`/platform/tickets/${id}`, { status: "resolved", adminReply: "Resolved by Platform Admin" });
    toast({ title: "Ticket Resolved" });
    loadAll();
  };

  const createTemplate = async () => {
    if (!newTpl.name.trim()) return;
    await api.post("/platform/templates", newTpl);
    setNewTpl({ name: "", description: "", defaultGrading: "percentage" });
    toast({ title: "Template Created" });
    loadAll();
  };

  const createAnnouncement = async () => {
    if (!newAnn.title.trim() || !newAnn.message.trim()) return;
    await api.post("/platform/announcements", newAnn);
    setNewAnn({ title: "", message: "" });
    toast({ title: "Platform Announcement Broadcast" });
    loadAll();
  };

  const nearLimitTenants = tenants.filter((t) => {
    const u = t.usage;
    if (!u) return false;
    const stuNear = u.maxStudents && u.students >= u.maxStudents * 0.9;
    const stfNear = u.maxStaff && u.staff >= u.maxStaff * 0.9;
    return stuNear || stfNear || t.status !== "active";
  });

  return (
    <div className="min-h-screen bg-background p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold font-heading">Platform Super-Admin Console</h1>
          <p className="text-sm text-muted-foreground">Signed in as {user?.name || user?.email}</p>
        </div>
        <Button variant="outline" onClick={logout} className="gap-2">
          <LogOut className="h-4 w-4" /> Logout
        </Button>
      </div>

      {/* Platform Usage & Quota Alert Banner */}
      {nearLimitTenants.length > 0 && (
        <Card className="border-amber-400 bg-amber-50/40 dark:bg-amber-950/20">
          <CardContent className="p-4 flex items-center gap-3 text-sm">
            <AlertTriangle className="h-5 w-5 text-amber-600 shrink-0" />
            <div>
              <span className="font-semibold">{nearLimitTenants.length} tenant(s)</span>{" "}
              require attention (approaching/exceeding plan quotas or suspended):{" "}
              <span className="text-muted-foreground">
                {nearLimitTenants.map((t) => t.schoolName).join(", ")}
              </span>
            </div>
          </CardContent>
        </Card>
      )}

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <Card><CardContent className="pt-6"><p className="text-xs text-muted-foreground">Total Schools</p><p className="text-2xl font-bold">{stats.totalSchools ?? 0}</p></CardContent></Card>
        <Card><CardContent className="pt-6"><p className="text-xs text-muted-foreground">Active Schools</p><p className="text-2xl font-bold">{stats.activeSchools ?? 0}</p></CardContent></Card>
        <Card><CardContent className="pt-6"><p className="text-xs text-muted-foreground">Total Students</p><p className="text-2xl font-bold">{stats.totalStudents ?? 0}</p></CardContent></Card>
        <Card><CardContent className="pt-6"><p className="text-xs text-muted-foreground">Monthly Revenue (MRR)</p><p className="text-2xl font-bold">₹{stats.mrr ?? 0}</p></CardContent></Card>
      </div>

      <Tabs defaultValue="tenants" className="space-y-4">
        <TabsList className="flex-wrap h-auto">
          <TabsTrigger value="tenants" className="gap-1.5"><Building2 className="h-3.5 w-3.5" /> Tenants</TabsTrigger>
          <TabsTrigger value="registrations" className="gap-1.5"><Check className="h-3.5 w-3.5" /> Requests ({registrations.length})</TabsTrigger>
          <TabsTrigger value="plans" className="gap-1.5"><CreditCard className="h-3.5 w-3.5" /> Plans</TabsTrigger>
          <TabsTrigger value="templates" className="gap-1.5"><LayoutTemplate className="h-3.5 w-3.5" /> Templates</TabsTrigger>
          <TabsTrigger value="announcements" className="gap-1.5">Announcements ({announcements.length})</TabsTrigger>
          <TabsTrigger value="tickets" className="gap-1.5"><LifeBuoy className="h-3.5 w-3.5" /> Support ({tickets.length})</TabsTrigger>
        </TabsList>

        <TabsContent value="tenants" className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="text-base">Add School Tenant</CardTitle></CardHeader>
            <CardContent className="grid grid-cols-1 md:grid-cols-4 gap-3">
              <Input placeholder="School Name" value={newSchool.schoolName} onChange={(e) => setNewSchool({ ...newSchool, schoolName: e.target.value })} />
              <Input placeholder="Admin Name" value={newSchool.adminName} onChange={(e) => setNewSchool({ ...newSchool, adminName: e.target.value })} />
              <Input placeholder="Admin Email" value={newSchool.adminEmail} onChange={(e) => setNewSchool({ ...newSchool, adminEmail: e.target.value })} />
              <Button onClick={createTenant} className="gap-1.5"><Plus className="h-4 w-4" /> Create Tenant</Button>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="pt-6 space-y-3">
              {tenants.map((t) => {
                const u = t.usage || {};
                return (
                  <div key={t._id} className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 p-3.5 rounded-lg border">
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <p className="font-medium text-sm">
                          {t.schoolName}{" "}
                          <span className="text-xs text-muted-foreground">({t.schoolCode})</span>
                        </p>
                        <Badge variant={t.status === "active" ? "default" : "destructive"}>{t.status}</Badge>
                      </div>
                      <p className="text-xs text-muted-foreground">
                        {t.schoolEmail || "No email"} · Current Plan:{" "}
                        <span className="font-medium text-foreground">{t.subscription?.planName || "Unassigned"}</span>
                      </p>
                      <div className="flex flex-wrap gap-2 pt-1 text-xs">
                        <Badge variant="outline">
                          Students: {u.students ?? 0} / {u.maxStudents ?? "∞"}
                        </Badge>
                        <Badge variant="outline">
                          Staff: {u.staff ?? 0} / {u.maxStaff ?? "∞"}
                        </Badge>
                        <Badge variant="outline">
                          Storage: {u.storageUsedMb ?? 0} MB / {u.maxStorageMb ? `${u.maxStorageMb} MB` : "∞"}
                        </Badge>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <Select
                        value={selectedPlans[t._id] || ""}
                        onValueChange={(val) => setSelectedPlans((prev) => ({ ...prev, [t._id]: val }))}
                      >
                        <SelectTrigger className="w-44 h-9 text-xs">
                          <SelectValue placeholder="Select Plan..." />
                        </SelectTrigger>
                        <SelectContent>
                          {plans.map((p) => (
                            <SelectItem key={p._id} value={p._id}>
                              {p.name} ({p.code})
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                      <Button size="sm" variant="secondary" onClick={() => assignPlan(t._id)}>
                        Assign Plan
                      </Button>
                      {t.status === "active" ? (
                        <Button size="sm" variant="outline" onClick={() => setTenantStatus(t._id, "suspended")}>
                          Suspend
                        </Button>
                      ) : (
                        <Button size="sm" variant="outline" onClick={() => setTenantStatus(t._id, "active")}>
                          Activate
                        </Button>
                      )}
                    </div>
                  </div>
                );
              })}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="registrations">
          <Card><CardContent className="pt-6 space-y-2">
            {registrations.length === 0 ? <p className="text-sm text-muted-foreground">No pending registration requests.</p> : registrations.map((r) => (
              <div key={r._id} className="flex items-center justify-between p-3 rounded border">
                <div><p className="font-medium text-sm">{r.schoolName}</p><p className="text-xs text-muted-foreground">{r.schoolEmail}</p></div>
                <div className="flex gap-2">
                  <Button size="sm" onClick={() => handleRegistration(r._id, "approve")}><Check className="h-4 w-4 mr-1" /> Approve</Button>
                  <Button size="sm" variant="destructive" onClick={() => handleRegistration(r._id, "reject")}><X className="h-4 w-4 mr-1" /> Reject</Button>
                </div>
              </div>
            ))}
          </CardContent></Card>
        </TabsContent>

        <TabsContent value="plans" className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="text-base">Create Subscription Plan</CardTitle></CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-6 gap-3">
                <div className="space-y-1">
                  <label className="text-xs text-muted-foreground">Plan Name</label>
                  <Input placeholder="e.g. Pro" value={newPlan.name} onChange={(e) => setNewPlan({ ...newPlan, name: e.target.value })} />
                </div>
                <div className="space-y-1">
                  <label className="text-xs text-muted-foreground">Code</label>
                  <Input placeholder="e.g. PRO" value={newPlan.code} onChange={(e) => setNewPlan({ ...newPlan, code: e.target.value })} />
                </div>
                <div className="space-y-1">
                  <label className="text-xs text-muted-foreground">Monthly Price (₹)</label>
                  <Input type="number" value={newPlan.priceMonthly} onChange={(e) => setNewPlan({ ...newPlan, priceMonthly: e.target.value })} />
                </div>
                <div className="space-y-1">
                  <label className="text-xs text-muted-foreground">Max Students</label>
                  <Input type="number" value={newPlan.maxStudents} onChange={(e) => setNewPlan({ ...newPlan, maxStudents: e.target.value })} />
                </div>
                <div className="space-y-1">
                  <label className="text-xs text-muted-foreground">Max Staff</label>
                  <Input type="number" value={newPlan.maxStaff} onChange={(e) => setNewPlan({ ...newPlan, maxStaff: e.target.value })} />
                </div>
                <div className="space-y-1">
                  <label className="text-xs text-muted-foreground">Max Storage (MB)</label>
                  <Input type="number" value={newPlan.maxStorageMb} onChange={(e) => setNewPlan({ ...newPlan, maxStorageMb: e.target.value })} />
                </div>
              </div>
              <div className="space-y-1.5">
                <label className="text-xs text-muted-foreground">
                  Included Modules (click to toggle)
                </label>
                <div className="flex flex-wrap gap-2">
                  {ALL_MODULES.map((m) => {
                    const checked = newPlan.includedModules.includes(m);
                    return (
                      <button
                        key={m}
                        type="button"
                        onClick={() =>
                          setNewPlan({
                            ...newPlan,
                            includedModules: checked
                              ? newPlan.includedModules.filter((x) => x !== m)
                              : [...newPlan.includedModules, m],
                          })
                        }
                        className={`px-2.5 py-1 rounded-md text-xs border transition-colors ${
                          checked
                            ? "bg-primary text-primary-foreground border-primary"
                            : "bg-background text-muted-foreground"
                        }`}
                      >
                        {m}
                      </button>
                    );
                  })}
                </div>
              </div>
              <Button onClick={createPlan}>Add Plan</Button>
            </CardContent>
          </Card>
          <Card><CardContent className="pt-6 space-y-2">
            {plans.length === 0 ? (
              <p className="text-sm text-muted-foreground">No subscription plans created yet.</p>
            ) : (
              plans.map((p) => (
                <div key={p._id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-3 rounded border text-sm">
                  <span className="font-medium">{p.name} ({p.code})</span>
                  <span className="text-xs text-muted-foreground">
                    ₹{p.priceMonthly}/mo · Max {p.maxStudents} students · Max {p.maxStaff ?? 50} staff · {p.maxStorageMb ?? 1024} MB
                    {Array.isArray(p.includedModules) && p.includedModules.length > 0
                      ? ` · Modules (${p.includedModules.length}): ${p.includedModules.join(", ")}`
                      : ""}
                  </span>
                </div>
              ))
            )}
          </CardContent></Card>
        </TabsContent>

        <TabsContent value="templates" className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="text-base">Create School Template</CardTitle></CardHeader>
            <CardContent className="grid grid-cols-1 md:grid-cols-4 gap-3">
              <Input placeholder="Template Name (e.g. CBSE K-12)" value={newTpl.name} onChange={(e) => setNewTpl({ ...newTpl, name: e.target.value })} />
              <Input placeholder="Description" value={newTpl.description} onChange={(e) => setNewTpl({ ...newTpl, description: e.target.value })} />
              <Input placeholder="Default Grading (percentage/gpa)" value={newTpl.defaultGrading} onChange={(e) => setNewTpl({ ...newTpl, defaultGrading: e.target.value })} />
              <Button onClick={createTemplate}>Add Template</Button>
            </CardContent>
          </Card>
          <Card><CardContent className="pt-6 space-y-2">
            {templates.length === 0 ? <p className="text-sm text-muted-foreground">No templates configured.</p> : templates.map((tp) => (
              <div key={tp._id} className="p-3 rounded border text-sm">
                <p className="font-medium">{tp.name}</p>
                <p className="text-xs text-muted-foreground">{tp.description}</p>
              </div>
            ))}
          </CardContent></Card>
        </TabsContent>

        <TabsContent value="announcements" className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="text-base">Broadcast Platform Announcement</CardTitle></CardHeader>
            <CardContent className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <Input placeholder="Announcement Title" value={newAnn.title} onChange={(e) => setNewAnn({ ...newAnn, title: e.target.value })} />
              <Input placeholder="Message to all schools..." value={newAnn.message} onChange={(e) => setNewAnn({ ...newAnn, message: e.target.value })} />
              <Button onClick={createAnnouncement}>Broadcast</Button>
            </CardContent>
          </Card>
          <Card><CardContent className="pt-6 space-y-2">
            {announcements.length === 0 ? <p className="text-sm text-muted-foreground">No platform announcements yet.</p> : announcements.map((a) => (
              <div key={a._id} className="p-3 rounded border text-sm">
                <p className="font-medium">{a.title}</p>
                <p className="text-xs text-muted-foreground">{a.message}</p>
              </div>
            ))}
          </CardContent></Card>
        </TabsContent>

        <TabsContent value="tickets">
          <Card><CardContent className="pt-6 space-y-2">
            {tickets.map((tk) => (
              <div key={tk._id} className="flex items-center justify-between p-3 rounded border">
                <div>
                  <p className="font-medium text-sm">{tk.subject} <span className="text-xs text-muted-foreground">({tk.schoolName})</span></p>
                  <p className="text-xs text-muted-foreground">{tk.message}</p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge>{tk.status}</Badge>
                  {tk.status !== "resolved" && <Button size="sm" variant="outline" onClick={() => resolveTicket(tk._id)}>Resolve</Button>}
                </div>
              </div>
            ))}
          </CardContent></Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
