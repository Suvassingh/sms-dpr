import { useEffect, useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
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
import { Loader2, Plus, Tag, Trash2 } from "lucide-react";
import { toast } from "sonner";
import api from "@/lib/api";

interface CategoryItem {
  _id: string;
  name: string;
  description: string;
}

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  students: { id: string; name: string; class: string; section: string; categoryId?: string | null }[];
  onUpdated?: () => void;
}

export function StudentCategoriesModal({ open, onOpenChange, students, onUpdated }: Props) {
  const [categories, setCategories] = useState<CategoryItem[]>([]);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [saving, setSaving] = useState(false);

  const [selectedStudentId, setSelectedStudentId] = useState("");
  const [selectedCategoryId, setSelectedCategoryId] = useState("");
  const [assigning, setAssigning] = useState(false);

  const loadCategories = () => {
    api
      .get("/admin/student-categories")
      .then((res) => setCategories(res.data?.data || []))
      .catch(() => {});
  };

  useEffect(() => {
    if (open) loadCategories();
  }, [open]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setSaving(true);
    try {
      await api.post("/admin/student-categories", {
        name: name.trim(),
        description: description.trim(),
      });
      setName("");
      setDescription("");
      toast.success("Student category created.");
      loadCategories();
      onUpdated?.();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to create category.");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await api.delete(`/admin/student-categories/${id}`);
      toast.success("Category deleted.");
      loadCategories();
      onUpdated?.();
    } catch {
      toast.error("Failed to delete category.");
    }
  };

  const handleAssign = async () => {
    if (!selectedStudentId) {
      toast.error("Select a student first.");
      return;
    }
    setAssigning(true);
    try {
      await api.put(`/admin/students/${selectedStudentId}`, {
        categoryId: selectedCategoryId === "__none__" ? null : selectedCategoryId,
      });
      toast.success("Student category assigned.");
      onUpdated?.();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to assign category.");
    } finally {
      setAssigning(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-lg max-h-[88vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Tag className="h-4 w-4 text-primary" /> Student Categories
          </DialogTitle>
          <DialogDescription>
            Create configurable student categories (e.g. General, Scholarship, RTE, Staff Ward) and assign them to students.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={handleAdd} className="space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <div className="space-y-1">
              <Label className="text-xs">Category Name *</Label>
              <Input
                placeholder="e.g. Merit Scholarship"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </div>
            <div className="space-y-1">
              <Label className="text-xs">Description</Label>
              <Input
                placeholder="Optional notes"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </div>
          </div>
          <Button type="submit" size="sm" disabled={saving} className="gap-1.5">
            {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
            Add Category
          </Button>
        </form>

        <div className="space-y-2 border-t pt-3">
          <p className="text-xs font-semibold text-muted-foreground">
            Configured Categories ({categories.length})
          </p>
          {categories.length === 0 ? (
            <p className="text-xs text-muted-foreground">No student categories created yet.</p>
          ) : (
            <div className="flex flex-wrap gap-2">
              {categories.map((c) => (
                <Badge key={c._id} variant="secondary" className="gap-1.5 py-1 px-2.5 text-xs">
                  <span>{c.name}</span>
                  <button
                    type="button"
                    onClick={() => handleDelete(c._id)}
                    className="text-muted-foreground hover:text-destructive"
                    title="Delete category"
                  >
                    <Trash2 className="h-3 w-3" />
                  </button>
                </Badge>
              ))}
            </div>
          )}
        </div>

        {categories.length > 0 && students.length > 0 && (
          <div className="space-y-2.5 border-t pt-3">
            <p className="text-xs font-semibold text-muted-foreground">Assign Category to Student</p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <Select value={selectedStudentId} onValueChange={setSelectedStudentId}>
                <SelectTrigger className="text-xs">
                  <SelectValue placeholder="Select student..." />
                </SelectTrigger>
                <SelectContent>
                  {students.map((s) => (
                    <SelectItem key={s.id} value={s.id}>
                      {s.name} ({s.class}-{s.section})
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Select value={selectedCategoryId} onValueChange={setSelectedCategoryId}>
                <SelectTrigger className="text-xs">
                  <SelectValue placeholder="Select category..." />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="__none__">— None —</SelectItem>
                  {categories.map((c) => (
                    <SelectItem key={c._id} value={c._id}>
                      {c.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <Button size="sm" variant="secondary" onClick={handleAssign} disabled={assigning}>
              {assigning && <Loader2 className="h-3.5 w-3.5 mr-1.5 animate-spin" />}
              Assign Category
            </Button>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
