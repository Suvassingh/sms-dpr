import React, { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import jsPDF from "jspdf";
import { DashboardLayout } from "@/components/DashboardLayout";
import api from "@/lib/api";
import { toast } from "sonner";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Bus,
  BedDouble,
  BookOpen,
  Calendar,
  CheckCircle2,
  ClipboardCheck,
  CreditCard,
  Download,
  ExternalLink,
  FileText,
  IdCard,
  Loader2,
  MapPin,
  Printer,
  Search,
  Upload,
  Wallet,
} from "lucide-react";
import { QrCodeBox } from "@/components/QrCodeBox";

export default function StudentPortalPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab = searchParams.get("tab") || "idcard";
  const [data, setData] = useState<any>(null);
  const [fees, setFees] = useState<any[]>([]);
  const [feeSummary, setFeeSummary] = useState<any>({ paid: 0, pending: 0, total: 0 });
  const [payTarget, setPayTarget] = useState<any | null>(null);
  const [payingProvider, setPayingProvider] = useState<string | null>(null);

  // SP-04: Student Portal Homework View & Submit state
  const [hwFilter, setHwFilter] = useState<"all" | "pending" | "submitted" | "graded">("all");
  const [hwSearch, setHwSearch] = useState("");
  const [submitTarget, setSubmitTarget] = useState<any | null>(null);
  const [subNote, setSubNote] = useState("");
  const [subPdf, setSubPdf] = useState<File | null>(null);
  const [isResubmit, setIsResubmit] = useState(false);
  const [submittingHw, setSubmittingHw] = useState(false);

  const loadPortalSummary = useCallback(() => {
    api
      .get("/student/portal/summary")
      .then((res) => setData(res.data.data))
      .catch((err) => toast.error(err?.response?.data?.message || "Failed to load student portal"));
  }, []);

  const loadFees = useCallback(() => {
    api
      .get("/fees/student/me")
      .then((res) => {
        const d = res.data?.data || {};
        setFees(d.fees || []);
        setFeeSummary(d.summary || { paid: 0, pending: 0, total: 0 });
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    loadPortalSummary();
    loadFees();
  }, [loadPortalSummary, loadFees]);

  const idCard = data?.idCard;
  const homeworkList: any[] = data?.homework || [];
  const hwSummary = data?.homeworkSummary || {
    total: homeworkList.length,
    pending: 0,
    submitted: 0,
    graded: 0,
  };
  const transport = data?.transport || { routes: [], trips: [], assignment: null };
  const hostel = data?.hostel;
  const library = data?.library || [];

  const filteredHomework = homeworkList.filter((hw) => {
    const sub = hw.mySubmission;
    const statusKey = !sub ? "pending" : sub.status === "graded" ? "graded" : "submitted";
    if (hwFilter !== "all" && statusKey !== hwFilter) return false;
    if (hwSearch.trim()) {
      const q = hwSearch.toLowerCase();
      return (
        (hw.title || "").toLowerCase().includes(q) ||
        (hw.subject || "").toLowerCase().includes(q) ||
        (hw.description || "").toLowerCase().includes(q)
      );
    }
    return true;
  });

  const openSubmitModal = (hw: any, resubmit = false) => {
    setSubmitTarget(hw);
    setIsResubmit(resubmit);
    setSubNote(hw.mySubmission?.note || "");
    setSubPdf(null);
  };

  const handleHomeworkSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!submitTarget) return;
    if (!subPdf && !subNote.trim()) {
      toast.error("Attach your PDF solution or enter submission notes.");
      return;
    }
    if (subPdf && !subPdf.name.toLowerCase().endsWith(".pdf")) {
      toast.error("Only PDF (.pdf) files are accepted for homework submission.");
      return;
    }
    setSubmittingHw(true);
    try {
      const fd = new FormData();
      if (subPdf) fd.append("file", subPdf);
      if (subNote.trim()) fd.append("note", subNote.trim());
      if (isResubmit) fd.append("resubmit", "true");
      await api.post(`/homework/${submitTarget._id || submitTarget.id}/submit`, fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      toast.success(isResubmit ? "Homework re-uploaded!" : "Homework submitted!");
      setSubmitTarget(null);
      setSubPdf(null);
      setSubNote("");
      loadPortalSummary();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to submit homework.");
    } finally {
      setSubmittingHw(false);
    }
  };

  const handleOnlinePay = async (provider: string) => {
    if (!payTarget) return;
    setPayingProvider(provider);
    try {
      const chkBody: any = {
        provider,
        returnUrl: `${window.location.origin}/student-portal?tab=fees`,
      };
      if (payTarget.isVirtual) {
        chkBody.feeStructureId = payTarget.feeStructure?._id || payTarget._id;
      } else {
        chkBody.feePaymentId = payTarget._id;
      }
      const orderRes = await api.post("/fees/checkout", chkBody);
      const fpId = orderRes.data?.data?.feePaymentId || payTarget._id;
      const verifyRes = await api.post("/fees/verify-online-payment", {
        feePaymentId: fpId,
        provider,
      });
      toast.success(
        verifyRes.data?.message || `Paid via ${provider.toUpperCase()}! Receipt: ${verifyRes.data?.data?.receiptNo}`
      );
      setPayTarget(null);
      loadFees();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Online payment failed.");
    } finally {
      setPayingProvider(null);
    }
  };

  const downloadReceiptPdf = (f: any) => {
    const doc = new jsPDF();
    doc.setFont("helvetica", "bold");
    doc.setFontSize(16);
    doc.text(idCard?.schoolName || "School Fee Receipt", 105, 20, { align: "center" });
    doc.setFontSize(11);
    doc.setFont("helvetica", "normal");
    doc.text(`Receipt No: ${f.receiptNo || "PAID"}`, 20, 38);
    doc.text(`Student: ${idCard?.name || "Student"} (${idCard?.studentId || ""})`, 20, 46);
    doc.text(`Class: ${idCard?.className || ""} ${idCard?.section || ""}`, 20, 54);
    doc.text(`Fee Head: ${f.title}`, 20, 66);
    if (f.discountAmount && f.discountAmount > 0) {
      doc.text(`Gross Fee: Rs. ${f.grossAmount ?? f.amount}`, 20, 74);
      doc.text(`Scholarship / Discount: -Rs. ${f.discountAmount}`, 20, 82);
    }
    doc.setFont("helvetica", "bold");
    doc.text(`Amount Paid: Rs. ${f.paidAmount}`, 20, 92);
    doc.setFont("helvetica", "normal");
    doc.text(`Payment Mode: ${(f.paymentMode || "online").toUpperCase()}`, 20, 100);
    doc.text(`Date: ${f.paidDate ? new Date(f.paidDate).toLocaleString() : new Date().toLocaleDateString()}`, 20, 108);
    doc.save(`receipt_${f.receiptNo || f._id}.pdf`);
  };

  const downloadIdCardPdf = () => {
    if (!idCard) return;
    const doc = new jsPDF({ orientation: "landscape", unit: "mm", format: [86, 54] });
    doc.setFillColor(249, 115, 22);
    doc.rect(0, 0, 86, 12, "F");
    doc.setTextColor(255, 255, 255);
    doc.setFont("helvetica", "bold");
    doc.setFontSize(9);
    doc.text(idCard.schoolName || "SCHOOL IDENTITY CARD", 43, 7.5, { align: "center" });
    doc.setTextColor(20, 20, 20);
    doc.setFontSize(10);
    doc.text(idCard.name || "Student", 6, 20);
    doc.setFont("helvetica", "normal");
    doc.setFontSize(7.5);
    doc.text(`ID: ${idCard.studentId || "—"}`, 6, 27);
    doc.text(`Class: ${idCard.className || "—"} ${idCard.section ? `(${idCard.section})` : ""}`, 6, 33);
    doc.text(`Roll No: ${idCard.rollNumber || "—"}`, 6, 39);
    doc.text(`Blood Group: ${idCard.bloodGroup || "—"}`, 6, 45);
    doc.save(`id_card_${idCard.studentId || "student"}.pdf`);
  };

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Student Portal</h1>
          <p className="text-sm text-muted-foreground">
            View your digital ID card, submit homework PDFs, pay fees online, check bus tracking, hostel allocation, and library books.
          </p>
        </div>

        <Tabs value={activeTab} onValueChange={(v) => setSearchParams({ tab: v })} className="space-y-4">
          <TabsList className="flex-wrap h-auto">
            <TabsTrigger value="idcard" className="gap-2"><IdCard className="h-4 w-4" /> Digital ID Card</TabsTrigger>
            <TabsTrigger value="homework" className="gap-2">
              <ClipboardCheck className="h-4 w-4" /> My Homework ({hwSummary.pending > 0 ? `${hwSummary.pending} due` : homeworkList.length})
            </TabsTrigger>
            <TabsTrigger value="fees" className="gap-2"><Wallet className="h-4 w-4" /> Fees & Online Pay</TabsTrigger>
            <TabsTrigger value="transport" className="gap-2"><Bus className="h-4 w-4" /> My Transport</TabsTrigger>
            <TabsTrigger value="hostel" className="gap-2"><BedDouble className="h-4 w-4" /> My Hostel</TabsTrigger>
            <TabsTrigger value="library" className="gap-2"><BookOpen className="h-4 w-4" /> My Library ({library.length})</TabsTrigger>
          </TabsList>

          {/* ── DIGITAL ID CARD ── */}
          <TabsContent value="idcard">
            <Card className="max-w-md overflow-hidden">
              <CardHeader className="flex flex-row items-center justify-between bg-primary/10 pb-3">
                <CardTitle className="text-base">{idCard?.schoolName || "Student ID Card"}</CardTitle>
                <div className="flex gap-1.5">
                  <Button size="sm" variant="outline" onClick={downloadIdCardPdf} className="gap-1 h-8 text-xs">
                    <Download className="h-3.5 w-3.5" /> PDF
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => window.print()} className="gap-1 h-8 text-xs">
                    <Printer className="h-3.5 w-3.5" /> Print
                  </Button>
                </div>
              </CardHeader>
              <CardContent className="flex items-center justify-between gap-4 pt-4 text-sm">
                <div className="space-y-1.5">
                  <div className="text-lg font-bold">{idCard?.name || "—"}</div>
                  <div>Student ID: <span className="font-mono font-medium">{idCard?.studentId || "—"}</span></div>
                  <div>Class: {idCard?.className || "—"} {idCard?.section ? `(${idCard.section})` : ""}</div>
                  <div>Roll No: {idCard?.rollNumber || "—"}</div>
                  <div>Blood Group: {idCard?.bloodGroup || "—"}</div>
                </div>
                {idCard?.id && <QrCodeBox value={`${window.location.origin}/verify/student/${idCard.id}`} size={104} />}
              </CardContent>
            </Card>
          </TabsContent>

          {/* ── SP-04: STUDENT PORTAL HOMEWORK VIEW & SUBMIT ── */}
          <TabsContent value="homework" className="space-y-4">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <Card><CardContent className="pt-4"><p className="text-xs text-muted-foreground">Total Assigned</p><p className="text-xl font-bold">{hwSummary.total}</p></CardContent></Card>
              <Card><CardContent className="pt-4"><p className="text-xs text-muted-foreground">Pending Submission</p><p className="text-xl font-bold text-amber-600">{hwSummary.pending}</p></CardContent></Card>
              <Card><CardContent className="pt-4"><p className="text-xs text-muted-foreground">Submitted</p><p className="text-xl font-bold text-blue-600">{hwSummary.submitted}</p></CardContent></Card>
              <Card><CardContent className="pt-4"><p className="text-xs text-muted-foreground">Evaluated / Graded</p><p className="text-xl font-bold text-emerald-600">{hwSummary.graded}</p></CardContent></Card>
            </div>

            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex flex-wrap gap-1.5">
                {(["all", "pending", "submitted", "graded"] as const).map((k) => (
                  <Button
                    key={k}
                    size="sm"
                    variant={hwFilter === k ? "default" : "outline"}
                    className="capitalize h-8 text-xs"
                    onClick={() => setHwFilter(k)}
                  >
                    {k}
                  </Button>
                ))}
              </div>
              <div className="relative w-full sm:w-64">
                <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-muted-foreground" />
                <Input
                  placeholder="Search subject or title..."
                  value={hwSearch}
                  onChange={(e) => setHwSearch(e.target.value)}
                  className="pl-8 h-8 text-xs"
                />
              </div>
            </div>

            <div className="space-y-3">
              {filteredHomework.length === 0 ? (
                <Card>
                  <CardContent className="py-10 text-center text-sm text-muted-foreground">
                    No homework assignments found matching this filter.
                  </CardContent>
                </Card>
              ) : (
                filteredHomework.map((hw) => {
                  const sub = hw.mySubmission;
                  const dueStr = hw.dueDate ? new Date(hw.dueDate).toLocaleDateString() : "No due date";
                  const isOverdue = !sub && hw.dueDate && new Date(hw.dueDate) < new Date();
                  return (
                    <Card key={hw._id || hw.id} className="hover-lift">
                      <CardContent className="p-4 space-y-3">
                        <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                          <div className="space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <Badge variant="outline">{hw.subject}</Badge>
                              <h3 className="font-semibold text-base">{hw.title}</h3>
                              {sub ? (
                                <Badge variant={sub.status === "graded" ? "default" : "secondary"} className="capitalize">
                                  {sub.status === "graded"
                                    ? `Graded: ${sub.marks ?? "—"}${hw.maxMarks ? ` / ${hw.maxMarks}` : ""}`
                                    : sub.status}
                                </Badge>
                              ) : isOverdue ? (
                                <Badge variant="destructive">Overdue</Badge>
                              ) : (
                                <Badge variant="secondary">Pending</Badge>
                              )}
                            </div>
                            <p className="text-sm text-muted-foreground">{hw.description}</p>
                            <div className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground pt-1">
                              <span className="inline-flex items-center gap-1">
                                <Calendar className="h-3.5 w-3.5" /> Due: {dueStr}
                              </span>
                              {hw.assignedBy?.name && <span>Teacher: {hw.assignedBy.name}</span>}
                              {hw.maxMarks && <span>Max Marks: {hw.maxMarks}</span>}
                            </div>
                          </div>

                          <div className="flex flex-wrap items-center gap-2 shrink-0">
                            {!sub ? (
                              <Button size="sm" onClick={() => openSubmitModal(hw, false)} className="gap-1.5">
                                <Upload className="h-3.5 w-3.5" /> Submit Homework
                              </Button>
                            ) : sub.status !== "graded" ? (
                              <Button size="sm" variant="outline" onClick={() => openSubmitModal(hw, true)} className="gap-1.5">
                                <Upload className="h-3.5 w-3.5" /> Update Submission
                              </Button>
                            ) : (
                              <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-600">
                                <CheckCircle2 className="h-4 w-4" /> Evaluated
                              </span>
                            )}
                          </div>
                        </div>

                        {Array.isArray(hw.attachments) && hw.attachments.length > 0 && (
                          <div className="flex flex-wrap gap-2 pt-1">
                            {hw.attachments.map((att: any, idx: number) => (
                              <a
                                key={idx}
                                href={att.url}
                                target="_blank"
                                rel="noreferrer"
                                className="inline-flex items-center gap-1.5 rounded-md border bg-muted/30 px-2.5 py-1 text-xs text-primary hover:underline"
                              >
                                <FileText className="h-3.5 w-3.5" /> Reference PDF: {att.name || "Attachment"}
                                <ExternalLink className="h-3 w-3" />
                              </a>
                            ))}
                          </div>
                        )}

                        {sub && (
                          <div className="rounded-lg border bg-muted/20 p-3 text-xs space-y-1.5">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-semibold">
                                Your Submission ({sub.submittedAt ? new Date(sub.submittedAt).toLocaleString() : "Submitted"})
                              </span>
                              {sub.fileUrl && (
                                <a
                                  href={sub.fileUrl}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="inline-flex items-center gap-1 text-primary font-medium hover:underline"
                                >
                                  <FileText className="h-3.5 w-3.5" /> {sub.fileName || "View Submitted PDF"}
                                  <ExternalLink className="h-3 w-3" />
                                </a>
                              )}
                            </div>
                            {sub.note && <p className="text-muted-foreground">Note: {sub.note}</p>}
                            {sub.status === "graded" && (
                              <div className="pt-1 border-t text-emerald-700 dark:text-emerald-300">
                                <span className="font-semibold">
                                  Marks: {sub.marks ?? "—"}{hw.maxMarks ? ` / ${hw.maxMarks}` : ""}
                                </span>
                                {sub.feedback && <span className="ml-2">· Feedback: {sub.feedback}</span>}
                              </div>
                            )}
                          </div>
                        )}
                      </CardContent>
                    </Card>
                  );
                })
              )}
            </div>
          </TabsContent>

          {/* ── FEES & ONLINE PAY ── */}
          <TabsContent value="fees" className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <Card><CardContent className="pt-5"><p className="text-xs text-muted-foreground">Total Billed</p><p className="text-xl font-bold">₹{(feeSummary.total || 0).toLocaleString()}</p></CardContent></Card>
              <Card><CardContent className="pt-5"><p className="text-xs text-muted-foreground">Total Paid</p><p className="text-xl font-bold text-emerald-600">₹{(feeSummary.paid || 0).toLocaleString()}</p></CardContent></Card>
              <Card><CardContent className="pt-5"><p className="text-xs text-muted-foreground">Pending Balance</p><p className="text-xl font-bold text-amber-600">₹{(feeSummary.pending || 0).toLocaleString()}</p></CardContent></Card>
            </div>

            <Card>
              <CardHeader><CardTitle className="text-base">Fee Invoices & Online Payment</CardTitle></CardHeader>
              <CardContent className="space-y-2.5">
                {fees.length === 0 ? (
                  <p className="text-sm text-muted-foreground py-6 text-center">No fee records assigned yet.</p>
                ) : (
                  fees.map((f: any) => {
                    const balance = Math.max(0, (f.amount || 0) - (f.paidAmount || 0));
                    return (
                      <div key={f._id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-lg border p-3.5 text-sm">
                        <div className="space-y-0.5">
                          <div className="flex items-center gap-2">
                            <span className="font-semibold">{f.title}</span>
                            <Badge variant={f.status === "paid" ? "secondary" : f.status === "overdue" ? "destructive" : "default"} className="capitalize text-xs">
                              {f.status}
                            </Badge>
                          </div>
                          <div className="text-xs text-muted-foreground">
                            {f.discountAmount > 0 ? (
                              <>
                                Gross: ₹{f.grossAmount} · <span className="text-emerald-600 font-medium">Discount: -₹{f.discountAmount}</span> · Net: ₹{f.amount}
                              </>
                            ) : (
                              <>Amount: ₹{f.amount}</>
                            )}
                            {" · "}Paid: ₹{f.paidAmount || 0}
                            {f.dueDate ? ` · Due: ${String(f.dueDate).slice(0, 10)}` : ""}
                            {f.receiptNo ? ` · Receipt: ${f.receiptNo}` : ""}
                          </div>
                        </div>

                        <div className="flex items-center gap-2 shrink-0">
                          {f.status === "paid" ? (
                            <Button size="sm" variant="outline" onClick={() => downloadReceiptPdf(f)} className="gap-1.5">
                              <Download className="h-3.5 w-3.5" /> Receipt PDF
                            </Button>
                          ) : (
                            <Button size="sm" onClick={() => setPayTarget(f)} className="gap-1.5">
                              <CreditCard className="h-3.5 w-3.5" /> Pay Online (₹{balance})
                            </Button>
                          )}
                        </div>
                      </div>
                    );
                  })
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* ── TRANSPORT & BUS TRACKING ── */}
          <TabsContent value="transport" className="space-y-4">
            {transport.assignment && (
              <Card>
                <CardHeader><CardTitle className="text-base">My Assigned Bus & Stop</CardTitle></CardHeader>
                <CardContent className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
                  <div>
                    <div className="text-xs text-muted-foreground">Route</div>
                    <div className="font-semibold">{transport.assignment.routeName} (#{transport.assignment.routeNumber})</div>
                  </div>
                  <div>
                    <div className="text-xs text-muted-foreground">Vehicle</div>
                    <div className="font-semibold">{transport.assignment.vehiclePlate || "Assigned Bus"}</div>
                  </div>
                  <div>
                    <div className="text-xs text-muted-foreground">Pickup / Drop Stop</div>
                    <div className="font-semibold">{transport.assignment.pickupStop || "—"}{transport.assignment.dropStop && transport.assignment.dropStop !== transport.assignment.pickupStop ? ` → ${transport.assignment.dropStop}` : ""}</div>
                  </div>
                  <div>
                    <div className="text-xs text-muted-foreground">Monthly Fare</div>
                    <div className="font-semibold">Rs. {transport.assignment.monthlyFee}</div>
                  </div>
                </CardContent>
              </Card>
            )}

            <Card>
              <CardHeader><CardTitle className="text-base">Live Bus Trips</CardTitle></CardHeader>
              <CardContent className="space-y-2.5">
                {transport.trips.map((t: any) => (
                  <div key={t._id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border rounded-lg p-3 text-sm">
                    <div className="space-y-0.5">
                      <div className="font-medium flex items-center gap-2">
                        <span>{t.routeName} · {t.vehiclePlate || "Bus"}</span>
                        {t.tripType && <Badge variant="outline" className="text-[10px] capitalize">{String(t.tripType).replace("_", " ")}</Badge>}
                      </div>
                      <div className="text-xs text-muted-foreground flex flex-wrap gap-x-3">
                        <span className="inline-flex items-center gap-1"><MapPin className="h-3 w-3" /> Current Stop: <strong>{t.currentStop || "Departed"}</strong></span>
                        {t.etaMinutes != null && <span>ETA: {t.etaMinutes} min</span>}
                        {t.driverName && <span>Driver: {t.driverName}{t.driverPhone ? ` (${t.driverPhone})` : ""}</span>}
                        {t.attendantName && <span>Attendant: {t.attendantName}</span>}
                      </div>
                      {t.delayNote && <div className="text-xs text-amber-600">Note: {t.delayNote}</div>}
                    </div>
                    <Badge variant={t.status === "in_progress" ? "default" : "secondary"}>{t.status}</Badge>
                  </div>
                ))}
                {transport.trips.length === 0 && <p className="text-sm text-muted-foreground">No active bus trips for your route.</p>}
              </CardContent>
            </Card>
          </TabsContent>

          {/* ── HOSTEL ── */}
          <TabsContent value="hostel">
            <Card>
              <CardHeader><CardTitle className="text-base">My Hostel Allocation</CardTitle></CardHeader>
              <CardContent className="text-sm">
                {hostel ? (
                  <div className="space-y-1">
                    <div className="font-medium">{hostel.hostelName} — Room {hostel.roomNumber}</div>
                    <div className="text-muted-foreground">Bed: {hostel.bedNumber || "—"} · Monthly Fee: Rs. {hostel.monthlyFee}</div>
                  </div>
                ) : (
                  <p className="text-muted-foreground">No active hostel allocation.</p>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* ── LIBRARY ── */}
          <TabsContent value="library">
            <Card>
              <CardHeader><CardTitle className="text-base">Issued Books</CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {library.map((b: any) => (
                  <div key={b._id} className="flex justify-between border rounded p-3 text-sm">
                    <span>{b.bookTitle}</span>
                    <div className="flex items-center gap-2">
                      <span className="text-xs text-muted-foreground">Due: {b.dueDate ? String(b.dueDate).slice(0, 10) : "N/A"}</span>
                      <Badge variant="secondary">{b.status}</Badge>
                    </div>
                  </div>
                ))}
                {library.length === 0 && <p className="text-sm text-muted-foreground">No books issued.</p>}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>

      {/* SP-04: Homework Submission Modal */}
      <Dialog open={!!submitTarget} onOpenChange={(o) => !o && setSubmitTarget(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>{isResubmit ? "Update Homework Submission" : "Submit Homework"}</DialogTitle>
          </DialogHeader>
          {submitTarget && (
            <form onSubmit={handleHomeworkSubmit} className="space-y-3">
              <div className="rounded-lg border bg-muted/30 p-3 text-xs space-y-1">
                <div className="font-semibold text-sm">{submitTarget.title}</div>
                <div className="text-muted-foreground">{submitTarget.subject} · Due: {submitTarget.dueDate ? new Date(submitTarget.dueDate).toLocaleDateString() : "—"}</div>
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs">Upload Solution (PDF only)</Label>
                <Input
                  type="file"
                  accept="application/pdf,.pdf"
                  onChange={(e) => setSubPdf(e.target.files?.[0] || null)}
                />
                {submitTarget.mySubmission?.fileName && !subPdf && (
                  <p className="text-[11px] text-muted-foreground">
                    Current file: {submitTarget.mySubmission.fileName}
                  </p>
                )}
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs">Submission Notes / Answer Summary</Label>
                <Textarea
                  rows={3}
                  placeholder="Optional remarks for your teacher..."
                  value={subNote}
                  onChange={(e) => setSubNote(e.target.value)}
                />
              </div>
              <DialogFooter>
                <Button type="button" variant="outline" onClick={() => setSubmitTarget(null)}>Cancel</Button>
                <Button type="submit" disabled={submittingHw}>
                  {submittingHw && <Loader2 className="h-3.5 w-3.5 mr-1.5 animate-spin" />}
                  {isResubmit ? "Save Changes" : "Submit"}
                </Button>
              </DialogFooter>
            </form>
          )}
        </DialogContent>
      </Dialog>

      {/* Online Payment Gateway Modal */}
      <Dialog open={!!payTarget} onOpenChange={(o) => !o && setPayTarget(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Pay Fee Online</DialogTitle>
          </DialogHeader>
          {payTarget && (
            <div className="space-y-4 py-2">
              <div className="rounded-lg border bg-muted/40 p-3 text-sm space-y-1">
                <div className="font-semibold">{payTarget.title}</div>
                <div className="text-xs text-muted-foreground">
                  Payable Balance:{" "}
                  <span className="font-bold text-foreground">
                    ₹{Math.max(0, (payTarget.amount || 0) - (payTarget.paidAmount || 0)).toLocaleString()}
                  </span>
                </div>
              </div>
              <div className="space-y-2">
                <p className="text-xs text-muted-foreground">Select Payment Gateway:</p>
                <div className="grid grid-cols-2 gap-2.5">
                  {[
                    { id: "esewa", label: "eSewa", cls: "border-emerald-600 text-emerald-700 hover:bg-emerald-50" },
                    { id: "khalti", label: "Khalti", cls: "border-purple-600 text-purple-700 hover:bg-purple-50" },
                    { id: "razorpay", label: "Razorpay", cls: "border-blue-600 text-blue-700 hover:bg-blue-50" },
                    { id: "stripe", label: "Stripe", cls: "border-indigo-600 text-indigo-700 hover:bg-indigo-50" },
                  ].map((g) => (
                    <Button
                      key={g.id}
                      variant="outline"
                      className={g.cls}
                      disabled={payingProvider !== null}
                      onClick={() => handleOnlinePay(g.id)}
                    >
                      {payingProvider === g.id && <Loader2 className="h-3.5 w-3.5 mr-1.5 animate-spin" />}
                      Pay via {g.label}
                    </Button>
                  ))}
                </div>
              </div>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setPayTarget(null)}>
              Cancel
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </DashboardLayout>
  );
}
