import { useEffect, useRef, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  ArrowRightLeft,
  ExternalLink,
  FileText,
  Loader2,
  Trash2,
  Upload,
} from "lucide-react";
import { toast } from "sonner";
import api from "@/lib/api";

interface DocItem {
  _id: string;
  title: string;
  docType: string;
  fileUrl: string;
  createdAt?: string;
}

interface TransferItem {
  _id: string;
  fromClass: string;
  fromSection: string;
  toClass: string;
  toSection: string;
  reason: string;
  transferredBy: string;
  createdAt?: string;
}

export function StudentDocumentsVault({
  studentId,
  canManage,
}: {
  studentId: string;
  canManage: boolean;
}) {
  const fileRef = useRef<HTMLInputElement>(null);
  const [docs, setDocs] = useState<DocItem[]>([]);
  const [transfers, setTransfers] = useState<TransferItem[]>([]);
  const [title, setTitle] = useState("");
  const [docType, setDocType] = useState("birth_certificate");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);

  const loadVault = () => {
    if (!studentId) return;
    api
      .get(`/students/${studentId}/documents`)
      .then((res) => setDocs(res.data?.data || []))
      .catch(() => {});
    api
      .get(`/students/${studentId}/transfers`)
      .then((res) => setTransfers(res.data?.data || []))
      .catch(() => {});
  };

  useEffect(() => {
    loadVault();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [studentId]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !selectedFile) {
      toast.error("Document title and file are required.");
      return;
    }
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("title", title.trim());
      fd.append("docType", docType);
      fd.append("file", selectedFile);
      await api.post(`/students/${studentId}/documents`, fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      toast.success("Document uploaded.");
      setTitle("");
      setSelectedFile(null);
      if (fileRef.current) fileRef.current.value = "";
      loadVault();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Document upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (docId: string) => {
    try {
      await api.delete(`/students/documents/${docId}`);
      toast.success("Document deleted.");
      loadVault();
    } catch {
      toast.error("Failed to delete document.");
    }
  };

  return (
    <div className="space-y-4">
      {canManage && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base font-semibold flex items-center gap-2">
              <Upload className="h-4 w-4 text-primary" /> Upload Student Document
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleUpload} className="grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
              <div className="space-y-1">
                <Label className="text-xs">Document Title *</Label>
                <Input
                  placeholder="e.g. Birth Certificate"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Document Type</Label>
                <Select value={docType} onValueChange={setDocType}>
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="birth_certificate">Birth Certificate</SelectItem>
                    <SelectItem value="transfer_certificate">Prior Transfer Certificate</SelectItem>
                    <SelectItem value="marksheet">Previous Marksheet</SelectItem>
                    <SelectItem value="id_proof">ID / Citizenship Proof</SelectItem>
                    <SelectItem value="medical">Medical Record</SelectItem>
                    <SelectItem value="other">Other</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1">
                <Label className="text-xs">File *</Label>
                <Input
                  ref={fileRef}
                  type="file"
                  onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                  required
                />
              </div>
              <Button type="submit" disabled={uploading} className="gap-1.5">
                {uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
                Upload
              </Button>
            </form>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="text-base font-semibold flex items-center gap-2">
            <FileText className="h-4 w-4 text-primary" /> Uploaded Documents ({docs.length})
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {docs.length === 0 ? (
            <p className="text-sm text-muted-foreground py-6 text-center">
              No documents uploaded yet.
            </p>
          ) : (
            docs.map((d) => (
              <div
                key={d._id}
                className="flex items-center justify-between gap-3 rounded-lg border p-3 text-sm"
              >
                <div className="space-y-0.5">
                  <div className="font-medium flex items-center gap-2">
                    <span>{d.title}</span>
                    <Badge variant="outline" className="text-[10px] capitalize">
                      {d.docType.replace(/_/g, " ")}
                    </Badge>
                  </div>
                  {d.createdAt && (
                    <div className="text-xs text-muted-foreground">
                      Uploaded {new Date(d.createdAt).toLocaleDateString()}
                    </div>
                  )}
                </div>
                <div className="flex items-center gap-1.5">
                  {d.fileUrl && (
                    <Button asChild size="sm" variant="outline" className="gap-1">
                      <a href={d.fileUrl} target="_blank" rel="noreferrer">
                        <ExternalLink className="h-3.5 w-3.5" /> View
                      </a>
                    </Button>
                  )}
                  {canManage && (
                    <Button
                      size="icon"
                      variant="ghost"
                      className="text-destructive h-8 w-8"
                      onClick={() => handleDelete(d._id)}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  )}
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      {transfers.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base font-semibold flex items-center gap-2">
              <ArrowRightLeft className="h-4 w-4 text-primary" /> Promotion & Transfer History
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {transfers.map((t) => (
              <div
                key={t._id}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-lg border p-3 text-xs"
              >
                <div>
                  <span className="font-semibold">
                    {t.fromClass || "—"}-{t.fromSection || "A"} → {t.toClass}
                    {t.toSection ? `-${t.toSection}` : ""}
                  </span>
                  {t.reason && <span className="text-muted-foreground"> · {t.reason}</span>}
                </div>
                <span className="text-muted-foreground">
                  {t.createdAt ? new Date(t.createdAt).toLocaleDateString() : ""}
                  {t.transferredBy ? ` by ${t.transferredBy}` : ""}
                </span>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
