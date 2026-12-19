import { useState, useEffect, useCallback } from "react";
import { DashboardLayout } from "@/components/DashboardLayout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { toast } from "sonner";
import api from "@/lib/api";
import { Shield, ChevronRight, Loader2, Save, Mail, Users, Plus, Edit, Trash2, Copy, Search } from "lucide-react";
import { InviteUserModal } from "@/components/modals/InviteUserModal";

interface TeacherItem {
  _id: string;
  name: string;
  email: string;
  teacherId: string;
}

interface TenantUserItem {
  _id: string;
  name: string;
  email: string;
  phone: string;
  role: string;
  code: string;
  details: string;
  branchId?: string | null;
  branchName?: string;
  isActive: boolean;
}

interface CustomRoleItem {
  _id: string;
  name: string;
  permissions: string[];
}

interface PermissionGroup {
  label: string;
  keys: { key: string; label: string }[];
}

const PERMISSION_GROUPS: PermissionGroup[] = [
  {
    label: "Students",
    keys: [
      { key: "canViewAllStudents", label: "View All Students" },
      { key: "canCreateStudent", label: "Create Student" },
      { key: "canEditStudent", label: "Edit Student" },
      { key: "canDeleteStudent", label: "Delete Student" },
    ],
  },
  {
    label: "Attendance",
    keys: [
      { key: "canViewAttendance", label: "View Attendance" },
      { key: "canMarkAttendance", label: "Mark Attendance" },
    ],
  },
  {
    label: "Exams & Results",
    keys: [
      { key: "canViewExams", label: "View Exams" },
      { key: "canCreateExam", label: "Create Exam" },
      { key: "canEnterMarks", label: "Enter Marks" },
    ],
  },
  {
    label: "Homework",
    keys: [
      { key: "canViewHomework", label: "View Homework" },
      { key: "canAssignHomework", label: "Assign Homework" },
    ],
  },
  {
    label: "Notice Board",
    keys: [
      { key: "canViewNotices", label: "View Notices" },
      { key: "canPostNotice", label: "Post Notice" },
      { key: "canPostNoticeBoard", label: "Post on Notice Board" },
    ],
  },
  {
    label: "Fees",
    keys: [
      { key: "canViewFees", label: "View Fees" },
      { key: "canManageFees", label: "Manage Fees" },
    ],
  },
  {
    label: "Other",
    keys: [
      { key: "canManageLibrary", label: "Manage Library" },
      { key: "canDailyChallenge", label: "Daily Challenge" },
      { key: "canAwardBadges", label: "Award Badges" },
    ],
  },
];

const ALL_PERMISSION_KEYS = PERMISSION_GROUPS.flatMap((g) => g.keys);

