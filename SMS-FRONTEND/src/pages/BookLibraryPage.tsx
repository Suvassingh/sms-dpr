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
  Bell,
  Info,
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
  bookCount?: number;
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
  borrowerCode?: string;
  borrowerName?: string;
  borrowerType?: string;
  borrowerDetails?: string;
  issueDate: string;
  dueDate: string;
  returnDate?: string | null;
  status: "issued" | "returned" | "overdue";
  displayStatus?: "issued" | "returned" | "overdue";
  daysLate?: number;
  fine: number;
  calculatedFine?: number;
}

interface BorrowerOption {
  borrowerId: string;
  borrowerCode: string;
  borrowerName: string;
  borrowerEmail: string;
  borrowerType: string;
  borrowerDetails: string;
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
  const roleStr = (user?.role as string) || "";
  const canManage = roleStr === "school_admin" || roleStr === "schooladmin" || roleStr === "teacher" || roleStr === "librarian";

  const [books, setBooks] = useState<Book[]>([]);
  const [categories, setCategories] = useState<BookCategory[]>([]);
  const [allIssues, setAllIssues] = useState<BookIssue[]>([]);
  const [issueSummary, setIssueSummary] = useState<any>({});
  const [borrowers, setBorrowers] = useState<BorrowerOption[]>([]);

  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [availFilter, setAvailFilter] = useState("all");
  const [historyFilter, setHistoryFilter] = useState("all");
  const [historySearch, setHistorySearch] = useState("");

  // Book Add/Edit modal
  const [showBookModal, setShowBookModal] = useState(false);
  const [editingBook, setEditingBook] = useState<Book | null>(null);
  const [bookForm, setBookForm] = useState(emptyBookForm);
  const [customCategoryMode, setCustomCategoryMode] = useState(false);
  const [savingBook, setSavingBook] = useState(false);

  // Issue Book modal
  const [showIssueModal, setShowIssueModal] = useState(false);
  const [issueBookTarget, setIssueBookTarget] = useState<Book | null>(null);
  const [borrowerSearch, setBorrowerSearch] = useState("");
  const [issueForm, setIssueForm] = useState({
    issuedTo: "",
    issuedToModel: "Student",
    dueDate: "",
  });
  const [issuing, setIssuing] = useState(false);

  // Return Confirmation modal
  const [returnTarget, setReturnTarget] = useState<BookIssue | null>(null);
  const [returning, setReturning] = useState(false);

