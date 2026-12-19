import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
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
  Calendar,
  Check,
  CreditCard,
  Edit,
  LayoutTemplate,
  LifeBuoy,
  LogOut,
  Plus,
  Shield,
  Sliders,
  Sparkles,
  Trash2,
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

const CUSTOMIZATION_PRESETS: Record<string, Record<string, any>> = {
  report_card_branding: { headerSubtitle: "Excellence in Education", showPrincipalSign: true },
  fee_receipt_note: { footerNote: "Fees once paid are non-refundable.", showGst: false },
  custom_feature_flags: { enableBetaAnalytics: true, allowParentLeaveAttach: true },
  id_card_layout: { orientation: "portrait", showBloodGroup: true },
};

function classesToText(items: any[]): string {
  if (!Array.isArray(items)) return "";
  return items.map((c) => `${c.name || ""}-${c.section || "A"}`).filter(Boolean).join(", ");
}

function parseClassesText(txt: string): { name: string; section: string }[] {
  return txt
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean)
    .map((s) => {
      const [name, sec] = s.split("-").map((x) => x.trim());
      return { name, section: (sec || "A").toUpperCase() };
    });
}

function subjectsToText(items: any[]): string {
  if (!Array.isArray(items)) return "";
  return items.map((s) => (s.code ? `${s.name}:${s.code}` : s.name)).filter(Boolean).join(", ");
}

function parseSubjectsText(txt: string): { name: string; code: string }[] {
  return txt
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean)
    .map((s) => {
      const [name, code] = s.split(":").map((x) => x.trim());
      return { name, code: (code || name.slice(0, 4)).toUpperCase() };
    });
}

function periodsToText(items: any[]): string {
  if (!Array.isArray(items)) return "";
  return items
    .map((p) => `${p.label || "Period"}|${p.startTime || "08:00"}|${p.endTime || "08:45"}${p.isBreak ? "|break" : ""}`)
    .join("\n");
}

function parsePeriodsText(txt: string): { label: string; startTime: string; endTime: string; isBreak: boolean }[] {
  return txt
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean)
    .map((line) => {
      const parts = line.split("|").map((x) => x.trim());
      return {
        label: parts[0] || "Period",
        startTime: parts[1] || "08:00",
        endTime: parts[2] || "08:45",
        isBreak: (parts[3] || "").toLowerCase() === "break",
      };
    });
}

