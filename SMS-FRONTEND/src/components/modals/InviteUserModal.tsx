import { useEffect, useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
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
import { Check, Copy, Loader2, Mail, Trash2 } from "lucide-react";
import { toast } from "sonner";
import api from "@/lib/api";

interface InviteItem {
  _id: string;
  name: string;
  email: string;
  role: string;
  branchId?: string | null;
  branchName?: string;
  token: string;
  inviteUrl?: string;
  status?: string;
  createdAt?: string;
}

interface InviteUserModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  defaultRole?: "teacher" | "student" | "accountant" | "receptionist" | "parent";
}

export function InviteUserModal({
  open,
  onOpenChange,
  defaultRole = "teacher",
}: InviteUserModalProps) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<string>(defaultRole);
  const [sending, setSending] = useState(false);
  const [latestLink, setLatestLink] = useState("");
  const [copied, setCopied] = useState(false);
  const [invitations, setInvitations] = useState<InviteItem[]>([]);
  const [branches, setBranches] = useState<{ _id: string; name: string }[]>([]);
  const [branchId, setBranchId] = useState("all");

  const loadInvitations = () => {
    api
      .get("/users/invite")
      .then((res) => setInvitations(res.data?.data || []))
      .catch(() => {});
  };

  useEffect(() => {
    if (open) {
      setRole(defaultRole);
      setLatestLink("");
      setBranchId("all");
      loadInvitations();
      api.get("/admin/branches").then((r) => setBranches(r.data?.data || [])).catch(() => {});
    }
  }, [open, defaultRole]);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !email.trim()) {
      toast.error("Name and email are required.");
      return;
    }
    setSending(true);
    try {
      const res = await api.post("/users/invite", {
        name: name.trim(),
        email: email.trim(),
        role,
        branchId: branchId !== "all" ? branchId : null,
      });
      const data = res.data?.data || {};
      const link = `${window.location.origin}/accept-invite?token=${data.token}`;
      setLatestLink(link);
      setName("");
      setEmail("");
      toast.success("Invitation created & sent!");
      loadInvitations();
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Failed to send invitation.");
    } finally {
      setSending(false);
    }
  };

  const handleCopy = (link: string) => {
    navigator.clipboard.writeText(link);
    setCopied(true);
    toast.success("Invite link copied to clipboard.");
    setTimeout(() => setCopied(false), 2000);
  };

  const handleRevoke = async (id: string) => {
    try {
      await api.delete(`/admin/invitations/${id}`);
      toast.success("Invitation revoked.");
      loadInvitations();
    } catch {
      toast.error("Failed to revoke invitation.");
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-lg">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Mail className="h-4 w-4 text-primary" /> Invite User
          </DialogTitle>
          <DialogDescription>
            Send a token-based email invitation link so the user can set their own password.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={handleSend} className="space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="space-y-1">
              <Label>Full Name *</Label>
              <Input
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Anिता Sharma"
                required
              />
            </div>
            <div className="space-y-1">
              <Label>Role *</Label>
              <Select value={role} onValueChange={setRole}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="teacher">Teacher</SelectItem>
                  <SelectItem value="student">Student</SelectItem>
                  <SelectItem value="accountant">Accountant</SelectItem>
                  <SelectItem value="receptionist">Receptionist</SelectItem>
                  <SelectItem value="parent">Parent</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="space-y-1">
            <Label>Email Address *</Label>
            <Input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="user@school.edu"
              required
            />
          </div>

          {branches.length > 0 && (
            <div className="space-y-1">
              <Label>Assign Branch (Optional)</Label>
              <Select value={branchId} onValueChange={setBranchId}>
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

          {latestLink && (
            <div className="rounded-md border bg-muted/40 p-2.5 space-y-1.5">
              <div className="text-xs font-medium text-foreground">
                Shareable Invite Link:
              </div>
              <div className="flex items-center gap-2">
                <Input value={latestLink} readOnly className="h-8 text-xs font-mono" />
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => handleCopy(latestLink)}
                  className="shrink-0 gap-1"
                >
                  {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                  Copy
                </Button>
              </div>
            </div>
          )}

          <DialogFooter className="pt-1">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Close
            </Button>
            <Button type="submit" disabled={sending}>
              {sending && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
              Send Invite
            </Button>
          </DialogFooter>
        </form>

        {invitations.length > 0 && (
          <div className="border-t pt-3 space-y-2">
            <p className="text-xs font-semibold text-muted-foreground">
              Recent Invitations ({invitations.length})
            </p>
            <div className="max-h-40 overflow-y-auto space-y-1.5 pr-1">
              {invitations.slice(0, 10).map((inv) => {
                const link = `${window.location.origin}/accept-invite?token=${inv.token}`;
                return (
                  <div
                    key={inv._id}
                    className="flex items-center justify-between gap-2 p-2 rounded border text-xs"
                  >
                    <div className="min-w-0">
                      <div className="font-medium truncate">
                        {inv.name}{" "}
                        <span className="text-muted-foreground font-normal">({inv.email})</span>
                      </div>
                      <div className="flex items-center gap-1.5 mt-0.5">
                        <Badge variant="outline" className="text-[10px] capitalize">
                          {inv.role}
                        </Badge>
                        {inv.branchName && (
                          <Badge variant="outline" className="text-[10px]">
                            {inv.branchName}
                          </Badge>
                        )}
                        <Badge
                          variant={inv.status === "accepted" ? "secondary" : "default"}
                          className="text-[10px] capitalize"
                        >
                          {inv.status || "pending"}
                        </Badge>
                      </div>
                    </div>
                    <div className="flex items-center gap-1 shrink-0">
                      {inv.status !== "accepted" && (
                        <>
                          <Button
                            type="button"
                            size="icon"
                            variant="ghost"
                            className="h-7 w-7"
                            onClick={() => handleCopy(link)}
                            title="Copy invite link"
                          >
                            <Copy className="h-3.5 w-3.5" />
                          </Button>
                          <Button
                            type="button"
                            size="icon"
                            variant="ghost"
                            className="h-7 w-7 text-destructive"
                            onClick={() => handleRevoke(inv._id)}
                            title="Revoke invitation"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        </>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
