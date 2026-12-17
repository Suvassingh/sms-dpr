import { useState, useEffect } from "react";
import { DashboardLayout } from "@/components/DashboardLayout";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from "@/components/ui/dialog";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  BookOpen,
  Search,
  Plus,
  Loader2,
  Trash2,
  Edit,
  ArrowRightLeft,
  RotateCcw,
  Tag,
} from "lucide-react";
import api from "@/lib/api";
import { toast } from "sonner";
import { useAuth } from "@/contexts/AuthContext";

interface Book {
  _id: string;
  title: string;
  author: string;
  isbn: string;
  category: string;
  publisher: string;
  totalCopies: number;
  availableCopies: number;
  shelfNumber: string;
  publishYear?: number | null;
}

interface BookCategory {
  _id: string;
  name: string;
  description: string;
}

interface BookIssue {
  _id: string;
  book: {
    _id: string;
    title: string;
    author: string;
    isbn: string;
  };
  issuedTo: string;
  issuedToModel: string;
  issueDate: string;
  dueDate: string;
  returnDate?: string | null;
  status: "issued" | "returned" | "overdue";
  fine: number;
}

const fmtDate = (d?: string | null) =>
  d
    ? new Date(d).toLocaleDateString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
      })
    : "—";

const emptyBookForm = {
  title: "",
  author: "",
  isbn: "",
  category: "",
  publisher: "",
  totalCopies: "1",
  shelfNumber: "",
  publishYear: "",
};

