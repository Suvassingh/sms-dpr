import { useEffect, useRef, useCallback } from "react";
import api from "@/lib/api";

export interface ChatMessage {
  id: string;
  conversationId: string;
  sender: string;
  senderName: string;
  senderRole: string;
  text: string;
  read: boolean;
  createdAt: string;
}

export interface ChatNotification {
  conversationId: string;
  fromUserId?: string;
  from?: string;
  fromRole?: string;
  text?: string;
  time?: string;
}

interface UseChatOptions {
  onMessage: (msg: ChatMessage) => void;
  onTyping: (data: { conversationId: string; userId: string; name: string }) => void;
  onStopTyping: (data: { conversationId: string; userId: string }) => void;
  onRead: (data: { conversationId: string; readBy: string }) => void;
  onUserOnline: (data: { userId: string }) => void;
  onUserOffline: (data: { userId: string }) => void;
  onNotification: (data: ChatNotification) => void;
}

function resolveWsBaseUrl(): string {
  const explicit = import.meta.env.VITE_WS_URL as string | undefined;
  if (explicit) return explicit.replace(/\/+$/, "");
  const apiBase = (import.meta.env.VITE_API_URL as string | undefined) || "http://localhost:5000/api";
  return apiBase
    .replace(/\/api\/?$/, "")
    .replace(/^https:\/\//i, "wss://")
    .replace(/^http:\/\//i, "ws://")
    .replace(/\/+$/, "");
}

export function useChat(options: UseChatOptions) {
  const wsRef = useRef<WebSocket | null>(null);
  const optionsRef = useRef(options);
  const ackMapRef = useRef<Map<string, (res: any) => void>>(new Map());
  const pendingJoinsRef = useRef<Set<string>>(new Set());
  optionsRef.current = options;

  useEffect(() => {
    let closedByCleanup = false;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;

    const connect = () => {
      const token = localStorage.getItem("eduflow_token");
      if (!token || closedByCleanup) return;

      const wsUrl = `${resolveWsBaseUrl()}/ws/chat/?token=${encodeURIComponent(token)}`;
      let ws: WebSocket;
      try {
        ws = new WebSocket(wsUrl);
      } catch {
        return;
      }
      wsRef.current = ws;

      ws.onopen = () => {
        pendingJoinsRef.current.forEach((conversationId) => {
          ws.send(JSON.stringify({ event: "chat:join", data: { conversationId } }));
        });
      };

      ws.onmessage = (evt) => {
        try {
          const pkt = JSON.parse(evt.data);
          const ev = pkt?.event;
          const data = pkt?.data;
          if (ev === "chat:ack" && pkt.ackId) {
            const cb = ackMapRef.current.get(pkt.ackId);
            if (cb) {
              ackMapRef.current.delete(pkt.ackId);
              cb(data);
            }
            return;
          }
          if (ev === "chat:message") optionsRef.current.onMessage(data);
          else if (ev === "chat:typing") optionsRef.current.onTyping(data);
          else if (ev === "chat:stopTyping") optionsRef.current.onStopTyping(data);
          else if (ev === "chat:read") optionsRef.current.onRead(data);
          else if (ev === "user:online") optionsRef.current.onUserOnline(data);
          else if (ev === "user:offline") optionsRef.current.onUserOffline(data);
          else if (ev === "chat:notification") optionsRef.current.onNotification(data);
        } catch {
          // ignore malformed frame
        }
      };

      ws.onclose = (evt) => {
        if (wsRef.current === ws) wsRef.current = null;
        if (!closedByCleanup && evt.code !== 4001) {
          reconnectTimer = setTimeout(connect, 4000);
        }
      };
    };

    connect();

    return () => {
      closedByCleanup = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      wsRef.current?.close();
      wsRef.current = null;
      ackMapRef.current.clear();
    };
  }, []);

  const sendFrame = useCallback((event: string, data: object, ackId?: string): boolean => {
    const ws = wsRef.current;
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(ackId ? { event, data, ackId } : { event, data }));
      return true;
    }
    return false;
  }, []);

  const joinConversation = useCallback(
    (conversationId: string) => {
      pendingJoinsRef.current.add(conversationId);
      sendFrame("chat:join", { conversationId });
    },
    [sendFrame]
  );

  const sendMessage = useCallback(
    (conversationId: string, text: string, ack?: (msg: any) => void) => {
      const ackId = `ack-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      if (ack) ackMapRef.current.set(ackId, ack);
      const sentViaWs = sendFrame("chat:send", { conversationId, text }, ackId);
      if (!sentViaWs) {
        ackMapRef.current.delete(ackId);
        // Seamless REST fallback when running under WSGI runserver
        api
          .post(`/chat/conversations/${conversationId}/messages`, { text })
          .then((res) => {
            if (ack && res.data?.success) {
              ack({ success: true, message: res.data.message });
            }
          })
          .catch((err) => {
            if (ack) ack({ success: false, error: err?.response?.data?.message || "Failed to send" });
          });
      }
    },
    [sendFrame]
  );

  const emitTyping = useCallback(
    (conversationId: string) => {
      sendFrame("chat:typing", { conversationId });
    },
    [sendFrame]
  );

  const emitStopTyping = useCallback(
    (conversationId: string) => {
      sendFrame("chat:stopTyping", { conversationId });
    },
    [sendFrame]
  );

  const markRead = useCallback(
    (conversationId: string) => {
      sendFrame("chat:markRead", { conversationId });
    },
    [sendFrame]
  );

  return { joinConversation, sendMessage, emitTyping, emitStopTyping, markRead };
}
