import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import jsPDF from "jspdf";
import { DashboardLayout } from "@/components/DashboardLayout";
import api from "@/lib/api";
import { toast } from "sonner";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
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
  CreditCard,
  Download,
  IdCard,
  Loader2,
  Printer,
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

  const loadFees = () => {
    api
      .get("/fees/student/me")
      .then((res) => {
        const d = res.data?.data || {};
        setFees(d.fees || []);
        setFeeSummary(d.summary || { paid: 0, pending: 0, total: 0 });
      })
      .catch(() => {});
  };

  useEffect(() => {
    api
      .get("/student/portal/summary")
      .then((res) => setData(res.data.data))
      .catch((err) => toast.error(err?.response?.data?.message || "Failed to load student portal"));
    loadFees();
  }, []);

  const idCard = data?.idCard;
  const transport = data?.transport || { routes: [], trips: [] };
  const hostel = data?.hostel;
  const library = data?.library || [];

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
            View your digital ID card, pay fees online, check bus tracking, hostel allocation, and library books.
          </p>
        </div>

        <Tabs value={activeTab} onValueChange={(v) => setSearchParams({ tab: v })} className="space-y-4">
          <TabsList className="flex-wrap h-auto">
            <TabsTrigger value="idcard" className="gap-2"><IdCard className="h-4 w-4" /> Digital ID Card</TabsTrigger>
            <TabsTrigger value="fees" className="gap-2"><Wallet className="h-4 w-4" /> Fees & Online Pay</TabsTrigger>
            <TabsTrigger value="transport" className="gap-2"><Bus className="h-4 w-4" /> My Transport</TabsTrigger>
            <TabsTrigger value="hostel" className="gap-2"><BedDouble className="h-4 w-4" /> My Hostel</TabsTrigger>
            <TabsTrigger value="library" className="gap-2"><BookOpen className="h-4 w-4" /> My Library ({library.length})</TabsTrigger>
          </TabsList>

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

          <TabsContent value="transport">
            <Card>
              <CardHeader><CardTitle className="text-base">My Bus Route & Live Trips</CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {transport.trips.map((t: any) => (
                  <div key={t._id} className="flex items-center justify-between border rounded-lg p-3 text-sm">
                    <div>
                      <div className="font-medium">{t.routeName} · {t.vehiclePlate || "Bus"}</div>
                      <div className="text-xs text-muted-foreground">Current Stop: {t.currentStop || "Departed"}</div>
                    </div>
                    <Badge variant={t.status === "in_progress" ? "default" : "secondary"}>{t.status}</Badge>
                  </div>
                ))}
                {transport.trips.length === 0 && <p className="text-sm text-muted-foreground">No active bus trips for your route.</p>}
              </CardContent>
            </Card>
          </TabsContent>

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

          <TabsContent value="library">
            <Card>
              <CardHeader><CardTitle className="text-base">Issued Books</CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {library.map((b: any) => (
                  <div key={b._id} className="flex justify-between border rounded p-3 text-sm">
                    <span>{b.bookTitle}</span>
                    <div className="flex items-center gap-2">
                      <span className="text-xs text-muted-foreground">Due: {b.dueDate || "N/A"}</span>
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
