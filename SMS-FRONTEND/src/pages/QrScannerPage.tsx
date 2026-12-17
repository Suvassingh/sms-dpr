import React, { useEffect, useRef, useState } from "react";
import jsQR from "jsqr";
import { DashboardLayout } from "@/components/DashboardLayout";
import api from "@/lib/api";
import { toast } from "sonner";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Camera, CameraOff, QrCode, CheckCircle2 } from "lucide-react";

export default function QrScannerPage() {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [scanning, setScanning] = useState(false);
  const [manualValue, setManualValue] = useState("");
  const [logs, setLogs] = useState<any[]>([]);

  const submitQr = async (qrValue: string) => {
    if (!qrValue.trim()) return;
    try {
      const res = await api.post("/attendance/qr-scan", { qrValue });
      const item = res.data.data;
      toast.success(res.data.message || `Marked ${item.name} present`);
      setLogs((prev) => [{ ...item, time: new Date().toLocaleTimeString() }, ...prev]);
      setManualValue("");
    } catch (err: any) {
      toast.error(err?.response?.data?.message || "Invalid QR code");
    }
  };

  useEffect(() => {
    let stream: MediaStream | null = null;
    let timer: number | null = null;

    const startCamera = async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play();
        }
        const canvas = document.createElement("canvas");
        const ctx = canvas.getContext("2d");
        let lastCode = "";
        timer = window.setInterval(() => {
          const video = videoRef.current;
          if (!video || video.readyState < 2 || !ctx || video.videoWidth === 0) return;
          canvas.width = video.videoWidth;
          canvas.height = video.videoHeight;
          ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
          const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
          const code = jsQR(imageData.data, imageData.width, imageData.height);
          if (code?.data && code.data !== lastCode) {
            lastCode = code.data;
            submitQr(code.data);
            setTimeout(() => { lastCode = ""; }, 3000);
          }
        }, 300);
      } catch {
        toast.error("Camera access denied or unavailable. Use manual/USB input below.");
        setScanning(false);
      }
    };

    if (scanning) startCamera();
    return () => {
      if (timer) clearInterval(timer);
      if (stream) stream.getTracks().forEach((t) => t.stop());
    };
  }, [scanning]);

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">QR Attendance Scanner</h1>
          <p className="text-sm text-muted-foreground">Scan a Student or Staff QR code with your camera or USB scanner to mark attendance.</p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="text-base flex items-center gap-2"><QrCode className="h-4 w-4" /> Camera Scanner</CardTitle>
              <Button size="sm" variant={scanning ? "destructive" : "default"} onClick={() => setScanning(!scanning)} className="gap-1">
                {scanning ? <><CameraOff className="h-4 w-4" /> Stop Camera</> : <><Camera className="h-4 w-4" /> Start Camera</>}
              </Button>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="aspect-video rounded-lg border bg-muted/40 overflow-hidden flex items-center justify-center">
                {scanning ? (
                  <video ref={videoRef} className="w-full h-full object-cover" muted playsInline />
                ) : (
                  <p className="text-sm text-muted-foreground">Click &quot;Start Camera&quot; to scan QR codes</p>
                )}
              </div>
              <div className="flex gap-2">
                <Input
                  placeholder="Or paste QR URL / scan with USB gun..."
                  value={manualValue}
                  onChange={(e) => setManualValue(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && submitQr(manualValue)}
                />
                <Button onClick={() => submitQr(manualValue)}>Mark</Button>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="text-base">Recent Scans ({logs.length})</CardTitle></CardHeader>
            <CardContent className="space-y-2">
              {logs.map((l, idx) => (
                <div key={idx} className="flex items-center justify-between border rounded-lg p-3 text-sm">
                  <div className="flex items-center gap-2">
                    <CheckCircle2 className="h-4 w-4 text-green-600" />
                    <div>
                      <div className="font-medium">{l.name} ({l.code})</div>
                      <div className="text-xs text-muted-foreground capitalize">{l.kind} · {l.time}</div>
                    </div>
                  </div>
                  <Badge>{l.status}</Badge>
                </div>
              ))}
              {logs.length === 0 && <p className="text-sm text-muted-foreground">No scans yet.</p>}
            </CardContent>
          </Card>
        </div>
      </div>
    </DashboardLayout>
  );
}