export default function BookLibraryPage() {
  const { user } = useAuth();
  const canManage = user?.role === "school_admin" || user?.role === "teacher";

  const [books, setBooks] = useState<Book[]>([]);
  const [categories, setCategories] = useState<BookCategory[]>([]);
  const [issuedBooks, setIssuedBooks] = useState<BookIssue[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("all");

  // Book Add/Edit modal
  const [showBookModal, setShowBookModal] = useState(false);
  const [editingBook, setEditingBook] = useState<Book | null>(null);
  const [bookForm, setBookForm] = useState(emptyBookForm);
  const [customCategoryMode, setCustomCategoryMode] = useState(false);
  const [savingBook, setSavingBook] = useState(false);

  // Issue Book modal
  const [showIssueModal, setShowIssueModal] = useState(false);
  const [issueBookTarget, setIssueBookTarget] = useState<Book | null>(null);
  const [issueForm, setIssueForm] = useState({
    issuedTo: "",
    issuedToModel: "Student",
    dueDate: "",
  });
  const [issuing, setIssuing] = useState(false);

  // Category modal
  const [showCatModal, setShowCatModal] = useState(false);
  const [catForm, setCatForm] = useState({ name: "", description: "" });
  const [savingCat, setSavingCat] = useState(false);

  const fetchAll = async () => {
    setLoading(true);
    try {
      const [booksRes, catsRes, issuedRes] = await Promise.all([
        api.get("/library/books"),
        api.get("/library/categories"),
        api.get("/library/issued"),
      ]);
      setBooks(booksRes.data?.data || []);
      setCategories(catsRes.data?.data || []);
      setIssuedBooks(issuedRes.data?.data || []);
    } catch {
      toast.error("Failed to load library data.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAll();
  }, []);

  const filteredBooks = books.filter((b) => {
    const matchesCat = categoryFilter === "all" || b.category === categoryFilter;
    const q = search.trim().toLowerCase();
    const matchesSearch =
      !q ||
      b.title.toLowerCase().includes(q) ||
      b.author.toLowerCase().includes(q) ||
      b.isbn.toLowerCase().includes(q);
    return matchesCat && matchesSearch;
  });

  const openAddBook = () => {
    setEditingBook(null);
    setBookForm(emptyBookForm);
    setCustomCategoryMode(categories.length === 0);
    setShowBookModal(true);
  };

  const openEditBook = (b: Book) => {
    setEditingBook(b);
    const catVal = b.category || "";
    const existsInList = !catVal || categories.some((c) => c.name === catVal);
    setCustomCategoryMode(categories.length === 0 || !existsInList);
    setBookForm({
      title: b.title,
      author: b.author,
      isbn: b.isbn || "",
      category: catVal,
      publisher: b.publisher || "",
      totalCopies: String(b.totalCopies ?? 1),
      shelfNumber: b.shelfNumber || "",
      publishYear: b.publishYear ? String(b.publishYear) : "",
    });
    setShowBookModal(true);
  };

  const handleSaveBook = async () => {
    if (!bookForm.title.trim() || !bookForm.author.trim()) {
      toast.error("Title and Author are required.");
      return;
    }
    setSavingBook(true);
    try {
      const payload = {
        title: bookForm.title.trim(),
        author: bookForm.author.trim(),
        isbn: bookForm.isbn.trim(),
        category: bookForm.category.trim(),
        publisher: bookForm.publisher.trim(),
        totalCopies: Number(bookForm.totalCopies) || 1,
        shelfNumber: bookForm.shelfNumber.trim(),
        publishYear: bookForm.publishYear ? Number(bookForm.publishYear) : null,
      };
      if (editingBook) {
        await api.put(`/library/books/${editingBook._id}`, payload);
        toast.success("Book updated.");
      } else {
        await api.post("/library/books", payload);
        toast.success("Book added.");
      }
      setShowBookModal(false);
      fetchAll();
    } catch {
      toast.error("Failed to save book.");
    } finally {
      setSavingBook(false);
    }
  };

  const handleDeleteBook = async (id: string) => {
    if (!confirm("Delete this book from the library?")) return;
    try {
      await api.delete(`/library/books/${id}`);
      toast.success("Book deleted.");
      fetchAll();
    } catch {
      toast.error("Failed to delete book.");
    }
  };

  const openIssueModal = (b: Book) => {
    setIssueBookTarget(b);
    const defaultDue = new Date(Date.now() + 14 * 86400000)
      .toISOString()
      .slice(0, 10);
    setIssueForm({
      issuedTo: "",
      issuedToModel: "Student",
      dueDate: defaultDue,
    });
    setShowIssueModal(true);
  };

  const handleIssueBook = async () => {
    if (!issueBookTarget || !issueForm.issuedTo.trim() || !issueForm.dueDate) {
      toast.error("Borrower User ID and Due Date are required.");
      return;
    }
    setIssuing(true);
    try {
      await api.post("/library/issue", {
        bookId: issueBookTarget._id,
        issuedTo: issueForm.issuedTo.trim(),
        issuedToModel: issueForm.issuedToModel,
        dueDate: issueForm.dueDate,
      });
      toast.success("Book issued.");
      setShowIssueModal(false);
      fetchAll();
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { message?: string } } })?.response?.data
          ?.message || "Failed to issue book.";
      toast.error(msg);
    } finally {
      setIssuing(false);
    }
  };

  const handleReturnBook = async (issueId: string) => {
    try {
      await api.post(`/library/return/${issueId}`);
      toast.success("Book returned.");
      fetchAll();
    } catch {
      toast.error("Failed to return book.");
    }
  };

  const handleSaveCategory = async () => {
    if (!catForm.name.trim()) {
      toast.error("Category name is required.");
      return;
    }
    setSavingCat(true);
    try {
      await api.post("/library/categories", {
        name: catForm.name.trim(),
        description: catForm.description.trim(),
      });
      toast.success("Category added.");
      setCatForm({ name: "", description: "" });
      setShowCatModal(false);
      fetchAll();
    } catch {
      toast.error("Failed to add category.");
    } finally {
      setSavingCat(false);
    }
  };

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-foreground font-heading">
              Library
            </h1>
            <p className="text-sm text-muted-foreground">
              {books.length} books in catalog ·{" "}
              {issuedBooks.filter((i) => i.status !== "returned").length} active
              issues
            </p>
          </div>
          {canManage && (
            <div className="flex items-center gap-2">
              <Button variant="outline" onClick={() => setShowCatModal(true)}>
                <Tag className="w-4 h-4 mr-2" />
                Add Category
              </Button>
              <Button onClick={openAddBook}>
                <Plus className="w-4 h-4 mr-2" />
                Add Book
              </Button>
            </div>
          )}
        </div>

        <Tabs defaultValue="books" className="space-y-4">
          <TabsList>
            <TabsTrigger value="books">Books Catalog</TabsTrigger>
            <TabsTrigger value="issued">Issued Books</TabsTrigger>
            <TabsTrigger value="categories">Categories</TabsTrigger>
          </TabsList>

          {/* Books Catalog */}
          <TabsContent value="books" className="space-y-4">
            <div className="flex flex-col sm:flex-row gap-3">
              <div className="relative flex-1">
                <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
                <Input
                  placeholder="Search by title, author, or ISBN..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  className="pl-9"
                />
              </div>
              <Select value={categoryFilter} onValueChange={setCategoryFilter}>
                <SelectTrigger className="w-full sm:w-48">
                  <SelectValue placeholder="All Categories" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All Categories</SelectItem>
                  {categories.map((c) => (
                    <SelectItem key={c._id} value={c.name}>
                      {c.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <Card>
              <CardContent className="p-0">
                {loading ? (
                  <div className="flex items-center justify-center py-12">
                    <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
                  </div>
                ) : filteredBooks.length === 0 ? (
                  <div className="text-center py-12 text-muted-foreground">
                    <BookOpen className="w-10 h-10 mx-auto mb-2 opacity-40" />
                    <p>No books found.</p>
                  </div>
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Title</TableHead>
                        <TableHead>Author</TableHead>
                        <TableHead>Category</TableHead>
                        <TableHead>ISBN</TableHead>
                        <TableHead>Shelf</TableHead>
                        <TableHead>Copies</TableHead>
                        {canManage && (
                          <TableHead className="text-right">Actions</TableHead>
                        )}
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {filteredBooks.map((b) => (
                        <TableRow key={b._id}>
                          <TableCell className="font-medium">{b.title}</TableCell>
                          <TableCell>{b.author}</TableCell>
                          <TableCell>
                            {b.category ? (
                              <Badge variant="secondary">{b.category}</Badge>
                            ) : (
                              "—"
                            )}
                          </TableCell>
                          <TableCell>{b.isbn || "—"}</TableCell>
                          <TableCell>{b.shelfNumber || "—"}</TableCell>
                          <TableCell>
                            <Badge
                              variant={
                                b.availableCopies > 0 ? "outline" : "destructive"
                              }
                            >
                              {b.availableCopies} / {b.totalCopies}
                            </Badge>
                          </TableCell>
                          {canManage && (
                            <TableCell className="text-right space-x-1">
                              <Button
                                size="sm"
                                variant="outline"
                                disabled={b.availableCopies < 1}
                                onClick={() => openIssueModal(b)}
                                title="Issue Book"
                              >
                                <ArrowRightLeft className="w-3.5 h-3.5 mr-1" />
                                Issue
                              </Button>
                              <Button
                                size="icon"
                                variant="ghost"
                                onClick={() => openEditBook(b)}
                                title="Edit"
                              >
                                <Edit className="w-4 h-4" />
                              </Button>
                              <Button
                                size="icon"
                                variant="ghost"
                                onClick={() => handleDeleteBook(b._id)}
                                title="Delete"
                              >
                                <Trash2 className="w-4 h-4 text-destructive" />
                              </Button>
                            </TableCell>
                          )}
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* Issued Books */}
          <TabsContent value="issued">
            <Card>
              <CardContent className="p-0">
                {issuedBooks.length === 0 ? (
                  <div className="text-center py-12 text-muted-foreground">
                    <p>No issued books yet.</p>
                  </div>
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Book</TableHead>
                        <TableHead>Borrower ID</TableHead>
                        <TableHead>Role</TableHead>
                        <TableHead>Issued On</TableHead>
                        <TableHead>Due Date</TableHead>
                        <TableHead>Status</TableHead>
                        {canManage && (
                          <TableHead className="text-right">Action</TableHead>
                        )}
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {issuedBooks.map((i) => (
                        <TableRow key={i._id}>
                          <TableCell className="font-medium">
                            {i.book?.title}
                          </TableCell>
                          <TableCell className="font-mono text-xs">
                            {i.issuedTo}
                          </TableCell>
                          <TableCell>{i.issuedToModel}</TableCell>
                          <TableCell>{fmtDate(i.issueDate)}</TableCell>
                          <TableCell>{fmtDate(i.dueDate)}</TableCell>
                          <TableCell>
                            <Badge
                              variant={
                                i.status === "returned"
                                  ? "secondary"
                                  : i.status === "overdue"
                                  ? "destructive"
                                  : "default"
                              }
                            >
                              {i.status}
                            </Badge>
                          </TableCell>
                          {canManage && (
                            <TableCell className="text-right">
                              {i.status !== "returned" && (
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() => handleReturnBook(i._id)}
                                >
                                  <RotateCcw className="w-3.5 h-3.5 mr-1" />
                                  Return
                                </Button>
                              )}
                            </TableCell>
                          )}
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* Categories */}
          <TabsContent value="categories">
            <Card>
              <CardContent className="p-4">
                {categories.length === 0 ? (
                  <p className="text-center py-8 text-muted-foreground">
                    No categories yet.
                  </p>
                ) : (
                  <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
                    {categories.map((c) => (
                      <div
                        key={c._id}
                        className="p-3 rounded-lg border bg-card space-y-1"
                      >
                        <div className="font-medium">{c.name}</div>
                        {c.description && (
                          <div className="text-xs text-muted-foreground">
                            {c.description}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>

      {/* Add/Edit Book Modal */}
      <Dialog open={showBookModal} onOpenChange={setShowBookModal}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{editingBook ? "Edit Book" : "Add Book"}</DialogTitle>
          </DialogHeader>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 py-2">
            <div className="sm:col-span-2 space-y-1">
              <Label>Title *</Label>
              <Input
                value={bookForm.title}
                onChange={(e) =>
                  setBookForm({ ...bookForm, title: e.target.value })
                }
              />
            </div>
            <div className="sm:col-span-2 space-y-1">
              <Label>Author *</Label>
              <Input
                value={bookForm.author}
                onChange={(e) =>
                  setBookForm({ ...bookForm, author: e.target.value })
                }
              />
            </div>
            <div className="space-y-1">
              <Label>ISBN</Label>
              <Input
                value={bookForm.isbn}
                onChange={(e) =>
                  setBookForm({ ...bookForm, isbn: e.target.value })
                }
              />
            </div>
            <div className="space-y-1">
              <div className="flex items-center justify-between">
                <Label>Category</Label>
                {categories.length > 0 && (
                  <button
                    type="button"
                    onClick={() => {
                      setCustomCategoryMode(!customCategoryMode);
                      setBookForm({ ...bookForm, category: "" });
                    }}
                    className="text-xs text-primary hover:underline"
                  >
                    {customCategoryMode ? "Select existing" : "+ New category"}
                  </button>
                )}
              </div>
              {categories.length > 0 && !customCategoryMode ? (
                <Select
                  value={bookForm.category || "__none__"}
                  onValueChange={(val) => {
                    if (val === "__new__") {
                      setCustomCategoryMode(true);
                      setBookForm({ ...bookForm, category: "" });
                    } else if (val === "__none__") {
                      setBookForm({ ...bookForm, category: "" });
                    } else {
                      setBookForm({ ...bookForm, category: val });
                    }
                  }}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="Select category..." />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="__none__">— None —</SelectItem>
                    {categories.map((c) => (
                      <SelectItem key={c._id} value={c.name}>
                        {c.name}
                      </SelectItem>
                    ))}
                    <SelectItem value="__new__" className="text-primary font-medium">
                      + Create new category...
                    </SelectItem>
                  </SelectContent>
                </Select>
              ) : (
                <Input
                  value={bookForm.category}
                  onChange={(e) =>
                    setBookForm({ ...bookForm, category: e.target.value })
                  }
                  placeholder="Type new category (auto-created on save)"
                />
              )}
            </div>
            <div className="space-y-1">
              <Label>Publisher</Label>
              <Input
                value={bookForm.publisher}
                onChange={(e) =>
                  setBookForm({ ...bookForm, publisher: e.target.value })
                }
              />
            </div>
            <div className="space-y-1">
              <Label>Total Copies</Label>
              <Input
                type="number"
                min={1}
                value={bookForm.totalCopies}
                onChange={(e) =>
                  setBookForm({ ...bookForm, totalCopies: e.target.value })
                }
              />
            </div>
            <div className="space-y-1">
              <Label>Shelf Number</Label>
              <Input
                value={bookForm.shelfNumber}
                onChange={(e) =>
                  setBookForm({ ...bookForm, shelfNumber: e.target.value })
                }
              />
            </div>
            <div className="space-y-1">
              <Label>Publish Year</Label>
              <Input
                type="number"
                value={bookForm.publishYear}
                onChange={(e) =>
                  setBookForm({ ...bookForm, publishYear: e.target.value })
                }
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowBookModal(false)}>
              Cancel
            </Button>
            <Button onClick={handleSaveBook} disabled={savingBook}>
              {savingBook && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
              Save
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Issue Book Modal */}
      <Dialog open={showIssueModal} onOpenChange={setShowIssueModal}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Issue Book: {issueBookTarget?.title}</DialogTitle>
          </DialogHeader>
          <div className="space-y-3 py-2">
            <div className="space-y-1">
              <Label>Borrower User ID *</Label>
              <Input
                value={issueForm.issuedTo}
                onChange={(e) =>
                  setIssueForm({ ...issueForm, issuedTo: e.target.value })
                }
                placeholder="Enter Student/Teacher User ID"
              />
            </div>
            <div className="space-y-1">
              <Label>Borrower Type</Label>
              <Select
                value={issueForm.issuedToModel}
                onValueChange={(v) =>
                  setIssueForm({ ...issueForm, issuedToModel: v })
                }
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="Student">Student</SelectItem>
                  <SelectItem value="Teacher">Teacher</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1">
              <Label>Due Date *</Label>
              <Input
                type="date"
                value={issueForm.dueDate}
                onChange={(e) =>
                  setIssueForm({ ...issueForm, dueDate: e.target.value })
                }
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowIssueModal(false)}>
              Cancel
            </Button>
            <Button onClick={handleIssueBook} disabled={issuing}>
              {issuing && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
              Issue Book
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Add Category Modal */}
      <Dialog open={showCatModal} onOpenChange={setShowCatModal}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add Book Category</DialogTitle>
          </DialogHeader>
          <div className="space-y-3 py-2">
            <div className="space-y-1">
              <Label>Name *</Label>
              <Input
                value={catForm.name}
                onChange={(e) => setCatForm({ ...catForm, name: e.target.value })}
              />
            </div>
            <div className="space-y-1">
              <Label>Description</Label>
              <Input
                value={catForm.description}
                onChange={(e) =>
                  setCatForm({ ...catForm, description: e.target.value })
                }
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowCatModal(false)}>
              Cancel
            </Button>
            <Button onClick={handleSaveCategory} disabled={savingCat}>
              {savingCat && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
              Save
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </DashboardLayout>
  );
}
