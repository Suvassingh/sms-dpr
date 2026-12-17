import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { DashboardLayout } from "@/components/DashboardLayout";
import api from "@/lib/api";
import { toast } from "sonner";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { BookOpen, ArrowLeftRight, Trash2 } from "lucide-react";

export default function BooksLibraryPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab = searchParams.get("tab") || "books";

  const [books, setBooks] = useState<any[]>([]);
  const [issued, setIssued] = useState<any[]>([]);
  const [students, setStudents] = useState<any[]>([]);

  const [bookForm, setBookForm] = useState({ title: "", author: "", isbn: "", category: "General", totalCopies: "5" });
  const [issueForm, setIssueForm] = useState({ bookId: "", studentId: "", dueDate: "" });

  const loadAll = async () => {
    try {
      const [b, i, s] = await Promise.all([
        api.get("/library/books"),
        api.get("/library/issued"),
        api.get("/admin/students").catch(() => ({ data: { data: [] } })),
      ]);
      setBooks(b.data.data || []);
      setIssued(i.data.data || []);
      setStudents(s.data.data || []);
    } catch (e: any) {
      toast.error(e?.response?.data?.message || "Failed to load library data");
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const addBook = async () => {
    if (!bookForm.title || !bookForm.author) return toast.error("Title & Author required");
    await api.post("/library/books", {
      title: bookForm.title,
      author: bookForm.author,
      isbn: bookForm.isbn,
      category: bookForm.category,
      totalCopies: Number(bookForm.totalCopies || 1),
    });
    setBookForm({ title: "", author: "", isbn: "", category: "General", totalCopies: "5" });
    toast.success("Book added");
    loadAll();
  };

  const deleteBook = async (id: string) => {
    await api.delete(`/library/books/${id}`);
    toast.success("Book deleted");
    loadAll();
  };

  const issueBook = async () => {
    if (!issueForm.bookId || !issueForm.studentId || !issueForm.dueDate) {
      return toast.error("Select book, student, and due date");
    }
    await api.post("/library/issue", issueForm);
    setIssueForm({ bookId: "", studentId: "", dueDate: "" });
    toast.success("Book issued");
    loadAll();
  };

  const returnBook = async (id: string) => {
    await api.post(`/library/return/${id}`, {});
    toast.success("Book returned");
    loadAll();
  };

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Library Management</h1>
          <p className="text-sm text-muted-foreground">Manage library books, issue books to students, and track returns.</p>
        </div>

        <Tabs value={activeTab} onValueChange={(v) => setSearchParams({ tab: v })} className="space-y-4">
          <TabsList>
            <TabsTrigger value="books" className="gap-2"><BookOpen className="h-4 w-4" /> Books ({books.length})</TabsTrigger>
            <TabsTrigger value="issue" className="gap-2"><ArrowLeftRight className="h-4 w-4" /> Issue &amp; Return ({issued.length})</TabsTrigger>
          </TabsList>

          <TabsContent value="books" className="space-y-4">
            <Card>
              <CardHeader><CardTitle className="text-base">Add Book</CardTitle></CardHeader>
              <CardContent className="grid grid-cols-1 md:grid-cols-5 gap-3">
                <Input placeholder="Book Title" value={bookForm.title} onChange={(e) => setBookForm({ ...bookForm, title: e.target.value })} />
                <Input placeholder="Author" value={bookForm.author} onChange={(e) => setBookForm({ ...bookForm, author: e.target.value })} />
                <Input placeholder="ISBN" value={bookForm.isbn} onChange={(e) => setBookForm({ ...bookForm, isbn: e.target.value })} />
                <Input placeholder="Category" value={bookForm.category} onChange={(e) => setBookForm({ ...bookForm, category: e.target.value })} />
                <Input type="number" placeholder="Copies" value={bookForm.totalCopies} onChange={(e) => setBookForm({ ...bookForm, totalCopies: e.target.value })} />
                <Button onClick={addBook} className="w-fit">Add Book</Button>
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle className="text-base">Book Catalog</CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {books.map((b) => (
                  <div key={b._id} className="flex items-center justify-between border rounded-lg p-3 text-sm">
                    <div>
                      <div className="font-medium">{b.title} <span className="text-xs text-muted-foreground">by {b.author}</span></div>
                      <div className="text-xs text-muted-foreground">{b.category || "General"} · ISBN: {b.isbn || "—"}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant="secondary">{b.availableCopies ?? b.totalCopies}/{b.totalCopies} avail</Badge>
                      <Button size="sm" variant="ghost" onClick={() => deleteBook(b._id)}><Trash2 className="h-4 w-4 text-destructive" /></Button>
                    </div>
                  </div>
                ))}
                {books.length === 0 && <p className="text-sm text-muted-foreground">No books in library yet.</p>}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="issue" className="space-y-4">
            <Card>
              <CardHeader><CardTitle className="text-base">Issue Book to Student</CardTitle></CardHeader>
              <CardContent className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <select className="border rounded-md px-3 py-2 text-sm bg-background" value={issueForm.bookId} onChange={(e) => setIssueForm({ ...issueForm, bookId: e.target.value })}>
                  <option value="">Select Book</option>
                  {books.map((b) => <option key={b._id} value={b._id}>{b.title}</option>)}
                </select>
                <select className="border rounded-md px-3 py-2 text-sm bg-background" value={issueForm.studentId} onChange={(e) => setIssueForm({ ...issueForm, studentId: e.target.value })}>
                  <option value="">Select Student</option>
                  {students.map((s) => <option key={s._id} value={s._id}>{s.name} ({s.studentId})</option>)}
                </select>
                <Input type="date" value={issueForm.dueDate} onChange={(e) => setIssueForm({ ...issueForm, dueDate: e.target.value })} />
                <Button onClick={issueBook} className="w-fit">Issue Book</Button>
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle className="text-base">Issued Books</CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {issued.map((i) => (
                  <div key={i._id} className="flex items-center justify-between border rounded-lg p-3 text-sm">
                    <div>
                      <div className="font-medium">{i.bookTitle || i.book?.title || "Book"}</div>
                      <div className="text-xs text-muted-foreground">Student: {i.studentName || i.issuedTo || "—"} · Due: {i.dueDate || "N/A"}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant={i.status === "returned" ? "secondary" : "default"}>{i.status}</Badge>
                      {i.status !== "returned" && <Button size="sm" variant="outline" onClick={() => returnBook(i._id)}>Return</Button>}
                    </div>
                  </div>
                ))}
                {issued.length === 0 && <p className="text-sm text-muted-foreground">No books issued yet.</p>}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </DashboardLayout>
  );
}
