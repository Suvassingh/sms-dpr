import { useState, useEffect } from "react";
import { DashboardLayout } from "@/components/DashboardLayout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { HomeworkModal } from "@/components/modals/HomeworkModal";
import { ConfirmDialog } from "@/components/modals/ConfirmDialog";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { BookOpen, Plus, Search, Calendar, Users, Trash2, User, FileText, ExternalLink, Lock, Upload } from "lucide-react";
import { toast } from "sonner";
import api from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";
import { usePermissions } from "@/contexts/PermissionsContext";

interface SubmissionItem {
  _id: string;
  student: string;
  studentCode?: string;
  studentName?: string;
  rollNumber?: string;
  submittedAt?: string | null;
  note?: string;
  fileUrl?: string;
  fileName?: string;
  status: string;
  marks?: number | null;
  feedback?: string;
}

interface HomeworkItem {
  id: string;
  title: string;
  subject: string;
  class: string;
  section: string;
  teacher: string;
  dueDate: string;
  description: string;
  status: "active" | "completed" | "overdue";
  submissions: number;
  rawSubmissions: SubmissionItem[];
  mySubmission?: SubmissionItem | null;
  canEvaluate: boolean;
  maxMarks?: number | null;
  attachments?: { name: string; url: string }[];
  totalStudents: number;
  assignedById?: string;
}

