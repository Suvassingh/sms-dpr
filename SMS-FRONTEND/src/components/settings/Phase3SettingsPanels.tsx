import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { ExternalLink, Key, LifeBuoy, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import api from "@/lib/api";

export function ApiKeysAndSupportPanel() {
  const [keys, setKeys] = useState<any[]>([]);
  const [keyName, setKeyName] = useState("");
  const [rawKey, setRawKey] = useState("");

  const [tickets, setTickets] = useState<any[]>([]);
  const [ticketForm, setTicketForm] = useState({ subject: "", message: "" });

  const loadAll = () => {
    api.get("/admin/api-keys").then((r) => setKeys(r.data?.data || [])).catch(() => {});
    api.get("/support-tickets").then((r) => setTickets(r.data?.data || [])).catch(() => {});
  };

  useEffect(() => {
    loadAll();
  }, []);

  const createKey = async () => {
    if (!keyName.trim()) return;
    try {
      const res = await api.post("/admin/api-keys", { name: keyName.trim() });
      setRawKey(res.data?.data?.rawKey || "");
      setKeyName("");
      toast.success("API key generated.");
      loadAll();
    } catch {
      toast.error("Failed to create API key.");
    }
  };

  const revokeKey = async (id: string) => {
    try {
      await api.delete(`/admin/api-keys/${id}`);
      toast.success("API key revoked.");
      loadAll();
    } catch {
      toast.error("Failed to revoke key.");
    }
  };

  const submitTicket = async () => {
    if (!ticketForm.subject.trim() || !ticketForm.message.trim()) return;
    try {
      await api.post("/support-tickets", ticketForm);
      setTicketForm({ subject: "", message: "" });
      toast.success("Support ticket submitted to Platform Admin.");
      loadAll();
    } catch {
      toast.error("Failed to submit support ticket.");
    }
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle className="text-base font-semibold flex items-center gap-2">
            <Key className="h-4 w-4 text-primary" /> Tenant API Keys & OpenAPI Docs
          </CardTitle>
          <Button asChild size="sm" variant="outline" className="gap-1.5">
            <a href="/api/docs/" target="_blank" rel="noreferrer">
              <ExternalLink className="h-3.5 w-3.5" /> Swagger API Docs
            </a>
          </Button>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex gap-2">
            <Input
              placeholder="API Key Name (e.g. ERP Integration)"
              value={keyName}
              onChange={(e) => setKeyName(e.target.value)}
            />
            <Button onClick={createKey} className="gap-1.5">
              <Plus className="h-4 w-4" /> Generate Key
            </Button>
          </div>
          {rawKey && (
            <div className="p-2.5 rounded border bg-muted/50 text-xs font-mono break-all">
              New Key (copy now): <span className="font-bold">{rawKey}</span>
            </div>
          )}
          <div className="space-y-2">
            {keys.map((k) => (
              <div key={k._id} className="flex items-center justify-between p-2.5 rounded border text-xs">
                <div>
                  <span className="font-medium">{k.name}</span>{" "}
                  <span className="font-mono text-muted-foreground">({k.keyPrefix}...)</span>
                </div>
                <Button size="icon" variant="ghost" onClick={() => revokeKey(k._id)}>
                  <Trash2 className="h-4 w-4 text-destructive" />
                </Button>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base font-semibold flex items-center gap-2">
            <LifeBuoy className="h-4 w-4 text-primary" /> Platform Support Tickets
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <Input
            placeholder="Subject"
            value={ticketForm.subject}
            onChange={(e) => setTicketForm({ ...ticketForm, subject: e.target.value })}
          />
          <Textarea
            rows={2}
            placeholder="Describe your issue or customization request..."
            value={ticketForm.message}
            onChange={(e) => setTicketForm({ ...ticketForm, message: e.target.value })}
          />
          <Button size="sm" onClick={submitTicket}>Submit Support Ticket</Button>
          <div className="space-y-2 pt-2">
            {tickets.map((t) => (
              <div key={t._id} className="flex items-center justify-between p-2.5 rounded border text-xs">
                <div>
                  <div className="font-medium">{t.subject}</div>
                  <div className="text-muted-foreground">{t.message}</div>
                </div>
                <Badge variant={t.status === "resolved" ? "secondary" : "default"}>{t.status}</Badge>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
