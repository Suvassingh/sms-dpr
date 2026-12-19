import { useState, useEffect, useCallback } from "react";
import { DashboardLayout } from "@/components/DashboardLayout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  Settings,
  School,
  Bell,
  Shield,
  Save,
  Calendar,
  History,
  CheckCircle2,
  Plus,
  AlertTriangle,
  Search,
  RotateCcw,
  ChevronLeft,
  ChevronRight,
  Lock,
  CreditCard,
  Database,
  Upload,
  Trash2,
  LayoutTemplate,
  Sliders,
  Globe,
  Building2,
} from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import api from "@/lib/api";
import {
  BackupAndExportPanel,
  BroadcastAlertCard,
  NotificationGatewaysAndTemplatesPanel,
  PaymentGatewaySettingsPanel,
} from "@/components/settings/Phase2SettingsPanels";
import { ApiKeysAndSupportPanel, BranchManagementPanel, DomainConfigurationPanel } from "@/components/settings/Phase3SettingsPanels";

interface SessionItem {
  _id: string;
  name: string;
  startDate: string;
  endDate: string;
  isCurrent: boolean;
}

interface AuditItem {
  _id: string;
  actorName: string;
  actorRole: string;
  action: string;
  entityType: string;
  entityId: string;
  ipAddress?: string | null;
  changes?: Record<string, any>;
  createdAt: string;
}

interface UsageSummary {
  students: number;
  maxStudents: number | null;
  staff: number;
  maxStaff: number | null;
  storageUsedMb: number;
  maxStorageMb: number | null;
  planName: string;
  planCode: string | null;
  subscriptionStatus: string;
  startsAt?: string | null;
  endsAt: string | null;
  daysRemaining?: number | null;
  isExpired?: boolean;
  includedModules: string[];
  moduleOverrides?: Record<string, boolean>;
}

const AUDIT_RESOURCES: { value: string; label: string }[] = [
  { value: "all", label: "All Resources" },
  { value: "SchoolClass", label: "Class (SchoolClass)" },
  { value: "User", label: "User" },
  { value: "StudentProfile", label: "Student (StudentProfile)" },
  { value: "TeacherProfile", label: "Teacher (TeacherProfile)" },
  { value: "CustomRole", label: "Role (CustomRole)" },
  { value: "UserInvitation", label: "Invitation (UserInvitation)" },
  { value: "StudentDocument", label: "Student Document" },
  { value: "StudentTransfer", label: "Student Transfer / Promotion" },
  { value: "SchoolSettings", label: "School Settings" },
  { value: "AcademicSession", label: "Academic Session" },
  { value: "Branch", label: "Campus Branch" },
  { value: "TenantAPIKey", label: "API Key" },
  { value: "Book", label: "Library Book" },
  { value: "BookCategory", label: "Book Category" },
  { value: "BookIssue", label: "Book Issue / Return" },
  { value: "FeeStructure", label: "Fee Structure" },
  { value: "FeePayment", label: "Fee Payment" },
  { value: "Concession", label: "Fee Concession" },
  { value: "Exam", label: "Exam" },
  { value: "Result", label: "Exam Result" },
  { value: "Homework", label: "Homework" },
  { value: "Notice", label: "Notice" },
  { value: "StudyMaterial", label: "Study Material" },
  { value: "StaffProfile", label: "HR Staff Profile" },
  { value: "LeaveRequest", label: "HR Leave Request" },
  { value: "PayrollRun", label: "HR Payroll Run" },
];

