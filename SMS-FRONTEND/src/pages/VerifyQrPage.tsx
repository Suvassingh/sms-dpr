import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import api from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { CheckCircle2, AlertCircle } from "lucide-react";

export default function VerifyQrPage() {
  const { kind, id } = useParams();
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!kind || !id) return;
    api.get(`/verify/${kind}/${id}`)
      .then((res) => setData(res.data.data))
      .catch(() => setError("Invalid or expired QR code."));
  }, [kind, id]);

  return (
    <div className="min-h-screen flex items-center justify-center bg-muted/30 p-4">
      <Card className="w-full max-w-md">
        <CardHeader className="text-center space-y-2">
          <div className="mx-auto">
            {error ? (
              <AlertCircle className="h-10 w-10 text-destructive" />
            ) : (
              <CheckCircle2 className="h-10 w-10 text-green-600" />
            )}
          </div>
          <CardTitle className="text-lg">
            {error ? "Verification Failed" : `${data?.schoolName || "SajiloPathshala"} — Verified ID`}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-sm">
          {error ? (
            <p className="text-center text-muted-foreground">{error}</p>
          ) : data ? (
            <>
              <div className="flex justify-between border-b pb-2">
                <span className="text-muted-foreground">Name</span>
                <span className="font-semibold">{data.name}</span>
              </div>
              <div className="flex justify-between border-b pb-2">
                <span className="text-muted-foreground">ID / Code</span>
                <span className="font-mono">{data.code}</span>
              </div>
              <div className="flex justify-between border-b pb-2">
                <span className="text-muted-foreground">Role</span>
                <Badge variant="secondary" className="capitalize">{data.kind}</Badge>
              </div>
              {data.kind === "student" ? (
                <>
                  <div className="flex justify-between border-b pb-2">
                    <span className="text-muted-foreground">Class</span>
                    <span>{data.className} {data.section} (Roll {data.rollNumber || "—"})</span>
                  </div>
                  <div className="flex justify-between border-b pb-2">
                    <span className="text-muted-foreground">Email</span>
                    <span>{data.email || "—"}</span>
                  </div>
                  <div className="flex justify-between border-b pb-2">
                    <span className="text-muted-foreground">Blood Group / Gender</span>
                    <span>{data.bloodGroup || "—"} · {data.gender || "—"}</span>
                  </div>
                  <div className="flex justify-between border-b pb-2">
                    <span className="text-muted-foreground">Parent / Guardian</span>
                    <span>{data.parentName || "—"}</span>
                  </div>
                </>
              ) : (
                <>
                  <div className="flex justify-between border-b pb-2">
                    <span className="text-muted-foreground">Department</span>
                    <span>{data.departmentName || "—"} · {data.designationName || "—"}</span>
                  </div>
                  <div className="flex justify-between border-b pb-2">
                    <span className="text-muted-foreground">Email / Phone</span>
                    <span>{data.email || "—"} · {data.phone || "—"}</span>
                  </div>
                  <div className="flex justify-between border-b pb-2">
                    <span className="text-muted-foreground">Qualification</span>
                    <span>{data.qualification || "—"}</span>
                  </div>
                </>
              )}
              <div className="flex justify-between">
                <span className="text-muted-foreground">Status</span>
                <Badge>{data.status}</Badge>
              </div>
            </>
          ) : (
            <p className="text-center text-muted-foreground">Verifying...</p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