export default function RolesPermissions() {
  // Teacher Permissions state
  const [teachers, setTeachers] = useState<TeacherItem[]>([]);
  const [selected, setSelected] = useState<TeacherItem | null>(null);
  const [perms, setPerms] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadingPerms, setLoadingPerms] = useState(false);
  const [inviteOpen, setInviteOpen] = useState(false);

  // Tenant Users state (MT-06)
  const [tenantUsers, setTenantUsers] = useState<TenantUserItem[]>([]);
  const [userSummary, setUserSummary] = useState<any>({});
  const [userRoleFilter, setUserRoleFilter] = useState("all");
  const [userSearch, setUserSearch] = useState("");
  const [usersLoading, setUsersLoading] = useState(false);
  const [invitations, setInvitations] = useState<any[]>([]);
  const [branches, setBranches] = useState<{ _id: string; name: string; code: string }[]>([]);
  const [userBranchFilter, setUserBranchFilter] = useState("all");

  const [addUserOpen, setAddUserOpen] = useState(false);
  const [newUserForm, setNewUserForm] = useState({
    name: "",
    email: "",
    phone: "",
    role: "teacher",
    password: "",
    branchId: "all",
  });

  const [editUserOpen, setEditUserOpen] = useState(false);
  const [editUserForm, setEditUserForm] = useState<any>(null);

  // Custom Roles CRUD state
  const [customRoles, setCustomRoles] = useState<CustomRoleItem[]>([]);
  const [roleForm, setRoleForm] = useState<{ id: string; name: string; permissions: string[] }>({
    id: "",
    name: "",
    permissions: [],
  });

  const loadTenantUsers = useCallback(async () => {
    setUsersLoading(true);
    try {
      const params = new URLSearchParams();
      if (userRoleFilter !== "all") params.set("role", userRoleFilter);
      if (userBranchFilter !== "all") params.set("branchId", userBranchFilter);
      if (userSearch.trim()) params.set("search", userSearch.trim());
      const [uRes, invRes] = await Promise.all([
        api.get(`/admin/users?${params.toString()}`),
        api.get("/admin/invitations").catch(() => ({ data: { data: [] } })),
      ]);
      setTenantUsers(uRes.data?.data || []);
      setUserSummary(uRes.data?.summary || {});
      setInvitations(invRes?.data?.data || []);
    } catch {
      toast.error("Failed to load school users.");
    } finally {
      setUsersLoading(false);
    }
  }, [userRoleFilter, userBranchFilter, userSearch]);

  const loadCustomRoles = async () => {
    try {
      const res = await api.get("/admin/roles");
      setCustomRoles(res.data?.data || []);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    api
      .get("/admin/teachers")
      .then((res) => {
        const raw: any[] = res.data?.data || [];
        setTeachers(raw.map((t) => ({ _id: t._id, name: t.name, email: t.email, teacherId: t.teacherId })));
      })
      .catch(() => toast.error("Failed to load teachers."))
      .finally(() => setLoading(false));
    loadCustomRoles();
    api.get("/admin/branches").then((res) => setBranches(res.data?.data || [])).catch(() => {});
  }, []);

  useEffect(() => {
    loadTenantUsers();
  }, [loadTenantUsers]);

  const selectTeacher = async (t: TeacherItem) => {
    setSelected(t);
    setLoadingPerms(true);
    try {
      const res = await api.get(`/permissions/${t._id}`);
      setPerms(res.data?.data?.permissions || []);
    } catch {
      setPerms([]);
    } finally {
      setLoadingPerms(false);
    }
  };

  const toggle = (key: string) => {
    setPerms((prev) => (prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key]));
  };

  const save = async () => {
    if (!selected) return;
    setSaving(true);
    try {
      await api.post(`/permissions/${selected._id}`, { permissions: perms });
      toast.success(`Permissions saved for ${selected.name}`);
    } catch {
      toast.error("Failed to save permissions.");
    } finally {
      setSaving(false);
    }
  };

  const handleCreateUser = async () => {
    if (!newUserForm.name.trim()) {
      toast.error("Name is required.");
      return;
    }
    try {
      await api.post("/admin/users", {
        ...newUserForm,
        branchId: newUserForm.branchId === "all" ? null : newUserForm.branchId,
      });
      toast.success("School user created.");
      setAddUserOpen(false);
      setNewUserForm({ name: "", email: "", phone: "", role: "teacher", password: "", branchId: "all" });
      loadTenantUsers();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to create user.");
    }
  };

  const handleToggleUserStatus = async (u: TenantUserItem) => {
    try {
      await api.patch(`/admin/users/${u._id}/status`, { isActive: !u.isActive });
      toast.success(`${u.name} ${!u.isActive ? "activated" : "deactivated"}.`);
      loadTenantUsers();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Could not update status.");
    }
  };

  const handleSaveEditUser = async () => {
    if (!editUserForm) return;
    try {
      await api.put(`/admin/users/${editUserForm._id}`, {
        name: editUserForm.name,
        email: editUserForm.email,
        phone: editUserForm.phone,
        role: editUserForm.role,
        branchId: editUserForm.branchId && editUserForm.branchId !== "all" ? editUserForm.branchId : null,
        password: editUserForm.password || undefined,
      });
      toast.success("User updated.");
      setEditUserOpen(false);
      loadTenantUsers();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to update user.");
    }
  };

  const handleDeleteUser = async (u: TenantUserItem) => {
    try {
      await api.delete(`/admin/users/${u._id}`);
      toast.success("User deleted.");
      loadTenantUsers();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Could not delete user.");
    }
  };

  const handleRevokeInvite = async (id: string) => {
    try {
      await api.delete(`/admin/invitations/${id}`);
      toast.success("Invitation revoked.");
      loadTenantUsers();
    } catch {
      toast.error("Failed to revoke invitation.");
    }
  };

  const saveCustomRole = async () => {
    if (!roleForm.name.trim()) {
      toast.error("Role name is required.");
      return;
    }
    try {
      if (roleForm.id) {
        await api.put(`/admin/roles/${roleForm.id}`, { name: roleForm.name.trim(), permissions: roleForm.permissions });
        toast.success("Custom role updated.");
      } else {
        await api.post("/admin/roles", { name: roleForm.name.trim(), permissions: roleForm.permissions });
        toast.success("Custom role created.");
      }
      setRoleForm({ id: "", name: "", permissions: [] });
      loadCustomRoles();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to save role.");
    }
  };

  const deleteCustomRole = async (id: string) => {
    try {
      await api.delete(`/admin/roles/${id}`);
      toast.success("Role deleted.");
      loadCustomRoles();
    } catch {
      toast.error("Failed to delete role.");
    }
  };

  return (
    <DashboardLayout>
      <div className="p-6 space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-xl orange-icon-bg flex items-center justify-center">
              <Shield className="h-5 w-5 text-primary" />
            </div>
            <div>
              <h1 className="text-xl font-bold font-heading">Users, Roles & Permissions</h1>
              <p className="text-sm text-muted-foreground">Manage independent school users, custom roles, invitations, and teacher permissions</p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button className="btn-gradient border-0 gap-2" onClick={() => setAddUserOpen(true)}>
              <Plus className="h-4 w-4" /> Add User
            </Button>
            <Button variant="outline" className="gap-2" onClick={() => setInviteOpen(true)}>
              <Mail className="h-4 w-4" /> Invite User
            </Button>
          </div>
        </div>

        <Tabs defaultValue="users" className="space-y-4">
          <TabsList>
            <TabsTrigger value="users" className="gap-1.5"><Users className="h-3.5 w-3.5" /> School Users ({userSummary.total ?? tenantUsers.length})</TabsTrigger>
            <TabsTrigger value="roles" className="gap-1.5"><Shield className="h-3.5 w-3.5" /> Custom Roles ({customRoles.length})</TabsTrigger>
            <TabsTrigger value="permissions" className="gap-1.5"><Save className="h-3.5 w-3.5" /> Teacher Permissions</TabsTrigger>
          </TabsList>

          {/* ── TAB 1: TENANT USER MANAGEMENT (MT-06) ── */}
          <TabsContent value="users" className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap gap-1.5">
                {["all", "teacher", "accountant", "receptionist", "librarian", "student", "parent"].map((r) => (
                  <Button
                    key={r}
                    size="sm"
                    variant={userRoleFilter === r ? "default" : "outline"}
                    onClick={() => setUserRoleFilter(r)}
                    className="capitalize h-8 text-xs"
                  >
                    {r === "all" ? `All (${userSummary.total ?? 0})` : `${r} (${userSummary.byRole?.[r] ?? 0})`}
                  </Button>
                ))}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {branches.length > 0 && (
                  <Select value={userBranchFilter} onValueChange={setUserBranchFilter}>
                    <SelectTrigger className="w-40 h-8 text-xs">
                      <SelectValue placeholder="All Branches" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="all">All Branches</SelectItem>
                      {branches.map((b) => (
                        <SelectItem key={b._id} value={b._id}>{b.name}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                )}
                <div className="relative w-64">
                  <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-muted-foreground" />
                  <Input
                    placeholder="Search name, email, phone..."
                    className="pl-8 h-8 text-xs"
                    value={userSearch}
                    onChange={(e) => setUserSearch(e.target.value)}
                  />
                </div>
              </div>
            </div>

            <Card className="border-[#FFE8D6]">
              <CardContent className="p-0">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Name</TableHead>
                      <TableHead>Role</TableHead>
                      <TableHead>Branch Access</TableHead>
                      <TableHead>ID / Details</TableHead>
                      <TableHead>Email / Phone</TableHead>
                      <TableHead>Active</TableHead>
                      <TableHead className="text-right">Actions</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {usersLoading ? (
                      <TableRow>
                        <TableCell colSpan={7} className="text-center py-8 text-muted-foreground">Loading users...</TableCell>
                      </TableRow>
                    ) : tenantUsers.length === 0 ? (
                      <TableRow>
                        <TableCell colSpan={7} className="text-center py-8 text-muted-foreground">No users matching filter.</TableCell>
                      </TableRow>
                    ) : (
                      tenantUsers.map((u) => (
                        <TableRow key={u._id}>
                          <TableCell className="font-medium text-sm">{u.name}</TableCell>
                          <TableCell><Badge variant="secondary" className="capitalize text-xs">{u.role}</Badge></TableCell>
                          <TableCell className="text-xs">
                            {u.branchName ? (
                              <Badge variant="outline" className="text-[10px]">{u.branchName}</Badge>
                            ) : (
                              <span className="text-muted-foreground">All Branches</span>
                            )}
                          </TableCell>
                          <TableCell className="text-xs text-muted-foreground">
                            {u.code ? <span className="font-mono">{u.code}</span> : "—"}
                            {u.details ? ` · ${u.details}` : ""}
                          </TableCell>
                          <TableCell className="text-xs">
                            <div>{u.email || "—"}</div>
                            {u.phone && <div className="text-muted-foreground">{u.phone}</div>}
                          </TableCell>
                          <TableCell>
                            <Switch checked={u.isActive} onCheckedChange={() => handleToggleUserStatus(u)} />
                          </TableCell>
                          <TableCell className="text-right space-x-1">
                            <Button
                              size="icon"
                              variant="ghost"
                              onClick={() => {
                                setEditUserForm({ ...u, branchId: u.branchId || "all", password: "" });
                                setEditUserOpen(true);
                              }}
                            >
                              <Edit className="h-3.5 w-3.5" />
                            </Button>
                            {u.role !== "schooladmin" && (
                              <Button size="icon" variant="ghost" className="text-destructive" onClick={() => handleDeleteUser(u)}>
                                <Trash2 className="h-3.5 w-3.5" />
                              </Button>
                            )}
                          </TableCell>
                        </TableRow>
                      ))
                    )}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>

            {invitations.length > 0 && (
              <Card>
                <CardHeader><CardTitle className="text-sm font-semibold">Pending & Recent Invitations</CardTitle></CardHeader>
                <CardContent className="space-y-2">
                  {invitations.map((inv) => (
                    <div key={inv._id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-2.5 rounded border text-xs">
                      <div>
                        <span className="font-medium">{inv.name}</span> ({inv.email}) · <Badge variant="outline" className="capitalize">{inv.role}</Badge>{" "}
                        <Badge variant={inv.status === "accepted" ? "secondary" : "default"}>{inv.status}</Badge>
                      </div>
                      <div className="flex items-center gap-2">
                        {inv.inviteUrl && (
                          <Button
                            size="sm"
                            variant="outline"
                            className="h-7 text-xs gap-1"
                            onClick={() => {
                              navigator.clipboard.writeText(inv.inviteUrl);
                              toast.success("Invite link copied");
                            }}
                          >
                            <Copy className="h-3 w-3" /> Copy Link
                          </Button>
                        )}
                        <Button size="sm" variant="ghost" className="h-7 text-xs text-destructive" onClick={() => handleRevokeInvite(inv._id)}>
                          Revoke
                        </Button>
                      </div>
                    </div>
                  ))}
                </CardContent>
              </Card>
            )}
          </TabsContent>

          {/* ── TAB 2: CUSTOM ROLES CRUD (MT-06) ── */}
          <TabsContent value="roles" className="space-y-4">
            <Card>
              <CardHeader><CardTitle className="text-base">{roleForm.id ? "Edit Custom Role" : "Create Custom Role"}</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <Input
                  placeholder="Role Name (e.g. Exam Coordinator, Hostel Warden)"
                  value={roleForm.name}
                  onChange={(e) => setRoleForm({ ...roleForm, name: e.target.value })}
                />
                <div className="flex flex-wrap gap-2">
                  {ALL_PERMISSION_KEYS.map(({ key, label }) => {
                    const checked = roleForm.permissions.includes(key);
                    return (
                      <button
                        key={key}
                        type="button"
                        onClick={() =>
                          setRoleForm({
                            ...roleForm,
                            permissions: checked
                              ? roleForm.permissions.filter((x) => x !== key)
                              : [...roleForm.permissions, key],
                          })
                        }
                        className={`px-2.5 py-1 rounded text-xs border ${
                          checked ? "bg-primary text-primary-foreground border-primary" : "bg-background text-muted-foreground"
                        }`}
                      >
                        {label}
                      </button>
                    );
                  })}
                </div>
                <div className="flex gap-2">
                  <Button onClick={saveCustomRole}>{roleForm.id ? "Update Role" : "Create Role"}</Button>
                  {roleForm.id && (
                    <Button variant="outline" onClick={() => setRoleForm({ id: "", name: "", permissions: [] })}>Cancel</Button>
                  )}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="pt-6 space-y-2">
                {customRoles.length === 0 ? (
                  <p className="text-sm text-muted-foreground">No custom roles created yet.</p>
                ) : (
                  customRoles.map((r) => (
                    <div key={r._id} className="flex items-center justify-between p-3 rounded border text-sm">
                      <div>
                        <p className="font-medium">{r.name}</p>
                        <p className="text-xs text-muted-foreground">
                          {(r.permissions || []).length} permission(s): {(r.permissions || []).join(", ") || "None"}
                        </p>
                      </div>
                      <div className="flex gap-2">
                        <Button size="sm" variant="outline" onClick={() => setRoleForm({ id: r._id, name: r.name, permissions: r.permissions || [] })}>
                          Edit
                        </Button>
                        <Button size="sm" variant="outline" className="text-destructive" onClick={() => deleteCustomRole(r._id)}>
                          Delete
                        </Button>
                      </div>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* ── TAB 3: TEACHER PERMISSIONS MATRIX ── */}
          <TabsContent value="permissions">
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <Card className="border-[#FFE8D6]">
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm font-semibold font-heading">Teachers</CardTitle>
                </CardHeader>
                <CardContent className="p-0">
                  {loading ? (
                    <div className="flex justify-center py-10">
                      <Loader2 className="h-5 w-5 animate-spin text-primary" />
                    </div>
                  ) : teachers.length === 0 ? (
                    <p className="text-sm text-muted-foreground text-center py-8">No teachers found.</p>
                  ) : (
                    <div className="divide-y divide-border">
                      {teachers.map((t) => (
                        <button
                          key={t._id}
                          onClick={() => selectTeacher(t)}
                          className={`w-full flex items-center gap-3 px-4 py-3 hover:bg-secondary/50 transition-colors text-left ${
                            selected?._id === t._id ? "bg-secondary border-l-[3px] border-l-primary" : ""
                          }`}
                        >
                          <Avatar className="h-8 w-8 shrink-0">
                            <AvatarFallback className="orange-icon-bg text-primary text-xs">
                              {t.name.split(" ").map((w) => w[0]).join("").slice(0, 2)}
                            </AvatarFallback>
                          </Avatar>
                          <div className="flex-1 min-w-0">
                            <p className="text-sm font-medium truncate">{t.name}</p>
                            <p className="text-xs text-muted-foreground truncate">{t.teacherId}</p>
                          </div>
                          <ChevronRight className="h-4 w-4 text-muted-foreground shrink-0" />
                        </button>
                      ))}
                    </div>
                  )}
                </CardContent>
              </Card>

              <div className="lg:col-span-2">
                {!selected ? (
                  <Card className="border-[#FFE8D6] h-full flex items-center justify-center min-h-[300px]">
                    <div className="text-center text-muted-foreground">
                      <Shield className="h-10 w-10 mx-auto mb-3 opacity-30" />
                      <p className="text-sm">Select a teacher to manage permissions</p>
                    </div>
                  </Card>
                ) : (
                  <Card className="border-[#FFE8D6]">
                    <CardHeader className="pb-3 flex flex-row items-center justify-between gap-2">
                      <div>
                        <CardTitle className="text-sm font-semibold font-heading">{selected.name}</CardTitle>
                        <p className="text-xs text-muted-foreground mt-0.5">{selected.email}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge variant="secondary" className="text-xs">
                          {perms.length} active
                        </Badge>
                        <Button size="sm" className="btn-gradient border-0 gap-1.5" onClick={save} disabled={saving}>
                          {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
                          Save
                        </Button>
                      </div>
                    </CardHeader>
                    <CardContent>
                      {loadingPerms ? (
                        <div className="flex justify-center py-10">
                          <Loader2 className="h-5 w-5 animate-spin text-primary" />
                        </div>
                      ) : (
                        <div className="space-y-5">
                          {PERMISSION_GROUPS.map((group) => (
                            <div key={group.label}>
                              <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-2 font-heading">
                                {group.label}
                              </p>
                              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                                {group.keys.map(({ key, label }) => (
                                  <div
                                    key={key}
                                    className={`flex items-center justify-between rounded-xl px-3 py-2.5 border transition-colors ${
                                      perms.includes(key)
                                        ? "border-primary/30 bg-primary/5"
                                        : "border-[#FFE8D6] bg-white"
                                    }`}
                                  >
                                    <span className="text-sm font-medium">{label}</span>
                                    <Switch checked={perms.includes(key)} onCheckedChange={() => toggle(key)} />
                                  </div>
                                ))}
                              </div>
                            </div>
                          ))}
                        </div>
                      )}
                    </CardContent>
                  </Card>
                )}
              </div>
            </div>
          </TabsContent>
        </Tabs>

        <InviteUserModal open={inviteOpen} onOpenChange={(o) => { setInviteOpen(o); if (!o) loadTenantUsers(); }} />

        {/* Add User Modal */}
        <Dialog open={addUserOpen} onOpenChange={setAddUserOpen}>
          <DialogContent className="max-w-md">
            <DialogHeader><DialogTitle>Add School User</DialogTitle></DialogHeader>
            <div className="space-y-3">
              <div className="space-y-1">
                <Label className="text-xs">Role</Label>
                <Select value={newUserForm.role} onValueChange={(v) => setNewUserForm({ ...newUserForm, role: v })}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="teacher">Teacher</SelectItem>
                    <SelectItem value="accountant">Accountant</SelectItem>
                    <SelectItem value="receptionist">Receptionist</SelectItem>
                    <SelectItem value="librarian">Librarian</SelectItem>
                    <SelectItem value="student">Student</SelectItem>
                    <SelectItem value="parent">Parent</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Full Name</Label>
                <Input value={newUserForm.name} onChange={(e) => setNewUserForm({ ...newUserForm, name: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Email</Label>
                <Input type="email" value={newUserForm.email} onChange={(e) => setNewUserForm({ ...newUserForm, email: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Phone</Label>
                <Input value={newUserForm.phone} onChange={(e) => setNewUserForm({ ...newUserForm, phone: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Password (optional, auto-generated if empty)</Label>
                <Input type="password" value={newUserForm.password} onChange={(e) => setNewUserForm({ ...newUserForm, password: e.target.value })} />
              </div>
              {branches.length > 0 && (
                <div className="space-y-1">
                  <Label className="text-xs">Branch Access Scope</Label>
                  <Select value={newUserForm.branchId} onValueChange={(v) => setNewUserForm({ ...newUserForm, branchId: v })}>
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="all">All Branches (Unrestricted)</SelectItem>
                      {branches.map((b) => (
                        <SelectItem key={b._id} value={b._id}>{b.name} Only</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              )}
              <div className="flex justify-end gap-2 pt-2">
                <Button variant="outline" onClick={() => setAddUserOpen(false)}>Cancel</Button>
                <Button onClick={handleCreateUser}>Create User</Button>
              </div>
            </div>
          </DialogContent>
        </Dialog>

        {/* Edit User Modal */}
        <Dialog open={editUserOpen} onOpenChange={setEditUserOpen}>
          <DialogContent className="max-w-md">
            <DialogHeader><DialogTitle>Edit School User</DialogTitle></DialogHeader>
            {editUserForm && (
              <div className="space-y-3">
                <div className="space-y-1">
                  <Label className="text-xs">Full Name</Label>
                  <Input value={editUserForm.name} onChange={(e) => setEditUserForm({ ...editUserForm, name: e.target.value })} />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Email</Label>
                  <Input value={editUserForm.email} onChange={(e) => setEditUserForm({ ...editUserForm, email: e.target.value })} />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Phone</Label>
                  <Input value={editUserForm.phone} onChange={(e) => setEditUserForm({ ...editUserForm, phone: e.target.value })} />
                </div>
                {["accountant", "receptionist", "librarian"].includes(editUserForm.role) && (
                  <div className="space-y-1">
                    <Label className="text-xs">Staff Role</Label>
                    <Select value={editUserForm.role} onValueChange={(v) => setEditUserForm({ ...editUserForm, role: v })}>
                      <SelectTrigger><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="accountant">Accountant</SelectItem>
                        <SelectItem value="receptionist">Receptionist</SelectItem>
                        <SelectItem value="librarian">Librarian</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                )}
                <div className="space-y-1">
                  <Label className="text-xs">New Password (leave blank to keep current)</Label>
                  <Input type="password" value={editUserForm.password} onChange={(e) => setEditUserForm({ ...editUserForm, password: e.target.value })} />
                </div>
                {branches.length > 0 && editUserForm.role !== "schooladmin" && (
                  <div className="space-y-1">
                    <Label className="text-xs">Branch Access Scope</Label>
                    <Select
                      value={editUserForm.branchId || "all"}
                      onValueChange={(v) => setEditUserForm({ ...editUserForm, branchId: v })}
                    >
                      <SelectTrigger><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="all">All Branches (Unrestricted)</SelectItem>
                        {branches.map((b) => (
                          <SelectItem key={b._id} value={b._id}>{b.name} Only</SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                )}
                <div className="flex justify-end gap-2 pt-2">
                  <Button variant="outline" onClick={() => setEditUserOpen(false)}>Cancel</Button>
                  <Button onClick={handleSaveEditUser}>Save Changes</Button>
                </div>
              </div>
            )}
          </DialogContent>
        </Dialog>
      </div>
    </DashboardLayout>
  );
}
