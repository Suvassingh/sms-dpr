import { useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { ArrowRightLeft, GraduationCap, Loader2 } from "lucide-react";
import { toast } from "sonner";
import api from "@/lib/api";

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  students: { id: string; name: string; class: string; section: string; rollNumber?: string }[];
  classes: { _id: string; name: string; section: string }[];
  onCompleted?: () => void;
}

export function PromoteTransferModal({
  open,
  onOpenChange,
  students,
  classes,
  onCompleted,
}: Props) {
  // Batch Promotion
  const [sourceClass, setSourceClass] = useState("all");
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [targetClass, setTargetClass] = useState("");
  const [targetSection, setTargetSection] = useState("A");
  const [promoting, setPromoting] = useState(false);

  // Single Transfer
  const [transferStudentId, setTransferStudentId] = useState("");
  const [toClass, setToClass] = useState("");
  const [toSection, setToSection] = useState("A");
  const [reason, setReason] = useState("");
  const [externalTransfer, setExternalTransfer] = useState(false);
  const [transferring, setTransferring] = useState(false);

  const uniqueClassNames = Array.from(new Set(classes.map((c) => c.name)));
  const candidates = students.filter((s) => sourceClass === "all" || s.class === sourceClass);

  const toggleCandidate = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const selectAllCandidates = () => {
    if (selectedIds.length === candidates.length) {
      setSelectedIds([]);
    } else {
      setSelectedIds(candidates.map((c) => c.id));
    }
  };

  const handlePromote = async (graduate: boolean) => {
    if (selectedIds.length === 0) {
      toast.error("Select at least one student to promote.");
      return;
    }
    if (!graduate && !targetClass.trim()) {
      toast.error("Enter or select target class.");
      return;
    }
    setPromoting(true);
    try {
      const res = await api.post("/students/promote", {
        studentIds: selectedIds,
        targetClass: targetClass.trim(),
        targetSection: targetSection.trim().toUpperCase() || "A",
        graduate,
      });
      toast.success(res.data?.message || "Students promoted.");
      setSelectedIds([]);
      onCompleted?.();
      onOpenChange(false);
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Promotion failed.");
    } finally {
      setPromoting(false);
    }
  };

  const handleTransfer = async () => {
    if (!transferStudentId) {
      toast.error("Select a student to transfer.");
      return;
    }
    if (!externalTransfer && !toClass.trim()) {
      toast.error("Enter target class for internal transfer.");
      return;
    }
    setTransferring(true);
    try {
      await api.post(`/students/${transferStudentId}/transfer`, {
        toClass: toClass.trim(),
        toSection: toSection.trim().toUpperCase() || "A",
        reason: reason.trim() || (externalTransfer ? "External School Transfer" : "Section/Class Transfer"),
        externalTransfer,
      });
      toast.success("Student transfer recorded.");
      setTransferStudentId("");
      setReason("");
      onCompleted?.();
      onOpenChange(false);
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Transfer failed.");
    } finally {
      setTransferring(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-xl max-h-[88vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Student Promotion & Transfer Wizard</DialogTitle>
          <DialogDescription>
            Promote batches to the next grade/alumni or transfer an individual student between classes, sections, or out of school.
          </DialogDescription>
        </DialogHeader>

        <Tabs defaultValue="promote" className="space-y-4">
          <TabsList className="grid grid-cols-2 w-full">
            <TabsTrigger value="promote" className="gap-1.5">
              <GraduationCap className="h-4 w-4" /> Batch Promotion
            </TabsTrigger>
            <TabsTrigger value="transfer" className="gap-1.5">
              <ArrowRightLeft className="h-4 w-4" /> Student Transfer
            </TabsTrigger>
          </TabsList>

          <TabsContent value="promote" className="space-y-3">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              <div className="space-y-1">
                <Label className="text-xs">Filter Source Class</Label>
                <Select value={sourceClass} onValueChange={(v) => { setSourceClass(v); setSelectedIds([]); }}>
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="all">All Classes</SelectItem>
                    {uniqueClassNames.map((cn) => (
                      <SelectItem key={cn} value={cn}>
                        Class {cn}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Target Class</Label>
                <Input
                  placeholder="e.g. 11"
                  value={targetClass}
                  onChange={(e) => setTargetClass(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Target Section</Label>
                <Input
                  placeholder="e.g. A"
                  value={targetSection}
                  onChange={(e) => setTargetSection(e.target.value)}
                />
              </div>
            </div>

            <div className="flex items-center justify-between text-xs pt-1">
              <span className="text-muted-foreground">
                {selectedIds.length} of {candidates.length} student(s) selected
              </span>
              <button
                type="button"
                onClick={selectAllCandidates}
                className="text-primary hover:underline font-medium"
              >
                {selectedIds.length === candidates.length ? "Deselect All" : "Select All"}
              </button>
            </div>

            <div className="max-h-48 overflow-y-auto rounded-md border divide-y">
              {candidates.length === 0 ? (
                <p className="text-xs text-muted-foreground text-center py-6">No students in selected class.</p>
              ) : (
                candidates.map((s) => (
                  <label
                    key={s.id}
                    className="flex items-center justify-between px-3 py-2 text-xs cursor-pointer hover:bg-muted/50"
                  >
                    <div className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        checked={selectedIds.includes(s.id)}
                        onChange={() => toggleCandidate(s.id)}
                      />
                      <span className="font-medium">{s.name}</span>
                    </div>
                    <span className="text-muted-foreground">
                      Class {s.class}-{s.section}
                    </span>
                  </label>
                ))
              )}
            </div>

            <div className="flex flex-wrap justify-end gap-2 pt-2">
              <Button
                variant="outline"
                disabled={promoting || selectedIds.length === 0}
                onClick={() => handlePromote(true)}
              >
                Graduate to Alumni ({selectedIds.length})
              </Button>
              <Button
                disabled={promoting || selectedIds.length === 0}
                onClick={() => handlePromote(false)}
              >
                {promoting && <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />}
                Promote Selected ({selectedIds.length})
              </Button>
            </div>
          </TabsContent>

          <TabsContent value="transfer" className="space-y-3">
            <div className="space-y-1">
              <Label className="text-xs">Select Student *</Label>
              <Select value={transferStudentId} onValueChange={setTransferStudentId}>
                <SelectTrigger>
                  <SelectValue placeholder="Choose student..." />
                </SelectTrigger>
                <SelectContent>
                  {students.map((s) => (
                    <SelectItem key={s.id} value={s.id}>
                      {s.name} (Class {s.class}-{s.section})
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="flex items-center justify-between rounded-lg border p-3">
              <div>
                <p className="text-xs font-medium">External Transfer (Leaving School / TC)</p>
                <p className="text-[11px] text-muted-foreground">
                  Marks student status as transferred and logs transfer certificate record.
                </p>
              </div>
              <Switch checked={externalTransfer} onCheckedChange={setExternalTransfer} />
            </div>

            {!externalTransfer && (
              <div className="grid grid-cols-2 gap-2.5">
                <div className="space-y-1">
                  <Label className="text-xs">New Class *</Label>
                  <Input
                    placeholder="e.g. 10"
                    value={toClass}
                    onChange={(e) => setToClass(e.target.value)}
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">New Section *</Label>
                  <Input
                    placeholder="e.g. B"
                    value={toSection}
                    onChange={(e) => setToSection(e.target.value)}
                  />
                </div>
              </div>
            )}

            <div className="space-y-1">
              <Label className="text-xs">Transfer Reason / Remarks</Label>
              <Input
                placeholder="e.g. Section balancing or Parent relocation"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
            </div>

            <div className="flex justify-end pt-2">
              <Button onClick={handleTransfer} disabled={transferring}>
                {transferring && <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />}
                Confirm Transfer
              </Button>
            </div>
          </TabsContent>
        </Tabs>
      </DialogContent>
    </Dialog>
  );
}
