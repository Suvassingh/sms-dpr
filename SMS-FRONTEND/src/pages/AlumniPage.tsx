import React, { useEffect, useState } from "react";
import { DashboardLayout } from "@/components/DashboardLayout";
import api from "@/lib/api";
import { toast } from "sonner";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { GraduationCap, Building2, Key, Download } from "lucide-react";

export default function AlumniPage() {
  const [alumni, setAlumni] = useState<any[]>([]);
  const [branches, setBranches] = useState<any[]>([]);
  const [apiKeys, setApiKeys] = useState<any[]>([]);
  const [branchName, setBranchName] = useState("");
  const [keyName, setKeyName] = useState("");
  const [newRawKey, setNewRawKey] = useState("");

  const loadAll = async () => {
    try {
      const [al, br, ak] = await Promise.all([
        api.get("/admin/alumni"),
        api.get("/admin/branches"),
        api.get("/admin/api-keys"),
      ]);
      setAlumni(al.data.data || []);
      setBranches(br.data.data || []);
      setApiKeys(ak.data.data || []);
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to load enterprise data");
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const addBranch = async () => {
    if (!branchName.trim()) return;
    await api.post("/admin/branches", { name: branchName });
    setBranchName("");
    toast.success("Branch added");
    loadAll();
  };

  const createKey = async () => {
    if (!keyName.trim()) return;
    const res = await api.post("/admin/api-keys", { name: keyName });
    setNewRawKey(res.data.data.rawKey || "");
    setKeyName("");
    toast.success("API Key created");
    loadAll();
  };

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

        <Tabs defaultValue="alumni" className="space-y-4">
          <TabsList>
            <TabsTrigger value="alumni" className="gap-2"><GraduationCap className="h-4 w-4" /> Alumni ({alumni.length})</TabsTrigger>
            <TabsTrigger value="branches" className="gap-2"><Building2 className="h-4 w-4" /> Branches ({branches.length})</TabsTrigger>
            <TabsTrigger value="apikeys" className="gap-2"><Key className="h-4 w-4" /> API Keys</TabsTrigger>
          </TabsList>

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

          <TabsContent value="branches" className="space-y-4">
            <Card>
              <CardHeader><CardTitle className="text-base">Campus Branches</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <div className="flex gap-2 max-w-md">
                  <Input placeholder="Branch name" value={branchName} onChange={(e) => setBranchName(e.target.value)} />
                  <Button onClick={addBranch}>Add Branch</Button>
                </div>
                {branches.map((b) => (
                  <div key={b._id} className="flex items-center justify-between border rounded p-3 text-sm">
                    <span>{b.name}</span>
                    {b.isMain && <Badge>Main</Badge>}
                  </div>
                ))}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="apikeys" className="space-y-4">
            <Card>
              <CardHeader><CardTitle className="text-base">Tenant API Keys</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <div className="flex gap-2 max-w-md">
                  <Input placeholder="Key label (e.g. Mobile App)" value={keyName} onChange={(e) => setKeyName(e.target.value)} />
                  <Button onClick={createKey}>Generate Key</Button>
                </div>
                {newRawKey && (
                  <div className="p-3 rounded bg-muted text-xs font-mono">
                    Copy now (shown once): <strong>{newRawKey}</strong>
                  </div>
                )}
                {apiKeys.map((k) => (
                  <div key={k._id} className="flex items-center justify-between border rounded p-3 text-sm">
                    <span>{k.name} ({k.keyPrefix}...)</span>
                    <Badge variant={k.isActive ? "default" : "secondary"}>{k.isActive ? "Active" : "Revoked"}</Badge>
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