export default function Homework() {
  const { user } = useAuth();
  const { hasPermission } = usePermissions();
  const isAdmin = user?.role === "school_admin" || (user?.role as string) === "schooladmin";
  const canAssign = isAdmin || hasPermission("canAssignHomework");

  const [homework, setHomework] = useState<HomeworkItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [classFilter, setClassFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [modalOpen, setModalOpen] = useState(false);
  const [deleteId, setDeleteId] = useState<string | null>(null);

  // Student PDF submission state
  const [submitHw, setSubmitHw] = useState<HomeworkItem | null>(null);
  const [subNotes, setSubNotes] = useState("");
  const [subPdf, setSubPdf] = useState<File | null>(null);
  const [isResubmit, setIsResubmit] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  // Assigned-teacher grading modal state (LM-03)
  const [gradeHw, setGradeHw] = useState<HomeworkItem | null>(null);
  const [gradeSubs, setGradeSubs] = useState<SubmissionItem[]>([]);
  const [loadingSubs, setLoadingSubs] = useState(false);
  const [gradeMarks, setGradeMarks] = useState<Record<string, string>>({});
  const [gradeFeedback, setGradeFeedback] = useState<Record<string, string>>({});
  const [savingStudentId, setSavingStudentId] = useState<string | null>(null);

  const normalize = (h: any): HomeworkItem => {
    const dueDate = h.dueDate || h.due_date || "";
    const isOverdue = dueDate && new Date(dueDate) < new Date() && !h.isCompleted;
    const status = h.status || (h.isCompleted ? "completed" : isOverdue ? "overdue" : "active");
    const rawSubs: SubmissionItem[] = Array.isArray(h.submissions) ? h.submissions : [];
    const submissions = h.submissionCount ?? rawSubs.length;
    return {
      id: h._id || h.id,
      title: h.title || "Untitled",
      subject: h.subject || "",
      class: h.class || h.className || "",
      section: h.section || "",
      teacher: h.assignedBy?.name || h.teacher || "",
      dueDate: dueDate ? new Date(dueDate).toISOString().slice(0, 10) : "",
      description: h.description || h.instructions || "",
      status,
      submissions,
      rawSubmissions: rawSubs,
      mySubmission: h.mySubmission || null,
      canEvaluate: Boolean(h.canEvaluate),
      maxMarks: h.maxMarks ?? null,
      attachments: Array.isArray(h.attachments) ? h.attachments : [],
      totalStudents: h.totalStudents ?? Math.max(submissions, 1),
      assignedById: h.assignedBy?._id || h.assignedBy,
    };
  };

  const fetchHomework = () => {
    setLoading(true);
    api
      .get("/homework")
      .then((res) => {
        const raw = res.data?.data || res.data?.homework || (Array.isArray(res.data) ? res.data : []);
        setHomework(raw.map(normalize));
      })
      .catch(() => toast.error("Failed to load homework."))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchHomework();
  }, []);

  const openGradeModal = async (hw: HomeworkItem) => {
    setGradeHw(hw);
    setLoadingSubs(true);
    try {
      const res = await api.get(`/homework/${hw.id}/submissions`);
      const list: SubmissionItem[] = res.data?.data || [];
      setGradeSubs(list);
      const marksMap: Record<string, string> = {};
      const fbMap: Record<string, string> = {};
      list.forEach((s) => {
        marksMap[s.student] = s.marks !== null && s.marks !== undefined ? String(s.marks) : "";
        fbMap[s.student] = s.feedback || "";
      });
      setGradeMarks(marksMap);
      setGradeFeedback(fbMap);
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Only the assigned teacher can view submissions.");
      setGradeHw(null);
    } finally {
      setLoadingSubs(false);
    }
  };

  const handleSaveGrade = async (sub: SubmissionItem) => {
    if (!gradeHw) return;
    const marksRaw = gradeMarks[sub.student];
    if (marksRaw === undefined || marksRaw === "") {
      toast.error("Enter marks before saving.");
      return;
    }
    setSavingStudentId(sub.student);
    try {
      const res = await api.put(`/homework/${gradeHw.id}/grade`, {
        studentId: sub.student,
        marks: Number(marksRaw),
        feedback: gradeFeedback[sub.student] || "",
      });
      toast.success(`Graded ${sub.studentName || "student"}.`);
      const updated = res.data?.data;
      if (updated) {
        setGradeSubs((prev) => prev.map((x) => (x.student === sub.student ? updated : x)));
      }
      fetchHomework();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to save grade.");
    } finally {
      setSavingStudentId(null);
    }
  };

  const handleStudentSubmit = async () => {
    if (!submitHw) return;
    if (!subPdf) {
      toast.error("Please upload your homework as a PDF (.pdf) file.");
      return;
    }
    if (!subPdf.name.toLowerCase().endsWith(".pdf")) {
      toast.error("Only PDF format (.pdf) is allowed.");
      return;
    }
    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append("file", subPdf);
      fd.append("note", subNotes);
      fd.append("requirePdf", "true");
      if (isResubmit) fd.append("resubmit", "true");
      const res = await api.post(`/homework/${submitHw.id}/submit`, fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      toast.success(res.data?.message || "Homework PDF submitted!");
      setSubmitHw(null);
      setSubPdf(null);
      setSubNotes("");
      fetchHomework();
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { message?: string } } })?.response?.data?.message;
      toast.error(msg || "Failed to submit homework.");
    } finally {
      setSubmitting(false);
    }
  };

  const classOptions = [...new Set(homework.map((h) => h.class).filter(Boolean))].sort();

  const filtered = homework.filter((hw) => {
    const matchSearch =
      hw.title.toLowerCase().includes(search.toLowerCase()) || hw.subject.toLowerCase().includes(search.toLowerCase());
    const matchClass = classFilter === "all" || hw.class === classFilter;
    const matchStatus = statusFilter === "all" || hw.status === statusFilter;
    return matchSearch && matchClass && matchStatus;
  });

  const handleDelete = async () => {
    if (!deleteId) return;
    try {
      await api.delete(`/homework/${deleteId}`);
      toast.success("Homework deleted.");
      fetchHomework();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to delete homework.");
    }
    setDeleteId(null);
  };

  const canDelete = (hw: HomeworkItem) => {
    if (isAdmin) return true;
    if (user?.role === "teacher") return hw.assignedById === user.id;
    return false;
  };

  const statusBadge = (status: string) => {
    switch (status) {
      case "active":
        return "bg-primary/10 text-primary";
      case "completed":
        return "bg-[hsl(var(--success))]/10 text-[hsl(var(--success))]";
      case "overdue":
        return "bg-destructive/10 text-destructive";
      default:
        return "bg-muted text-muted-foreground";
    }
  };

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-foreground">Homework</h1>
            <p className="text-sm text-muted-foreground mt-1">
              {homework.length} assignment{homework.length !== 1 ? "s" : ""} total · PDF format submissions &amp; assigned-teacher grading.
            </p>
          </div>
          {canAssign && (
            <Button className="gap-2" onClick={() => setModalOpen(true)}>
              <Plus className="h-4 w-4" /> New Assignment
            </Button>
          )}
        </div>

        {/* Filters */}
        <div className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1 max-w-sm">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder="Search by title or subject…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-9"
            />
          </div>

          {classOptions.length > 0 && (
            <Select value={classFilter} onValueChange={setClassFilter}>
              <SelectTrigger className="w-40">
                <SelectValue placeholder="All Classes" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Classes</SelectItem>
                {classOptions.map((c) => (
                  <SelectItem key={c} value={c}>Class {c}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          )}

          <Select value={statusFilter} onValueChange={setStatusFilter}>
            <SelectTrigger className="w-36">
              <SelectValue placeholder="All Status" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All Status</SelectItem>
              <SelectItem value="active">Active</SelectItem>
              <SelectItem value="overdue">Overdue</SelectItem>
              <SelectItem value="completed">Completed</SelectItem>
            </SelectContent>
          </Select>
        </div>

        {/* Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {loading
            ? Array.from({ length: 6 }).map((_, i) => (
                <Card key={i} className="hover-lift animate-pulse">
                  <CardHeader className="pb-3">
                    <div className="flex items-center gap-2">
                      <div className="h-9 w-9 rounded-lg bg-muted shrink-0" />
                      <div className="flex-1 space-y-1">
                        <div className="h-4 bg-muted rounded w-3/4" />
                        <div className="h-3 bg-muted rounded w-1/2" />
                      </div>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-2">
                    <div className="h-3 bg-muted rounded" />
                    <div className="h-3 bg-muted rounded w-2/3" />
                  </CardContent>
                </Card>
              ))
            : filtered.map((hw) => {
                const mySub = hw.mySubmission;
                return (
                  <Card key={hw.id} className="hover-lift">
                    <CardHeader className="pb-3">
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex items-center gap-2 flex-1 min-w-0">
                          <div className="h-9 w-9 rounded-lg bg-primary/10 flex items-center justify-center shrink-0">
                            <BookOpen className="h-4 w-4 text-primary" />
                          </div>
                          <div className="min-w-0">
                            <CardTitle className="text-sm font-semibold truncate">{hw.title}</CardTitle>
                            <p className="text-xs text-muted-foreground">{hw.subject}</p>
                          </div>
                        </div>
                        <div className="flex items-center gap-1 shrink-0">
                          <Badge variant="secondary" className={`text-xs capitalize ${statusBadge(hw.status)}`}>
                            {hw.status}
                          </Badge>
                          {canDelete(hw) && (
                            <Button
                              variant="ghost"
                              size="icon"
                              className="h-7 w-7 text-muted-foreground hover:text-destructive"
                              onClick={() => setDeleteId(hw.id)}
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </Button>
                          )}
                        </div>
                      </div>
                    </CardHeader>

                    <CardContent className="space-y-3">
                      <p className="text-sm text-muted-foreground line-clamp-2">{hw.description}</p>

                      {hw.attachments && hw.attachments.length > 0 && (
                        <div className="flex flex-wrap gap-1.5">
                          {hw.attachments.map((att, idx) => (
                            <a
                              key={idx}
                              href={att.url}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 text-xs text-primary hover:underline bg-primary/5 px-2 py-1 rounded border border-primary/20"
                            >
                              <FileText className="h-3 w-3" /> {att.name || "Worksheet PDF"}
                              <ExternalLink className="h-2.5 w-2.5" />
                            </a>
                          ))}
                        </div>
                      )}

                      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
                        <span className="flex items-center gap-1">
                          <Calendar className="h-3 w-3" />
                          Due: {hw.dueDate}
                        </span>
                        <span className="flex items-center gap-1">
                          <Users className="h-3 w-3" />
                          Class {hw.class}{hw.section ? `-${hw.section}` : ""}
                        </span>
                        {hw.teacher && (
                          <span className="flex items-center gap-1">
                            <User className="h-3 w-3" />
                            {hw.teacher}
                          </span>
                        )}
                        {hw.maxMarks && <span>Max: {hw.maxMarks} marks</span>}
                      </div>

                      <div>
                        <div className="flex items-center justify-between text-xs mb-1">
                          <span className="text-muted-foreground">Submissions</span>
                          <span className="font-medium text-foreground">
                            {hw.submissions}/{hw.totalStudents}
                          </span>
                        </div>
                        <div className="w-full h-2 bg-muted rounded-full overflow-hidden mb-2">
                          <div
                            className="h-full bg-primary rounded-full transition-all"
                            style={{ width: `${Math.min(100, (hw.submissions / hw.totalStudents) * 100)}%` }}
                          />
                        </div>

                        {user?.role === "student" ? (
                          <div className="space-y-2 pt-1">
                            {mySub ? (
                              <div className="p-2.5 rounded-lg border bg-muted/30 text-xs space-y-1.5">
                                <div className="flex items-center justify-between">
                                  <Badge variant={mySub.status === "graded" ? "secondary" : "default"} className="capitalize">
                                    {mySub.status === "graded"
                                      ? `Graded: ${mySub.marks ?? 0}${hw.maxMarks ? `/${hw.maxMarks}` : ""}`
                                      : mySub.status === "late"
                                      ? "Submitted Late"
                                      : "Submitted"}
                                  </Badge>
                                  {mySub.fileUrl && (
                                    <a
                                      href={mySub.fileUrl}
                                      target="_blank"
                                      rel="noreferrer"
                                      className="inline-flex items-center gap-1 text-primary hover:underline font-medium"
                                    >
                                      <FileText className="h-3 w-3" /> View PDF
                                    </a>
                                  )}
                                </div>
                                {mySub.feedback && (
                                  <p className="text-muted-foreground">
                                    <strong>Feedback:</strong> {mySub.feedback}
                                  </p>
                                )}
                                {mySub.status !== "graded" && (
                                  <Button
                                    size="sm"
                                    variant="outline"
                                    className="w-full h-7 text-xs"
                                    onClick={() => {
                                      setSubmitHw(hw);
                                      setSubNotes(mySub.note || "");
                                      setSubPdf(null);
                                      setIsResubmit(true);
                                    }}
                                  >
                                    <Upload className="h-3 w-3 mr-1" /> Re-upload PDF
                                  </Button>
                                )}
                              </div>
                            ) : (
                              <Button
                                size="sm"
                                variant="outline"
                                className="w-full gap-1.5"
                                onClick={() => {
                                  setSubmitHw(hw);
                                  setSubNotes("");
                                  setSubPdf(null);
                                  setIsResubmit(false);
                                }}
                              >
                                <Upload className="h-3.5 w-3.5" /> Submit PDF Homework
                              </Button>
                            )}
                          </div>
                        ) : hw.canEvaluate ? (
                          <Button size="sm" variant="outline" className="w-full" onClick={() => openGradeModal(hw)}>
                            View &amp; Grade ({hw.submissions})
                          </Button>
                        ) : (
                          <div className="flex items-center justify-center gap-1.5 text-xs text-muted-foreground border rounded-md py-1.5 bg-muted/20">
                            <Lock className="h-3 w-3" /> Assigned Evaluator: {hw.teacher || "Assigned Teacher"}
                          </div>
                        )}
                      </div>
                    </CardContent>
                  </Card>
                );
              })}

          {!loading && filtered.length === 0 && (
            <div className="col-span-full text-center py-16 text-muted-foreground">
              <BookOpen className="h-12 w-12 mx-auto mb-3 opacity-30" />
              <p className="text-sm">No homework found.</p>
              {canAssign && (
                <Button variant="outline" className="mt-3 gap-2" onClick={() => setModalOpen(true)}>
                  <Plus className="h-4 w-4" /> Assign First Homework
                </Button>
              )}
            </div>
          )}
        </div>
      </div>

      <HomeworkModal open={modalOpen} onOpenChange={setModalOpen} onSaved={fetchHomework} />

      {/* Student PDF Submission Modal (LM-02) */}
      <Dialog open={!!submitHw} onOpenChange={(o) => !o && setSubmitHw(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>
              {isResubmit ? "Re-upload PDF Homework" : "Submit PDF Homework"}: {submitHw?.title}
            </DialogTitle>
          </DialogHeader>
          <div className="space-y-3 py-2">
            <div className="space-y-1.5">
              <Label className="text-xs">Upload Homework PDF * (.pdf format only)</Label>
              <Input
                type="file"
                accept="application/pdf,.pdf"
                onChange={(e) => {
                  const f = e.target.files?.[0] || null;
                  if (f && !f.name.toLowerCase().endsWith(".pdf")) {
                    toast.error("Only PDF (.pdf) files are accepted.");
                    e.target.value = "";
                    setSubPdf(null);
                    return;
                  }
                  setSubPdf(f);
                }}
              />
              {subPdf && (
                <p className="text-xs text-muted-foreground flex items-center gap-1">
                  <FileText className="h-3.5 w-3.5 text-primary" /> {subPdf.name} ({Math.max(1, Math.round(subPdf.size / 1024))} KB)
                </p>
              )}
            </div>
            <div className="space-y-1">
              <Label className="text-xs">Notes for Teacher (Optional)</Label>
              <Textarea
                rows={3}
                placeholder="Any notes regarding your PDF submission..."
                value={subNotes}
                onChange={(e) => setSubNotes(e.target.value)}
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setSubmitHw(null)}>Cancel</Button>
            <Button disabled={submitting} onClick={handleStudentSubmit}>
              {submitting ? "Uploading PDF..." : "Submit PDF"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Assigned-Teacher Evaluation Modal (LM-03) */}
      <Dialog open={!!gradeHw} onOpenChange={(o) => !o && setGradeHw(null)}>
        <DialogContent className="max-w-2xl max-h-[85vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>
              Grade Submissions — {gradeHw?.title}
              {gradeHw?.maxMarks ? ` (Max ${gradeHw.maxMarks})` : ""}
            </DialogTitle>
          </DialogHeader>
          {loadingSubs ? (
            <p className="text-sm text-muted-foreground py-8 text-center">Loading submissions...</p>
          ) : gradeSubs.length === 0 ? (
            <p className="text-sm text-muted-foreground py-8 text-center">No student submissions yet.</p>
          ) : (
            <div className="space-y-3 py-2">
              {gradeSubs.map((sub) => (
                <div key={sub._id} className="p-3.5 rounded-lg border space-y-2.5 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-semibold text-sm">{sub.studentName || "Student"}</span>{" "}
                      {sub.studentCode && (
                        <Badge variant="outline" className="font-mono text-[10px] ml-1">
                          {sub.studentCode}
                        </Badge>
                      )}
                      {sub.rollNumber && <span className="text-muted-foreground ml-2">Roll: {sub.rollNumber}</span>}
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant={sub.status === "graded" ? "secondary" : sub.status === "late" ? "destructive" : "default"}>
                        {sub.status}
                      </Badge>
                      {sub.fileUrl ? (
                        <a
                          href={sub.fileUrl}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 px-2 py-1 rounded border text-primary hover:bg-primary/5 font-medium"
                        >
                          <FileText className="h-3.5 w-3.5" /> {sub.fileName || "Open PDF"}
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      ) : (
                        <span className="text-muted-foreground">No PDF attached</span>
                      )}
                    </div>
                  </div>

                  {sub.note && <p className="text-muted-foreground bg-muted/40 p-2 rounded">Note: {sub.note}</p>}

                  <div className="grid grid-cols-1 sm:grid-cols-4 gap-2 items-end">
                    <div className="space-y-1">
                      <Label className="text-[11px]">Marks {gradeHw?.maxMarks ? `(0–${gradeHw.maxMarks})` : ""}</Label>
                      <Input
                        type="number"
                        min={0}
                        max={gradeHw?.maxMarks ?? undefined}
                        value={gradeMarks[sub.student] ?? ""}
                        onChange={(e) => setGradeMarks((p) => ({ ...p, [sub.student]: e.target.value }))}
                        className="h-8 text-xs"
                      />
                    </div>
                    <div className="space-y-1 sm:col-span-2">
                      <Label className="text-[11px]">Feedback</Label>
                      <Input
                        placeholder="Feedback for student..."
                        value={gradeFeedback[sub.student] ?? ""}
                        onChange={(e) => setGradeFeedback((p) => ({ ...p, [sub.student]: e.target.value }))}
                        className="h-8 text-xs"
                      />
                    </div>
                    <Button
                      size="sm"
                      className="h-8"
                      disabled={savingStudentId === sub.student}
                      onClick={() => handleSaveGrade(sub)}
                    >
                      {savingStudentId === sub.student ? "Saving..." : "Save Grade"}
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={!!deleteId}
        onOpenChange={() => setDeleteId(null)}
        title="Delete Homework"
        description="Are you sure you want to delete this homework assignment? This cannot be undone."
        onConfirm={handleDelete}
      />
    </DashboardLayout>
  );
}