export default function PlatformAdminPage() {
  const { user, logout } = useAuth();
  const { toast } = useToast();
  const [stats, setStats] = useState<any>({});
  const [tenants, setTenants] = useState<any[]>([]);
  const [registrations, setRegistrations] = useState<any[]>([]);
  const [plans, setPlans] = useState<any[]>([]);
  const [templates, setTemplates] = useState<any[]>([]);
  const [customizations, setCustomizations] = useState<any[]>([]);
  const [tickets, setTickets] = useState<any[]>([]);
  const [announcements, setAnnouncements] = useState<any[]>([]);

  const [newSchool, setNewSchool] = useState({ schoolName: "", adminName: "", adminEmail: "", subdomain: "", templateId: "" });
  const [selectedPlans, setSelectedPlans] = useState<Record<string, string>>({});
  const [regPlans, setRegPlans] = useState<Record<string, string>>({});

  // Edit Tenant & Config modal
  const [editTenantOpen, setEditTenantOpen] = useState(false);
  const [editTenantForm, setEditTenantForm] = useState<any>(null);
  const [editTenantConfig, setEditTenantConfig] = useState<any>({
    timezone: "Asia/Kolkata",
    dateFormat: "DD/MM/YYYY",
    currencySymbol: "₹",
    language: "en",
    gradingScale: "percentage",
    termStructure: "semester",
    attendanceLockDays: "7",
  });
  const [savingTenant, setSavingTenant] = useState(false);

  // Subscription Period modal
  const [subModalOpen, setSubModalOpen] = useState(false);
  const [subForm, setSubForm] = useState({
    tenantId: "",
    schoolName: "",
    planId: "",
    status: "active",
    presetDays: "365",
    startsAt: "",
    endsAt: "",
  });

  // Module Access modal
  const [modModalOpen, setModModalOpen] = useState(false);
  const [modTenantId, setModTenantId] = useState("");
  const [modPayload, setModPayload] = useState<any>(null);
  const [modEnabled, setModEnabled] = useState<Record<string, boolean>>({});
  const [modOverrides, setModOverrides] = useState<Record<string, boolean>>({});

  // Plan Create & Edit
  const [newPlan, setNewPlan] = useState({
    name: "",
    code: "",
    priceMonthly: "0",
    maxStudents: "500",
    maxStaff: "50",
    maxStorageMb: "1024",
    includedModules: [...ALL_MODULES],
  });
  const [editPlanOpen, setEditPlanOpen] = useState(false);
  const [editPlanForm, setEditPlanForm] = useState<any>(null);

  // Template Create & Edit
  const [newTpl, setNewTpl] = useState({
    name: "",
    description: "",
    defaultGrading: "percentage",
    classesText: "9-A, 10-A",
    subjectsText: "Mathematics:MATH, Science:SCI, English:ENG",
    periodsText: "Period 1|08:00|08:45\nBreak|10:15|10:45|break\nPeriod 2|10:45|11:30",
  });
  const [editTplOpen, setEditTplOpen] = useState(false);
  const [editTplForm, setEditTplForm] = useState<any>(null);

  // Customizations CRUD
  const [custSchoolFilter, setCustSchoolFilter] = useState("all");
  const [custSearch, setCustSearch] = useState("");
  const [custForm, setCustForm] = useState({
    id: "",
    schoolId: "",
    key: "",
    configText: '{\n  "headerSubtitle": "Excellence in Education"\n}',
  });

  const [newAnn, setNewAnn] = useState({ title: "", message: "" });

  const loadAll = () => {
    Promise.all([
      api.get("/platform/dashboard"),
      api.get("/platform/tenants"),
      api.get("/platform/registration-requests"),
      api.get("/platform/plans"),
      api.get("/platform/templates"),
      api.get("/platform/customizations").catch(() => ({ data: { data: [] } })),
      api.get("/platform/tickets"),
      api.get("/platform/announcements").catch(() => ({ data: { data: [] } })),
    ])
      .then(([d, t, r, p, tp, cu, tk, an]) => {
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
        setCustomizations(cu?.data?.data || []);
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
      await api.post("/platform/tenants", {
        ...newSchool,
        templateId: newSchool.templateId && newSchool.templateId !== "none" ? newSchool.templateId : undefined,
        subdomain: newSchool.subdomain.trim() || undefined,
      });
      setNewSchool({ schoolName: "", adminName: "", adminEmail: "", subdomain: "", templateId: "" });
      toast({ title: "School Created" });
      loadAll();
    } catch (err: any) {
      toast({ title: "Error", description: err?.response?.data?.message || "Failed", variant: "destructive" });
    }
  };

  const openEditTenant = async (t: any) => {
    setEditTenantForm({
      _id: t._id,
      schoolName: t.schoolName || "",
      schoolEmail: t.schoolEmail || "",
      schoolPhone: t.schoolPhone || "",
      schoolAddress: t.schoolAddress || "",
      website: t.website || "",
      subdomain: t.subdomain || "",
      customDomain: t.customDomain || "",
      primaryColor: t.primaryColor || "#F97316",
      secondaryColor: t.secondaryColor || "#EA580C",
      status: t.status || "active",
      adminName: t.adminName || "",
      adminPhone: t.adminPhone || "",
    });
    setEditTenantOpen(true);
    try {
      const res = await api.get(`/platform/tenants/${t._id}/config`);
      const cfg = res.data?.data || {};
      setEditTenantConfig({
        timezone: cfg.timezone || "Asia/Kolkata",
        dateFormat: cfg.dateFormat || "DD/MM/YYYY",
        currencySymbol: cfg.currencySymbol || "₹",
        language: cfg.language || "en",
        gradingScale: cfg.gradingScale || "percentage",
        termStructure: cfg.termStructure || "semester",
        attendanceLockDays: String(cfg.attendanceLockDays ?? 7),
      });
    } catch {
      // ignore
    }
  };

  const saveEditTenant = async () => {
    if (!editTenantForm) return;
    setSavingTenant(true);
    try {
      await Promise.all([
        api.put(`/platform/tenants/${editTenantForm._id}`, editTenantForm),
        api.put(`/platform/tenants/${editTenantForm._id}/config`, {
          ...editTenantConfig,
          attendanceLockDays: Number(editTenantConfig.attendanceLockDays) || 7,
          primaryColor: editTenantForm.primaryColor,
          secondaryColor: editTenantForm.secondaryColor,
        }),
      ]);
      toast({ title: "Tenant & Config Updated" });
      setEditTenantOpen(false);
      loadAll();
    } catch (err: any) {
      toast({ title: "Update failed", description: err?.response?.data?.message || "Failed", variant: "destructive" });
    } finally {
      setSavingTenant(false);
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
      await api.post(`/platform/tenants/${tenantId}/assign-plan`, {
        planId,
        status: "active",
        durationDays: Number((selectedPlans as any)[`${tenantId}_days`] || 365),
      });
      toast({ title: "Plan Assigned", description: "Tenant subscription and modules updated." });
      loadAll();
    } catch (err: any) {
      toast({ title: "Error", description: err?.response?.data?.message || "Failed to assign plan", variant: "destructive" });
    }
  };

  const openSubModal = (t: any) => {
    const today = new Date().toISOString().slice(0, 10);
    setSubForm({
      tenantId: t._id,
      schoolName: t.schoolName,
      planId: t.subscription?.planId || plans[0]?._id || "",
      status: t.subscription?.status || "active",
      presetDays: "365",
      startsAt: t.subscription?.startsAt || today,
      endsAt: t.subscription?.endsAt || "",
    });
    setSubModalOpen(true);
  };

  const saveSubModal = async () => {
    if (!subForm.planId) {
      toast({ title: "Select a plan", variant: "destructive" });
      return;
    }
    try {
      const payload: any = {
        planId: subForm.planId,
        status: subForm.status,
        startsAt: subForm.startsAt || undefined,
      };
      if (subForm.presetDays === "custom" && subForm.endsAt) {
        payload.endsAt = subForm.endsAt;
      } else {
        payload.durationDays = Number(subForm.presetDays) || 365;
      }
      await api.post(`/platform/tenants/${subForm.tenantId}/assign-plan`, payload);
      toast({ title: "Subscription Updated" });
      setSubModalOpen(false);
      loadAll();
    } catch (err: any) {
      toast({ title: "Error", description: err?.response?.data?.message || "Failed to save subscription", variant: "destructive" });
    }
  };

  const openModuleModal = async (t: any) => {
    setModTenantId(t._id);
    setModModalOpen(true);
    try {
      const res = await api.get(`/platform/tenants/${t._id}/modules`);
      const d = res.data?.data || {};
      setModPayload(d);
      setModEnabled(d.enabledModules || {});
      setModOverrides(d.moduleOverrides || {});
    } catch {
      toast({ title: "Failed to load modules", variant: "destructive" });
    }
  };

  const saveModuleAccess = async () => {
    try {
      await api.put(`/platform/tenants/${modTenantId}/modules`, {
        enabledModules: modEnabled,
        moduleOverrides: modOverrides,
      });
      toast({ title: "Module Access Saved" });
      setModModalOpen(false);
      loadAll();
    } catch (err: any) {
      toast({ title: "Error", description: err?.response?.data?.message || "Failed", variant: "destructive" });
    }
  };

  const resetModuleAccess = async () => {
    try {
      const res = await api.delete(`/platform/tenants/${modTenantId}/modules`);
      const d = res.data?.data || {};
      setModPayload(d);
      setModEnabled(d.enabledModules || {});
      setModOverrides({});
      toast({ title: "Reset to Plan Defaults" });
      loadAll();
    } catch {
      toast({ title: "Reset failed", variant: "destructive" });
    }
  };

  const handleRegistration = async (id: string, action: "approve" | "reject") => {
    try {
      const payload =
        action === "approve" && regPlans[id]
          ? { planId: regPlans[id], durationDays: 365, status: "active" }
          : {};
      await api.post(`/platform/registration-requests/${id}/${action}`, payload);
      toast({ title: `Registration ${action}d` });
      loadAll();
    } catch (err: any) {
      toast({ title: "Error", description: err?.response?.data?.message || "Action failed", variant: "destructive" });
    }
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

  const saveEditPlan = async () => {
    if (!editPlanForm) return;
    try {
      await api.put(`/platform/plans/${editPlanForm._id}`, {
        name: editPlanForm.name,
        code: editPlanForm.code,
        priceMonthly: Number(editPlanForm.priceMonthly) || 0,
        maxStudents: Number(editPlanForm.maxStudents) || 500,
        maxStaff: Number(editPlanForm.maxStaff) || 50,
        maxStorageMb: Number(editPlanForm.maxStorageMb) || 1024,
        includedModules: editPlanForm.includedModules || [],
      });
      toast({ title: "Plan Updated" });
      setEditPlanOpen(false);
      loadAll();
    } catch (err: any) {
      toast({ title: "Error", description: err?.response?.data?.message || "Update failed", variant: "destructive" });
    }
  };

  const deletePlan = async (id: string) => {
    try {
      await api.delete(`/platform/plans/${id}`);
      toast({ title: "Plan Deleted" });
      loadAll();
    } catch (err: any) {
      toast({ title: "Cannot Delete Plan", description: err?.response?.data?.message || "Plan may be in use.", variant: "destructive" });
    }
  };

  const resolveTicket = async (id: string) => {
    await api.patch(`/platform/tickets/${id}`, { status: "resolved", adminReply: "Resolved by Platform Admin" });
    toast({ title: "Ticket Resolved" });
    loadAll();
  };

  const createTemplate = async () => {
    if (!newTpl.name.trim()) return;
    try {
      await api.post("/platform/templates", {
        name: newTpl.name.trim(),
        description: newTpl.description,
        defaultGrading: newTpl.defaultGrading,
        defaultClasses: parseClassesText(newTpl.classesText),
        defaultSubjects: parseSubjectsText(newTpl.subjectsText),
        defaultPeriods: parsePeriodsText(newTpl.periodsText),
      });
      setNewTpl({
        name: "",
        description: "",
        defaultGrading: "percentage",
        classesText: "9-A, 10-A",
        subjectsText: "Mathematics:MATH, Science:SCI, English:ENG",
        periodsText: "Period 1|08:00|08:45\nBreak|10:15|10:45|break\nPeriod 2|10:45|11:30",
      });
      toast({ title: "Template Created" });
      loadAll();
    } catch (err: any) {
      toast({ title: "Error", description: err?.response?.data?.message || "Failed", variant: "destructive" });
    }
  };

  const saveEditTemplate = async () => {
    if (!editTplForm) return;
    try {
      await api.put(`/platform/templates/${editTplForm._id}`, {
        name: editTplForm.name,
        description: editTplForm.description,
        defaultGrading: editTplForm.defaultGrading,
        defaultClasses: parseClassesText(editTplForm.classesText),
        defaultSubjects: parseSubjectsText(editTplForm.subjectsText),
        defaultPeriods: parsePeriodsText(editTplForm.periodsText),
      });
      toast({ title: "Template Updated" });
      setEditTplOpen(false);
      loadAll();
    } catch (err: any) {
      toast({ title: "Error", description: err?.response?.data?.message || "Update failed", variant: "destructive" });
    }
  };

  const seedDefaultTemplates = async () => {
    try {
      const res = await api.post("/platform/templates/seed-defaults", {});
      toast({ title: "Standard Blueprints Loaded", description: res.data?.message || "Templates added." });
      loadAll();
    } catch {
      toast({ title: "Failed to load blueprints", variant: "destructive" });
    }
  };

  const saveCustomization = async () => {
    if (!custForm.schoolId || !custForm.key.trim()) {
      toast({ title: "School and customization key are required", variant: "destructive" });
      return;
    }
    let parsed: Record<string, any> = {};
    try {
      parsed = JSON.parse(custForm.configText || "{}");
    } catch {
      toast({ title: "Invalid JSON", description: "Please enter valid JSON configuration.", variant: "destructive" });
      return;
    }
    try {
      if (custForm.id) {
        await api.put(`/platform/customizations/${custForm.id}`, {
          schoolId: custForm.schoolId,
          key: custForm.key.trim(),
          config: parsed,
        });
        toast({ title: "Customization Updated" });
      } else {
        await api.post("/platform/customizations", {
          schoolId: custForm.schoolId,
          key: custForm.key.trim(),
          config: parsed,
        });
        toast({ title: "Customization Created" });
      }
      setCustForm({ id: "", schoolId: "", key: "", configText: '{\n  "headerSubtitle": "Excellence in Education"\n}' });
      loadAll();
    } catch (err: any) {
      toast({ title: "Error", description: err?.response?.data?.message || "Failed", variant: "destructive" });
    }
  };

  const deleteCustomization = async (id: string) => {
    await api.delete(`/platform/customizations/${id}`);
    toast({ title: "Customization Deleted" });
    loadAll();
  };

  const createAnnouncement = async () => {
    if (!newAnn.title.trim() || !newAnn.message.trim()) return;
    const res = await api.post("/platform/announcements", { title: newAnn.title, content: newAnn.message, message: newAnn.message });
    setNewAnn({ title: "", message: "" });
    toast({
      title: "Platform Announcement Broadcast",
      description: res.data?.message || "Delivered to active schools.",
    });
    loadAll();
  };

  const deleteAnnouncement = async (id: string) => {
    await api.delete(`/platform/announcements/${id}`);
    toast({ title: "Announcement Deleted" });
    loadAll();
  };

  const nearLimitTenants = tenants.filter((t) => {
    const u = t.usage;
    if (!u) return false;
    const stuNear = u.maxStudents && u.students >= u.maxStudents * 0.9;
    const stfNear = u.maxStaff && u.staff >= u.maxStaff * 0.9;
    return stuNear || stfNear || u.isExpired || t.status !== "active";
  });

  const filteredCustomizations = customizations.filter((c) => {
    if (custSchoolFilter !== "all" && c.schoolId !== custSchoolFilter) return false;
    if (custSearch.trim()) {
      const q = custSearch.toLowerCase();
      return (c.key || "").toLowerCase().includes(q) || (c.schoolName || "").toLowerCase().includes(q);
    }
    return true;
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

      {registrations.length > 0 && (
        <Card className="border-primary/40 bg-primary/5">
          <CardContent className="p-4 flex items-center gap-3 text-sm">
            <Building2 className="h-5 w-5 text-primary shrink-0" />
            <div>
              <span className="font-semibold">{registrations.length} school registration request(s)</span> waiting for approval in the{" "}
              <span className="font-medium">Requests</span> tab.
            </div>
          </CardContent>
        </Card>
      )}

      {nearLimitTenants.length > 0 && (
        <Card className="border-amber-400 bg-amber-50/40 dark:bg-amber-950/20">
          <CardContent className="p-4 flex items-center gap-3 text-sm">
            <AlertTriangle className="h-5 w-5 text-amber-600 shrink-0" />
            <div>
              <span className="font-semibold">{nearLimitTenants.length} tenant(s)</span>{" "}
              require attention (approaching/exceeding quotas, expired, or non-active):{" "}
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
          <TabsTrigger value="customizations" className="gap-1.5"><Sliders className="h-3.5 w-3.5" /> Customizations ({customizations.length})</TabsTrigger>
          <TabsTrigger value="announcements" className="gap-1.5">Announcements ({announcements.length})</TabsTrigger>
          <TabsTrigger value="tickets" className="gap-1.5"><LifeBuoy className="h-3.5 w-3.5" /> Support ({tickets.length})</TabsTrigger>
        </TabsList>

        {/* ── TENANTS ── */}
        <TabsContent value="tenants" className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="text-base">Add School Tenant</CardTitle></CardHeader>
            <CardContent className="grid grid-cols-1 md:grid-cols-6 gap-3">
              <Input placeholder="School Name" value={newSchool.schoolName} onChange={(e) => setNewSchool({ ...newSchool, schoolName: e.target.value })} />
              <Input placeholder="Admin Name" value={newSchool.adminName} onChange={(e) => setNewSchool({ ...newSchool, adminName: e.target.value })} />
              <Input placeholder="Admin Email" value={newSchool.adminEmail} onChange={(e) => setNewSchool({ ...newSchool, adminEmail: e.target.value })} />
              <Input placeholder="Subdomain (opt.)" value={newSchool.subdomain} onChange={(e) => setNewSchool({ ...newSchool, subdomain: e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, "") })} />
              <Select value={newSchool.templateId} onValueChange={(v) => setNewSchool({ ...newSchool, templateId: v })}>
                <SelectTrigger className="text-xs">
                  <SelectValue placeholder="Optional Blueprint..." />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="none">No Template</SelectItem>
                  {templates.map((tp) => (
                    <SelectItem key={tp._id} value={tp._id}>{tp.name}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Button onClick={createTenant} className="gap-1.5"><Plus className="h-4 w-4" /> Create Tenant</Button>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="pt-6 space-y-3">
              {tenants.map((t) => {
                const u = t.usage || {};
                const sub = t.subscription;
                return (
                  <div key={t._id} className="flex flex-col xl:flex-row xl:items-center justify-between gap-3 p-3.5 rounded-lg border">
                    <div className="space-y-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        {t.logo && (
                          <img src={t.logo} alt={t.schoolName} className="h-7 w-7 rounded object-cover border bg-white" />
                        )}
                        <p className="font-medium text-sm">
                          {t.schoolName}{" "}
                          <span className="text-xs text-muted-foreground">({t.schoolCode})</span>
                        </p>
                        <Badge variant={t.status === "active" ? "default" : "destructive"}>{t.status}</Badge>
                        {sub && (
                          <Badge variant={sub.isExpired ? "destructive" : "secondary"}>
                            {sub.planName} · {sub.effectiveStatus || sub.status}
                          </Badge>
                        )}
                        {t.onboardingTemplate?.templateName && (
                          <Badge variant="outline" className="text-[10px]">
                            {t.onboardingTemplate.templateName}
                          </Badge>
                        )}
                      </div>
                      <p className="text-xs text-muted-foreground">
                        {t.adminName ? `${t.adminName} · ` : ""}{t.schoolEmail || t.adminEmail || "No email"}
                        {t.schoolPhone ? ` · ${t.schoolPhone}` : ""}
                        {t.subdomain ? ` · ${t.subdomain}` : ""}
                        {sub?.endsAt && (
                          <span className={sub.isExpired ? " text-destructive font-medium" : ""}>
                            {" "}· Period: {sub.startsAt} → {sub.endsAt}{" "}
                            {typeof sub.daysRemaining === "number"
                              ? sub.daysRemaining < 0
                                ? "(Expired)"
                                : `(${sub.daysRemaining}d left)`
                              : ""}
                          </span>
                        )}
                      </p>
                      <div className="flex flex-wrap gap-2 pt-0.5 text-xs">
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
                        <SelectTrigger className="w-40 h-9 text-xs">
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
                      <Select
                        value={(selectedPlans as any)[`${t._id}_days`] || "365"}
                        onValueChange={(val) => setSelectedPlans((prev) => ({ ...prev, [`${t._id}_days`]: val }))}
                      >
                        <SelectTrigger className="w-24 h-9 text-xs">
                          <SelectValue placeholder="Duration" />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="30">30 days</SelectItem>
                          <SelectItem value="90">90 days</SelectItem>
                          <SelectItem value="180">180 days</SelectItem>
                          <SelectItem value="365">1 year</SelectItem>
                        </SelectContent>
                      </Select>
                      <Button size="sm" variant="secondary" onClick={() => assignPlan(t._id)}>
                        Assign Plan
                      </Button>
                      <Button size="sm" variant="outline" className="gap-1" onClick={() => openSubModal(t)}>
                        <Calendar className="h-3.5 w-3.5" /> Period
                      </Button>
                      <Button size="sm" variant="outline" className="gap-1" onClick={() => openEditTenant(t)}>
                        <Edit className="h-3.5 w-3.5" /> Edit
                      </Button>
                      <Button size="sm" variant="outline" className="gap-1" onClick={() => openModuleModal(t)}>
                        <Shield className="h-3.5 w-3.5" /> Modules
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

        {/* ── REGISTRATION REQUESTS (PA-03) ── */}
        <TabsContent value="registrations">
          <Card>
            <CardHeader><CardTitle className="text-base">Pending School Registration Requests</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              {registrations.length === 0 ? (
                <p className="text-sm text-muted-foreground">No pending registration requests.</p>
              ) : (
                registrations.map((r) => (
                  <div key={r._id} className="flex flex-col md:flex-row md:items-center justify-between gap-3 p-3.5 rounded-lg border">
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <p className="font-medium text-sm">{r.schoolName}</p>
                        <Badge variant="outline">{r.schoolCode}</Badge>
                        <Badge variant={r.isVerified ? "secondary" : "destructive"}>
                          {r.isVerified ? "Email Verified" : "OTP Unverified"}
                        </Badge>
                      </div>
                      <p className="text-xs text-muted-foreground">
                        Admin: {r.adminName || "—"} ({r.adminEmail || r.schoolEmail})
                        {r.schoolPhone ? ` · Phone: ${r.schoolPhone}` : ""}
                        {r.schoolAddress ? ` · ${r.schoolAddress}` : ""}
                      </p>
                      <p className="text-[11px] text-muted-foreground">
                        Requested: {r.createdAt ? new Date(r.createdAt).toLocaleString() : "—"}
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Select
                        value={regPlans[r._id] || ""}
                        onValueChange={(v) => setRegPlans((p) => ({ ...p, [r._id]: v }))}
                      >
                        <SelectTrigger className="w-40 h-9 text-xs">
                          <SelectValue placeholder="Optional Plan..." />
                        </SelectTrigger>
                        <SelectContent>
                          {plans.map((p) => (
                            <SelectItem key={p._id} value={p._id}>{p.name}</SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                      <Button size="sm" onClick={() => handleRegistration(r._id, "approve")}>
                        <Check className="h-4 w-4 mr-1" /> Approve
                      </Button>
                      <Button size="sm" variant="destructive" onClick={() => handleRegistration(r._id, "reject")}>
                        <X className="h-4 w-4 mr-1" /> Reject
                      </Button>
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* ── PLANS (MT-05, MT-07) ── */}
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
                <label className="text-xs text-muted-foreground">Included Modules (click to toggle)</label>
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
                          checked ? "bg-primary text-primary-foreground border-primary" : "bg-background text-muted-foreground"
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
          <Card>
            <CardContent className="pt-6 space-y-2">
              {plans.length === 0 ? (
                <p className="text-sm text-muted-foreground">No subscription plans created yet.</p>
              ) : (
                plans.map((p) => (
                  <div key={p._id} className="flex flex-col md:flex-row md:items-center justify-between gap-2 p-3 rounded border text-sm">
                    <div className="space-y-1">
                      <span className="font-medium">{p.name} ({p.code})</span>
                      <p className="text-xs text-muted-foreground">
                        ₹{p.priceMonthly}/mo · Max {p.maxStudents} students · Max {p.maxStaff ?? 50} staff · {p.maxStorageMb ?? 1024} MB
                        {Array.isArray(p.includedModules) && p.includedModules.length > 0
                          ? ` · Modules (${p.includedModules.length}): ${p.includedModules.join(", ")}`
                          : ""}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        className="gap-1"
                        onClick={() => {
                          setEditPlanForm({
                            _id: p._id,
                            name: p.name,
                            code: p.code,
                            priceMonthly: String(p.priceMonthly ?? 0),
                            maxStudents: String(p.maxStudents ?? 500),
                            maxStaff: String(p.maxStaff ?? 50),
                            maxStorageMb: String(p.maxStorageMb ?? 1024),
                            includedModules: p.includedModules || [],
                          });
                          setEditPlanOpen(true);
                        }}
                      >
                        <Edit className="h-3.5 w-3.5" /> Edit
                      </Button>
                      <Button size="sm" variant="outline" className="gap-1 text-destructive" onClick={() => deletePlan(p._id)}>
                        <Trash2 className="h-3.5 w-3.5" /> Delete
                      </Button>
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* ── TEMPLATES (PA-09) ── */}
        <TabsContent value="templates" className="space-y-4">
          <Card className="border-primary/30 bg-primary/5">
            <CardContent className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="text-xs space-y-1">
                <p className="text-sm font-semibold">What are School Templates?</p>
                <p className="text-muted-foreground">
                  Templates are reusable academic onboarding blueprints (default Classes, Subjects, Bell Periods, and Grading Scale) that new schools can apply in one click from Settings.
                </p>
              </div>
              <Button size="sm" variant="outline" className="gap-1.5 shrink-0" onClick={seedDefaultTemplates}>
                <Sparkles className="h-3.5 w-3.5" /> Load 4 Standard Blueprints
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="text-base">Create School Template</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <Input placeholder="Template Name (e.g. CBSE K-12)" value={newTpl.name} onChange={(e) => setNewTpl({ ...newTpl, name: e.target.value })} />
                <Input placeholder="Description" value={newTpl.description} onChange={(e) => setNewTpl({ ...newTpl, description: e.target.value })} />
                <Select value={newTpl.defaultGrading} onValueChange={(v) => setNewTpl({ ...newTpl, defaultGrading: v })}>
                  <SelectTrigger><SelectValue placeholder="Grading Scale" /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="percentage">Percentage (0-100%)</SelectItem>
                    <SelectItem value="gpa">GPA (0-10.0)</SelectItem>
                    <SelectItem value="letter">Letter Grade (A+-F)</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <div className="space-y-1">
                  <Label className="text-xs">Default Classes (e.g. 9-A, 10-A)</Label>
                  <Input value={newTpl.classesText} onChange={(e) => setNewTpl({ ...newTpl, classesText: e.target.value })} />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Default Subjects (Name:CODE, ...)</Label>
                  <Input value={newTpl.subjectsText} onChange={(e) => setNewTpl({ ...newTpl, subjectsText: e.target.value })} />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Bell Periods (Label|Start|End[|break])</Label>
                  <Textarea rows={2} value={newTpl.periodsText} onChange={(e) => setNewTpl({ ...newTpl, periodsText: e.target.value })} />
                </div>
              </div>
              <Button onClick={createTemplate}>Add Template</Button>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="pt-6 space-y-2">
              {templates.length === 0 ? (
                <p className="text-sm text-muted-foreground">No templates configured. Click "Load 4 Standard Blueprints" above to get started.</p>
              ) : (
                templates.map((tp) => (
                  <div key={tp._id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-3 rounded border text-sm">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="font-medium">{tp.name}</p>
                        <Badge variant="secondary">{tp.defaultGrading || "percentage"}</Badge>
                        <Badge variant="outline">{(tp.defaultClasses || []).length} Classes</Badge>
                        <Badge variant="outline">{(tp.defaultSubjects || []).length} Subjects</Badge>
                        <Badge variant="outline">{(tp.defaultPeriods || []).length} Periods</Badge>
                      </div>
                      <p className="text-xs text-muted-foreground">{tp.description}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        className="gap-1"
                        onClick={() => {
                          setEditTplForm({
                            _id: tp._id,
                            name: tp.name,
                            description: tp.description || "",
                            defaultGrading: tp.defaultGrading || "percentage",
                            classesText: classesToText(tp.defaultClasses),
                            subjectsText: subjectsToText(tp.defaultSubjects),
                            periodsText: periodsToText(tp.defaultPeriods),
                          });
                          setEditTplOpen(true);
                        }}
                      >
                        <Edit className="h-3.5 w-3.5" /> Edit
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        className="text-destructive"
                        onClick={async () => {
                          await api.delete(`/platform/templates/${tp._id}`);
                          toast({ title: "Template deleted" });
                          loadAll();
                        }}
                      >
                        Delete
                      </Button>
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* ── TENANT CUSTOMIZATIONS CRUD (MT-12) ── */}
        <TabsContent value="customizations" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                {custForm.id ? "Edit Tenant Customization" : "Create Tenant Customization"}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <div className="space-y-1">
                  <Label className="text-xs">School Tenant</Label>
                  <Select value={custForm.schoolId} onValueChange={(v) => setCustForm({ ...custForm, schoolId: v })}>
                    <SelectTrigger><SelectValue placeholder="Select school..." /></SelectTrigger>
                    <SelectContent>
                      {tenants.map((t) => (
                        <SelectItem key={t._id} value={t._id}>{t.schoolName} ({t.schoolCode})</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Customization Key</Label>
                  <Input
                    placeholder="e.g. report_card_branding"
                    value={custForm.key}
                    onChange={(e) => setCustForm({ ...custForm, key: e.target.value })}
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Load Preset Template</Label>
                  <Select
                    value=""
                    onValueChange={(presetKey) =>
                      setCustForm({
                        ...custForm,
                        key: presetKey,
                        configText: JSON.stringify(CUSTOMIZATION_PRESETS[presetKey] || {}, null, 2),
                      })
                    }
                  >
                    <SelectTrigger><SelectValue placeholder="Quick preset..." /></SelectTrigger>
                    <SelectContent>
                      {Object.keys(CUSTOMIZATION_PRESETS).map((k) => (
                        <SelectItem key={k} value={k}>{k}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              </div>
              <div className="space-y-1">
                <Label className="text-xs">JSON Configuration</Label>
                <Textarea
                  rows={4}
                  className="font-mono text-xs"
                  value={custForm.configText}
                  onChange={(e) => setCustForm({ ...custForm, configText: e.target.value })}
                />
              </div>
              <div className="flex gap-2">
                <Button onClick={saveCustomization}>
                  {custForm.id ? "Update Customization" : "Add Customization"}
                </Button>
                {custForm.id && (
                  <Button
                    variant="outline"
                    onClick={() =>
                      setCustForm({ id: "", schoolId: "", key: "", configText: '{\n  "headerSubtitle": "Excellence in Education"\n}' })
                    }
                  >
                    Cancel Edit
                  </Button>
                )}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <CardTitle className="text-base">Approved Tenant Customizations</CardTitle>
              <div className="flex gap-2">
                <Select value={custSchoolFilter} onValueChange={setCustSchoolFilter}>
                  <SelectTrigger className="w-44 h-8 text-xs"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="all">All Schools</SelectItem>
                    {tenants.map((t) => (
                      <SelectItem key={t._id} value={t._id}>{t.schoolName}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <Input
                  placeholder="Search key or school..."
                  className="w-44 h-8 text-xs"
                  value={custSearch}
                  onChange={(e) => setCustSearch(e.target.value)}
                />
              </div>
            </CardHeader>
            <CardContent className="space-y-2">
              {filteredCustomizations.length === 0 ? (
                <p className="text-sm text-muted-foreground">No customizations found.</p>
              ) : (
                filteredCustomizations.map((c) => (
                  <div key={c._id} className="flex flex-col md:flex-row md:items-center justify-between gap-3 p-3 rounded border text-xs">
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <Badge variant="secondary">{c.schoolName}</Badge>
                        <span className="font-mono font-semibold text-sm">{c.key}</span>
                        {c.approvedBy && <span className="text-muted-foreground">by {c.approvedBy}</span>}
                      </div>
                      <pre className="p-2 rounded bg-muted/50 font-mono text-[11px] overflow-x-auto">
                        {JSON.stringify(c.config || {}, null, 2)}
                      </pre>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          setCustForm({
                            id: c._id,
                            schoolId: c.schoolId,
                            key: c.key,
                            configText: JSON.stringify(c.config || {}, null, 2),
                          })
                        }
                      >
                        Edit
                      </Button>
                      <Button size="sm" variant="outline" className="text-destructive" onClick={() => deleteCustomization(c._id)}>
                        Delete
                      </Button>
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* ── ANNOUNCEMENTS ── */}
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
              <div key={a._id} className="flex items-center justify-between gap-2 p-3 rounded border text-sm">
                <div>
                  <p className="font-medium">{a.title}</p>
                  <p className="text-xs text-muted-foreground">{a.content || a.message}</p>
                </div>
                <Button size="sm" variant="outline" className="text-destructive" onClick={() => deleteAnnouncement(a._id)}>
                  Delete
                </Button>
              </div>
            ))}
          </CardContent></Card>
        </TabsContent>

        {/* ── TICKETS ── */}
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

      {/* ── DIALOG: EDIT TENANT & PER-TENANT CONFIG (PA-04, MT-03) ── */}
      <Dialog open={editTenantOpen} onOpenChange={setEditTenantOpen}>
        <DialogContent className="max-w-2xl max-h-[85vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>Edit Tenant Details & Configuration</DialogTitle>
          </DialogHeader>
          {editTenantForm && (
            <div className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="space-y-1">
                  <Label className="text-xs">School Name</Label>
                  <Input value={editTenantForm.schoolName} onChange={(e) => setEditTenantForm({ ...editTenantForm, schoolName: e.target.value })} />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">School Email</Label>
                  <Input value={editTenantForm.schoolEmail} onChange={(e) => setEditTenantForm({ ...editTenantForm, schoolEmail: e.target.value })} />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Admin Name</Label>
                  <Input value={editTenantForm.adminName} onChange={(e) => setEditTenantForm({ ...editTenantForm, adminName: e.target.value })} />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">School Phone</Label>
                  <Input value={editTenantForm.schoolPhone} onChange={(e) => setEditTenantForm({ ...editTenantForm, schoolPhone: e.target.value })} />
                </div>
                <div className="space-y-1 sm:col-span-2">
                  <Label className="text-xs">Address</Label>
                  <Input value={editTenantForm.schoolAddress} onChange={(e) => setEditTenantForm({ ...editTenantForm, schoolAddress: e.target.value })} />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Website</Label>
                  <Input value={editTenantForm.website} onChange={(e) => setEditTenantForm({ ...editTenantForm, website: e.target.value })} />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Status</Label>
                  <Select value={editTenantForm.status} onValueChange={(v) => setEditTenantForm({ ...editTenantForm, status: v })}>
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="active">Active</SelectItem>
                      <SelectItem value="pending_review">Pending Review</SelectItem>
                      <SelectItem value="suspended">Suspended</SelectItem>
                      <SelectItem value="deactivated">Deactivated</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Subdomain</Label>
                  <Input value={editTenantForm.subdomain} onChange={(e) => setEditTenantForm({ ...editTenantForm, subdomain: e.target.value })} />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Custom Domain</Label>
                  <Input value={editTenantForm.customDomain} onChange={(e) => setEditTenantForm({ ...editTenantForm, customDomain: e.target.value })} />
                </div>
              </div>

              <div className="border-t pt-3 space-y-3">
                <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Tenant Localization & Academic Config</p>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div className="space-y-1">
                    <Label className="text-xs">Timezone</Label>
                    <Input value={editTenantConfig.timezone} onChange={(e) => setEditTenantConfig({ ...editTenantConfig, timezone: e.target.value })} />
                  </div>
                  <div className="space-y-1">
                    <Label className="text-xs">Language</Label>
                    <Select value={editTenantConfig.language} onValueChange={(v) => setEditTenantConfig({ ...editTenantConfig, language: v })}>
                      <SelectTrigger><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="en">English (en)</SelectItem>
                        <SelectItem value="ne">Nepali (ne)</SelectItem>
                        <SelectItem value="hi">Hindi (hi)</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="space-y-1">
                    <Label className="text-xs">Date Format</Label>
                    <Select value={editTenantConfig.dateFormat} onValueChange={(v) => setEditTenantConfig({ ...editTenantConfig, dateFormat: v })}>
                      <SelectTrigger><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="DD/MM/YYYY">DD/MM/YYYY</SelectItem>
                        <SelectItem value="MM/DD/YYYY">MM/DD/YYYY</SelectItem>
                        <SelectItem value="YYYY-MM-DD">YYYY-MM-DD</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="space-y-1">
                    <Label className="text-xs">Currency</Label>
                    <Input value={editTenantConfig.currencySymbol} onChange={(e) => setEditTenantConfig({ ...editTenantConfig, currencySymbol: e.target.value })} />
                  </div>
                  <div className="space-y-1">
                    <Label className="text-xs">Primary Color</Label>
                    <Input type="color" className="h-9 p-1" value={editTenantForm.primaryColor} onChange={(e) => setEditTenantForm({ ...editTenantForm, primaryColor: e.target.value })} />
                  </div>
                  <div className="space-y-1">
                    <Label className="text-xs">Secondary Color</Label>
                    <Input type="color" className="h-9 p-1" value={editTenantForm.secondaryColor} onChange={(e) => setEditTenantForm({ ...editTenantForm, secondaryColor: e.target.value })} />
                  </div>
                </div>
              </div>

              <div className="flex justify-end gap-2">
                <Button variant="outline" onClick={() => setEditTenantOpen(false)}>Cancel</Button>
                <Button onClick={saveEditTenant} disabled={savingTenant}>
                  {savingTenant ? "Saving..." : "Save Tenant"}
                </Button>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>

      {/* ── DIALOG: SUBSCRIPTION PERIOD & VALIDATION (MT-07) ── */}
      <Dialog open={subModalOpen} onOpenChange={setSubModalOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Manage Subscription — {subForm.schoolName}</DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <div className="space-y-1">
              <Label className="text-xs">Plan</Label>
              <Select value={subForm.planId} onValueChange={(v) => setSubForm({ ...subForm, planId: v })}>
                <SelectTrigger><SelectValue placeholder="Select plan..." /></SelectTrigger>
                <SelectContent>
                  {plans.map((p) => <SelectItem key={p._id} value={p._id}>{p.name} ({p.code})</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1">
              <Label className="text-xs">Subscription Status</Label>
              <Select value={subForm.status} onValueChange={(v) => setSubForm({ ...subForm, status: v })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="active">Active</SelectItem>
                  <SelectItem value="trial">Trial</SelectItem>
                  <SelectItem value="past_due">Past Due</SelectItem>
                  <SelectItem value="cancelled">Cancelled</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1">
              <Label className="text-xs">Time Period</Label>
              <Select value={subForm.presetDays} onValueChange={(v) => setSubForm({ ...subForm, presetDays: v })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="14">14-day Trial</SelectItem>
                  <SelectItem value="30">30 days (1 month)</SelectItem>
                  <SelectItem value="90">90 days (3 months)</SelectItem>
                  <SelectItem value="180">180 days (6 months)</SelectItem>
                  <SelectItem value="365">365 days (1 year)</SelectItem>
                  <SelectItem value="custom">Custom End Date</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label className="text-xs">Starts At</Label>
                <Input type="date" value={subForm.startsAt} onChange={(e) => setSubForm({ ...subForm, startsAt: e.target.value })} />
              </div>
              {subForm.presetDays === "custom" && (
                <div className="space-y-1">
                  <Label className="text-xs">Ends At</Label>
                  <Input type="date" value={subForm.endsAt} onChange={(e) => setSubForm({ ...subForm, endsAt: e.target.value })} />
                </div>
              )}
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setSubModalOpen(false)}>Cancel</Button>
              <Button onClick={saveSubModal}>Save Subscription</Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>

      {/* ── DIALOG: TENANT MODULE ACCESS CRUD (MT-05) ── */}
      <Dialog open={modModalOpen} onOpenChange={setModModalOpen}>
        <DialogContent className="max-w-2xl max-h-[85vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>Module Access — {modPayload?.schoolName}</DialogTitle>
          </DialogHeader>
          {modPayload && (
            <div className="space-y-3">
              <p className="text-xs text-muted-foreground">
                Plan: <span className="font-medium text-foreground">{modPayload.planName}</span>. Toggle school module switches or set a platform override (force allow/block regardless of plan).
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {ALL_MODULES.map((m) => {
                  const inPlan = !modPayload.includedModules?.length || modPayload.includedModules.includes(m);
                  const ov = modOverrides[m];
                  return (
                    <div key={m} className="flex items-center justify-between p-2.5 rounded border text-xs">
                      <div className="space-y-0.5">
                        <div className="flex items-center gap-1.5">
                          <span className="font-medium capitalize">{m}</span>
                          {!inPlan && <Badge variant="outline" className="text-[10px]">Not in Plan</Badge>}
                        </div>
                        <select
                          className="text-[11px] border rounded px-1.5 py-0.5 bg-background"
                          value={ov === true ? "allow" : ov === false ? "block" : "plan"}
                          onChange={(e) => {
                            const val = e.target.value;
                            setModOverrides((prev) => {
                              const next = { ...prev };
                              if (val === "plan") delete next[m];
                              else next[m] = val === "allow";
                              return next;
                            });
                          }}
                        >
                          <option value="plan">Follow Plan Default</option>
                          <option value="allow">Platform Force Allow</option>
                          <option value="block">Platform Force Block</option>
                        </select>
                      </div>
                      <Switch
                        checked={modEnabled[m] !== false}
                        onCheckedChange={(v) => setModEnabled((prev) => ({ ...prev, [m]: v }))}
                      />
                    </div>
                  );
                })}
              </div>
              <div className="flex justify-between pt-2">
                <Button variant="outline" onClick={resetModuleAccess}>Reset to Plan Defaults</Button>
                <div className="flex gap-2">
                  <Button variant="outline" onClick={() => setModModalOpen(false)}>Cancel</Button>
                  <Button onClick={saveModuleAccess}>Save Module Access</Button>
                </div>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>

      {/* ── DIALOG: EDIT PLAN (MT-05) ── */}
      <Dialog open={editPlanOpen} onOpenChange={setEditPlanOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader><DialogTitle>Edit Subscription Plan</DialogTitle></DialogHeader>
          {editPlanForm && (
            <div className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <Input placeholder="Plan Name" value={editPlanForm.name} onChange={(e) => setEditPlanForm({ ...editPlanForm, name: e.target.value })} />
                <Input placeholder="Code" value={editPlanForm.code} onChange={(e) => setEditPlanForm({ ...editPlanForm, code: e.target.value })} />
                <Input type="number" placeholder="Price" value={editPlanForm.priceMonthly} onChange={(e) => setEditPlanForm({ ...editPlanForm, priceMonthly: e.target.value })} />
                <Input type="number" placeholder="Max Students" value={editPlanForm.maxStudents} onChange={(e) => setEditPlanForm({ ...editPlanForm, maxStudents: e.target.value })} />
                <Input type="number" placeholder="Max Staff" value={editPlanForm.maxStaff} onChange={(e) => setEditPlanForm({ ...editPlanForm, maxStaff: e.target.value })} />
                <Input type="number" placeholder="Storage MB" value={editPlanForm.maxStorageMb} onChange={(e) => setEditPlanForm({ ...editPlanForm, maxStorageMb: e.target.value })} />
              </div>
              <div className="flex flex-wrap gap-1.5">
                {ALL_MODULES.map((m) => {
                  const checked = (editPlanForm.includedModules || []).includes(m);
                  return (
                    <button
                      key={m}
                      type="button"
                      onClick={() =>
                        setEditPlanForm({
                          ...editPlanForm,
                          includedModules: checked
                            ? editPlanForm.includedModules.filter((x: string) => x !== m)
                            : [...(editPlanForm.includedModules || []), m],
                        })
                      }
                      className={`px-2 py-1 rounded text-xs border ${checked ? "bg-primary text-primary-foreground border-primary" : "bg-background text-muted-foreground"}`}
                    >
                      {m}
                    </button>
                  );
                })}
              </div>
              <div className="flex justify-end gap-2">
                <Button variant="outline" onClick={() => setEditPlanOpen(false)}>Cancel</Button>
                <Button onClick={saveEditPlan}>Save Plan</Button>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>

      {/* ── DIALOG: EDIT TEMPLATE (PA-09) ── */}
      <Dialog open={editTplOpen} onOpenChange={setEditTplOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader><DialogTitle>Edit School Template</DialogTitle></DialogHeader>
          {editTplForm && (
            <div className="space-y-3">
              <Input placeholder="Name" value={editTplForm.name} onChange={(e) => setEditTplForm({ ...editTplForm, name: e.target.value })} />
              <Input placeholder="Description" value={editTplForm.description} onChange={(e) => setEditTplForm({ ...editTplForm, description: e.target.value })} />
              <Select value={editTplForm.defaultGrading} onValueChange={(v) => setEditTplForm({ ...editTplForm, defaultGrading: v })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="percentage">Percentage</SelectItem>
                  <SelectItem value="gpa">GPA</SelectItem>
                  <SelectItem value="letter">Letter</SelectItem>
                </SelectContent>
              </Select>
              <div className="space-y-1">
                <Label className="text-xs">Classes (e.g. 9-A, 10-A)</Label>
                <Input value={editTplForm.classesText} onChange={(e) => setEditTplForm({ ...editTplForm, classesText: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Subjects (Name:CODE, ...)</Label>
                <Input value={editTplForm.subjectsText} onChange={(e) => setEditTplForm({ ...editTplForm, subjectsText: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Bell Periods (Label|Start|End[|break])</Label>
                <Textarea rows={3} value={editTplForm.periodsText} onChange={(e) => setEditTplForm({ ...editTplForm, periodsText: e.target.value })} />
              </div>
              <div className="flex justify-end gap-2">
                <Button variant="outline" onClick={() => setEditTplOpen(false)}>Cancel</Button>
                <Button onClick={saveEditTemplate}>Save Template</Button>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
