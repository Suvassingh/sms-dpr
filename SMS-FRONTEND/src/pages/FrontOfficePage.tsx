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
import { ClipboardList, UserPlus, LogOut, CheckCircle } from "lucide-react";

export default function FrontOfficePage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab = searchParams.get("tab") || "visitors";
  const [visitors, setVisitors] = useState<any[]>([]);
  const [enquiries, setEnquiries] = useState<any[]>([]);

  const [visForm, setVisForm] = useState({ visitorName: "", phone: "", purpose: "", personToMeet: "" });
  const [enqForm, setEnqForm] = useState({ studentName: "", parentName: "", phone: "", targetGrade: "", source: "walk-in" });

  const loadAll = async () => {
    try {
      const [v, e] = await Promise.all([api.get("/frontoffice/visitors"), api.get("/frontoffice/enquiries")]);
      setVisitors(v.data.data || []);
      setEnquiries(e.data.data || []);
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to load front office data");
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const addVisitor = async () => {
    if (!visForm.visitorName || !visForm.purpose) return toast.error("Visitor name & purpose required");
    await api.post("/frontoffice/visitors", visForm);
    setVisForm({ visitorName: "", phone: "", purpose: "", personToMeet: "" });
    toast.success("Visitor checked in");
    loadAll();
  };

  const checkoutVisitor = async (id: string) => {
    await api.post(`/frontoffice/visitors/${id}/checkout`, {});
    toast.success("Visitor checked out");
    loadAll();
  };

  const addEnquiry = async () => {
    if (!enqForm.studentName || !enqForm.phone) return toast.error("Student name & phone required");
    await api.post("/frontoffice/enquiries", enqForm);
    setEnqForm({ studentName: "", parentName: "", phone: "", targetGrade: "", source: "walk-in" });
    toast.success("Enquiry logged");
    loadAll();
  };

  const convertEnquiry = async (id: string) => {
    try {
      await api.post(`/frontoffice/enquiries/${id}/convert`, {});
      toast.success("Enquiry converted to Student!");
      loadAll();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Conversion failed");
    }
  };

  return (
    <DashboardLayout>
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Front Office & Reception</h1>
        <p className="text-sm text-muted-foreground">Manage visitor gate passes and admission enquiry pipeline.</p>
      </div>

      <Tabs value={activeTab} onValueChange={(v) => setSearchParams({ tab: v })} className="space-y-4">
        <TabsList>
          <TabsTrigger value="visitors" className="gap-2"><ClipboardList className="h-4 w-4" /> Visitor Log</TabsTrigger>
          <TabsTrigger value="enquiries" className="gap-2"><UserPlus className="h-4 w-4" /> Admission Enquiries</TabsTrigger>
        </TabsList>

        <TabsContent value="visitors" className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="text-base">Check-In Visitor</CardTitle></CardHeader>
            <CardContent className="grid grid-cols-1 md:grid-cols-4 gap-3">
              <Input placeholder="Visitor Name" value={visForm.visitorName} onChange={(e) => setVisForm({ ...visForm, visitorName: e.target.value })} />
              <Input placeholder="Phone" value={visForm.phone} onChange={(e) => setVisForm({ ...visForm, phone: e.target.value })} />
              <Input placeholder="Purpose" value={visForm.purpose} onChange={(e) => setVisForm({ ...visForm, purpose: e.target.value })} />
              <Input placeholder="Person to Meet" value={visForm.personToMeet} onChange={(e) => setVisForm({ ...visForm, personToMeet: e.target.value })} />
              <Button onClick={addVisitor} className="w-fit">Check In</Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="text-base">Recent Visitors ({visitors.length})</CardTitle></CardHeader>
            <CardContent className="space-y-2">
              {visitors.map((v) => (
                <div key={v._id} className="flex items-center justify-between border rounded-lg p-3 text-sm">
                  <div>
                    <div className="font-medium">{v.visitorName} <span className="text-xs text-muted-foreground">({v.passNumber})</span></div>
                    <div className="text-xs text-muted-foreground">{v.purpose} · Meet: {v.personToMeet || "Reception"} · {v.phone}</div>
                  </div>
                  {v.checkOut ? (
                    <Badge variant="secondary">Checked Out</Badge>
                  ) : (
                    <Button size="sm" variant="outline" onClick={() => checkoutVisitor(v._id)} className="gap-1">
                      <LogOut className="h-3.5 w-3.5" /> Check Out
                    </Button>
                  )}
                </div>
              ))}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="enquiries" className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="text-base">New Admission Enquiry</CardTitle></CardHeader>
            <CardContent className="grid grid-cols-1 md:grid-cols-4 gap-3">
              <Input placeholder="Student Name" value={enqForm.studentName} onChange={(e) => setEnqForm({ ...enqForm, studentName: e.target.value })} />
              <Input placeholder="Parent Name" value={enqForm.parentName} onChange={(e) => setEnqForm({ ...enqForm, parentName: e.target.value })} />
              <Input placeholder="Phone" value={enqForm.phone} onChange={(e) => setEnqForm({ ...enqForm, phone: e.target.value })} />
              <Input placeholder="Target Grade" value={enqForm.targetGrade} onChange={(e) => setEnqForm({ ...enqForm, targetGrade: e.target.value })} />
              <Button onClick={addEnquiry} className="w-fit">Log Enquiry</Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="text-base">Enquiry Pipeline ({enquiries.length})</CardTitle></CardHeader>
            <CardContent className="space-y-2">
              {enquiries.map((e) => (
                <div key={e._id} className="flex items-center justify-between border rounded-lg p-3 text-sm">
                  <div>
                    <div className="font-medium">{e.studentName} ({e.targetGrade || "Any Grade"})</div>
                    <div className="text-xs text-muted-foreground">Parent: {e.parentName || "N/A"} · {e.phone} · Source: {e.source}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant={e.status === "converted" ? "default" : "secondary"}>{e.status}</Badge>
                    {e.status !== "converted" && (
                      <Button size="sm" onClick={() => convertEnquiry(e._id)} className="gap-1">
                        <CheckCircle className="h-3.5 w-3.5" /> 1-Click Admit
                      </Button>
                    )}
                  </div>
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
