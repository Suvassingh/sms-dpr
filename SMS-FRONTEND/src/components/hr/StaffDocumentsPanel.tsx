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
import { ExternalLink, FileText, Loader2, Trash2, Upload } from "lucide-react";
import { toast } from "sonner";
import api from "@/lib/api";

interface StaffDocItem {
  _id: string;
  staffId: string;
  staffName: string;
  title: string;
  documentType: string;
  fileUrl: string;
  notes: string;
  createdAt: string;
}

export function StaffDocumentsPanel({
  staffList,
}: {
  staffList: { _id: string; fullName: string; employeeCode: string }[];
}) {
  const fileRef = useRef<HTMLInputElement>(null);
  const [docs, setDocs] = useState<StaffDocItem[]>([]);
  const [filterStaffId, setFilterStaffId] = useState("all");
  const [staffId, setStaffId] = useState("");
  const [title, setTitle] = useState("");
  const [documentType, setDocumentType] = useState("cv");
  const [notes, setNotes] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);

  const loadDocs = () => {
    const q = filterStaffId !== "all" ? `?staffId=${filterStaffId}` : "";
    api
      .get(`/hr/documents${q}`)
      .then((res) => setDocs(res.data?.data || []))
      .catch(() => {});
  };

  useEffect(() => {
    loadDocs();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filterStaffId]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!staffId || !title.trim() || !selectedFile) {
      toast.error("Staff member, document title, and file are required.");
      return;
    }
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("staffId", staffId);
      fd.append("title", title.trim());
      fd.append("documentType", documentType);
      fd.append("notes", notes.trim());
      fd.append("file", selectedFile);
      await api.post("/hr/documents", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      toast.success("Staff document uploaded.");
      setTitle("");
      setNotes("");
      setSelectedFile(null);
      if (fileRef.current) fileRef.current.value = "";
      loadDocs();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await api.delete(`/hr/documents/${id}`);
      toast.success("Staff document deleted.");
      loadDocs();
    } catch {
      toast.error("Failed to delete document.");
    }
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle className="text-base font-semibold flex items-center gap-2">
            <Upload className="h-4 w-4 text-primary" /> Upload Staff Document
          </CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleUpload} className="grid grid-cols-1 md:grid-cols-5 gap-3 items-end">
            <div className="space-y-1">
              <Label className="text-xs">Staff Member *</Label>
              <Select value={staffId} onValueChange={setStaffId}>
                <SelectTrigger>
                  <SelectValue placeholder="Select staff..." />
                </SelectTrigger>
                <SelectContent>
                  {staffList.map((s) => (
                    <SelectItem key={s._id} value={s._id}>
                      {s.fullName} ({s.employeeCode})
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1">
              <Label className="text-xs">Document Title *</Label>
              <Input
                placeholder="e.g. Master's Degree"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                required
              />
            </div>
            <div className="space-y-1">
              <Label className="text-xs">Type</Label>
              <Select value={documentType} onValueChange={setDocumentType}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="cv">CV / Resume</SelectItem>
                  <SelectItem value="certificate">Qualification Certificate</SelectItem>
                  <SelectItem value="appointment">Appointment Letter</SelectItem>
                  <SelectItem value="id_proof">Citizenship / ID Proof</SelectItem>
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

      <Card>
        <CardHeader className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <CardTitle className="text-base font-semibold flex items-center gap-2">
            <FileText className="h-4 w-4 text-primary" /> Staff Documents Vault ({docs.length})
          </CardTitle>
          <Select value={filterStaffId} onValueChange={setFilterStaffId}>
            <SelectTrigger className="w-56 h-8 text-xs">
              <SelectValue placeholder="All Staff Members" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All Staff Members</SelectItem>
              {staffList.map((s) => (
                <SelectItem key={s._id} value={s._id}>
                  {s.fullName}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </CardHeader>
        <CardContent className="space-y-2">
          {docs.length === 0 ? (
            <p className="text-sm text-muted-foreground py-8 text-center">
              No staff documents uploaded yet.
            </p>
          ) : (
            docs.map((d) => (
              <div
                key={d._id}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-lg border p-3 text-sm"
              >
                <div className="space-y-0.5">
                  <div className="flex items-center gap-2">
                    <span className="font-medium">{d.title}</span>
                    <Badge variant="outline" className="text-[10px] capitalize">
                      {d.documentType.replace(/_/g, " ")}
                    </Badge>
                  </div>
                  <div className="text-xs text-muted-foreground">
                    Staff: <span className="font-medium text-foreground">{d.staffName}</span> · Uploaded{" "}
                    {d.createdAt ? new Date(d.createdAt).toLocaleDateString() : ""}
                  </div>
                </div>
                <div className="flex items-center gap-1.5">
                  {d.fileUrl && (
                    <Button asChild size="sm" variant="outline" className="gap-1">
                      <a href={d.fileUrl} target="_blank" rel="noreferrer">
                        <ExternalLink className="h-3.5 w-3.5" /> View
                      </a>
                    </Button>
                  )}
                  <Button
                    size="icon"
                    variant="ghost"
                    className="text-destructive h-8 w-8"
                    onClick={() => handleDelete(d._id)}
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
