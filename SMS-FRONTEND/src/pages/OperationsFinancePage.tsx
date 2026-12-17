import { useEffect, useState } from "react";
import { DashboardLayout } from "@/components/DashboardLayout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { BookOpen, DollarSign, GraduationCap, Upload, UserCheck, Users } from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import api from "@/lib/api";

export default function Phase34SuitePage() {
  const { toast } = useToast();

  // Bulk import & invites
  const [csvText, setCsvText] = useState("name,class,section,rollNumber\n");
  const [importRole, setImportRole] = useState("student");
  const [invite, setInvite] = useState({ name: "", email: "", role: "accountant" });

  // Promotion
  const [students, setStudents] = useState<any[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [targetClass, setTargetClass] = useState("10");
  const [targetSection, setTargetSection] = useState("A");

  // Staff Attendance
  const [staffList, setStaffList] = useState<any[]>([]);
  const [staffDate, setStaffDate] = useState(new Date().toISOString().slice(0, 10));

  // Academics & Exams
  const [classrooms, setClassrooms] = useState<any[]>([]);
  const [roomNum, setRoomNum] = useState("");
  const [lessonTitle, setLessonTitle] = useState("");
  const [lessonSubject, setLessonSubject] = useState("Mathematics");
  const [lessonPlans, setLessonPlans] = useState<any[]>([]);

  // Finance (Expenses, Income, P&L, Gateway)
  const [pnl, setPnl] = useState<any>({});
  const [expenses, setExpenses] = useState<any[]>([]);
  const [incomes, setIncomes] = useState<any[]>([]);
  const [expForm, setExpForm] = useState({ title: "", amount: "", categoryName: "Utilities" });
  const [incForm, setIncForm] = useState({ title: "", amount: "", categoryName: "Other" });
  const [gateway, setGateway] = useState({ provider: "esewa", keyId: "EPAYTEST", isActive: true });

  const loadAll = () => {
    Promise.all([
      api.get("/admin/students").catch(() => ({ data: { data: [] } })),
      api.get(`/attendance/staff?date=${staffDate}`).catch(() => ({ data: { data: [] } })),
      api.get("/classrooms").catch(() => ({ data: { data: [] } })),
      api.get("/lesson-plans").catch(() => ({ data: { data: [] } })),
      api.get("/finance/summary").catch(() => ({ data: { data: {} } })),
      api.get("/finance/expenses").catch(() => ({ data: { data: [] } })),
      api.get("/finance/income").catch(() => ({ data: { data: [] } })),
      api.get("/finance/gateway").catch(() => ({ data: { data: {} } })),
    ]).then(([st, sa, cr, lp, pn, ex, inc, gw]) => {
      setStudents(st.data?.data || []);
      setStaffList(sa.data?.data || []);
      setClassrooms(cr.data?.data || []);
      setLessonPlans(lp.data?.data || []);
      setPnl(pn.data?.data || {});
      setExpenses(ex.data?.data || []);
      setIncomes(inc.data?.data || []);
      if (gw.data?.data) setGateway(gw.data.data);
    });
  };

  useEffect(() => {
    loadAll();
  }, [staffDate]);

  const handleBulkImport = async () => {
    try {
      const res = await api.post("/admin/users/bulk-import", { role: importRole, csvText });
      toast({ title: "Import Complete", description: res.data?.message });
      loadAll();
    } catch (err: any) {
      toast({ title: "Import Failed", description: err?.response?.data?.message || "Error", variant: "destructive" });
    }
  };

  const handleInvite = async () => {
    if (!invite.name || !invite.email) return;
    const res = await api.post("/admin/invitations", invite);
    toast({ title: "Invitation Created", description: `Token: ${res.data?.data?.token}` });
    setInvite({ name: "", email: "", role: "accountant" });
  };

  const handlePromote = async (graduate = false) => {
    if (selectedIds.length === 0) return;
    const res = await api.post("/admin/students/promote", {
      studentIds: selectedIds,
      targetClass,
      targetSection,
      graduate,
    });
    toast({ title: "Promotion Complete", description: res.data?.message });
    setSelectedIds([]);
    loadAll();
  };

  const saveStaffAttendance = async () => {
    await api.post("/attendance/staff", {
      date: staffDate,
      records: staffList.map((s) => ({ staffId: s.staffId, status: s.status || "present" })),
    });
    toast({ title: "Staff Attendance Saved" });
  };

  const addExpense = async () => {
    if (!expForm.title || !expForm.amount) return;
    await api.post("/finance/expenses", expForm);
    setExpForm({ title: "", amount: "", categoryName: "Utilities" });
    toast({ title: "Expense Recorded" });
    loadAll();
  };

  const addIncome = async () => {
    if (!incForm.title || !incForm.amount) return;
    await api.post("/finance/income", incForm);
    setIncForm({ title: "", amount: "", categoryName: "Other" });
    toast({ title: "Income Recorded" });
    loadAll();
  };

  const saveGateway = async () => {
    await api.put("/finance/gateway", gateway);
    toast({ title: "Payment Gateway Saved" });
  };

  return (
    <DashboardLayout>
      <div className="space-y-6 animate-fade-in">
        <div>
          <h1 className="text-2xl font-bold font-heading">Operations & Finance Suite</h1>
          <p className="text-sm text-muted-foreground mt-1">
            Bulk Import, Student Promotion, Staff Attendance, Academics, and Income/Expense Ledger.
          </p>
        </div>

        <Tabs defaultValue="finance" className="space-y-4">
          <TabsList className="flex-wrap h-auto">
            <TabsTrigger value="finance" className="gap-1.5"><DollarSign className="h-3.5 w-3.5" /> Finance & Gateway</TabsTrigger>
            <TabsTrigger value="import" className="gap-1.5"><Upload className="h-3.5 w-3.5" /> Bulk Import & Invites</TabsTrigger>
            <TabsTrigger value="promote" className="gap-1.5"><GraduationCap className="h-3.5 w-3.5" /> Student Promotion</TabsTrigger>
            <TabsTrigger value="staff-att" className="gap-1.5"><UserCheck className="h-3.5 w-3.5" /> Staff Attendance</TabsTrigger>
            <TabsTrigger value="academics" className="gap-1.5"><BookOpen className="h-3.5 w-3.5" /> Classrooms & Lesson Plans</TabsTrigger>
          </TabsList>

          <TabsContent value="finance" className="space-y-4">
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <Card><CardContent className="pt-6"><p className="text-xs text-muted-foreground">Tuition Collected</p><p className="text-xl font-bold">₹{pnl.tuitionCollected ?? 0}</p></CardContent></Card>
              <Card><CardContent className="pt-6"><p className="text-xs text-muted-foreground">Other Income</p><p className="text-xl font-bold">₹{pnl.otherIncome ?? 0}</p></CardContent></Card>
              <Card><CardContent className="pt-6"><p className="text-xs text-muted-foreground">Total Expenses</p><p className="text-xl font-bold text-destructive">₹{pnl.totalExpenses ?? 0}</p></CardContent></Card>
              <Card><CardContent className="pt-6"><p className="text-xs text-muted-foreground">Net Balance</p><p className="text-xl font-bold text-emerald-600">₹{pnl.netBalance ?? 0}</p></CardContent></Card>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Card>
                <CardHeader><CardTitle className="text-base">Record Expense</CardTitle></CardHeader>
                <CardContent className="space-y-3">
                  <div className="flex gap-2">
                    <Input placeholder="Expense title" value={expForm.title} onChange={(e) => setExpForm({ ...expForm, title: e.target.value })} />
                    <Input type="number" placeholder="Amount" value={expForm.amount} onChange={(e) => setExpForm({ ...expForm, amount: e.target.value })} />
                    <Button onClick={addExpense}>Add</Button>
                  </div>
                  {expenses.slice(0, 5).map((e) => (
                    <div key={e._id} className="flex justify-between text-xs p-2 border rounded">
                      <span>{e.title} ({e.categoryName})</span>
                      <span className="font-semibold">₹{e.amount}</span>
                    </div>
                  ))}
                </CardContent>
              </Card>

              <Card>
                <CardHeader><CardTitle className="text-base">Record Other Income</CardTitle></CardHeader>
                <CardContent className="space-y-3">
                  <div className="flex gap-2">
                    <Input placeholder="Income title" value={incForm.title} onChange={(e) => setIncForm({ ...incForm, title: e.target.value })} />
                    <Input type="number" placeholder="Amount" value={incForm.amount} onChange={(e) => setIncForm({ ...incForm, amount: e.target.value })} />
                    <Button onClick={addIncome}>Add</Button>
                  </div>
                  {incomes.slice(0, 5).map((i) => (
                    <div key={i._id} className="flex justify-between text-xs p-2 border rounded">
                      <span>{i.title} ({i.categoryName})</span>
                      <span className="font-semibold">₹{i.amount}</span>
                    </div>
                  ))}
                </CardContent>
              </Card>
            </div>

            <Card>
              <CardHeader><CardTitle className="text-base">Nepali Payment Gateway (Development / Sandbox)</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
                  <Select value={gateway.provider} onValueChange={(v) => setGateway({ ...gateway, provider: v })}>
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="esewa">eSewa (Sandbox: EPAYTEST)</SelectItem>
                      <SelectItem value="khalti">Khalti (Sandbox)</SelectItem>
                      <SelectItem value="mobile_banking">Mobile Banking (Coming Soon)</SelectItem>
                    </SelectContent>
                  </Select>
                  <Input placeholder="Merchant / Product Code (e.g. EPAYTEST)" value={gateway.keyId} onChange={(e) => setGateway({ ...gateway, keyId: e.target.value })} />
                  <Button variant={gateway.isActive ? "default" : "outline"} onClick={() => setGateway({ ...gateway, isActive: !gateway.isActive })}>
                    {gateway.isActive ? "Active" : "Disabled"}
                  </Button>
                  <Button onClick={saveGateway}>Save Gateway</Button>
                </div>
                <div className="rounded-lg bg-muted/50 p-3 text-xs text-muted-foreground space-y-1">
                  <p><strong>eSewa Sandbox:</strong> Product Code <code>EPAYTEST</code> · Test ID: <code>9806800001</code> · MPIN: <code>1122</code> · OTP: <code>123456</code></p>
                  <p><strong>Khalti Sandbox:</strong> Test ID: <code>9800000000</code> · MPIN: <code>1111</code> · OTP: <code>987654</code></p>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="import" className="space-y-4">
            <Card>
              <CardHeader><CardTitle className="text-base">Bulk CSV Import</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <Select
                  value={importRole}
                  onValueChange={(val) => {
                    setImportRole(val);
                    setCsvText(
                      val === "teacher"
                        ? "name,email,phone\nRamesh Kumar,ramesh@school.edu,9800000002"
                        : "name,class,section,rollNumber,email,phone\nNeha Sharma,10,A,001,neha@school.edu,9800000001"
                    );
                  }}
                >
                  <SelectTrigger className="w-48"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="student">Students</SelectItem>
                    <SelectItem value="teacher">Teachers</SelectItem>
                  </SelectContent>
                </Select>
                <div className="text-xs text-muted-foreground rounded-md bg-muted/50 p-2.5">
                  {importRole === "teacher" ? (
                    <>
                      <span className="font-medium text-foreground">Required:</span> <code>name, email</code> (unique per teacher) ·{" "}
                      <span className="font-medium text-foreground">Optional:</span> <code>phone</code>
                    </>
                  ) : (
                    <>
                      <span className="font-medium text-foreground">Required:</span> <code>name</code> ·{" "}
                      <span className="font-medium text-foreground">Optional:</span> <code>class</code> (default 10), <code>section</code> (default A), <code>rollNumber, email, phone</code>
                    </>
                  )}
                </div>
                <Textarea rows={4} value={csvText} onChange={(e) => setCsvText(e.target.value)} />
                <Button onClick={handleBulkImport}>Import CSV</Button>
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle className="text-base">Invite Staff / User</CardTitle></CardHeader>
              <CardContent className="grid grid-cols-1 md:grid-cols-4 gap-3">
                <Input placeholder="Full Name" value={invite.name} onChange={(e) => setInvite({ ...invite, name: e.target.value })} />
                <Input placeholder="Email" value={invite.email} onChange={(e) => setInvite({ ...invite, email: e.target.value })} />
                <Select value={invite.role} onValueChange={(v) => setInvite({ ...invite, role: v })}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="teacher">Teacher</SelectItem>
                    <SelectItem value="accountant">Accountant</SelectItem>
                    <SelectItem value="receptionist">Receptionist</SelectItem>
                    <SelectItem value="librarian">Librarian</SelectItem>
                  </SelectContent>
                </Select>
                <Button onClick={handleInvite}>Send Invite</Button>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="promote" className="space-y-4">
            <Card>
              <CardHeader><CardTitle className="text-base">Batch Student Promotion</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <div className="flex flex-wrap gap-2">
                  <Input className="w-32" placeholder="Target Class" value={targetClass} onChange={(e) => setTargetClass(e.target.value)} />
                  <Input className="w-24" placeholder="Section" value={targetSection} onChange={(e) => setTargetSection(e.target.value)} />
                  <Button onClick={() => handlePromote(false)}>Promote Selected ({selectedIds.length})</Button>
                  <Button variant="outline" onClick={() => handlePromote(true)}>Graduate Selected</Button>
                </div>
                <div className="max-h-64 overflow-y-auto space-y-1">
                  {students.map((s) => (
                    <label key={s._id} className="flex items-center gap-2 p-2 border rounded text-sm cursor-pointer">
                      <input
                        type="checkbox"
                        checked={selectedIds.includes(s._id)}
                        onChange={(e) =>
                          setSelectedIds((prev) => (e.target.checked ? [...prev, s._id] : prev.filter((x) => x !== s._id)))
                        }
                      />
                      <span>{s.name}</span>
                      <Badge variant="outline">{s.class}-{s.section}</Badge>
                    </label>
                  ))}
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="staff-att">
            <Card>
              <CardHeader className="flex flex-row items-center justify-between">
                <CardTitle className="text-base">Staff Attendance</CardTitle>
                <div className="flex gap-2">
                  <Input type="date" value={staffDate} onChange={(e) => setStaffDate(e.target.value)} className="w-44" />
                  <Button onClick={saveStaffAttendance}>Save Attendance</Button>
                </div>
              </CardHeader>
              <CardContent className="space-y-2">
                {staffList.map((st, idx) => (
                  <div key={st.staffId} className="flex items-center justify-between p-2.5 border rounded text-sm">
                    <span>{st.name} <span className="text-xs text-muted-foreground">({st.role})</span></span>
                    <Select
                      value={st.status || "present"}
                      onValueChange={(v) => setStaffList((prev) => prev.map((x, i) => (i === idx ? { ...x, status: v } : x)))}
                    >
                      <SelectTrigger className="w-32"><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="present">Present</SelectItem>
                        <SelectItem value="absent">Absent</SelectItem>
                        <SelectItem value="late">Late</SelectItem>
                        <SelectItem value="leave">Leave</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                ))}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="academics" className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Card>
              <CardHeader><CardTitle className="text-base">Classrooms</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <div className="flex gap-2">
                  <Input placeholder="Room No (e.g. 101)" value={roomNum} onChange={(e) => setRoomNum(e.target.value)} />
                  <Button onClick={async () => {
                    if (!roomNum) return;
                    await api.post("/classrooms", { roomNumber: roomNum });
                    setRoomNum("");
                    loadAll();
                  }}>Add</Button>
                </div>
                {classrooms.map((c) => (
                  <div key={c._id} className="p-2 border rounded text-xs flex justify-between">
                    <span>Room {c.roomNumber} ({c.roomType})</span>
                    <span>Cap: {c.capacity}</span>
                  </div>
                ))}
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle className="text-base">Saved Lesson Plans</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <div className="flex gap-2">
                  <Input placeholder="Lesson Title" value={lessonTitle} onChange={(e) => setLessonTitle(e.target.value)} />
                  <Input placeholder="Subject" value={lessonSubject} onChange={(e) => setLessonSubject(e.target.value)} />
                  <Button onClick={async () => {
                    if (!lessonTitle) return;
                    await api.post("/lesson-plans", { title: lessonTitle, subject: lessonSubject });
                    setLessonTitle("");
                    loadAll();
                  }}>Save</Button>
                </div>
                {lessonPlans.map((lp) => (
                  <div key={lp._id} className="p-2 border rounded text-xs flex justify-between">
                    <span>{lp.title} ({lp.subject})</span>
                    <Badge variant="outline">{lp.status}</Badge>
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