export default function SettingsPage() {
  const { toast } = useToast();
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  // School Profile & Branding
  const [schoolName, setSchoolName] = useState("");
  const [schoolCode, setSchoolCode] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [address, setAddress] = useState("");
  const [website, setWebsite] = useState("");
  const [logoUrl, setLogoUrl] = useState("");
  const [logoUploading, setLogoUploading] = useState(false);
  const [primaryColor, setPrimaryColor] = useState("#F97316");
  const [secondaryColor, setSecondaryColor] = useState("#EA580C");

  // Plan & Usage & Customizations & Templates
  const [usage, setUsage] = useState<UsageSummary | null>(null);
  const [planModules, setPlanModules] = useState<string[]>([]);
  const [customizations, setCustomizations] = useState<any[]>([]);
  const [publicTemplates, setPublicTemplates] = useState<any[]>([]);
  const [selectedTemplateId, setSelectedTemplateId] = useState("");
  const [applyingTpl, setApplyingTpl] = useState(false);
  const [onboardingTemplate, setOnboardingTemplate] = useState<any>(null);
  const [subdomain, setSubdomain] = useState("");
  const [customDomain, setCustomDomain] = useState("");
  const [moduleSearch, setModuleSearch] = useState("");

  // School Settings
  const [timezone, setTimezone] = useState("Asia/Kolkata");
  const [language, setLanguage] = useState("en");
  const [gradingScale, setGradingScale] = useState("percentage");
  const [termStructure, setTermStructure] = useState("semester");
  const [currencySymbol, setCurrencySymbol] = useState("₹");
  const [dateFormat, setDateFormat] = useState("DD/MM/YYYY");
  const [attendanceLockDays, setAttendanceLockDays] = useState("7");
  const [enabledModules, setEnabledModules] = useState<Record<string, boolean>>({});
  const [notifications, setNotifications] = useState({
    emailAlerts: true,
    smsAlerts: false,
    attendanceAlerts: true,
    feeReminders: true,
    examNotifications: true,
  });

  // Sessions
  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [newSessionName, setNewSessionName] = useState("");
  const [newStart, setNewStart] = useState("");
  const [newEnd, setNewEnd] = useState("");

  // Audit Logs filters & pagination
  const [auditLogs, setAuditLogs] = useState<AuditItem[]>([]);
  const [auditLoading, setAuditLoading] = useState(false);
  const [auditActor, setAuditActor] = useState("");
  const [auditAction, setAuditAction] = useState("");
  const [auditResource, setAuditResource] = useState("all");
  const [auditStartDate, setAuditStartDate] = useState("");
  const [auditEndDate, setAuditEndDate] = useState("");
  const [auditPage, setAuditPage] = useState(1);
  const [auditTotal, setAuditTotal] = useState(0);
  const [auditTotalPages, setAuditTotalPages] = useState(1);

  const fetchAuditLogs = useCallback(
    async (
      pageNum = 1,
      overrides?: {
        actor?: string;
        action?: string;
        resource?: string;
        startDate?: string;
        endDate?: string;
      }
    ) => {
      setAuditLoading(true);
      try {
        const params = new URLSearchParams();
        params.set("page", String(pageNum));
        params.set("limit", "15");
        const actorVal = overrides?.actor !== undefined ? overrides.actor : auditActor;
        const actionVal = overrides?.action !== undefined ? overrides.action : auditAction;
        const resVal = overrides?.resource !== undefined ? overrides.resource : auditResource;
        const startVal = overrides?.startDate !== undefined ? overrides.startDate : auditStartDate;
        const endVal = overrides?.endDate !== undefined ? overrides.endDate : auditEndDate;

        if (actorVal.trim()) params.set("actor", actorVal.trim());
        if (actionVal.trim()) params.set("action", actionVal.trim());
        if (resVal && resVal !== "all") params.set("resource", resVal);
        if (startVal) params.set("startDate", startVal);
        if (endVal) params.set("endDate", endVal);

        const res = await api.get(`/audit-logs?${params.toString()}`);
        setAuditLogs(res.data?.data || []);
        setAuditTotal(res.data?.total ?? (res.data?.data?.length || 0));
        setAuditPage(res.data?.page ?? pageNum);
        setAuditTotalPages(res.data?.totalPages ?? 1);
      } catch {
        toast({ title: "Error", description: "Failed to load audit logs.", variant: "destructive" });
      } finally {
        setAuditLoading(false);
      }
    },
    [auditActor, auditAction, auditResource, auditStartDate, auditEndDate, toast]
  );

  useEffect(() => {
    Promise.all([
      api.get("/admin/profile"),
      api.get("/admin/settings"),
      api.get("/admin/sessions"),
      api.get("/school/config"),
      api.get("/public/templates").catch(() => ({ data: { data: [] } })),
    ])
      .then(([profRes, setRes, sesRes, cfgRes, tplRes]) => {
        const p = profRes.data?.data || {};
        setSchoolName(p.schoolName || "");
        setSchoolCode(p.schoolCode || "");
        setEmail(p.schoolEmail || p.email || "");
        setPhone(p.schoolPhone || p.phone || "");
        setAddress(p.schoolAddress || "");
        setWebsite(p.website || "");

        const s = setRes.data?.data || {};
        setTimezone(s.timezone || "Asia/Kolkata");
        setLanguage(s.language || "en");
        setGradingScale(s.gradingScale || "percentage");
        setTermStructure(s.termStructure || "semester");
        setCurrencySymbol(s.currencySymbol || "₹");
        setDateFormat(s.dateFormat || "DD/MM/YYYY");
        setAttendanceLockDays(String(s.attendanceLockDays ?? 7));
        if (s.enabledModules) setEnabledModules(s.enabledModules);
        if (s.notificationPrefs) setNotifications(s.notificationPrefs);

        const cfg = cfgRes.data?.data || {};
        if (cfg.logo) setLogoUrl(cfg.logo);
        if (cfg.primaryColor) setPrimaryColor(cfg.primaryColor);
        if (cfg.secondaryColor) setSecondaryColor(cfg.secondaryColor);
        if (cfg.usage) setUsage(cfg.usage);
        if (Array.isArray(cfg.includedModules)) setPlanModules(cfg.includedModules);
        if (Array.isArray(cfg.customizations)) setCustomizations(cfg.customizations);
        if (cfg.onboardingTemplate) setOnboardingTemplate(cfg.onboardingTemplate);
        if (cfg.subdomain) setSubdomain(cfg.subdomain);
        if (cfg.customDomain) setCustomDomain(cfg.customDomain);
        if (!p.schoolCode && cfg.schoolCode) setSchoolCode(cfg.schoolCode);

        setSessions(sesRes.data?.data || []);
        setPublicTemplates(tplRes?.data?.data || []);
      })
      .catch(() => {
        toast({ title: "Error", description: "Failed to load settings.", variant: "destructive" });
      })
      .finally(() => setLoading(false));

    fetchAuditLogs(1, { actor: "", action: "", resource: "all", startDate: "", endDate: "" });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSave = async () => {
    setSaving(true);
    try {
      await Promise.all([
        api.put("/admin/profile", {
          schoolName,
          schoolEmail: email,
          schoolPhone: phone,
          schoolAddress: address,
          website,
          logo: logoUrl,
        }),
        api.put("/admin/settings", {
          timezone,
          language,
          gradingScale,
          termStructure,
          currencySymbol,
          dateFormat,
          attendanceLockDays: Number(attendanceLockDays) || 7,
          enabledModules,
          notificationPrefs: notifications,
          primaryColor,
          secondaryColor,
        }),
      ]);
      window.dispatchEvent(new Event("sms:school-config-updated"));
      fetchAuditLogs(1);
      toast({ title: "Settings Saved", description: "School profile and settings saved." });
    } catch (err: any) {
      toast({
        title: "Save failed",
        description: err?.response?.data?.message || "Could not save settings.",
        variant: "destructive",
      });
    } finally {
      setSaving(false);
    }
  };

  const handleCreateSession = async () => {
    if (!newSessionName.trim() || !newStart || !newEnd) return;
    try {
      const res = await api.post("/admin/sessions", {
        name: newSessionName.trim(),
        startDate: newStart,
        endDate: newEnd,
      });
      setSessions((prev) => [res.data.data, ...prev]);
      setNewSessionName("");
      setNewStart("");
      setNewEnd("");
      fetchAuditLogs(1);
      toast({ title: "Session Created", description: "Academic session added." });
    } catch (err: any) {
      toast({
        title: "Failed",
        description: err?.response?.data?.message || "Could not create session.",
        variant: "destructive",
      });
    }
  };

  const handleActivateSession = async (id: string) => {
    try {
      await api.patch(`/admin/sessions/${id}/activate`, {});
      setSessions((prev) => prev.map((s) => ({ ...s, isCurrent: s._id === id })));
      window.dispatchEvent(new Event("sms:school-config-updated"));
      fetchAuditLogs(1);
      toast({ title: "Active Session Updated", description: "Current academic session switched." });
    } catch {
      toast({ title: "Error", description: "Could not activate session.", variant: "destructive" });
    }
  };

  const handleDeleteSession = async (id: string) => {
    try {
      await api.delete(`/admin/sessions/${id}`);
      setSessions((prev) => prev.filter((s) => s._id !== id));
      fetchAuditLogs(1);
      toast({ title: "Session Deleted" });
    } catch {
      toast({ title: "Error", description: "Could not delete session.", variant: "destructive" });
    }
  };

  const handleLogoUpload = async (file?: File) => {
    if (!file) return;
    setLogoUploading(true);
    try {
      const fd = new FormData();
      fd.append("logo", file);
      const res = await api.post("/admin/logo", fd, { headers: { "Content-Type": "multipart/form-data" } });
      setLogoUrl(res.data?.data?.logo || "");
      window.dispatchEvent(new Event("sms:school-config-updated"));
      fetchAuditLogs(1);
      toast({ title: "School Logo Uploaded" });
    } catch (err: any) {
      toast({ title: "Upload Failed", description: err?.response?.data?.message || "Could not upload logo.", variant: "destructive" });
    } finally {
      setLogoUploading(false);
    }
  };

  const handleLogoRemove = async () => {
    setLogoUploading(true);
    try {
      await api.delete("/admin/logo");
      setLogoUrl("");
      window.dispatchEvent(new Event("sms:school-config-updated"));
      fetchAuditLogs(1);
      toast({ title: "School Logo Removed" });
    } catch {
      toast({ title: "Failed to remove logo", variant: "destructive" });
    } finally {
      setLogoUploading(false);
    }
  };

  const handleApplyTemplate = async () => {
    if (!selectedTemplateId) return;
    setApplyingTpl(true);
    try {
      const res = await api.post("/tenants/apply-template", { templateId: selectedTemplateId });
      if (res.data?.data) setOnboardingTemplate(res.data.data);
      toast({ title: "Template Applied", description: res.data?.message || "Classes, subjects, and periods provisioned." });
      window.dispatchEvent(new Event("sms:school-config-updated"));
      fetchAuditLogs(1);
    } catch (err: any) {
      toast({ title: "Failed", description: err?.response?.data?.message || "Could not apply template.", variant: "destructive" });
    } finally {
      setApplyingTpl(false);
    }
  };

  const handleResetAuditFilters = () => {
    setAuditActor("");
    setAuditAction("");
    setAuditResource("all");
    setAuditStartDate("");
    setAuditEndDate("");
    fetchAuditLogs(1, { actor: "", action: "", resource: "all", startDate: "", endDate: "" });
  };

  const nearStudentLimit =
    usage?.maxStudents && usage.students / usage.maxStudents >= 0.85;
  const nearStaffLimit =
    usage?.maxStaff && usage.staff / usage.maxStaff >= 0.85;
  const subInactive =
    usage && (usage.isExpired || !["active", "trial"].includes(usage.subscriptionStatus));

  return (
    <DashboardLayout>
      <div className="space-y-6 animate-fade-in">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-foreground font-heading">Settings</h1>
            <p className="text-sm text-muted-foreground mt-1">
              Manage your school configuration, sessions, modules, and audit logs.
            </p>
          </div>
          <Button className="btn-gradient border-0 rounded-[10px] gap-2" onClick={handleSave} disabled={loading || saving}>
            <Save className="h-4 w-4" /> {saving ? "Saving..." : "Save Changes"}
          </Button>
        </div>

        {/* Subscription & Usage Limit Banner */}
        {usage && (
          <Card className={subInactive || nearStudentLimit || nearStaffLimit ? "border-amber-400 bg-amber-50/40 dark:bg-amber-950/20" : ""}>
            <CardContent className="p-4 flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  {(subInactive || nearStudentLimit || nearStaffLimit) && (
                    <AlertTriangle className="h-4 w-4 text-amber-600" />
                  )}
                  <span className="text-sm font-semibold">
                    Plan: {usage.planName}
                  </span>
                  <Badge variant={subInactive ? "destructive" : "secondary"}>
                    {usage.subscriptionStatus}
                  </Badge>
                    {usage.endsAt && (
                      <span className="text-xs text-muted-foreground">
                        · {usage.startsAt ? `${usage.startsAt} → ` : "Valid until "}
                        {usage.endsAt}
                        {typeof usage.daysRemaining === "number"
                          ? usage.daysRemaining < 0
                            ? " (Expired)"
                            : ` (${usage.daysRemaining}d left)`
                          : ""}
                      </span>
                    )}
                </div>
                <p className="text-xs text-muted-foreground">
                  {subInactive
                    ? "Your subscription is inactive or expired. Creation and module operations are restricted."
                    : nearStudentLimit || nearStaffLimit
                    ? "You are approaching your plan quota limits. Consider upgrading your subscription plan."
                    : "Tenant usage and module quotas enforced under your active subscription plan."}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-3 text-xs">
                <div className="px-3 py-1.5 rounded-md border bg-background">
                  <span className="text-muted-foreground">Students:</span>{" "}
                  <span className="font-semibold">
                    {usage.students} / {usage.maxStudents ?? "∞"}
                  </span>
                </div>
                <div className="px-3 py-1.5 rounded-md border bg-background">
                  <span className="text-muted-foreground">Staff:</span>{" "}
                  <span className="font-semibold">
                    {usage.staff} / {usage.maxStaff ?? "∞"}
                  </span>
                </div>
                <div className="px-3 py-1.5 rounded-md border bg-background">
                  <span className="text-muted-foreground">Storage:</span>{" "}
                  <span className="font-semibold">
                    {usage.storageUsedMb} MB / {usage.maxStorageMb ? `${usage.maxStorageMb} MB` : "∞"}
                  </span>
                </div>
              </div>
            </CardContent>
          </Card>
        )}

        {/* Tenant Configuration Quick Strip (MT-03) */}
        <div className="flex flex-wrap gap-2 text-xs">
          {schoolCode && <Badge variant="outline">School Code: {schoolCode}</Badge>}
          {subdomain && <Badge variant="outline">Subdomain: {subdomain}</Badge>}
          {customDomain && <Badge variant="outline">Domain: {customDomain}</Badge>}
          {onboardingTemplate?.templateName && <Badge variant="outline">Blueprint: {onboardingTemplate.templateName}</Badge>}
          <Badge variant="outline">Timezone: {timezone}</Badge>
          <Badge variant="outline">Language: {language.toUpperCase()}</Badge>
          <Badge variant="outline">Date: {dateFormat}</Badge>
          <Badge variant="outline">Currency: {currencySymbol}</Badge>
        </div>

        <Tabs defaultValue="school" className="space-y-4">
          <TabsList className="flex-wrap h-auto">
            <TabsTrigger value="school" className="gap-1.5"><School className="h-3.5 w-3.5" /> School Profile</TabsTrigger>
            <TabsTrigger value="domains" className="gap-1.5"><Globe className="h-3.5 w-3.5" /> Domains & Branches</TabsTrigger>
            <TabsTrigger value="academic" className="gap-1.5"><Settings className="h-3.5 w-3.5" /> Academic & Localization</TabsTrigger>
            <TabsTrigger value="sessions" className="gap-1.5"><Calendar className="h-3.5 w-3.5" /> Sessions</TabsTrigger>
            <TabsTrigger value="modules" className="gap-1.5"><Shield className="h-3.5 w-3.5" /> Modules</TabsTrigger>
            <TabsTrigger value="notifications" className="gap-1.5"><Bell className="h-3.5 w-3.5" /> Notifications & Templates</TabsTrigger>
            <TabsTrigger value="payments" className="gap-1.5"><CreditCard className="h-3.5 w-3.5" /> Payment Gateway</TabsTrigger>
            <TabsTrigger value="backup" className="gap-1.5"><Database className="h-3.5 w-3.5" /> Backup & Export</TabsTrigger>
            <TabsTrigger value="api" className="gap-1.5"><Shield className="h-3.5 w-3.5" /> API & Support</TabsTrigger>
            <TabsTrigger value="audit" className="gap-1.5"><History className="h-3.5 w-3.5" /> Audit Logs</TabsTrigger>
          </TabsList>

          <TabsContent value="school" className="space-y-4">
            <Card className="hover-lift">
              <CardHeader>
                <CardTitle className="text-base font-semibold flex items-center gap-2">
                  <div className="h-8 w-8 rounded-lg orange-icon-bg flex items-center justify-center"><School className="h-4 w-4 text-primary" /></div>
                  School Information & Branding
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-6">
                {/* Logo Upload & Preview (TC-02) */}
                <div className="flex flex-col sm:flex-row sm:items-center gap-4 p-4 rounded-xl border bg-muted/20">
                  <div className="h-20 w-20 rounded-xl border bg-white flex items-center justify-center overflow-hidden shrink-0">
                    {logoUrl ? (
                      <img src={logoUrl} alt="School Logo" className="h-full w-full object-contain" />
                    ) : (
                      <School className="h-8 w-8 text-muted-foreground/40" />
                    )}
                  </div>
                  <div className="flex-1 space-y-2">
                    <Label className="text-sm font-medium">School Logo Branding</Label>
                    <div className="flex flex-wrap items-center gap-2">
                      <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border bg-background text-xs font-medium cursor-pointer hover:bg-secondary">
                        <Upload className="h-3.5 w-3.5" />
                        {logoUploading ? "Uploading..." : "Upload Logo Image"}
                        <input
                          type="file"
                          accept="image/*"
                          className="hidden"
                          disabled={logoUploading}
                          onChange={(e) => handleLogoUpload(e.target.files?.[0])}
                        />
                      </label>
                      {logoUrl && (
                        <Button type="button" size="sm" variant="outline" className="gap-1 text-destructive" onClick={handleLogoRemove} disabled={logoUploading}>
                          <Trash2 className="h-3.5 w-3.5" /> Remove Logo
                        </Button>
                      )}
                    </div>
                    <Input
                      placeholder="Or paste external logo URL..."
                      value={logoUrl}
                      onChange={(e) => setLogoUrl(e.target.value)}
                      className="text-xs h-8"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="space-y-2">
                    <Label>School Name</Label>
                    <Input value={schoolName} onChange={(e) => setSchoolName(e.target.value)} />
                  </div>
                  <div className="space-y-2">
                    <Label>School Email</Label>
                    <Input value={email} onChange={(e) => setEmail(e.target.value)} />
                  </div>
                  <div className="space-y-2">
                    <Label>Phone</Label>
                    <Input value={phone} onChange={(e) => setPhone(e.target.value)} />
                  </div>
                  <div className="space-y-2">
                    <Label>Website</Label>
                    <Input placeholder="https://yourschool.edu" value={website} onChange={(e) => setWebsite(e.target.value)} />
                  </div>
                  <div className="space-y-2 md:col-span-2">
                    <Label>Address</Label>
                    <Input value={address} onChange={(e) => setAddress(e.target.value)} />
                  </div>
                  <div className="space-y-2">
                    <Label>Brand Primary Color</Label>
                    <Input type="color" value={primaryColor} onChange={(e) => setPrimaryColor(e.target.value)} className="h-10 w-24 p-1" />
                  </div>
                  <div className="space-y-2">
                    <Label>Brand Secondary Color</Label>
                    <Input type="color" value={secondaryColor} onChange={(e) => setSecondaryColor(e.target.value)} className="h-10 w-24 p-1" />
                  </div>
                </div>
              </CardContent>
            </Card>

            {customizations.length > 0 && (
              <Card>
                <CardHeader>
                  <CardTitle className="text-base font-semibold flex items-center gap-2">
                    <Sliders className="h-4 w-4 text-primary" /> Approved Platform Customizations
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-2">
                  {customizations.map((c) => (
                    <div key={c._id} className="p-3 rounded border text-xs space-y-1">
                      <span className="font-mono font-semibold">{c.key}</span>
                      <pre className="p-2 rounded bg-muted/40 font-mono text-[11px] overflow-x-auto">
                        {JSON.stringify(c.config || {}, null, 2)}
                      </pre>
                    </div>
                  ))}
                </CardContent>
              </Card>
            )}
          </TabsContent>

          <TabsContent value="domains" className="space-y-4">
            <DomainConfigurationPanel />
            <BranchManagementPanel />
          </TabsContent>

          <TabsContent value="academic" className="space-y-4">
            <Card className="hover-lift">
              <CardHeader>
                <CardTitle className="text-base font-semibold flex items-center gap-2">
                  <div className="h-8 w-8 rounded-lg orange-icon-bg flex items-center justify-center"><Settings className="h-4 w-4 text-primary" /></div>
                  Academic & Localization Rules
                </CardTitle>
              </CardHeader>
              <CardContent className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label>Timezone</Label>
                  <Select value={timezone} onValueChange={setTimezone}>
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="Asia/Kathmandu">Asia/Kathmandu (UTC+05:45)</SelectItem>
                      <SelectItem value="Asia/Kolkata">Asia/Kolkata (UTC+05:30)</SelectItem>
                      <SelectItem value="UTC">UTC</SelectItem>
                      <SelectItem value="Asia/Dubai">Asia/Dubai (UTC+04:00)</SelectItem>
                      <SelectItem value="Asia/Singapore">Asia/Singapore (UTC+08:00)</SelectItem>
                      <SelectItem value="Europe/London">Europe/London</SelectItem>
                      <SelectItem value="America/New_York">America/New_York</SelectItem>
                      <SelectItem value="Australia/Sydney">Australia/Sydney</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label>Language</Label>
                  <Select value={language} onValueChange={setLanguage}>
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="en">English (en)</SelectItem>
                      <SelectItem value="ne">Nepali (ne)</SelectItem>
                      <SelectItem value="hi">Hindi (hi)</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label>Grading Scale</Label>
                  <Select value={gradingScale} onValueChange={setGradingScale}>
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="percentage">Percentage (0-100%)</SelectItem>
                      <SelectItem value="gpa">GPA (0-10.0)</SelectItem>
                      <SelectItem value="letter">Letter Grade (A+-F)</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label>Term Structure</Label>
                  <Select value={termStructure} onValueChange={setTermStructure}>
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="semester">Semester (2 terms)</SelectItem>
                      <SelectItem value="trimester">Trimester (3 terms)</SelectItem>
                      <SelectItem value="quarterly">Quarterly (4 terms)</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label>Currency Symbol</Label>
                  <Input value={currencySymbol} onChange={(e) => setCurrencySymbol(e.target.value)} />
                </div>
                <div className="space-y-2">
                  <Label>Date Format</Label>
                  <Select value={dateFormat} onValueChange={setDateFormat}>
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="DD/MM/YYYY">DD/MM/YYYY</SelectItem>
                      <SelectItem value="MM/DD/YYYY">MM/DD/YYYY</SelectItem>
                      <SelectItem value="YYYY-MM-DD">YYYY-MM-DD</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label>Attendance Edit Lock (Days)</Label>
                  <Input type="number" min={0} value={attendanceLockDays} onChange={(e) => setAttendanceLockDays(e.target.value)} />
                </div>
              </CardContent>
            </Card>

            {publicTemplates.length > 0 && (
              <Card>
                <CardHeader className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <CardTitle className="text-base font-semibold flex items-center gap-2">
                    <LayoutTemplate className="h-4 w-4 text-primary" /> Apply School Blueprint Template
                  </CardTitle>
                  {onboardingTemplate?.templateName && (
                    <Badge variant="secondary" className="text-xs">
                      Current Blueprint: {onboardingTemplate.templateName}
                    </Badge>
                  )}
                </CardHeader>
                <CardContent className="space-y-3">
                  <div className="flex flex-col sm:flex-row gap-3 items-start sm:items-center">
                    <Select value={selectedTemplateId} onValueChange={setSelectedTemplateId}>
                      <SelectTrigger className="w-full sm:w-96"><SelectValue placeholder="Choose a template..." /></SelectTrigger>
                      <SelectContent>
                        {publicTemplates.map((tp) => (
                          <SelectItem key={tp._id} value={tp._id}>
                            {tp.name} ({(tp.defaultClasses || []).length} classes, {(tp.defaultSubjects || []).length} subjects)
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                    <Button variant="outline" onClick={handleApplyTemplate} disabled={!selectedTemplateId || applyingTpl}>
                      {applyingTpl ? "Applying..." : "Apply Blueprint"}
                    </Button>
                  </div>
                  {selectedTemplateId && (() => {
                    const tpl = publicTemplates.find((x) => x._id === selectedTemplateId);
                    if (!tpl) return null;
                    return (
                      <div className="p-3 rounded-lg border bg-muted/20 text-xs space-y-1">
                        <div className="font-medium">{tpl.description || tpl.name}</div>
                        <div className="text-muted-foreground">
                          Provisioned setup: {(tpl.defaultClasses || []).length} classes · {(tpl.defaultSubjects || []).length} subjects · {(tpl.defaultPeriods || []).length} bell periods · Grading: <span className="uppercase">{tpl.defaultGrading}</span>
                        </div>
                      </div>
                    );
                  })()}
                </CardContent>
              </Card>
            )}
          </TabsContent>

          <TabsContent value="sessions">
            <Card className="hover-lift">
              <CardHeader>
                <CardTitle className="text-base font-semibold">Academic Sessions</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
                  <Input placeholder="e.g. 2027-2028" value={newSessionName} onChange={(e) => setNewSessionName(e.target.value)} />
                  <Input type="date" value={newStart} onChange={(e) => setNewStart(e.target.value)} />
                  <Input type="date" value={newEnd} onChange={(e) => setNewEnd(e.target.value)} />
                  <Button variant="outline" onClick={handleCreateSession} className="gap-1.5">
                    <Plus className="h-4 w-4" /> Add Session
                  </Button>
                </div>
                <div className="space-y-2">
                  {sessions.map((s) => (
                    <div key={s._id} className="flex items-center justify-between p-3 rounded-lg border border-border">
                      <div>
                        <p className="text-sm font-medium">{s.name}</p>
                        <p className="text-xs text-muted-foreground">{s.startDate} → {s.endDate}</p>
                      </div>
                      {s.isCurrent ? (
                        <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-600">
                          <CheckCircle2 className="h-4 w-4" /> Active
                        </span>
                      ) : (
                        <div className="flex items-center gap-2">
                          <Button size="sm" variant="outline" onClick={() => handleActivateSession(s._id)}>
                            Set Active
                          </Button>
                          <Button size="sm" variant="ghost" className="text-destructive" onClick={() => handleDeleteSession(s._id)}>
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="modules">
            <Card className="hover-lift">
              <CardHeader className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <CardTitle className="text-base font-semibold">Enabled School Modules</CardTitle>
                <div className="flex flex-wrap items-center gap-2">
                  <Input
                    placeholder="Filter modules..."
                    className="w-44 h-8 text-xs"
                    value={moduleSearch}
                    onChange={(e) => setModuleSearch(e.target.value)}
                  />
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      const next: Record<string, boolean> = { ...enabledModules };
                      Object.keys(next).forEach((k) => {
                        const locked = planModules.length > 0 && !planModules.includes(k);
                        if (!locked) next[k] = true;
                      });
                      setEnabledModules(next);
                    }}
                  >
                    Enable All Available
                  </Button>
                  <Button size="sm" onClick={handleSave} disabled={saving}>
                    Save Module Access
                  </Button>
                </div>
              </CardHeader>
              <CardContent className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {Object.entries(enabledModules)
                  .filter(([k]) => !moduleSearch.trim() || k.toLowerCase().includes(moduleSearch.toLowerCase()))
                  .map(([key, enabled]) => {
                    const ov = usage?.moduleOverrides?.[key];
                    const lockedByPlan = ov === false || (ov !== true && planModules.length > 0 && !planModules.includes(key));
                    const isActive = lockedByPlan ? false : enabled;
                    return (
                      <div key={key} className="flex items-center justify-between p-3 rounded-lg border border-border">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-medium capitalize">{key}</span>
                          {ov !== undefined && (
                            <Badge variant="outline" className="text-[10px]">
                              Platform Override
                            </Badge>
                          )}
                          {lockedByPlan ? (
                            <Badge variant="outline" className="text-[10px] gap-1 text-muted-foreground">
                              <Lock className="h-2.5 w-2.5" /> Locked by Plan
                            </Badge>
                          ) : (
                            <Badge variant={isActive ? "secondary" : "outline"} className="text-[10px]">
                              {isActive ? "Enabled" : "Disabled"}
                            </Badge>
                          )}
                        </div>
                        <Switch
                          checked={isActive}
                          disabled={lockedByPlan}
                          onCheckedChange={(v) => setEnabledModules((prev) => ({ ...prev, [key]: v }))}
                        />
                      </div>
                    );
                  })}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="notifications" className="space-y-4">
            <Card className="hover-lift">
              <CardHeader>
                <CardTitle className="text-base font-semibold flex items-center gap-2">
                  <div className="h-8 w-8 rounded-lg orange-icon-bg flex items-center justify-center"><Bell className="h-4 w-4 text-primary" /></div>
                  Notification Preferences (Click "Save Changes" above after toggling)
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-5">
                {[
                  { key: "emailAlerts", label: "Email Alerts", desc: "Dispatch notifications via email" },
                  { key: "smsAlerts", label: "SMS Alerts", desc: "Dispatch notifications via SMS gateway" },
                  { key: "attendanceAlerts", label: "Attendance Absence Alerts", desc: "Notify parents & students automatically on absence" },
                  { key: "feeReminders", label: "Fee & Receipt Alerts", desc: "Send fee reminders and online payment receipts" },
                  { key: "examNotifications", label: "Exam & Result Notifications", desc: "Notify students and parents about exams & results" },
                ].map((item) => (
                  <div key={item.key} className="flex items-center justify-between py-2 border-b border-border last:border-0">
                    <div>
                      <p className="text-sm font-medium text-foreground">{item.label}</p>
                      <p className="text-xs text-muted-foreground">{item.desc}</p>
                    </div>
                    <Switch
                      checked={notifications[item.key as keyof typeof notifications]}
                      onCheckedChange={(v) => setNotifications((p) => ({ ...p, [item.key]: v }))}
                    />
                  </div>
                ))}
              </CardContent>
            </Card>

            <BroadcastAlertCard />
            <NotificationGatewaysAndTemplatesPanel />
          </TabsContent>

          <TabsContent value="payments">
            <PaymentGatewaySettingsPanel />
          </TabsContent>

          <TabsContent value="backup">
            <BackupAndExportPanel />
          </TabsContent>

          <TabsContent value="api">
            <ApiKeysAndSupportPanel />
          </TabsContent>

          <TabsContent value="audit">
            <Card className="hover-lift">
              <CardHeader className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <CardTitle className="text-base font-semibold">
                  Tenant Audit Logs ({auditTotal})
                </CardTitle>
                <div className="flex items-center gap-2">
                  <Button size="sm" variant="outline" onClick={() => fetchAuditLogs(1)} className="gap-1.5">
                    <Search className="h-3.5 w-3.5" /> Apply Filters
                  </Button>
                  <Button size="sm" variant="ghost" onClick={handleResetAuditFilters} className="gap-1.5">
                    <RotateCcw className="h-3.5 w-3.5" /> Reset
                  </Button>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                {/* Filter Bar */}
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
                  <div className="space-y-1">
                    <Label className="text-xs text-muted-foreground">User / Role</Label>
                    <Input
                      placeholder="e.g. Admin or teacher..."
                      value={auditActor}
                      onChange={(e) => setAuditActor(e.target.value)}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label className="text-xs text-muted-foreground">Action</Label>
                    <Input
                      placeholder="e.g. created, deleted..."
                      value={auditAction}
                      onChange={(e) => setAuditAction(e.target.value)}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label className="text-xs text-muted-foreground">Resource / Module</Label>
                    <Select value={auditResource} onValueChange={setAuditResource}>
                      <SelectTrigger>
                        <SelectValue placeholder="All Resources" />
                      </SelectTrigger>
                      <SelectContent>
                        {AUDIT_RESOURCES.map((r) => (
                          <SelectItem key={r.value} value={r.value}>
                            {r.label}
                          </SelectItem>
                        ))}
                        {Array.from(new Set(auditLogs.map((a) => a.entityType)))
                          .filter(
                            (et) =>
                              et && !AUDIT_RESOURCES.some((r) => r.value.toLowerCase() === et.toLowerCase())
                          )
                          .map((et) => (
                            <SelectItem key={et} value={et}>
                              {et}
                            </SelectItem>
                          ))}
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="space-y-1">
                    <Label className="text-xs text-muted-foreground">Start Date (From)</Label>
                    <Input
                      type="date"
                      value={auditStartDate}
                      onChange={(e) => setAuditStartDate(e.target.value)}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label className="text-xs text-muted-foreground">End Date (To)</Label>
                    <Input
                      type="date"
                      value={auditEndDate}
                      onChange={(e) => setAuditEndDate(e.target.value)}
                    />
                  </div>
                </div>

                {/* Paginated Table */}
                <div className="rounded-md border">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Timestamp</TableHead>
                        <TableHead>User</TableHead>
                        <TableHead>Action</TableHead>
                        <TableHead>Resource</TableHead>
                        <TableHead>Details</TableHead>
                        <TableHead>IP</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {auditLoading ? (
                        <TableRow>
                          <TableCell colSpan={6} className="text-center py-8 text-muted-foreground">
                            Loading audit logs...
                          </TableCell>
                        </TableRow>
                      ) : auditLogs.length === 0 ? (
                        <TableRow>
                          <TableCell colSpan={6} className="text-center py-8 text-muted-foreground">
                            No audit events matching your filters.
                          </TableCell>
                        </TableRow>
                      ) : (
                        auditLogs.map((a) => {
                          const metaEntries = Object.entries(a.changes || {}).slice(0, 3);
                          return (
                            <TableRow key={a._id}>
                              <TableCell className="text-xs whitespace-nowrap text-muted-foreground">
                                {a.createdAt ? new Date(a.createdAt).toLocaleString() : "—"}
                              </TableCell>
                              <TableCell className="text-xs">
                                <div className="font-medium">{a.actorName || "System"}</div>
                                {a.actorRole && (
                                  <span className="text-[10px] text-muted-foreground uppercase">
                                    {a.actorRole}
                                  </span>
                                )}
                              </TableCell>
                              <TableCell>
                                <Badge variant="secondary" className="text-xs font-mono">
                                  {a.action}
                                </Badge>
                              </TableCell>
                              <TableCell className="text-xs">
                                <div className="font-medium">{a.entityType}</div>
                                {a.entityId && (
                                  <div className="text-[10px] font-mono text-muted-foreground truncate max-w-[110px]">
                                    {a.entityId}
                                  </div>
                                )}
                              </TableCell>
                              <TableCell className="text-xs text-muted-foreground max-w-[240px] truncate">
                                {metaEntries.length === 0
                                  ? "—"
                                  : metaEntries.map(([k, v]) => `${k}: ${JSON.stringify(v)}`).join(", ")}
                              </TableCell>
                              <TableCell className="text-xs font-mono text-muted-foreground">
                                {a.ipAddress || "—"}
                              </TableCell>
                            </TableRow>
                          );
                        })
                      )}
                    </TableBody>
                  </Table>
                </div>

                {/* Pagination */}
                <div className="flex items-center justify-between text-xs text-muted-foreground">
                  <span>
                    Page {auditPage} of {auditTotalPages} · {auditTotal} total event(s)
                  </span>
                  <div className="flex items-center gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={auditPage <= 1 || auditLoading}
                      onClick={() => fetchAuditLogs(auditPage - 1)}
                    >
                      <ChevronLeft className="h-3.5 w-3.5 mr-1" /> Previous
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={auditPage >= auditTotalPages || auditLoading}
                      onClick={() => fetchAuditLogs(auditPage + 1)}
                    >
                      Next <ChevronRight className="h-3.5 w-3.5 ml-1" />
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </DashboardLayout>
  );
}
