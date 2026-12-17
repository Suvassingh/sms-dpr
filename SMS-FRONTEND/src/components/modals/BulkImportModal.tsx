import { useEffect, useRef, useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Loader2,
  Upload,
} from "lucide-react";
import { toast } from "sonner";
import api from "@/lib/api";

interface PreviewRow {
  row: number;
  valid: boolean;
  error?: string | null;
  data: {
    name: string;
    email: string;
    phone: string;
    class: string;
    section: string;
    rollNumber: string;
  };
}

interface BulkImportModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  role: "student" | "teacher";
  onImported?: () => void;
}

const SAMPLE_STUDENT_CSV =
  "name,class,section,rollNumber,email,phone\nNeha Sharma,10,A,001,neha@school.edu,9800000001\nKaran Thapa,10,A,002,karan@school.edu,9800000002";

const SAMPLE_TEACHER_CSV =
  "name,email,phone\nRamesh Kumar,ramesh@school.edu,9800000003\nSita Rai,sita@school.edu,9800000004";

export function BulkImportModal({
  open,
  onOpenChange,
  role,
  onImported,
}: BulkImportModalProps) {
  const fileRef = useRef<HTMLInputElement>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [csvText, setCsvText] = useState(
    role === "teacher" ? SAMPLE_TEACHER_CSV : SAMPLE_STUDENT_CSV
  );
  const [validating, setValidating] = useState(false);
  const [importing, setImporting] = useState(false);
  const [preview, setPreview] = useState<{
    totalRows: number;
    validCount: number;
    errorCount: number;
    quotaError?: string | null;
    rows: PreviewRow[];
  } | null>(null);

  useEffect(() => {
    if (open) {
      setSelectedFile(null);
      setCsvText(role === "teacher" ? SAMPLE_TEACHER_CSV : SAMPLE_STUDENT_CSV);
      setPreview(null);
    }
  }, [open, role]);

  const handleDownloadSample = () => {
    const content = role === "teacher" ? SAMPLE_TEACHER_CSV : SAMPLE_STUDENT_CSV;
    const blob = new Blob([content], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `sample_${role}s_import.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const buildFormData = (dryRun: boolean) => {
    const fd = new FormData();
    fd.append("role", role);
    fd.append("dryRun", dryRun ? "true" : "false");
    if (selectedFile) {
      fd.append("file", selectedFile);
    } else {
      fd.append("csvText", csvText);
    }
    return fd;
  };

  const handleValidate = async () => {
    if (!selectedFile && !csvText.trim()) {
      toast.error("Please upload a .csv/.xlsx file or paste CSV data.");
      return;
    }
    setValidating(true);
    try {
      const res = await api.post("/users/bulk-import", buildFormData(true), {
        headers: { "Content-Type": "multipart/form-data" },
      });
      const d = res.data?.data || {};
      setPreview({
        totalRows: d.totalRows ?? 0,
        validCount: d.validCount ?? 0,
        errorCount: d.errorCount ?? 0,
        quotaError: d.quotaError || null,
        rows: d.rows || [],
      });
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to validate file.");
    } finally {
      setValidating(false);
    }
  };

  const handleImport = async () => {
    if (!selectedFile && !csvText.trim()) {
      toast.error("Please upload a .csv/.xlsx file or paste CSV data.");
      return;
    }
    setImporting(true);
    try {
      const res = await api.post("/users/bulk-import", buildFormData(false), {
        headers: { "Content-Type": "multipart/form-data" },
      });
      const d = res.data?.data || {};
      toast.success(
        res.data?.message || `Imported ${d.created ?? 0} ${role}(s).`
      );
      if (d.rows) {
        setPreview({
          totalRows: d.totalRows ?? 0,
          validCount: d.validCount ?? 0,
          errorCount: d.errorCount ?? 0,
          quotaError: null,
          rows: d.rows || [],
        });
      }
      onImported?.();
      if ((d.errorCount ?? 0) === 0) {
        onOpenChange(false);
      }
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Bulk import failed.");
    } finally {
      setImporting(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl max-h-[88vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2 capitalize">
            <FileSpreadsheet className="h-4 w-4 text-primary" /> Bulk Import {role}s (.csv / .xlsx)
          </DialogTitle>
          <DialogDescription>
            Upload a CSV or Excel (.xlsx) file, download the sample template, and preview row validation before importing.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-md bg-muted/50 p-3 text-xs">
            <div>
              {role === "teacher" ? (
                <>
                  <span className="font-semibold">Required:</span>{" "}
                  <code>name, email</code> · <span className="font-semibold">Optional:</span>{" "}
                  <code>phone</code>
                </>
              ) : (
                <>
                  <span className="font-semibold">Required:</span>{" "}
                  <code>name</code> · <span className="font-semibold">Optional:</span>{" "}
                  <code>class</code> (10), <code>section</code> (A),{" "}
                  <code>rollNumber, email, phone</code>
                </>
              )}
            </div>
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={handleDownloadSample}
              className="h-7 text-xs gap-1.5"
            >
              <Download className="h-3.5 w-3.5" /> Sample CSV
            </Button>
          </div>

          {/* File Upload */}
          <div className="space-y-2">
            <input
              ref={fileRef}
              type="file"
              accept=".csv,.xlsx"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0] || null;
                setSelectedFile(f);
                setPreview(null);
              }}
            />
            <div className="flex items-center gap-2">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => fileRef.current?.click()}
                className="gap-1.5"
              >
                <Upload className="h-3.5 w-3.5" /> Choose .csv or .xlsx File
              </Button>
              {selectedFile ? (
                <div className="flex items-center gap-2 text-xs">
                  <Badge variant="outline">{selectedFile.name}</Badge>
                  <button
                    type="button"
                    className="text-destructive hover:underline"
                    onClick={() => {
                      setSelectedFile(null);
                      if (fileRef.current) fileRef.current.value = "";
                      setPreview(null);
                    }}
                  >
                    Clear
                  </button>
                </div>
              ) : (
                <span className="text-xs text-muted-foreground">
                  Or paste CSV rows below
                </span>
              )}
            </div>

            {!selectedFile && (
              <Textarea
                rows={4}
                value={csvText}
                onChange={(e) => {
                  setCsvText(e.target.value);
                  setPreview(null);
                }}
                className="font-mono text-xs"
              />
            )}
          </div>

          {/* Validation Preview */}
          {preview && (
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <Badge variant="secondary">Total Rows: {preview.totalRows}</Badge>
                <Badge className="bg-emerald-600 text-white">
                  Valid: {preview.validCount}
                </Badge>
                {preview.errorCount > 0 && (
                  <Badge variant="destructive">Errors: {preview.errorCount}</Badge>
                )}
              </div>

              {preview.quotaError && (
                <div className="flex items-center gap-2 rounded-md border border-destructive/40 bg-destructive/10 p-2.5 text-xs text-destructive">
                  <AlertTriangle className="h-4 w-4 shrink-0" />
                  <span>{preview.quotaError}</span>
                </div>
              )}

              <div className="max-h-48 overflow-y-auto rounded-md border">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead className="w-14">Row</TableHead>
                      <TableHead>Name</TableHead>
                      {role === "student" ? (
                        <TableHead>Class/Sec</TableHead>
                      ) : (
                        <TableHead>Email</TableHead>
                      )}
                      <TableHead>Status</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {preview.rows.map((r) => (
                      <TableRow key={r.row}>
                        <TableCell className="text-xs font-mono">#{r.row}</TableCell>
                        <TableCell className="text-xs font-medium">
                          {r.data.name || "—"}
                        </TableCell>
                        <TableCell className="text-xs">
                          {role === "student"
                            ? `${r.data.class}-${r.data.section}`
                            : r.data.email || "—"}
                        </TableCell>
                        <TableCell className="text-xs">
                          {r.valid ? (
                            <span className="inline-flex items-center gap-1 text-emerald-600 font-medium">
                              <CheckCircle2 className="h-3.5 w-3.5" /> Valid
                            </span>
                          ) : (
                            <span className="text-destructive font-medium">
                              {r.error}
                            </span>
                          )}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </div>
          )}
        </div>

        <DialogFooter className="gap-2">
          <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button
            type="button"
            variant="secondary"
            onClick={handleValidate}
            disabled={validating || importing}
          >
            {validating && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
            Validate & Preview
          </Button>
          <Button
            type="button"
            onClick={handleImport}
            disabled={
              importing ||
              validating ||
              Boolean(preview?.quotaError) ||
              (preview !== null && preview.validCount === 0)
            }
          >
            {importing && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
            Import {preview ? `(${preview.validCount})` : "Now"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
