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
import { CalendarCheck, Wallet, School, Printer } from "lucide-react";
import { QrCodeBox } from "@/components/QrCodeBox";

export default function MyHRPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab = searchParams.get("tab") || "leaves";

  const [hrData, setHrData] = useState<any>(null);
  const [classes, setClasses] = useState<any[]>([]);
  const [leaveForm, setLeaveForm] = useState({ leaveTypeId: "", startDate: "", endDate: "", days: "1", reason: "" });

  const loadAll = async () => {
    try {
      const [me, cls] = await Promise.all([api.get("/hr/me"), api.get("/hr/me/classes")]);
      setHrData(me.data.data);
      setClasses(cls.data.data || []);
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to load teacher HR data");
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const applyLeave = async () => {
    if (!leaveForm.leaveTypeId || !leaveForm.startDate || !leaveForm.endDate) {
      return toast.error("Select leave type, start date, and end date");
    }
    await api.post("/hr/me/leave", leaveForm);
    setLeaveForm({ leaveTypeId: "", startDate: "", endDate: "", days: "1", reason: "" });
    toast.success("Leave request submitted");
    loadAll();
  };

  const leaveTypes = hrData?.leaveTypes || [];
  const balances = hrData?.balances || [];
  const leaves = hrData?.leaves || [];
  const payslips = hrData?.payslips || [];

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">My HR &amp; Classes</h1>
          <p className="text-sm text-muted-foreground">Apply for leave, view payslips, and manage your assigned classes.</p>
        </div>

        {hrData?.staff && (
          <Card>
            <CardContent className="pt-6 flex items-center justify-between gap-4 text-sm">
              <div className="space-y-1">
                <div className="text-lg font-bold">{hrData.staff.fullName}</div>
                <div className="text-muted-foreground">Employee Code: <span className="font-mono">{hrData.staff.employeeCode}</span></div>
                <div className="text-muted-foreground">Email: {hrData.staff.email || "—"} · Type: <span className="capitalize">{hrData.staff.staffType}</span></div>
              </div>
              <QrCodeBox value={`${window.location.origin}/verify/staff/${hrData.staff._id}`} size={112} />
            </CardContent>
          </Card>
        )}

        <Tabs value={activeTab} onValueChange={(v) => setSearchParams({ tab: v })} className="space-y-4">
          <TabsList>
            <TabsTrigger value="leaves" className="gap-2"><CalendarCheck className="h-4 w-4" /> My Leaves</TabsTrigger>
            <TabsTrigger value="payslips" className="gap-2"><Wallet className="h-4 w-4" /> My Payslips ({payslips.length})</TabsTrigger>
            <TabsTrigger value="classes" className="gap-2"><School className="h-4 w-4" /> My Classes ({classes.length})</TabsTrigger>
          </TabsList>

          <TabsContent value="leaves" className="space-y-4">
            <Card>
              <CardHeader><CardTitle className="text-base">Apply for Leave</CardTitle></CardHeader>
              <CardContent className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <select className="border rounded-md px-3 py-2 text-sm bg-background" value={leaveForm.leaveTypeId} onChange={(e) => setLeaveForm({ ...leaveForm, leaveTypeId: e.target.value })}>
                  <option value="">Select Leave Type</option>
                  {leaveTypes.map((lt: any) => <option key={lt._id} value={lt._id}>{lt.name}</option>)}
                </select>
                <Input type="date" value={leaveForm.startDate} onChange={(e) => setLeaveForm({ ...leaveForm, startDate: e.target.value })} />
                <Input type="date" value={leaveForm.endDate} onChange={(e) => setLeaveForm({ ...leaveForm, endDate: e.target.value })} />
                <Input type="number" placeholder="Days" value={leaveForm.days} onChange={(e) => setLeaveForm({ ...leaveForm, days: e.target.value })} />
                <Input placeholder="Reason" value={leaveForm.reason} onChange={(e) => setLeaveForm({ ...leaveForm, reason: e.target.value })} />
                <Button onClick={applyLeave} className="w-fit">Submit Leave</Button>
              </CardContent>
            </Card>

            {balances.length > 0 && (
              <Card>
                <CardHeader><CardTitle className="text-base">Leave Balances</CardTitle></CardHeader>
                <CardContent className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  {balances.map((b: any) => (
                    <div key={b._id} className="border rounded-lg p-3 text-sm">
                      <div className="font-medium">{b.leaveTypeName}</div>
                      <div className="text-xs text-muted-foreground">Remaining: {b.remaining} / {b.totalDays} days</div>
                    </div>
                  ))}
                </CardContent>
              </Card>
            )}

            <Card>
              <CardHeader><CardTitle className="text-base">Leave History ({leaves.length})</CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {leaves.map((lv: any) => (
                  <div key={lv._id} className="flex items-center justify-between border rounded p-3 text-sm">
                    <span>{lv.leaveTypeName} ({lv.days}d) · {lv.startDate} to {lv.endDate}</span>
                    <Badge variant={lv.status === "approved" ? "default" : lv.status === "rejected" ? "destructive" : "secondary"}>{lv.status}</Badge>
                  </div>
                ))}
                {leaves.length === 0 && <p className="text-sm text-muted-foreground">No leave requests yet.</p>}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="payslips">
            <Card>
              <CardHeader className="flex flex-row items-center justify-between">
                <CardTitle className="text-base">My Payslips</CardTitle>
                <Button size="sm" variant="outline" onClick={() => window.print()} className="gap-1"><Printer className="h-3.5 w-3.5" /> Print</Button>
              </CardHeader>
              <CardContent className="space-y-2">
                {payslips.map((ps: any) => (
                  <div key={ps._id} className="flex items-center justify-between border rounded-lg p-3 text-sm">
                    <div>
                      <div className="font-medium">Payslip {ps.month}/{ps.year}</div>
                      <div className="text-xs text-muted-foreground">Basic: {ps.basicSalary} · Allowances: {ps.allowances} · Deductions: {ps.deductions}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold">Net: {ps.netSalary}</span>
                      <Badge>{ps.status}</Badge>
                    </div>
                  </div>
                ))}
                {payslips.length === 0 && <p className="text-sm text-muted-foreground">No payslips generated yet.</p>}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="classes" className="space-y-4">
            {classes.map((c: any) => (
              <Card key={c._id}>
                <CardHeader><CardTitle className="text-base">{c.name} {c.section} ({c.studentCount} students)</CardTitle></CardHeader>
                <CardContent className="space-y-1 text-sm">
                  {c.students.map((s: any) => (
                    <div key={s._id} className="flex justify-between border-b py-1.5 last:border-0">
                      <span>{s.name}</span>
                      <span className="text-xs text-muted-foreground">{s.studentId} · Roll {s.rollNumber || "—"}</span>
                    </div>
                  ))}
                </CardContent>
              </Card>
            ))}
            {classes.length === 0 && <p className="text-sm text-muted-foreground">No classes assigned as class teacher.</p>}
          </TabsContent>
        </Tabs>
      </div>
    </DashboardLayout>
  );
}
