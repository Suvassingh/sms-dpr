import { useEffect, useRef, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Switch } from "@/components/ui/switch";
import { Badge } from "@/components/ui/badge";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  CreditCard,
  Database,
  Download,
  FileArchive,
  Loader2,
  Mail,
  MessageSquare,
  Plus,
  Send,
  Trash2,
  Upload,
} from "lucide-react";
import { toast } from "sonner";
import api from "@/lib/api";

interface TemplateItem {
  _id: string;
  name: string;
  code: string;
  channel: string;
  subject: string;
  body: string;
  isActive: boolean;
}

export function NotificationGatewaysAndTemplatesPanel() {
  const [provider, setProvider] = useState({
    emailEnabled: true,
    emailProvider: "smtp",
    smtpHost: "",
    smtpPort: "587",
    smtpUser: "",
    smtpPassword: "",
    fromEmail: "",
    smsEnabled: false,
    smsProvider: "sparrow",
    smsApiKey: "",
    smsApiSecret: "",
    smsSenderId: "",
  });
  const [savingProv, setSavingProv] = useState(false);
  const [testingChannel, setTestingChannel] = useState<string | null>(null);
  const [testRecipient, setTestRecipient] = useState("");

  const [templates, setTemplates] = useState<TemplateItem[]>([]);
  const [tplForm, setTplForm] = useState({
    name: "",
    code: "absence_alert",
    channel: "in_app",
    subject: "",
    body: "Dear {{name}}, your child {{studentName}} was marked absent on {{date}} at {{school}}.",
  });
  const [savingTpl, setSavingTpl] = useState(false);

  const loadData = () => {
    api
      .get("/notification-providers")
      .then((res) => {
        const d = res.data?.data || {};
        setProvider((prev) => ({
          ...prev,
          emailEnabled: d.emailEnabled ?? true,
          emailProvider: d.emailProvider || "smtp",
          smtpHost: d.smtpHost || "",
          smtpPort: String(d.smtpPort ?? 587),
          smtpUser: d.smtpUser || "",
          fromEmail: d.fromEmail || "",
          smsEnabled: d.smsEnabled ?? false,
          smsProvider: d.smsProvider || "sparrow",
          smsApiKey: d.smsApiKey || "",
          smsSenderId: d.smsSenderId || "",
        }));
      })
      .catch(() => {});

    api
      .get("/notification-templates")
      .then((res) => setTemplates(res.data?.data || []))
      .catch(() => {});
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleSaveProvider = async () => {
    setSavingProv(true);
    try {
      await api.put("/notification-providers", {
        ...provider,
        smtpPort: Number(provider.smtpPort) || 587,
      });
      toast.success("Email & SMS gateway configuration saved.");
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to save gateway config.");
    } finally {
      setSavingProv(false);
    }
  };

  const handleTest = async (channel: "in_app" | "email" | "sms") => {
    setTestingChannel(channel);
    try {
      const res = await api.post("/notification-providers/test", {
        channel,
        recipient: testRecipient.trim() || undefined,
      });
      toast.success(res.data?.message || `Test ${channel} alert sent.`);
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Test dispatch failed.");
    } finally {
      setTestingChannel(null);
    }
  };

  const handleSaveTemplate = async () => {
    if (!tplForm.name.trim() || !tplForm.code.trim() || !tplForm.body.trim()) {
      toast.error("Template name, code, and body are required.");
      return;
    }
    setSavingTpl(true);
    try {
      await api.post("/notification-templates", tplForm);
      toast.success("Notification template saved.");
      setTplForm({
        name: "",
        code: "",
        channel: "in_app",
        subject: "",
        body: "",
      });
      loadData();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to save template.");
    } finally {
      setSavingTpl(false);
    }
  };

  const handleDeleteTemplate = async (id: string) => {
    try {
      await api.delete(`/notification-templates/${id}`);
      toast.success("Template deleted.");
      loadData();
    } catch {
      toast.error("Failed to delete template.");
    }
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <CardTitle className="text-base font-semibold flex items-center gap-2">
            <Mail className="h-4 w-4 text-primary" /> Email (SMTP) & SMS Gateway Providers
          </CardTitle>
          <div className="flex flex-wrap items-center gap-2">
            <Input
              placeholder="Optional test email / phone"
              value={testRecipient}
              onChange={(e) => setTestRecipient(e.target.value)}
              className="w-48 h-8 text-xs"
            />
            <Button
              size="sm"
              variant="outline"
              disabled={testingChannel !== null}
              onClick={() => handleTest("in_app")}
            >
              {testingChannel === "in_app" && <Loader2 className="h-3.5 w-3.5 mr-1 animate-spin" />}
              Test In-App
            </Button>
            <Button
              size="sm"
              variant="outline"
              disabled={testingChannel !== null}
              onClick={() => handleTest("email")}
            >
              {testingChannel === "email" && <Loader2 className="h-3.5 w-3.5 mr-1 animate-spin" />}
              Test Email
            </Button>
            <Button
              size="sm"
              variant="outline"
              disabled={testingChannel !== null}
              onClick={() => handleTest("sms")}
            >
              {testingChannel === "sms" && <Loader2 className="h-3.5 w-3.5 mr-1 animate-spin" />}
              Test SMS
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-5">
          {/* Email SMTP */}
          <div className="space-y-3 rounded-lg border p-3.5">
            <div className="flex items-center justify-between">
              <div className="font-medium text-sm">Email Provider (SMTP)</div>
              <Switch
                checked={provider.emailEnabled}
                onCheckedChange={(v) => setProvider({ ...provider, emailEnabled: v })}
              />
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <div className="space-y-1">
                <Label className="text-xs text-muted-foreground">Email Provider</Label>
                <Select value={provider.emailProvider} onValueChange={(v) => setProvider({ ...provider, emailProvider: v })}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="smtp">Custom SMTP / Brevo Fallback</SelectItem>
                    <SelectItem value="sendgrid">SendGrid HTTP API</SelectItem>
                    <SelectItem value="console">Console / Dev Log</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1">
                <Label className="text-xs text-muted-foreground">SMTP Host</Label>
                <Input
                  placeholder="smtp.gmail.com"
                  value={provider.smtpHost}
                  onChange={(e) => setProvider({ ...provider, smtpHost: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs text-muted-foreground">SMTP Port</Label>
                <Input
                  type="number"
                  value={provider.smtpPort}
                  onChange={(e) => setProvider({ ...provider, smtpPort: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs text-muted-foreground">From Email</Label>
                <Input
                  placeholder="noreply@school.edu"
                  value={provider.fromEmail}
                  onChange={(e) => setProvider({ ...provider, fromEmail: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs text-muted-foreground">SMTP Username</Label>
                <Input
                  placeholder="smtp-user@school.edu"
                  value={provider.smtpUser}
                  onChange={(e) => setProvider({ ...provider, smtpUser: e.target.value })}
                />
              </div>
              <div className="space-y-1 md:col-span-2">
                <Label className="text-xs text-muted-foreground">SMTP Password / App Key</Label>
                <Input
                  type="password"
                  placeholder="Leave blank to keep existing password"
                  value={provider.smtpPassword}
                  onChange={(e) => setProvider({ ...provider, smtpPassword: e.target.value })}
                />
              </div>
            </div>
          </div>

          {/* SMS Gateway */}
          <div className="space-y-3 rounded-lg border p-3.5">
            <div className="flex items-center justify-between">
              <div className="font-medium text-sm">SMS Gateway Provider</div>
              <Switch
                checked={provider.smsEnabled}
                onCheckedChange={(v) => setProvider({ ...provider, smsEnabled: v })}
              />
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <div className="space-y-1">
                <Label className="text-xs text-muted-foreground">Provider</Label>
                <Select
                  value={provider.smsProvider}
                  onValueChange={(v) => setProvider({ ...provider, smsProvider: v })}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="sparrow">Sparrow SMS (Nepal)</SelectItem>
                    <SelectItem value="msg91">MSG91</SelectItem>
                    <SelectItem value="twilio">Twilio</SelectItem>
                    <SelectItem value="sandbox">Sandbox / Dev Log</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1">
                <Label className="text-xs text-muted-foreground">Sender ID / From</Label>
                <Input
                  placeholder="e.g. Demo / SCHOOL"
                  value={provider.smsSenderId}
                  onChange={(e) => setProvider({ ...provider, smsSenderId: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs text-muted-foreground">API Token / Key (Twilio SID)</Label>
                <Input
                  placeholder="SMS API Token"
                  value={provider.smsApiKey}
                  onChange={(e) => setProvider({ ...provider, smsApiKey: e.target.value })}
                />
              </div>
              {provider.smsProvider === "twilio" && (
                <div className="space-y-1 md:col-span-3">
                  <Label className="text-xs text-muted-foreground">Twilio Auth Token (API Secret)</Label>
                  <Input
                    type="password"
                    placeholder="Twilio Auth Token (leave blank to keep existing)"
                    value={provider.smsApiSecret}
                    onChange={(e) => setProvider({ ...provider, smsApiSecret: e.target.value })}
                  />
                </div>
              )}
            </div>
          </div>

          <Button onClick={handleSaveProvider} disabled={savingProv}>
            {savingProv && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
            Save Email & SMS Gateways
          </Button>
        </CardContent>
      </Card>

      {/* Reusable Notification Templates */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base font-semibold flex items-center gap-2">
            <MessageSquare className="h-4 w-4 text-primary" /> Reusable Notification Templates
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-xs text-muted-foreground">
            Supported placeholders: <code>{"{{name}}"}</code>, <code>{"{{studentName}}"}</code>,{" "}
            <code>{"{{date}}"}</code>, <code>{"{{amount}}"}</code>, <code>{"{{receiptNo}}"}</code>,{" "}
            <code>{"{{school}}"}</code>. Built-in trigger codes: <code>absence_alert</code>,{" "}
            <code>fee_receipt</code>, <code>fee_due</code>.
          </p>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
            <div className="space-y-1">
              <Label className="text-xs text-muted-foreground">Template Name</Label>
              <Input
                placeholder="e.g. Absence Alert"
                value={tplForm.name}
                onChange={(e) => setTplForm({ ...tplForm, name: e.target.value })}
              />
            </div>
            <div className="space-y-1">
              <Label className="text-xs text-muted-foreground">Code</Label>
              <Input
                placeholder="e.g. absence_alert"
                value={tplForm.code}
                onChange={(e) => setTplForm({ ...tplForm, code: e.target.value })}
              />
            </div>
            <div className="space-y-1">
              <Label className="text-xs text-muted-foreground">Primary Channel</Label>
              <Select
                value={tplForm.channel}
                onValueChange={(v) => setTplForm({ ...tplForm, channel: v })}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="in_app">In-App</SelectItem>
                  <SelectItem value="email">Email</SelectItem>
                  <SelectItem value="sms">SMS</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1">
              <Label className="text-xs text-muted-foreground">Subject / Title</Label>
              <Input
                placeholder="Absence Alert — {{studentName}}"
                value={tplForm.subject}
                onChange={(e) => setTplForm({ ...tplForm, subject: e.target.value })}
              />
            </div>
          </div>
          <div className="space-y-1">
            <Label className="text-xs text-muted-foreground">Message Body</Label>
            <Textarea
              rows={2}
              value={tplForm.body}
              onChange={(e) => setTplForm({ ...tplForm, body: e.target.value })}
              placeholder="Dear {{name}}, ..."
            />
          </div>
          <Button size="sm" onClick={handleSaveTemplate} disabled={savingTpl} className="gap-1.5">
            {savingTpl ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
            Save Template
          </Button>

          {templates.length > 0 && (
            <div className="space-y-2 pt-2">
              {templates.map((t) => (
                <div
                  key={t._id}
                  className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-lg border p-3 text-xs"
                >
                  <div className="space-y-0.5">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-sm">{t.name}</span>
                      <Badge variant="outline" className="font-mono text-[10px]">
                        {t.code}
                      </Badge>
                      <Badge variant="secondary" className="text-[10px] uppercase">
                        {t.channel}
                      </Badge>
                    </div>
                    {t.subject && <div className="font-medium text-foreground">{t.subject}</div>}
                    <div className="text-muted-foreground">{t.body}</div>
                  </div>
                  <div className="flex items-center gap-1 shrink-0">
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() =>
                        setTplForm({
                          name: t.name,
                          code: t.code,
                          channel: t.channel,
                          subject: t.subject || "",
                          body: t.body,
                        })
                      }
                    >
                      Edit
                    </Button>
                    <Button
                      size="icon"
                      variant="ghost"
                      className="text-destructive h-8 w-8"
                      onClick={() => handleDeleteTemplate(t._id)}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

export function PaymentGatewaySettingsPanel() {
  const [gw, setGw] = useState({
    provider: "esewa",
    keyId: "EPAYTEST",
    keySecret: "",
    webhookSecret: "",
    isActive: true,
  });
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api
      .get("/finance/gateway")
      .then((res) => {
        const d = res.data?.data || {};
        setGw((prev) => ({
          ...prev,
          provider: d.provider || "esewa",
          keyId: d.keyId || "",
          isActive: d.isActive ?? true,
        }));
      })
      .catch(() => {});
  }, []);

  const handleSave = async () => {
    setSaving(true);
    try {
      await api.put("/finance/gateway", gw);
      toast.success("Online payment gateway saved.");
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to save payment gateway.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base font-semibold flex items-center gap-2">
          <CreditCard className="h-4 w-4 text-primary" /> Online Payment Gateway Configuration
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex items-center justify-between rounded-lg border p-3">
          <div>
            <p className="text-sm font-medium">Enable Online Fee Payments</p>
            <p className="text-xs text-muted-foreground">
              Allow Parents and Students to pay pending fees online and receive instant receipts.
            </p>
          </div>
          <Switch checked={gw.isActive} onCheckedChange={(v) => setGw({ ...gw, isActive: v })} />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div className="space-y-1">
            <Label className="text-xs text-muted-foreground">Payment Provider</Label>
            <Select value={gw.provider} onValueChange={(v) => setGw({ ...gw, provider: v })}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="esewa">eSewa (Nepal)</SelectItem>
                <SelectItem value="khalti">Khalti (Nepal)</SelectItem>
                <SelectItem value="razorpay">Razorpay</SelectItem>
                <SelectItem value="stripe">Stripe</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1">
            <Label className="text-xs text-muted-foreground">Merchant Code / Public Key ID</Label>
            <Input
              placeholder="e.g. EPAYTEST or rzp_test_..."
              value={gw.keyId}
              onChange={(e) => setGw({ ...gw, keyId: e.target.value })}
            />
          </div>
          <div className="space-y-1">
            <Label className="text-xs text-muted-foreground">Secret Key</Label>
            <Input
              type="password"
              placeholder="Leave blank to keep existing secret"
              value={gw.keySecret}
              onChange={(e) => setGw({ ...gw, keySecret: e.target.value })}
            />
          </div>
          <div className="space-y-1">
            <Label className="text-xs text-muted-foreground">Webhook Signing Secret</Label>
            <Input
              type="password"
              placeholder="HMAC webhook verification secret"
              value={gw.webhookSecret}
              onChange={(e) => setGw({ ...gw, webhookSecret: e.target.value })}
            />
          </div>
        </div>

        <div className="rounded-md bg-muted/50 p-3 text-xs text-muted-foreground space-y-1">
          <div>
            <strong>Sandbox Test Mode:</strong> Works out-of-the-box for local testing across eSewa (
            <code>EPAYTEST</code>), Khalti, Razorpay, and Stripe.
          </div>
          <div>
            Webhook Callback URL: <code>{window.location.origin}/api/fees/webhook</code>
          </div>
        </div>

        <Button onClick={handleSave} disabled={saving}>
          {saving && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
          Save Payment Gateway
        </Button>
      </CardContent>
    </Card>
  );
}

export function BackupAndExportPanel() {
  const fileRef = useRef<HTMLInputElement>(null);
  const [exportingZip, setExportingZip] = useState(false);
  const [downloadingBackup, setDownloadingBackup] = useState(false);
  const [restoring, setRestoring] = useState(false);
  const [restoreResult, setRestoreResult] = useState<Record<string, number> | null>(null);

  const handleExportZip = async () => {
    setExportingZip(true);
    try {
      const res = await api.get("/admin/export-data", { responseType: "blob" });
      const url = URL.createObjectURL(new Blob([res.data], { type: "application/zip" }));
      const a = document.createElement("a");
      a.href = url;
      a.download = `school_data_export_${new Date().toISOString().slice(0, 10)}.zip`;
      a.click();
      URL.revokeObjectURL(url);
      toast.success("Full school data ZIP exported.");
    } catch {
      toast.error("Failed to export school data.");
    } finally {
      setExportingZip(false);
    }
  };

  const handleDownloadBackup = async () => {
    setDownloadingBackup(true);
    try {
      const res = await api.get("/admin/backup", { responseType: "blob" });
      const url = URL.createObjectURL(new Blob([res.data], { type: "application/json" }));
      const a = document.createElement("a");
      a.href = url;
      a.download = `tenant_backup_${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
      toast.success("Tenant backup snapshot downloaded.");
    } catch {
      toast.error("Failed to create tenant backup.");
    } finally {
      setDownloadingBackup(false);
    }
  };

  const handleRestoreFile = async (file: File) => {
    setRestoring(true);
    setRestoreResult(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await api.post("/admin/backup/restore", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setRestoreResult(res.data?.data?.restored || {});
      toast.success("Tenant backup restored successfully!");
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to restore backup.");
    } finally {
      setRestoring(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      <Card>
        <CardHeader>
          <CardTitle className="text-base font-semibold flex items-center gap-2">
            <FileArchive className="h-4 w-4 text-primary" /> Full School Data Export (.zip)
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm">
          <p className="text-xs text-muted-foreground">
            Export all tenant records (Students, Teachers, Staff, Classes, Fees, Concessions, Expenses, Income, Library Books, and Audit Logs) as a portable JSON + CSV ZIP archive.
          </p>
          <Button onClick={handleExportZip} disabled={exportingZip} className="gap-2">
            {exportingZip ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
            Export School Data (.zip)
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base font-semibold flex items-center gap-2">
            <Database className="h-4 w-4 text-primary" /> Tenant Backup & Recovery (.json)
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm">
          <p className="text-xs text-muted-foreground">
            Download a logical tenant snapshot compatible with <code>manage.py restore_tenant</code>, or upload a snapshot JSON to restore school settings, sessions, categories, classes, subjects, departments, and books.
          </p>
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" onClick={handleDownloadBackup} disabled={downloadingBackup} className="gap-2">
              {downloadingBackup ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
              Download Backup (.json)
            </Button>
            <input
              ref={fileRef}
              type="file"
              accept=".json"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleRestoreFile(f);
              }}
            />
            <Button
              variant="secondary"
              disabled={restoring}
              onClick={() => fileRef.current?.click()}
              className="gap-2"
            >
              {restoring ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
              Restore Backup (.json)
            </Button>
          </div>
          {restoreResult && (
            <div className="rounded-md border bg-emerald-50/50 dark:bg-emerald-950/20 p-2.5 text-xs">
              <div className="font-semibold text-emerald-700 dark:text-emerald-400">Restored Items:</div>
              <div className="text-muted-foreground mt-0.5">
                {Object.entries(restoreResult)
                  .map(([k, v]) => `${k}: ${v}`)
                  .join(" · ")}
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

export function BroadcastAlertCard() {
  const [templates, setTemplates] = useState<TemplateItem[]>([]);
  const [mode, setMode] = useState<"broadcast" | "direct">("broadcast");
  const [templateCode, setTemplateCode] = useState("__custom__");
  const [targetRole, setTargetRole] = useState("all");
  const [targetClass, setTargetClass] = useState("");
  const [directEmail, setDirectEmail] = useState("");
  const [directPhone, setDirectPhone] = useState("");
  const [category, setCategory] = useState("announcement");
  const [title, setTitle] = useState("");
  const [message, setMessage] = useState("");
  const [channels, setChannels] = useState<string[]>(["in_app", "email"]);
  const [sending, setSending] = useState(false);

  const [logs, setLogs] = useState<any[]>([]);
  const [logChannel, setLogChannel] = useState("all");
  const [logSummary, setLogSummary] = useState({ emailCount: 0, smsCount: 0 });

  const loadLogs = (ch = logChannel) => {
    api
      .get(`/notifications/logs?channel=${ch}`)
      .then((res) => {
        setLogs(res.data?.data || []);
        setLogSummary(res.data?.summary || { emailCount: 0, smsCount: 0 });
      })
      .catch(() => {});
  };

  useEffect(() => {
    api
      .get("/notification-templates")
      .then((res) => setTemplates(res.data?.data || []))
      .catch(() => {});
    loadLogs("all");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const toggleChannel = (ch: string) => {
    setChannels((prev) => (prev.includes(ch) ? prev.filter((x) => x !== ch) : [...prev, ch]));
  };

  const handleBroadcast = async () => {
    if (mode === "direct") {
      if (!message.trim()) {
        toast.error("Message is required.");
        return;
      }
      if (!directEmail.trim() && !directPhone.trim()) {
        toast.error("Enter a recipient email and/or phone number.");
        return;
      }
      setSending(true);
      try {
        const res = await api.post("/notifications/send", {
          toEmail: directEmail.trim(),
          toPhone: directPhone.trim(),
          subject: title.trim() || "School Notification",
          message: message.trim(),
          channels: channels.filter((c) => c !== "in_app").length ? channels : ["email", "sms"],
        });
        toast.success(res.data?.message || "Notification sent!");
        setDirectEmail("");
        setDirectPhone("");
        setTitle("");
        setMessage("");
        loadLogs(logChannel);
      } catch (err: any) {
        toast.error(err?.response?.data?.message || "Send failed.");
      } finally {
        setSending(false);
      }
      return;
    }

    if (templateCode === "__custom__" && (!title.trim() || !message.trim())) {
      toast.error("Enter title and message, or pick a saved template.");
      return;
    }
    if (channels.length === 0) {
      toast.error("Select at least one delivery channel.");
      return;
    }
    setSending(true);
    try {
      const res = await api.post("/notifications/broadcast", {
        targetRole,
        targetClass: targetClass.trim(),
        category,
        channels,
        templateCode: templateCode !== "__custom__" ? templateCode : "",
        title: title.trim(),
        message: message.trim(),
      });
      toast.success(res.data?.message || "Broadcast dispatched!");
      setTitle("");
      setMessage("");
      loadLogs(logChannel);
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Broadcast failed.");
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <CardTitle className="text-base font-semibold flex items-center gap-2">
            <Send className="h-4 w-4 text-primary" /> Send Email, SMS &amp; In-App Alerts
          </CardTitle>
          <div className="flex gap-1.5">
            <Button size="sm" variant={mode === "broadcast" ? "default" : "outline"} onClick={() => setMode("broadcast")} className="h-7 text-xs">
              Role / Class Broadcast
            </Button>
            <Button size="sm" variant={mode === "direct" ? "default" : "outline"} onClick={() => setMode("direct")} className="h-7 text-xs">
              Direct Email / SMS
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-3">
          {mode === "broadcast" ? (
            <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
              <div className="space-y-1">
                <Label className="text-xs text-muted-foreground">Target Audience</Label>
                <Select value={targetRole} onValueChange={setTargetRole}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="all">All School Users</SelectItem>
                    <SelectItem value="parent">Parents</SelectItem>
                    <SelectItem value="student">Students</SelectItem>
                    <SelectItem value="teacher">Teachers</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1">
                <Label className="text-xs text-muted-foreground">Class Filter (Optional)</Label>
                <Input placeholder="e.g. 10" value={targetClass} onChange={(e) => setTargetClass(e.target.value)} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs text-muted-foreground">Category</Label>
                <Select value={category} onValueChange={setCategory}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="announcement">General Announcement</SelectItem>
                    <SelectItem value="fee">Fee Reminder</SelectItem>
                    <SelectItem value="exam">Exam Notification</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1">
                <Label className="text-xs text-muted-foreground">Use Saved Template</Label>
                <Select value={templateCode} onValueChange={setTemplateCode}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="__custom__">— Custom Message —</SelectItem>
                    {templates.map((t) => (
                      <SelectItem key={t._id} value={t.code}>{t.name} ({t.code})</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label className="text-xs text-muted-foreground">Recipient Email</Label>
                <Input type="email" placeholder="parent@example.com" value={directEmail} onChange={(e) => setDirectEmail(e.target.value)} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs text-muted-foreground">Recipient Phone (SMS)</Label>
                <Input placeholder="+9779800000000" value={directPhone} onChange={(e) => setDirectPhone(e.target.value)} />
              </div>
            </div>
          )}

          {(mode === "direct" || templateCode === "__custom__") && (
            <div className="space-y-2">
              <Input
                placeholder="Alert Subject / Title (supports {{name}}, {{school}})"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
              />
              <Textarea
                rows={2}
                placeholder="Message content..."
                value={message}
                onChange={(e) => setMessage(e.target.value)}
              />
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <div className="flex items-center gap-2">
              <span className="text-xs text-muted-foreground">Channels:</span>
              {[
                ...(mode === "broadcast" ? [{ id: "in_app", label: "In-App" }] : []),
                { id: "email", label: "Email" },
                { id: "sms", label: "SMS" },
              ].map((ch) => (
                <button
                  key={ch.id}
                  type="button"
                  onClick={() => toggleChannel(ch.id)}
                  className={`px-2.5 py-1 rounded-md text-xs border ${
                    channels.includes(ch.id)
                      ? "bg-primary text-primary-foreground border-primary"
                      : "bg-background text-muted-foreground"
                  }`}
                >
                  {ch.label}
                </button>
              ))}
            </div>
            <Button size="sm" onClick={handleBroadcast} disabled={sending} className="gap-1.5">
              {sending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
              {mode === "direct" ? "Send Direct Alert" : "Dispatch Broadcast"}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Email & SMS Delivery History (CM-03, CM-04) */}
      <Card>
        <CardHeader className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3">
          <CardTitle className="text-sm font-semibold">
            Email &amp; SMS Delivery History ({logSummary.emailCount} Email · {logSummary.smsCount} SMS)
          </CardTitle>
          <div className="flex gap-1.5">
            {(["all", "email", "sms"] as const).map((ch) => (
              <Button
                key={ch}
                size="sm"
                variant={logChannel === ch ? "default" : "outline"}
                className="h-7 text-xs uppercase"
                onClick={() => {
                  setLogChannel(ch);
                  loadLogs(ch);
                }}
              >
                {ch}
              </Button>
            ))}
          </div>
        </CardHeader>
        <CardContent className="space-y-2 max-h-72 overflow-y-auto">
          {logs.length === 0 ? (
            <p className="text-xs text-muted-foreground py-4 text-center">No Email/SMS dispatches logged yet.</p>
          ) : (
            logs.map((l) => (
              <div key={l._id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-2.5 rounded border text-xs">
                <div className="space-y-0.5 min-w-0">
                  <div className="flex items-center gap-2">
                    <Badge variant="outline" className="uppercase text-[10px]">{l.channel}</Badge>
                    <span className="font-medium truncate">{l.recipient}</span>
                    {l.subject && <span className="text-muted-foreground truncate">· {l.subject}</span>}
                  </div>
                  <p className="text-muted-foreground truncate">{l.message}</p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <Badge variant={l.delivered ? "secondary" : "destructive"} className="text-[10px]">
                    {l.delivered ? `Sent (${l.provider})` : "Failed"}
                  </Badge>
                  <span className="text-[10px] text-muted-foreground">
                    {l.createdAt ? new Date(l.createdAt).toLocaleString() : ""}
                  </span>
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