  // Category Add/Edit modal
  const [showCatModal, setShowCatModal] = useState(false);
  const [editingCat, setEditingCat] = useState<BookCategory | null>(null);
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
      setAllIssues(issuedRes.data?.data || []);
      setIssueSummary(issuedRes.data?.summary || {});
      if (canManage) {
        api
          .get("/library/borrowers")
          .then((r) => setBorrowers(r.data?.data || []))
          .catch(() => {});
      }
    } catch {
      toast.error("Failed to load library data.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const filteredBooks = books.filter((b) => {
    const matchesCat = categoryFilter === "all" || b.category === categoryFilter;
    const matchesAvail =
      availFilter === "all" ||
      (availFilter === "available" && b.availableCopies > 0) ||
      (availFilter === "out" && b.availableCopies <= 0);
    const q = search.trim().toLowerCase();
    const matchesSearch =
      !q ||
      b.title.toLowerCase().includes(q) ||
      b.author.toLowerCase().includes(q) ||
      b.isbn.toLowerCase().includes(q);
    return matchesCat && matchesAvail && matchesSearch;
  });

  const activeIssues = allIssues.filter((i) => i.status !== "returned");
  const returnHistory = allIssues.filter((i) => {
    if (historyFilter === "returned" && i.status !== "returned") return false;
    if (historyFilter === "fined" && (i.fine || i.calculatedFine || 0) <= 0) return false;
    if (historySearch.trim()) {
      const q = historySearch.toLowerCase();
      return (
        (i.book?.title || "").toLowerCase().includes(q) ||
        (i.borrowerName || "").toLowerCase().includes(q) ||
        (i.borrowerCode || "").toLowerCase().includes(q)
      );
    }
    return true;
  });

  const totalCatalogCopies = books.reduce((sum, b) => sum + (b.totalCopies || 0), 0);
  const availableCatalogCopies = books.reduce((sum, b) => sum + (b.availableCopies || 0), 0);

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
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to save book.");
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
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to delete book.");
    }
  };

  const openIssueModal = (b: Book) => {
    setIssueBookTarget(b);
    setBorrowerSearch("");
    const defaultDue = new Date(Date.now() + 14 * 86400000).toISOString().slice(0, 10);
    setIssueForm({
      issuedTo: "",
      issuedToModel: "Student",
      dueDate: defaultDue,
    });
    setShowIssueModal(true);
  };

  const handleIssueBook = async () => {
    if (!issueBookTarget || !issueForm.issuedTo.trim() || !issueForm.dueDate) {
      toast.error("Borrower Student/Staff ID and Due Date are required.");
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
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to issue book.");
    } finally {
      setIssuing(false);
    }
  };

  const confirmReturnBook = async () => {
    if (!returnTarget) return;
    setReturning(true);
    try {
      const res = await api.post(`/library/return/${returnTarget._id}`);
      toast.success(`Book returned. ${res.data?.fine || "No fine."}`);
      setReturnTarget(null);
      fetchAll();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to return book.");
    } finally {
      setReturning(false);
    }
  };

  const handleSendOverdueReminders = async (issueId?: string) => {
    try {
      const res = await api.post("/library/remind-overdue", issueId ? { issueId } : {});
      toast.success(res.data?.message || "Library reminders sent.");
    } catch {
      toast.error("Failed to send reminders.");
    }
  };

  const openAddCategory = () => {
    setEditingCat(null);
    setCatForm({ name: "", description: "" });
    setShowCatModal(true);
  };

  const openEditCategory = (c: BookCategory) => {
    setEditingCat(c);
    setCatForm({ name: c.name, description: c.description || "" });
    setShowCatModal(true);
  };

  const handleSaveCategory = async () => {
    if (!catForm.name.trim()) {
      toast.error("Category name is required.");
      return;
    }
    setSavingCat(true);
    try {
      if (editingCat) {
        await api.put(`/library/categories/${editingCat._id}`, {
          name: catForm.name.trim(),
          description: catForm.description.trim(),
        });
        toast.success("Category updated.");
      } else {
        await api.post("/library/categories", {
          name: catForm.name.trim(),
          description: catForm.description.trim(),
        });
        toast.success("Category added.");
      }
      setCatForm({ name: "", description: "" });
      setEditingCat(null);
      setShowCatModal(false);
      fetchAll();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to save category.");
    } finally {
      setSavingCat(false);
    }
  };

  const handleDeleteCategory = async (c: BookCategory) => {
    if (!confirm(`Delete category "${c.name}"? Books in this category will become uncategorized.`)) return;
    try {
      await api.delete(`/library/categories/${c._id}`);
      toast.success("Category deleted.");
      fetchAll();
    } catch {
      toast.error("Failed to delete category.");
    }
  };

  const filteredBorrowers = borrowers.filter((b) => {
    const isStu = b.borrowerType === "Student";
    if (issueForm.issuedToModel === "Student" && !isStu) return false;
    if (issueForm.issuedToModel !== "Student" && isStu) return false;
    if (!borrowerSearch.trim()) return true;
    const q = borrowerSearch.toLowerCase();
    return (
      b.borrowerName.toLowerCase().includes(q) ||
      b.borrowerCode.toLowerCase().includes(q) ||
      b.borrowerEmail.toLowerCase().includes(q)
    );
  });

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-foreground font-heading">Library</h1>
            <p className="text-sm text-muted-foreground">
              {books.length} books ({availableCatalogCopies}/{totalCatalogCopies} copies available) · {activeIssues.length} active issues
            </p>
          </div>
          {canManage && (
            <div className="flex flex-wrap items-center gap-2">
              <Button variant="outline" onClick={openAddCategory}>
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

        {/* Summary KPI Strip */}
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          <Card><CardContent className="pt-4"><p className="text-xs text-muted-foreground">Books / Copies</p><p className="text-xl font-bold">{books.length} / {totalCatalogCopies}</p></CardContent></Card>
          <Card><CardContent className="pt-4"><p className="text-xs text-muted-foreground">Available Copies</p><p className="text-xl font-bold">{availableCatalogCopies}</p></CardContent></Card>
          <Card><CardContent className="pt-4"><p className="text-xs text-muted-foreground">Active Issued</p><p className="text-xl font-bold">{issueSummary.activeCount ?? activeIssues.length}</p></CardContent></Card>
          <Card><CardContent className="pt-4"><p className="text-xs text-muted-foreground">Overdue</p><p className="text-xl font-bold text-destructive">{issueSummary.overdueCount ?? 0}</p></CardContent></Card>
          <Card><CardContent className="pt-4"><p className="text-xs text-muted-foreground">Fines Collected / Due</p><p className="text-xl font-bold">Rs.{issueSummary.totalFineCollected ?? 0} / Rs.{issueSummary.totalAccruedFine ?? 0}</p></CardContent></Card>
        </div>

        {/* Tiered Fine Policy Banner */}
        <Card className="border-primary/30 bg-primary/5">
          <CardContent className="p-3.5 flex items-center gap-2.5 text-xs">
            <Info className="h-4 w-4 text-primary shrink-0" />
            <span>
              <strong>Late Return Fine Rule:</strong> Rs. 3/day for the first 5 late days, then Rs. 5/day from day 6 onward. Returning books safely restores available copies capped at the original book total.
            </span>
          </CardContent>
        </Card>

        <Tabs defaultValue="books" className="space-y-4">
          <TabsList className="flex-wrap h-auto">
            <TabsTrigger value="books">Books Catalog ({books.length})</TabsTrigger>
            <TabsTrigger value="issued">Active Issues ({activeIssues.length})</TabsTrigger>
            <TabsTrigger value="history">Returns &amp; Fine History ({allIssues.length})</TabsTrigger>
            <TabsTrigger value="categories">Categories ({categories.length})</TabsTrigger>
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
              <Select value={availFilter} onValueChange={setAvailFilter}>
                <SelectTrigger className="w-full sm:w-40">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All Copies</SelectItem>
                  <SelectItem value="available">Available Only</SelectItem>
                  <SelectItem value="out">Out of Stock</SelectItem>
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
                        {canManage && <TableHead className="text-right">Actions</TableHead>}
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {filteredBooks.map((b) => (
                        <TableRow key={b._id}>
                          <TableCell className="font-medium">{b.title}</TableCell>
                          <TableCell>{b.author}</TableCell>
                          <TableCell>{b.category ? <Badge variant="secondary">{b.category}</Badge> : "—"}</TableCell>
                          <TableCell>{b.isbn || "—"}</TableCell>
                          <TableCell>{b.shelfNumber || "—"}</TableCell>
                          <TableCell>
                            <Badge variant={b.availableCopies > 0 ? "outline" : "destructive"}>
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
                              <Button size="icon" variant="ghost" onClick={() => openEditBook(b)} title="Edit">
                                <Edit className="w-4 h-4" />
                              </Button>
                              <Button size="icon" variant="ghost" onClick={() => handleDeleteBook(b._id)} title="Delete">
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

          {/* Active Issued Books */}
          <TabsContent value="issued" className="space-y-3">
            {canManage && activeIssues.some((i) => i.displayStatus === "overdue") && (
              <div className="flex justify-end">
                <Button size="sm" variant="outline" className="gap-1.5" onClick={() => handleSendOverdueReminders()}>
                  <Bell className="h-3.5 w-3.5" /> Send Overdue Alerts
                </Button>
              </div>
            )}
            <Card>
              <CardContent className="p-0">
                {activeIssues.length === 0 ? (
                  <div className="text-center py-12 text-muted-foreground">
                    <p>No active issued books.</p>
                  </div>
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Book</TableHead>
                        <TableHead>Borrower (Clear ID)</TableHead>
                        <TableHead>Type</TableHead>
                        <TableHead>Issued On</TableHead>
                        <TableHead>Due Date</TableHead>
                        <TableHead>Days Late / Fine</TableHead>
                        <TableHead>Status</TableHead>
                        {canManage && <TableHead className="text-right">Action</TableHead>}
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {activeIssues.map((i) => (
                        <TableRow key={i._id}>
                          <TableCell className="font-medium">{i.book?.title}</TableCell>
                          <TableCell className="text-xs">
                            <div className="font-medium">{i.borrowerName || "Borrower"}</div>
                            <Badge variant="outline" className="font-mono text-[10px] mt-0.5">
                              {i.borrowerCode || i.issuedTo}
                            </Badge>
                          </TableCell>
                          <TableCell className="text-xs">
                            <div>{i.borrowerType || i.issuedToModel}</div>
                            {i.borrowerDetails && <div className="text-muted-foreground">{i.borrowerDetails}</div>}
                          </TableCell>
                          <TableCell className="text-xs">{fmtDate(i.issueDate)}</TableCell>
                          <TableCell className="text-xs">{fmtDate(i.dueDate)}</TableCell>
                          <TableCell className="text-xs">
                            {(i.daysLate || 0) > 0 ? (
                              <span className="font-semibold text-destructive">
                                {i.daysLate}d late · Rs. {i.calculatedFine ?? 0}
                              </span>
                            ) : (
                              <span className="text-muted-foreground">On time</span>
                            )}
                          </TableCell>
                          <TableCell>
                            <Badge variant={i.displayStatus === "overdue" ? "destructive" : "default"}>
                              {i.displayStatus || i.status}
                            </Badge>
                          </TableCell>
                          {canManage && (
                            <TableCell className="text-right space-x-1">
                              {i.displayStatus === "overdue" && (
                                <Button size="sm" variant="ghost" onClick={() => handleSendOverdueReminders(i._id)} title="Send Reminder">
                                  <Bell className="w-3.5 h-3.5" />
                                </Button>
                              )}
                              <Button size="sm" variant="outline" onClick={() => setReturnTarget(i)}>
                                <RotateCcw className="w-3.5 h-3.5 mr-1" />
                                Return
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

          {/* Full Returns & Fine History (LB-04) */}
          <TabsContent value="history" className="space-y-4">
            <div className="flex flex-col sm:flex-row gap-3">
              <div className="relative flex-1">
                <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
                <Input
                  placeholder="Search borrower name, Student/Teacher ID, or book..."
                  value={historySearch}
                  onChange={(e) => setHistorySearch(e.target.value)}
                  className="pl-9"
                />
              </div>
              <Select value={historyFilter} onValueChange={setHistoryFilter}>
                <SelectTrigger className="w-48"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All Records</SelectItem>
                  <SelectItem value="returned">Returned Only</SelectItem>
                  <SelectItem value="fined">With Late Fine</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <Card>
              <CardContent className="p-0">
                {returnHistory.length === 0 ? (
                  <p className="text-center py-10 text-sm text-muted-foreground">No records matching filter.</p>
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Book</TableHead>
                        <TableHead>Borrower (ID)</TableHead>
                        <TableHead>Issued</TableHead>
                        <TableHead>Due</TableHead>
                        <TableHead>Returned</TableHead>
                        <TableHead>Days Late</TableHead>
                        <TableHead>Fine</TableHead>
                        <TableHead>Status</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {returnHistory.map((i) => (
                        <TableRow key={i._id}>
                          <TableCell className="font-medium text-xs">{i.book?.title}</TableCell>
                          <TableCell className="text-xs">
                            <span className="font-medium">{i.borrowerName}</span>{" "}
                            <Badge variant="outline" className="font-mono text-[10px]">{i.borrowerCode}</Badge>
                          </TableCell>
                          <TableCell className="text-xs">{fmtDate(i.issueDate)}</TableCell>
                          <TableCell className="text-xs">{fmtDate(i.dueDate)}</TableCell>
                          <TableCell className="text-xs">{fmtDate(i.returnDate)}</TableCell>
                          <TableCell className="text-xs">{i.daysLate || 0}d</TableCell>
                          <TableCell className="text-xs font-medium">
                            {(i.status === "returned" ? i.fine : i.calculatedFine || 0) > 0
                              ? `Rs. ${i.status === "returned" ? i.fine : i.calculatedFine}`
                              : "No fine"}
                          </TableCell>
                          <TableCell>
                            <Badge variant={i.status === "returned" ? "secondary" : i.displayStatus === "overdue" ? "destructive" : "default"}>
                              {i.displayStatus || i.status}
                            </Badge>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* Categories (LB-02 Full CRUD) */}
          <TabsContent value="categories">
            <Card>
              <CardContent className="p-4">
                {categories.length === 0 ? (
                  <p className="text-center py-8 text-muted-foreground">No categories yet.</p>
                ) : (
                  <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
                    {categories.map((c) => (
                      <div key={c._id} className="p-3 rounded-lg border bg-card flex items-start justify-between gap-2">
                        <div className="space-y-1">
                          <div className="flex items-center gap-2">
                            <span className="font-medium">{c.name}</span>
                            <Badge variant="outline" className="text-[10px]">{c.bookCount ?? 0} books</Badge>
                          </div>
                          {c.description && <div className="text-xs text-muted-foreground">{c.description}</div>}
                        </div>
                        {canManage && (
                          <div className="flex gap-1 shrink-0">
                            <Button size="icon" variant="ghost" className="h-7 w-7" onClick={() => openEditCategory(c)}>
                              <Edit className="w-3.5 h-3.5" />
                            </Button>
                            <Button size="icon" variant="ghost" className="h-7 w-7 text-destructive" onClick={() => handleDeleteCategory(c)}>
                              <Trash2 className="w-3.5 h-3.5" />
                            </Button>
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
              <Input value={bookForm.title} onChange={(e) => setBookForm({ ...bookForm, title: e.target.value })} />
            </div>
            <div className="sm:col-span-2 space-y-1">
              <Label>Author *</Label>
              <Input value={bookForm.author} onChange={(e) => setBookForm({ ...bookForm, author: e.target.value })} />
            </div>
            <div className="space-y-1">
              <Label>ISBN</Label>
              <Input value={bookForm.isbn} onChange={(e) => setBookForm({ ...bookForm, isbn: e.target.value })} />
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
                  <SelectTrigger><SelectValue placeholder="Select category..." /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="__none__">— None —</SelectItem>
                    {categories.map((c) => (
                      <SelectItem key={c._id} value={c.name}>{c.name}</SelectItem>
                    ))}
                    <SelectItem value="__new__" className="text-primary font-medium">+ Create new category...</SelectItem>
                  </SelectContent>
                </Select>
              ) : (
                <Input
                  value={bookForm.category}
                  onChange={(e) => setBookForm({ ...bookForm, category: e.target.value })}
                  placeholder="Type new category (auto-created on save)"
                />
              )}
            </div>
            <div className="space-y-1">
              <Label>Publisher</Label>
              <Input value={bookForm.publisher} onChange={(e) => setBookForm({ ...bookForm, publisher: e.target.value })} />
            </div>
            <div className="space-y-1">
              <Label>Total Copies</Label>
              <Input type="number" min={1} value={bookForm.totalCopies} onChange={(e) => setBookForm({ ...bookForm, totalCopies: e.target.value })} />
            </div>
            <div className="space-y-1">
              <Label>Shelf Number</Label>
              <Input value={bookForm.shelfNumber} onChange={(e) => setBookForm({ ...bookForm, shelfNumber: e.target.value })} />
            </div>
            <div className="space-y-1">
              <Label>Publish Year</Label>
              <Input type="number" value={bookForm.publishYear} onChange={(e) => setBookForm({ ...bookForm, publishYear: e.target.value })} />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowBookModal(false)}>Cancel</Button>
            <Button onClick={handleSaveBook} disabled={savingBook}>
              {savingBook && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
              Save
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Issue Book Modal with Student/Staff ID Directory Picker */}
      <Dialog open={showIssueModal} onOpenChange={setShowIssueModal}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Issue Book: {issueBookTarget?.title}</DialogTitle>
          </DialogHeader>
          <div className="space-y-3 py-2">
            <div className="space-y-1">
              <Label>Borrower Type</Label>
              <Select
                value={issueForm.issuedToModel}
                onValueChange={(v) => setIssueForm({ ...issueForm, issuedToModel: v, issuedTo: "" })}
              >
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="Student">Student</SelectItem>
                  <SelectItem value="Staff">Staff / Teacher</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label>Pick {issueForm.issuedToModel === "Student" ? "Student" : "Staff"} (or type ID below)</Label>
              <Input
                placeholder={`Filter by name or ${issueForm.issuedToModel === "Student" ? "STU-" : "TCH-"} ID...`}
                value={borrowerSearch}
                onChange={(e) => setBorrowerSearch(e.target.value)}
                className="h-8 text-xs"
              />
              {filteredBorrowers.length > 0 && (
                <Select
                  value={issueForm.issuedTo}
                  onValueChange={(val) => setIssueForm({ ...issueForm, issuedTo: val })}
                >
                  <SelectTrigger className="text-xs">
                    <SelectValue placeholder={`Select ${issueForm.issuedToModel} from directory...`} />
                  </SelectTrigger>
                  <SelectContent>
                    {filteredBorrowers.slice(0, 60).map((b) => (
                      <SelectItem key={b.borrowerId} value={b.borrowerCode}>
                        {b.borrowerCode} — {b.borrowerName} ({b.borrowerDetails})
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              )}
            </div>
            <div className="space-y-1">
              <Label>Student / Teacher ID or Email *</Label>
              <Input
                value={issueForm.issuedTo}
                onChange={(e) => setIssueForm({ ...issueForm, issuedTo: e.target.value })}
                placeholder="e.g. STU-2026-0001 or TCH-2026-0001"
              />
            </div>
            <div className="space-y-1">
              <Label>Due Date *</Label>
              <Input type="date" value={issueForm.dueDate} onChange={(e) => setIssueForm({ ...issueForm, dueDate: e.target.value })} />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowIssueModal(false)}>Cancel</Button>
            <Button onClick={handleIssueBook} disabled={issuing}>
              {issuing && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
              Issue Book
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Confirm Return & Fine Breakdown Modal */}
      <Dialog open={!!returnTarget} onOpenChange={(o) => !o && setReturnTarget(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Confirm Book Return</DialogTitle>
          </DialogHeader>
          {returnTarget && (
            <div className="space-y-3 py-2 text-sm">
              <div className="p-3 rounded-lg border bg-muted/30 space-y-1">
                <p className="font-semibold">{returnTarget.book?.title}</p>
                <p className="text-xs text-muted-foreground">
                  Borrower: {returnTarget.borrowerName} (<span className="font-mono">{returnTarget.borrowerCode}</span>)
                </p>
                <p className="text-xs text-muted-foreground">Due Date: {fmtDate(returnTarget.dueDate)}</p>
              </div>
              <div className="p-3 rounded-lg border space-y-1 text-xs">
                <div className="flex justify-between">
                  <span>Days Late:</span>
                  <span className="font-semibold">{returnTarget.daysLate ?? 0} day(s)</span>
                </div>
                <div className="flex justify-between">
                  <span>Calculated Late Fine:</span>
                  <span className="font-bold text-base">Rs. {returnTarget.calculatedFine ?? 0}</span>
                </div>
                <p className="text-[11px] text-muted-foreground pt-1">
                  Rate: Rs. 3/day for days 1–5 late, then Rs. 5/day from day 6 onward.
                </p>
              </div>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setReturnTarget(null)}>Cancel</Button>
            <Button onClick={confirmReturnBook} disabled={returning}>
              {returning ? "Returning..." : "Confirm Return"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Add / Edit Category Modal */}
      <Dialog open={showCatModal} onOpenChange={setShowCatModal}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{editingCat ? "Edit Book Category" : "Add Book Category"}</DialogTitle>
          </DialogHeader>
          <div className="space-y-3 py-2">
            <div className="space-y-1">
              <Label>Name *</Label>
              <Input value={catForm.name} onChange={(e) => setCatForm({ ...catForm, name: e.target.value })} />
            </div>
            <div className="space-y-1">
              <Label>Description</Label>
              <Input value={catForm.description} onChange={(e) => setCatForm({ ...catForm, description: e.target.value })} />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowCatModal(false)}>Cancel</Button>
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
