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
import { Users, CalendarCheck, Wallet, Building2, CheckCircle2, XCircle, FileText } from "lucide-react";
import { QrCodeBox } from "@/components/QrCodeBox";
import { StaffDocumentsPanel } from "@/components/hr/StaffDocumentsPanel";

export default function StaffHRPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab = searchParams.get("tab") || "staff";
  const [departments, setDepartments] = useState<any[]>([]);
  const [designations, setDesignations] = useState<any[]>([]);
  const [staff, setStaff] = useState<any[]>([]);
  const [leaveTypes, setLeaveTypes] = useState<any[]>([]);
  const [leaves, setLeaves] = useState<any[]>([]);
  const [salaries, setSalaries] = useState<any[]>([]);
  const [payrolls, setPayrolls] = useState<any[]>([]);

  const [deptName, setDeptName] = useState("");
  const [staffSearch, setStaffSearch] = useState("");
  const [staffTypeFilter, setStaffTypeFilter] = useState("all");
  const [staffSort, setStaffSort] = useState("name_asc");
  const [desigName, setDesigName] = useState("");
  const [staffForm, setStaffForm] = useState({ employeeCode: "", fullName: "", email: "", phone: "", staffType: "teaching", departmentId: "", designationId: "" });
  const [ltName, setLtName] = useState("");
  const [leaveForm, setLeaveForm] = useState({ staffId: "", leaveTypeId: "", startDate: "", endDate: "", days: "1", reason: "" });
  const [salForm, setSalForm] = useState({ staffId: "", basicSalary: "", allowances: "0", deductions: "0" });
  const [payrollForm, setPayrollForm] = useState({ month: String(new Date().getMonth() + 1), year: String(new Date().getFullYear()) });

  const loadAll = async () => {
    try {
      const [d, dg, st, lt, lv, sal, pr] = await Promise.all([
        api.get("/hr/departments"),
        api.get("/hr/designations"),
        api.get(`/hr/staff?search=${encodeURIComponent(staffSearch)}&staffType=${staffTypeFilter}&sort=${staffSort}`),
        api.get("/hr/leave-types"),
        api.get("/hr/leaves"),
        api.get("/hr/salaries"),
        api.get("/hr/payroll"),
      ]);
      setDepartments(d.data.data || []);
      setDesignations(dg.data.data || []);
      setStaff(st.data.data || []);
      setLeaveTypes(lt.data.data || []);
      setLeaves(lv.data.data || []);
      setSalaries(sal.data.data || []);
      setPayrolls(pr.data.data || []);
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to load HR data");
    }
  };

  useEffect(() => {
    loadAll();
  }, [staffSearch, staffTypeFilter, staffSort]);

  const addDepartment = async () => {
    if (!deptName.trim()) return;
    await api.post("/hr/departments", { name: deptName });
    setDeptName("");
    toast.success("Department added");
    loadAll();
  };

  const addDesignation = async () => {
    if (!desigName.trim()) return;
    await api.post("/hr/designations", { name: desigName });
    setDesigName("");
    toast.success("Designation added");
    loadAll();
  };

  const addStaff = async () => {
    if (!staffForm.employeeCode || !staffForm.fullName) return toast.error("Code & Name required");
    await api.post("/hr/staff", staffForm);
    setStaffForm({ employeeCode: "", fullName: "", email: "", phone: "", staffType: "teaching", departmentId: "", designationId: "" });
    toast.success("Staff member added");
    loadAll();
  };

  const addLeaveType = async () => {
    if (!ltName.trim()) return;
    await api.post("/hr/leave-types", { name: ltName, annualQuota: 12 });
    setLtName("");
    toast.success("Leave type added");
    loadAll();
  };

  const applyLeave = async () => {
    if (!leaveForm.staffId || !leaveForm.leaveTypeId || !leaveForm.startDate || !leaveForm.endDate) {
      return toast.error("Fill all leave fields");
    }
    await api.post("/hr/leaves", leaveForm);
    setLeaveForm({ staffId: "", leaveTypeId: "", startDate: "", endDate: "", days: "1", reason: "" });
    toast.success("Leave request submitted");
    loadAll();
  };

  const handleLeaveAction = async (id: string, action: "approve" | "reject") => {
    await api.post(`/hr/leaves/${id}/${action}`, {});
    toast.success(`Leave ${action}d`);
    loadAll();
  };

  const saveSalary = async () => {
    if (!salForm.staffId || !salForm.basicSalary) return toast.error("Select staff & basic salary");
    await api.post("/hr/salaries", salForm);
    setSalForm({ staffId: "", basicSalary: "", allowances: "0", deductions: "0" });
    toast.success("Salary structure saved");
    loadAll();
  };

  const runPayroll = async () => {
    try {
      await api.post("/hr/payroll", payrollForm);
      toast.success("Payroll generated");
      loadAll();
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Payroll failed");
    }
  };

  const markPayrollPaid = async (id: string) => {
    await api.post(`/hr/payroll/${id}/pay`, {});
    toast.success("Payroll marked as paid");
    loadAll();
  };

  return (
    <DashboardLayout>
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Staff HR & Payroll</h1>
        <p className="text-sm text-muted-foreground">Manage staff directory, departments, leaves, and monthly payroll.</p>
      </div>

      <Tabs value={activeTab} onValueChange={(v) => setSearchParams({ tab: v })} className="space-y-4">
        <TabsList>
          <TabsTrigger value="staff" className="gap-2"><Users className="h-4 w-4" /> Staff Directory</TabsTrigger>
          <TabsTrigger value="attendance" className="gap-2"><CalendarCheck className="h-4 w-4" /> Staff Attendance</TabsTrigger>
          <TabsTrigger value="departments" className="gap-2"><Building2 className="h-4 w-4" /> Departments</TabsTrigger>
          <TabsTrigger value="leaves" className="gap-2"><CalendarCheck className="h-4 w-4" /> Leaves</TabsTrigger>
          <TabsTrigger value="payroll" className="gap-2"><Wallet className="h-4 w-4" /> Payroll</TabsTrigger>
          <TabsTrigger value="documents" className="gap-2"><FileText className="h-4 w-4" /> Staff Documents</TabsTrigger>
        </TabsList>

        <TabsContent value="staff" className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="text-base">Add Staff Member</CardTitle></CardHeader>
            <CardContent className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <Input placeholder="Employee Code (e.g. EMP-001)" value={staffForm.employeeCode} onChange={(e) => setStaffForm({ ...staffForm, employeeCode: e.target.value })} />
              <Input placeholder="Full Name" value={staffForm.fullName} onChange={(e) => setStaffForm({ ...staffForm, fullName: e.target.value })} />
              <Input placeholder="Email" value={staffForm.email} onChange={(e) => setStaffForm({ ...staffForm, email: e.target.value })} />
              <Input placeholder="Phone" value={staffForm.phone} onChange={(e) => setStaffForm({ ...staffForm, phone: e.target.value })} />
              <select className="border rounded-md px-3 py-2 text-sm bg-background" value={staffForm.departmentId} onChange={(e) => setStaffForm({ ...staffForm, departmentId: e.target.value })}>
                <option value="">Select Department</option>
                {departments.map((d) => <option key={d._id} value={d._id}>{d.name}</option>)}
              </select>
              <select className="border rounded-md px-3 py-2 text-sm bg-background" value={staffForm.designationId} onChange={(e) => setStaffForm({ ...staffForm, designationId: e.target.value })}>
                <option value="">Select Designation</option>
                {designations.map((d) => <option key={d._id} value={d._id}>{d.name}</option>)}
              </select>
              <Button onClick={addStaff} className="md:col-span-3 w-fit">Add Staff</Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-wrap flex-row items-center justify-between gap-3">
              <CardTitle className="text-base">Staff List ({staff.length})</CardTitle>
              <div className="flex flex-wrap gap-2">
                <Input className="w-48" placeholder="Search name, code, email..." value={staffSearch} onChange={(e) => setStaffSearch(e.target.value)} />
                <select className="border rounded-md px-2 py-1.5 text-sm bg-background" value={staffTypeFilter} onChange={(e) => setStaffTypeFilter(e.target.value)}>
                  <option value="all">All Categories</option>
                  <option value="teaching">Teaching</option>
                  <option value="non_teaching">Non-Teaching</option>
                  <option value="admin">Administration</option>
                </select>
                <select className="border rounded-md px-2 py-1.5 text-sm bg-background" value={staffSort} onChange={(e) => setStaffSort(e.target.value)}>
                  <option value="name_asc">Name (A-Z)</option>
                  <option value="name_desc">Name (Z-A)</option>
                  <option value="code_asc">Employee Code</option>
                </select>
              </div>
            </CardHeader>
            <CardContent className="space-y-2">
              {staff.map((s) => (
                <div key={s._id} className="flex items-center justify-between border rounded-lg p-3 text-sm gap-3">
                  <div>
                    <div className="font-medium">{s.fullName} <span className="text-xs text-muted-foreground">({s.employeeCode})</span></div>
                    <div className="text-xs text-muted-foreground">{s.departmentName || "No Dept"} · {s.designationName || "No Designation"} · {s.email}</div>
                  </div>
                  <div className="flex items-center gap-3">
                    <Badge variant={s.isActive ? "default" : "secondary"}>{s.staffType}</Badge>
                    <QrCodeBox value={`${window.location.origin}/verify/staff/${s._id}`} size={104} />
                  </div>
                </div>
              ))}
              {staff.length === 0 && <p className="text-sm text-muted-foreground">No staff members yet.</p>}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="attendance" className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="text-base">Mark Today&apos;s Staff Attendance (Admin Only)</CardTitle></CardHeader>
            <CardContent className="space-y-2">
              {staff.map((s) => (
                <div key={s._id} className="flex items-center justify-between border rounded-lg p-3 text-sm">
                  <div>
                    <div className="font-medium">{s.fullName} <span className="text-xs text-muted-foreground">({s.employeeCode})</span></div>
                    <div className="text-xs text-muted-foreground">{s.departmentName || "No Dept"} · {s.designationName || "No Designation"}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button
                      size="sm"
                      variant={s.todayAttendance === "present" ? "default" : "outline"}
                      className={s.todayAttendance === "present" ? "bg-green-600 hover:bg-green-700 text-white font-bold" : "text-green-600 border-green-600/40"}
                      onClick={async () => {
                        await api.post("/attendance/qr-scan", { qrValue: `/verify/staff/${s._id}`, status: "present" });
                        toast.success(`Marked ${s.fullName} Present`);
                        loadAll();
                      }}
                    >
                      Present
                    </Button>
                    <Button
                      size="sm"
                      variant={s.todayAttendance === "absent" ? "default" : "outline"}
                      className={s.todayAttendance === "absent" ? "bg-red-600 hover:bg-red-700 text-white font-bold" : "text-red-600 border-red-600/40"}
                      onClick={async () => {
                        await api.post("/attendance/qr-scan", { qrValue: `/verify/staff/${s._id}`, status: "absent" });
                        toast.info(`Marked ${s.fullName} Absent`);
                        loadAll();
                      }}
                    >
                      Absent
                    </Button>
                    <Button
                      size="sm"
                      variant={s.todayAttendance === "late" ? "default" : "outline"}
                      className={s.todayAttendance === "late" ? "bg-amber-600 hover:bg-amber-700 text-white font-bold" : "text-amber-600 border-amber-600/40"}
                      onClick={async () => {
                        await api.post("/attendance/qr-scan", { qrValue: `/verify/staff/${s._id}`, status: "late" });
                        toast.info(`Marked ${s.fullName} Late`);
                        loadAll();
                      }}
                    >
                      Late
                    </Button>
                  </div>
                </div>
              ))}
              {staff.length === 0 && <p className="text-sm text-muted-foreground">No staff members yet.</p>}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="departments" className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <Card>
            <CardHeader><CardTitle className="text-base">Departments</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <div className="flex gap-2">
                <Input placeholder="Department name" value={deptName} onChange={(e) => setDeptName(e.target.value)} />
                <Button onClick={addDepartment}>Add</Button>
              </div>
              {departments.map((d) => <div key={d._id} className="border rounded p-2 text-sm">{d.name}</div>)}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle className="text-base">Designations</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <div className="flex gap-2">
                <Input placeholder="Designation name" value={desigName} onChange={(e) => setDesigName(e.target.value)} />
                <Button onClick={addDesignation}>Add</Button>
              </div>
              {designations.map((d) => <div key={d._id} className="border rounded p-2 text-sm">{d.name}</div>)}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="leaves" className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="text-base">Leave Types & Apply Leave</CardTitle></CardHeader>
            <CardContent className="space-y-4">
              <div className="flex gap-2 max-w-md">
                <Input placeholder="New Leave Type (e.g. Sick Leave)" value={ltName} onChange={(e) => setLtName(e.target.value)} />
                <Button onClick={addLeaveType}>Add Type</Button>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-2 border-t">
                <select className="border rounded-md px-3 py-2 text-sm bg-background" value={leaveForm.staffId} onChange={(e) => setLeaveForm({ ...leaveForm, staffId: e.target.value })}>
                  <option value="">Select Staff</option>
                  {staff.map((s) => <option key={s._id} value={s._id}>{s.fullName}</option>)}
                </select>
                <select className="border rounded-md px-3 py-2 text-sm bg-background" value={leaveForm.leaveTypeId} onChange={(e) => setLeaveForm({ ...leaveForm, leaveTypeId: e.target.value })}>
                  <option value="">Select Leave Type</option>
                  {leaveTypes.map((lt) => <option key={lt._id} value={lt._id}>{lt.name}</option>)}
                </select>
                <Input type="number" placeholder="Days" value={leaveForm.days} onChange={(e) => setLeaveForm({ ...leaveForm, days: e.target.value })} />
                <Input type="date" value={leaveForm.startDate} onChange={(e) => setLeaveForm({ ...leaveForm, startDate: e.target.value })} />
                <Input type="date" value={leaveForm.endDate} onChange={(e) => setLeaveForm({ ...leaveForm, endDate: e.target.value })} />
                <Input placeholder="Reason" value={leaveForm.reason} onChange={(e) => setLeaveForm({ ...leaveForm, reason: e.target.value })} />
                <Button onClick={applyLeave} className="w-fit">Submit Leave</Button>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="text-base">Leave Requests</CardTitle></CardHeader>
            <CardContent className="space-y-2">
              {leaves.map((lv) => (
                <div key={lv._id} className="flex items-center justify-between border rounded-lg p-3 text-sm">
                  <div>
                    <div className="font-medium">{lv.staffName} — {lv.leaveTypeName} ({lv.days}d)</div>
                    <div className="text-xs text-muted-foreground">{lv.startDate} to {lv.endDate} · {lv.reason}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant={lv.status === "approved" ? "default" : lv.status === "rejected" ? "destructive" : "secondary"}>{lv.status}</Badge>
                    {lv.status === "pending" && (
                      <>
                        <Button size="sm" variant="outline" onClick={() => handleLeaveAction(lv._id, "approve")}><CheckCircle2 className="h-4 w-4 text-green-600" /></Button>
                        <Button size="sm" variant="outline" onClick={() => handleLeaveAction(lv._id, "reject")}><XCircle className="h-4 w-4 text-red-600" /></Button>
                      </>
                    )}
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="payroll" className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="text-base">Salary Structure</CardTitle></CardHeader>
            <CardContent className="grid grid-cols-1 md:grid-cols-4 gap-3">
              <select className="border rounded-md px-3 py-2 text-sm bg-background" value={salForm.staffId} onChange={(e) => setSalForm({ ...salForm, staffId: e.target.value })}>
                <option value="">Select Staff</option>
                {staff.map((s) => <option key={s._id} value={s._id}>{s.fullName}</option>)}
              </select>
              <Input type="number" placeholder="Basic Salary" value={salForm.basicSalary} onChange={(e) => setSalForm({ ...salForm, basicSalary: e.target.value })} />
              <Input type="number" placeholder="Allowances" value={salForm.allowances} onChange={(e) => setSalForm({ ...salForm, allowances: e.target.value })} />
              <Input type="number" placeholder="Deductions" value={salForm.deductions} onChange={(e) => setSalForm({ ...salForm, deductions: e.target.value })} />
              <Button onClick={saveSalary} className="w-fit">Save Salary</Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="text-base">Monthly Payroll Runs</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <div className="flex gap-2 items-center">
                <Input type="number" className="w-24" placeholder="Month" value={payrollForm.month} onChange={(e) => setPayrollForm({ ...payrollForm, month: e.target.value })} />
                <Input type="number" className="w-28" placeholder="Year" value={payrollForm.year} onChange={(e) => setPayrollForm({ ...payrollForm, year: e.target.value })} />
                <Button onClick={runPayroll}>Run Payroll</Button>
              </div>
              {payrolls.map((pr) => (
                <div key={pr._id} className="flex items-center justify-between border rounded-lg p-3 text-sm">
                  <div>
                    <div className="font-medium">Payroll {pr.month}/{pr.year}</div>
                    <div className="text-xs text-muted-foreground">{pr.payslipCount} payslips · Total Net: {pr.totalNet}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge>{pr.status}</Badge>
                    {pr.status !== "paid" && <Button size="sm" onClick={() => markPayrollPaid(pr._id)}>Mark Paid</Button>}
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="documents">
          <StaffDocumentsPanel staffList={staff} />
        </TabsContent>
      </Tabs>
    </div>
    </DashboardLayout>
  );
}
