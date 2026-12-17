import jsPDF from "jspdf";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Download, IdCard, Printer } from "lucide-react";
import { QrCodeBox } from "@/components/QrCodeBox";

export interface IdCardStudent {
  id: string;
  profileId?: string;
  studentId?: string;
  name: string;
  class?: string;
  section?: string;
  rollNumber?: string;
  categoryName?: string;
  parentName?: string;
  parentPhone?: string;
  dateOfBirth?: string;
  bloodGroup?: string;
  schoolName?: string;
}

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  student: IdCardStudent | null;
  schoolName?: string;
}

export function StudentIdCardModal({ open, onOpenChange, student, schoolName }: Props) {
  if (!student) return null;

  const verifyId = student.profileId || student.id;
  const qrUrl = `${window.location.origin}/verify/student/${verifyId}`;
  const displaySchool = student.schoolName || schoolName || "School Identity Card";
  const displayCode = student.studentId || student.rollNumber || student.id.slice(0, 8).toUpperCase();

  const handleDownloadPdf = () => {
    const doc = new jsPDF({ orientation: "landscape", unit: "mm", format: [86, 54] });
    doc.setFillColor(249, 115, 22);
    doc.rect(0, 0, 86, 13, "F");
    doc.setTextColor(255, 255, 255);
    doc.setFont("helvetica", "bold");
    doc.setFontSize(9.5);
    doc.text(displaySchool.toUpperCase(), 43, 6.5, { align: "center" });
    doc.setFontSize(6.5);
    doc.setFont("helvetica", "normal");
    doc.text("STUDENT IDENTITY CARD", 43, 10.8, { align: "center" });

    doc.setTextColor(20, 20, 20);
    doc.setFont("helvetica", "bold");
    doc.setFontSize(10);
    doc.text(student.name, 6, 20);

    doc.setFont("helvetica", "normal");
    doc.setFontSize(7.5);
    doc.text(`ID: ${displayCode}`, 6, 26);
    doc.text(
      `Class: ${student.class || "—"}${student.section ? ` - ${student.section}` : ""}${
        student.rollNumber ? `  |  Roll: ${student.rollNumber}` : ""
      }`,
      6,
      31.5
    );
    if (student.categoryName) {
      doc.text(`Category: ${student.categoryName}`, 6, 37);
    }
    if (student.parentPhone || student.parentName) {
      doc.text(
        `Guardian: ${student.parentName || "—"}${student.parentPhone ? ` (${student.parentPhone})` : ""}`,
        6,
        42.5
      );
    }
    doc.setFontSize(6);
    doc.setTextColor(100, 100, 100);
    doc.text(`Verify: ${qrUrl}`, 6, 50);

    doc.save(`ID_Card_${displayCode}.pdf`);
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <IdCard className="h-4 w-4 text-primary" /> Student Identity Card
          </DialogTitle>
        </DialogHeader>

        <div className="rounded-xl border-2 border-primary/30 overflow-hidden shadow-sm bg-card">
          <div className="bg-primary px-4 py-3 text-primary-foreground text-center">
            <div className="font-bold text-sm tracking-wide uppercase">{displaySchool}</div>
            <div className="text-[10px] opacity-90 tracking-widest uppercase">
              Student Identity Card
            </div>
          </div>

          <div className="p-4 flex items-center justify-between gap-4">
            <div className="space-y-1.5 text-xs">
              <div className="text-base font-bold text-foreground">{student.name}</div>
              <div>
                <span className="text-muted-foreground">Student ID:</span>{" "}
                <span className="font-mono font-semibold">{displayCode}</span>
              </div>
              <div>
                <span className="text-muted-foreground">Class:</span>{" "}
                <span className="font-medium">
                  {student.class || "—"}
                  {student.section ? ` - ${student.section}` : ""}
                </span>
                {student.rollNumber ? ` · Roll #${student.rollNumber}` : ""}
              </div>
              {student.categoryName && (
                <div>
                  <Badge variant="secondary" className="text-[10px]">
                    {student.categoryName}
                  </Badge>
                </div>
              )}
              {(student.parentName || student.parentPhone) && (
                <div className="text-muted-foreground">
                  Guardian: {student.parentName || "—"}
                  {student.parentPhone ? ` (${student.parentPhone})` : ""}
                </div>
              )}
            </div>

            <div className="shrink-0 flex flex-col items-center gap-1">
              <QrCodeBox value={qrUrl} size={96} />
              <span className="text-[9px] text-muted-foreground">Scan to Verify</span>
            </div>
          </div>
        </div>

        <DialogFooter className="gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Close
          </Button>
          <Button variant="secondary" onClick={() => window.print()} className="gap-1.5">
            <Printer className="h-4 w-4" /> Print
          </Button>
          <Button onClick={handleDownloadPdf} className="gap-1.5">
            <Download className="h-4 w-4" /> Download PDF
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
