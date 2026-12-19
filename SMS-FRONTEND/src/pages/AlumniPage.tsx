import React, { useEffect, useState } from "react";
import { DashboardLayout } from "@/components/DashboardLayout";
import api from "@/lib/api";
import { toast } from "sonner";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { GraduationCap, Building2, Key, Download } from "lucide-react";
import { ApiKeysAndSupportPanel, BranchManagementPanel } from "@/components/settings/Phase3SettingsPanels";

export default function AlumniPage() {
  const [alumni, setAlumni] = useState<any[]>([]);
  const [branchCount, setBranchCount] = useState(0);

  const loadAll = async () => {
    try {
      const [al, br] = await Promise.all([
        api.get("/admin/alumni"),
        api.get("/admin/branches"),
      ]);
      setAlumni(al.data.data || []);
      setBranchCount((br.data.data || []).length);
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to load enterprise data");
    }
  };

  useEffect(() => {
    loadAll();
    const refresh = () => loadAll();
    window.addEventListener("sms:school-config-updated", refresh);
    return () => window.removeEventListener("sms:school-config-updated", refresh);
  }, []);

  const downloadExport = async () => {
    const res = await api.get("/admin/export-data", { responseType: "blob" });
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const a = document.createElement("a");
    a.href = url;
    a.download = "school_export.zip";
    a.click();
  };

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Enterprise, Branches & Alumni</h1>
            <p className="text-sm text-muted-foreground">Manage alumni records, campus branches, API keys, and data exports.</p>
          </div>
          <Button onClick={downloadExport} variant="outline" className="gap-2">
            <Download className="h-4 w-4" /> Export School ZIP
          </Button>
        </div>

        <Tabs defaultValue="branches" className="space-y-4">
          <TabsList>
            <TabsTrigger value="branches" className="gap-2"><Building2 className="h-4 w-4" /> Branches ({branchCount})</TabsTrigger>
            <TabsTrigger value="alumni" className="gap-2"><GraduationCap className="h-4 w-4" /> Alumni ({alumni.length})</TabsTrigger>
            <TabsTrigger value="apikeys" className="gap-2"><Key className="h-4 w-4" /> API Keys & Integrations</TabsTrigger>
          </TabsList>

          <TabsContent value="branches">
            <BranchManagementPanel />
          </TabsContent>

          <TabsContent value="alumni">
            <Card>
              <CardHeader><CardTitle className="text-base">Alumni Directory</CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {alumni.map((a) => (
                  <div key={a._id} className="flex items-center justify-between border rounded-lg p-3 text-sm">
                    <div>
                      <div className="font-medium">{a.name} ({a.studentId})</div>
                      <div className="text-xs text-muted-foreground">{a.className} · {a.email}</div>
                    </div>
                    <Badge variant="secondary">{a.status}</Badge>
                  </div>
                ))}
                {alumni.length === 0 && <p className="text-sm text-muted-foreground">No graduated/alumni records yet.</p>}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="apikeys">
            <ApiKeysAndSupportPanel />
          </TabsContent>
        </Tabs>
      </div>
    </DashboardLayout>
  );
}
