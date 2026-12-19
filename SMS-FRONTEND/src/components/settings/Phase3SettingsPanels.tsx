import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Switch } from "@/components/ui/switch";
import {
  Dialog,
  DialogContent,
  DialogFooter,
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
  Building2,
  CheckCircle2,
  Copy,
  Edit,
  ExternalLink,
  Globe,
  Key,
  LifeBuoy,
  Play,
  Plus,
  RefreshCw,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { toast } from "sonner";
import api from "@/lib/api";

// ── TC-03: Domain Configuration Panel ─────────────────────────────────────
export function DomainConfigurationPanel({ onUpdated }: { onUpdated?: () => void }) {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [subdomain, setSubdomain] = useState("");
  const [customDomain, setCustomDomain] = useState("");
  const [domainInfo, setDomainInfo] = useState<any>(null);

  const loadDomain = () => {
    setLoading(true);
    api
      .get("/admin/domain")
      .then((res) => {
        const d = res.data?.data || {};
        setDomainInfo(d);
        setSubdomain(d.subdomain || "");
        setCustomDomain(d.customDomain || "");
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadDomain();
  }, []);

  const handleSave = async () => {
    setSaving(true);
    try {
      const res = await api.put("/admin/domain", {
        subdomain: subdomain.trim(),
        customDomain: customDomain.trim(),
      });
      setDomainInfo(res.data?.data || {});
      toast.success("Domain configuration saved.");
      window.dispatchEvent(new Event("sms:school-config-updated"));
      onUpdated?.();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to update domain configuration.");
    } finally {
      setSaving(false);
    }
  };

  const handleVerify = async (confirmDns = false) => {
    setVerifying(true);
    try {
      const res = await api.post("/admin/domain/verify", confirmDns ? { confirmDns: true } : {});
      setDomainInfo(res.data?.data || {});
      const ok = res.data?.data?.verified;
      if (ok) {
        toast.success(res.data?.message || "Domain verified!");
      } else {
        toast.warning(res.data?.message || "DNS verification still pending.");
      }
      window.dispatchEvent(new Event("sms:school-config-updated"));
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Verification failed.");
    } finally {
      setVerifying(false);
    }
  };

  const copyText = (val: string, label: string) => {
    navigator.clipboard.writeText(val);
    toast.success(`${label} copied.`);
  };

  const previewUrl = domainInfo?.subdomain
    ? `${window.location.origin}/login?school=${domainInfo.subdomain}`
    : "";

  return (
    <Card className="hover-lift">
      <CardHeader className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <CardTitle className="text-base font-semibold flex items-center gap-2">
          <div className="h-8 w-8 rounded-lg orange-icon-bg flex items-center justify-center">
            <Globe className="h-4 w-4 text-primary" />
          </div>
          Domain & Branded Portal Configuration
        </CardTitle>
        <div className="flex items-center gap-2">
          {domainInfo?.customDomain && (
            <Badge variant={domainInfo.customDomainVerified ? "default" : "secondary"}>
              {domainInfo.customDomainVerified ? "Custom Domain Verified" : "DNS Verification Pending"}
            </Badge>
          )}
          <Button size="sm" onClick={handleSave} disabled={loading || saving}>
            {saving ? "Saving..." : "Save Domain Settings"}
          </Button>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <Label className="text-xs font-medium">School Subdomain</Label>
            <div className="flex items-center gap-2">
              <Input
                placeholder="e.g. greenvalley"
                value={subdomain}
                onChange={(e) => setSubdomain(e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, ""))}
              />
              <span className="text-xs text-muted-foreground whitespace-nowrap">
                .{domainInfo?.platformBaseDomain || "sajilopathshala.com"}
              </span>
            </div>
            <p className="text-[11px] text-muted-foreground">
              Lowercase letters, numbers, and hyphens (3–63 characters).
            </p>
            {previewUrl && (
              <div className="flex flex-wrap items-center gap-2 pt-1 text-xs">
                <a
                  href={previewUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="text-primary hover:underline inline-flex items-center gap-1 font-medium"
                >
                  <ExternalLink className="h-3 w-3" /> Open Branded Login
                </a>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  className="h-6 px-2 text-xs gap-1"
                  onClick={() => copyText(previewUrl, "Branded login link")}
                >
                  <Copy className="h-3 w-3" /> Copy Link
                </Button>
              </div>
            )}
          </div>

          <div className="space-y-1.5">
            <Label className="text-xs font-medium">Custom Domain (Optional)</Label>
            <div className="flex items-center gap-2">
              <Input
                placeholder="e.g. portal.yourschool.edu"
                value={customDomain}
                onChange={(e) => setCustomDomain(e.target.value)}
              />
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={verifying || !domainInfo?.customDomain}
                onClick={() => handleVerify(false)}
                className="shrink-0 gap-1"
              >
                <ShieldCheck className="h-3.5 w-3.5" />
                {verifying ? "Checking..." : "Check DNS"}
              </Button>
            </div>
            <p className="text-[11px] text-muted-foreground">
              Save your custom domain, point CNAME & TXT records below, then run DNS verification.
            </p>
          </div>
        </div>

        {(domainInfo?.customDomain || customDomain.trim()) && (
          <div className="rounded-lg border bg-muted/30 p-3 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold">DNS Records Required for Custom Domain</span>
              {domainInfo?.customDomain && !domainInfo?.customDomainVerified && (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  className="h-7 text-xs"
                  disabled={verifying}
                  onClick={() => handleVerify(true)}
                >
                  Mark DNS Verified
                </Button>
              )}
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs">
              {(domainInfo?.dnsRecords || []).map((rec: any, i: number) => (
                <div key={i} className="p-2 rounded border bg-background flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <div className="font-mono font-semibold">{rec.type} · {rec.host}</div>
                    <div className="font-mono text-[11px] text-muted-foreground truncate">{rec.value}</div>
                  </div>
                  <Button
                    type="button"
                    size="icon"
                    variant="ghost"
                    className="h-7 w-7 shrink-0"
                    onClick={() => copyText(rec.value, `${rec.type} value`)}
                  >
                    <Copy className="h-3.5 w-3.5" />
                  </Button>
                </div>
              ))}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

// ── TC-07: Branch Management Panel ────────────────────────────────────────
const EMPTY_BRANCH_FORM = {
  id: "",
  name: "",
  code: "",
  principalName: "",
  email: "",
  phone: "",
  address: "",
  isMain: false,
  isActive: true,
};

export function BranchManagementPanel() {
  const [branches, setBranches] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState(EMPTY_BRANCH_FORM);

  const loadBranches = () => {
    setLoading(true);
    api
      .get("/admin/branches")
      .then((res) => setBranches(res.data?.data || []))
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadBranches();
  }, []);

  const openCreate = () => {
    setForm({ ...EMPTY_BRANCH_FORM, isMain: branches.length === 0 });
    setModalOpen(true);
  };

  const openEdit = (b: any) => {
    setForm({
      id: b._id,
      name: b.name || "",
      code: b.code || "",
      principalName: b.principalName || "",
      email: b.email || "",
      phone: b.phone || "",
      address: b.address || "",
      isMain: !!b.isMain,
      isActive: b.isActive !== false,
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.name.trim()) {
      toast.error("Branch name is required.");
      return;
    }
    setSaving(true);
    try {
      const payload = {
        name: form.name.trim(),
        code: form.code.trim(),
        principalName: form.principalName.trim(),
        email: form.email.trim(),
        phone: form.phone.trim(),
        address: form.address.trim(),
        isMain: form.isMain,
        isActive: form.isActive,
      };
      if (form.id) {
        await api.put(`/admin/branches/${form.id}`, payload);
        toast.success("Branch updated.");
      } else {
        await api.post("/admin/branches", payload);
        toast.success("Branch created.");
      }
      setModalOpen(false);
      loadBranches();
      window.dispatchEvent(new Event("sms:school-config-updated"));
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to save branch.");
    } finally {
      setSaving(false);
    }
  };

  const setAsMain = async (b: any) => {
    try {
      await api.patch(`/admin/branches/${b._id}`, { isMain: true });
      toast.success(`${b.name} set as Main Campus.`);
      loadBranches();
      window.dispatchEvent(new Event("sms:school-config-updated"));
    } catch {
      toast.error("Failed to set main branch.");
    }
  };

  const toggleActive = async (b: any) => {
    try {
      await api.patch(`/admin/branches/${b._id}`, { isActive: !(b.isActive !== false) });
      loadBranches();
      window.dispatchEvent(new Event("sms:school-config-updated"));
    } catch {
      toast.error("Failed to update branch status.");
    }
  };

  const deleteBranch = async (id: string) => {
    try {
      await api.delete(`/admin/branches/${id}`);
      toast.success("Branch deleted.");
      loadBranches();
      window.dispatchEvent(new Event("sms:school-config-updated"));
    } catch {
      toast.error("Failed to delete branch.");
    }
  };

  const mainBranch = branches.find((b) => b.isMain);
  const totalBranchStudents = branches.reduce((acc, b) => acc + (b.studentCount || 0), 0);
  const totalBranchStaff = branches.reduce((acc, b) => acc + (b.userCount || 0), 0);

  return (
    <Card className="hover-lift">
      <CardHeader className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <CardTitle className="text-base font-semibold flex items-center gap-2">
            <div className="h-8 w-8 rounded-lg orange-icon-bg flex items-center justify-center">
              <Building2 className="h-4 w-4 text-primary" />
            </div>
            Campus Branches ({branches.length})
          </CardTitle>
          <p className="text-xs text-muted-foreground mt-1">
            Create multiple school campuses and restrict staff, classes, and students by branch.
          </p>
        </div>
        <Button size="sm" onClick={openCreate} className="gap-1.5">
          <Plus className="h-4 w-4" /> Add Branch
        </Button>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          <div className="p-3 rounded-lg border bg-muted/20">
            <div className="text-muted-foreground">Total Branches</div>
            <div className="text-lg font-bold">{branches.length}</div>
          </div>
          <div className="p-3 rounded-lg border bg-muted/20">
            <div className="text-muted-foreground">Main Campus</div>
            <div className="text-sm font-semibold truncate">{mainBranch?.name || "—"}</div>
          </div>
          <div className="p-3 rounded-lg border bg-muted/20">
            <div className="text-muted-foreground">Assigned Users</div>
            <div className="text-lg font-bold">{totalBranchStaff}</div>
          </div>
          <div className="p-3 rounded-lg border bg-muted/20">
            <div className="text-muted-foreground">Assigned Students</div>
            <div className="text-lg font-bold">{totalBranchStudents}</div>
          </div>
        </div>

        {loading ? (
          <p className="text-xs text-muted-foreground py-4">Loading branches...</p>
        ) : branches.length === 0 ? (
          <p className="text-xs text-muted-foreground py-4">
            No branches configured yet. Add your Main Campus to enable multi-branch filtering and access scoping.
          </p>
        ) : (
          <div className="space-y-2.5">
            {branches.map((b) => (
              <div
                key={b._id}
                className="flex flex-col md:flex-row md:items-center justify-between gap-3 p-3.5 rounded-xl border bg-background"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-sm">{b.name}</span>
                    {b.code && <Badge variant="outline" className="font-mono text-[10px]">{b.code}</Badge>}
                    {b.isMain && <Badge className="text-[10px]">Main Campus</Badge>}
                    <Badge variant={b.isActive !== false ? "secondary" : "destructive"} className="text-[10px]">
                      {b.isActive !== false ? "Active" : "Inactive"}
                    </Badge>
                  </div>
                  <div className="text-xs text-muted-foreground flex flex-wrap gap-x-3 gap-y-0.5">
                    {b.principalName && <span>Head: {b.principalName}</span>}
                    {b.phone && <span>Phone: {b.phone}</span>}
                    {b.email && <span>Email: {b.email}</span>}
                    {b.address && <span>Address: {b.address}</span>}
                  </div>
                  <div className="flex flex-wrap gap-2 text-[11px] text-muted-foreground pt-0.5">
                    <span>{b.userCount || 0} users</span>
                    <span>· {b.studentCount || 0} students</span>
                    <span>· {b.teacherCount || 0} teachers</span>
                    <span>· {b.classCount || 0} classes</span>
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Switch checked={b.isActive !== false} onCheckedChange={() => toggleActive(b)} />
                  {!b.isMain && (
                    <Button size="sm" variant="outline" className="h-7 text-xs" onClick={() => setAsMain(b)}>
                      Set Main
                    </Button>
                  )}
                  <Button size="icon" variant="ghost" className="h-8 w-8" onClick={() => openEdit(b)}>
                    <Edit className="h-3.5 w-3.5" />
                  </Button>
                  <Button size="icon" variant="ghost" className="h-8 w-8 text-destructive" onClick={() => deleteBranch(b._id)}>
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </CardContent>

      <Dialog open={modalOpen} onOpenChange={setModalOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>{form.id ? "Edit Campus Branch" : "Add Campus Branch"}</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleSave} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label className="text-xs">Branch Name *</Label>
                <Input
                  placeholder="e.g. North Campus"
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  required
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Code (auto if blank)</Label>
                <Input
                  placeholder="e.g. BR-01"
                  value={form.code}
                  onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })}
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label className="text-xs">Campus Head / Principal</Label>
                <Input
                  placeholder="Full name"
                  value={form.principalName}
                  onChange={(e) => setForm({ ...form, principalName: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Phone</Label>
                <Input
                  placeholder="+977 ..."
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                />
              </div>
            </div>
            <div className="space-y-1">
              <Label className="text-xs">Branch Email</Label>
              <Input
                type="email"
                placeholder="north@school.edu"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
              />
            </div>
            <div className="space-y-1">
              <Label className="text-xs">Address</Label>
              <Input
                placeholder="Campus street address"
                value={form.address}
                onChange={(e) => setForm({ ...form, address: e.target.value })}
              />
            </div>
            <div className="flex items-center justify-between pt-1">
              <label className="flex items-center gap-2 text-xs font-medium">
                <Switch checked={form.isMain} onCheckedChange={(v) => setForm({ ...form, isMain: v })} />
                Main Campus
              </label>
              <label className="flex items-center gap-2 text-xs font-medium">
                <Switch checked={form.isActive} onCheckedChange={(v) => setForm({ ...form, isActive: v })} />
                Active
              </label>
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={saving}>{saving ? "Saving..." : form.id ? "Save Changes" : "Create Branch"}</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </Card>
  );
}

// ── SS-07: API Key Management + Integrations + Support Tickets Panel ──────
const DEFAULT_SCOPES = [
  { key: "students:read", label: "Students (Read)" },
  { key: "teachers:read", label: "Teachers (Read)" },
  { key: "classes:read", label: "Classes (Read)" },
  { key: "attendance:read", label: "Attendance (Read)" },
  { key: "attendance:write", label: "Biometric Attendance (Write)" },
  { key: "fees:read", label: "Fees & ERP (Read)" },
  { key: "branches:read", label: "Branches (Read)" },
];

export function ApiKeysAndSupportPanel() {
  const [keys, setKeys] = useState<any[]>([]);
  const [branches, setBranches] = useState<any[]>([]);
  const [integrations, setIntegrations] = useState<any[]>([]);

  const [keyName, setKeyName] = useState("");
  const [selectedScopes, setSelectedScopes] = useState<string[]>([
    "students:read",
    "teachers:read",
    "classes:read",
    "attendance:read",
    "branches:read",
  ]);
  const [expiresInDays, setExpiresInDays] = useState("never");
  const [branchScopeId, setBranchScopeId] = useState("all");
  const [allowedIps, setAllowedIps] = useState("");
  const [rawKey, setRawKey] = useState("");

  const [testEndpoint, setTestEndpoint] = useState("/integrations/v1/ping");
  const [testResult, setTestResult] = useState<string>("");
  const [testing, setTesting] = useState(false);

  const [tickets, setTickets] = useState<any[]>([]);
  const [ticketForm, setTicketForm] = useState({ subject: "", message: "" });

  const loadAll = () => {
    api
      .get("/admin/api-keys")
      .then((r) => {
        setKeys(r.data?.data || []);
        if (Array.isArray(r.data?.supportedIntegrations)) {
          setIntegrations(r.data.supportedIntegrations);
        }
      })
      .catch(() => {});
    api.get("/admin/branches").then((r) => setBranches(r.data?.data || [])).catch(() => {});
    api.get("/support-tickets").then((r) => setTickets(r.data?.data || [])).catch(() => {});
  };

  useEffect(() => {
    loadAll();
  }, []);

  const toggleScope = (scope: string) => {
    setSelectedScopes((prev) =>
      prev.includes(scope) ? prev.filter((s) => s !== scope) : [...prev, scope]
    );
  };

  const createKey = async () => {
    if (!keyName.trim()) {
      toast.error("API key name is required.");
      return;
    }
    try {
      const payload: any = {
        name: keyName.trim(),
        scopes: selectedScopes.length > 0 ? selectedScopes : ["*"],
        allowedIps: allowedIps.trim(),
      };
      if (expiresInDays !== "never") payload.expiresInDays = Number(expiresInDays);
      if (branchScopeId !== "all") payload.branchId = branchScopeId;

      const res = await api.post("/admin/api-keys", payload);
      setRawKey(res.data?.data?.rawKey || "");
      setKeyName("");
      setAllowedIps("");
      toast.success("API key generated.");
      loadAll();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to create API key.");
    }
  };

  const toggleKeyActive = async (k: any) => {
    try {
      await api.patch(`/admin/api-keys/${k._id}`, { isActive: !k.isActive });
      toast.success(`${k.name} ${!k.isActive ? "activated" : "paused"}.`);
      loadAll();
    } catch {
      toast.error("Failed to update API key.");
    }
  };

  const rotateKey = async (k: any) => {
    try {
      const res = await api.post(`/admin/api-keys/${k._id}/rotate`, {});
      setRawKey(res.data?.data?.rawKey || "");
      toast.success(`Rotated key for ${k.name}. Copy the new key now.`);
      loadAll();
    } catch {
      toast.error("Failed to rotate API key.");
    }
  };

  const revokeKey = async (id: string) => {
    try {
      await api.delete(`/admin/api-keys/${id}`);
      toast.success("API key revoked.");
      loadAll();
    } catch {
      toast.error("Failed to revoke key.");
    }
  };

  const runLiveTest = async () => {
    setTesting(true);
    try {
      const res = await api.get(testEndpoint);
      setTestResult(JSON.stringify(res.data, null, 2));
    } catch (err: any) {
      setTestResult(JSON.stringify(err?.response?.data || { error: "Request failed" }, null, 2));
    } finally {
      setTesting(false);
    }
  };

  const submitTicket = async () => {
    if (!ticketForm.subject.trim() || !ticketForm.message.trim()) return;
    try {
      await api.post("/support-tickets", ticketForm);
      setTicketForm({ subject: "", message: "" });
      toast.success("Support ticket submitted to Platform Admin.");
      loadAll();
    } catch {
      toast.error("Failed to submit support ticket.");
    }
  };

  const apiBase = (api.defaults.baseURL || "http://localhost:5000/api").replace(/\/+$/, "");

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle className="text-base font-semibold flex items-center gap-2">
              <Key className="h-4 w-4 text-primary" /> Tenant API Keys & Integration Scopes
            </CardTitle>
            <p className="text-xs text-muted-foreground mt-1">
              Authenticate external biometric, ERP, or LMS tools via <code className="font-mono">X-API-Key</code> or <code className="font-mono">Authorization: Api-Key ...</code>.
            </p>
          </div>
          <Button asChild size="sm" variant="outline" className="gap-1.5">
            <a href="/api/docs/" target="_blank" rel="noreferrer">
              <ExternalLink className="h-3.5 w-3.5" /> OpenAPI / Swagger Docs
            </a>
          </Button>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="p-3.5 rounded-xl border bg-muted/20 space-y-3">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
              <Input
                placeholder="Key Name (e.g. ZKTeco Biometric / Tally ERP)"
                value={keyName}
                onChange={(e) => setKeyName(e.target.value)}
              />
              <Select value={expiresInDays} onValueChange={setExpiresInDays}>
                <SelectTrigger><SelectValue placeholder="Expiry" /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="never">No Expiry</SelectItem>
                  <SelectItem value="30">Expires in 30 days</SelectItem>
                  <SelectItem value="90">Expires in 90 days</SelectItem>
                  <SelectItem value="365">Expires in 1 year</SelectItem>
                </SelectContent>
              </Select>
              <Select value={branchScopeId} onValueChange={setBranchScopeId}>
                <SelectTrigger><SelectValue placeholder="Branch Scope" /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All Branches</SelectItem>
                  {branches.map((b) => (
                    <SelectItem key={b._id} value={b._id}>{b.name} Only</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label className="text-xs text-muted-foreground">Permission Scopes</Label>
              <div className="flex flex-wrap gap-1.5">
                {DEFAULT_SCOPES.map((sc) => {
                  const active = selectedScopes.includes(sc.key);
                  return (
                    <button
                      key={sc.key}
                      type="button"
                      onClick={() => toggleScope(sc.key)}
                      className={`px-2.5 py-1 rounded-md text-xs border transition-colors ${
                        active ? "bg-primary text-primary-foreground border-primary" : "bg-background text-muted-foreground"
                      }`}
                    >
                      {sc.label}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="flex flex-col sm:flex-row gap-2">
              <Input
                placeholder="Optional Allowed IPs (comma-separated, leave blank for any IP)"
                value={allowedIps}
                onChange={(e) => setAllowedIps(e.target.value)}
                className="flex-1 text-xs"
              />
              <Button onClick={createKey} className="gap-1.5 shrink-0">
                <Plus className="h-4 w-4" /> Generate API Key
              </Button>
            </div>
          </div>

          {rawKey && (
            <div className="p-3 rounded-lg border border-emerald-300 bg-emerald-50/60 dark:bg-emerald-950/20 text-xs space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-emerald-700 dark:text-emerald-300 flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4" /> Copy Secret API Key Now (shown only once)
                </span>
                <Button
                  size="sm"
                  variant="outline"
                  className="h-7 text-xs gap-1"
                  onClick={() => {
                    navigator.clipboard.writeText(rawKey);
                    toast.success("API key copied.");
                  }}
                >
                  <Copy className="h-3 w-3" /> Copy
                </Button>
              </div>
              <div className="font-mono font-bold break-all bg-background p-2 rounded border">{rawKey}</div>
            </div>
          )}

          <div className="space-y-2">
            {keys.length === 0 ? (
              <p className="text-xs text-muted-foreground">No API keys created yet.</p>
            ) : (
              keys.map((k) => (
                <div key={k._id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-3 rounded-lg border text-xs">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-sm">{k.name}</span>
                      <span className="font-mono text-muted-foreground">({k.keyPrefix}...)</span>
                      <Badge variant={k.isActive && !k.isExpired ? "secondary" : "destructive"} className="text-[10px]">
                        {k.isExpired ? "Expired" : k.isActive ? "Active" : "Paused"}
                      </Badge>
                      {k.branchName && (
                        <Badge variant="outline" className="text-[10px]">{k.branchName}</Badge>
                      )}
                    </div>
                    <div className="flex flex-wrap gap-1">
                      {(k.scopes || ["*"]).map((sc: string) => (
                        <Badge key={sc} variant="outline" className="font-mono text-[10px]">
                          {sc}
                        </Badge>
                      ))}
                    </div>
                    <div className="text-[11px] text-muted-foreground flex flex-wrap gap-x-3">
                      <span>Requests: {k.requestCount ?? 0}</span>
                      <span>Last Used: {k.lastUsedAt ? new Date(k.lastUsedAt).toLocaleString() : "Never"}</span>
                      {k.expiresAt && <span>Expires: {new Date(k.expiresAt).toLocaleDateString()}</span>}
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Switch checked={!!k.isActive} onCheckedChange={() => toggleKeyActive(k)} />
                    <Button size="sm" variant="outline" className="h-7 text-xs gap-1" onClick={() => rotateKey(k)}>
                      <RefreshCw className="h-3 w-3" /> Rotate
                    </Button>
                    <Button size="icon" variant="ghost" className="h-8 w-8" onClick={() => revokeKey(k._id)}>
                      <Trash2 className="h-4 w-4 text-destructive" />
                    </Button>
                  </div>
                </div>
              ))
            )}
          </div>

          {/* Supported Integrations & Live Test Playground */}
          <div className="border-t pt-4 space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <p className="text-sm font-semibold">Supported Integrations & Endpoint Tester</p>
                <p className="text-xs text-muted-foreground">
                  Ready-to-use <code className="font-mono">/api/integrations/v1/*</code> endpoints for external systems.
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Select value={testEndpoint} onValueChange={setTestEndpoint}>
                  <SelectTrigger className="w-60 h-8 text-xs font-mono">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="/integrations/v1/ping">/integrations/v1/ping</SelectItem>
                    <SelectItem value="/integrations/v1/students">/integrations/v1/students</SelectItem>
                    <SelectItem value="/integrations/v1/teachers">/integrations/v1/teachers</SelectItem>
                    <SelectItem value="/integrations/v1/classes">/integrations/v1/classes</SelectItem>
                    <SelectItem value="/integrations/v1/attendance">/integrations/v1/attendance</SelectItem>
                    <SelectItem value="/integrations/v1/fees">/integrations/v1/fees</SelectItem>
                    <SelectItem value="/integrations/v1/branches">/integrations/v1/branches</SelectItem>
                  </SelectContent>
                </Select>
                <Button size="sm" variant="outline" className="h-8 text-xs gap-1" onClick={runLiveTest} disabled={testing}>
                  <Play className="h-3 w-3" /> {testing ? "Testing..." : "Test Endpoint"}
                </Button>
              </div>
            </div>

            <div className="p-2.5 rounded border bg-muted/40 text-[11px] font-mono flex items-center justify-between gap-2">
              <span className="truncate">
                curl -H &quot;X-API-Key: {rawKey || "YOUR_API_KEY"}&quot; {apiBase}{testEndpoint}
              </span>
              <Button
                type="button"
                size="icon"
                variant="ghost"
                className="h-6 w-6 shrink-0"
                onClick={() => {
                  navigator.clipboard.writeText(`curl -H "X-API-Key: ${rawKey || "YOUR_API_KEY"}" ${apiBase}${testEndpoint}`);
                  toast.success("cURL command copied.");
                }}
              >
                <Copy className="h-3 w-3" />
              </Button>
            </div>

            {testResult && (
              <pre className="p-3 rounded border bg-muted/30 font-mono text-[11px] max-h-48 overflow-auto">
                {testResult}
              </pre>
            )}

            {integrations.length > 0 && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                {integrations.map((intg: any) => (
                  <div key={intg.id} className="p-2.5 rounded border text-xs space-y-0.5">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold">{intg.name}</span>
                      <Badge variant="outline" className="font-mono text-[10px]">{intg.scope}</Badge>
                    </div>
                    <div className="font-mono text-[11px] text-primary">{intg.method} {intg.endpoint}</div>
                    <div className="text-muted-foreground">{intg.description}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base font-semibold flex items-center gap-2">
            <LifeBuoy className="h-4 w-4 text-primary" /> Platform Support Tickets
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <Input
            placeholder="Subject"
            value={ticketForm.subject}
            onChange={(e) => setTicketForm({ ...ticketForm, subject: e.target.value })}
          />
          <Textarea
            rows={2}
            placeholder="Describe your issue or customization request..."
            value={ticketForm.message}
            onChange={(e) => setTicketForm({ ...ticketForm, message: e.target.value })}
          />
          <Button size="sm" onClick={submitTicket}>Submit Support Ticket</Button>
          <div className="space-y-2 pt-2">
            {tickets.map((t) => (
              <div key={t._id} className="flex items-center justify-between p-2.5 rounded border text-xs">
                <div>
                  <div className="font-medium">{t.subject}</div>
                  <div className="text-muted-foreground">{t.message}</div>
                </div>
                <Badge variant={t.status === "resolved" ? "secondary" : "default"}>{t.status}</Badge>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
