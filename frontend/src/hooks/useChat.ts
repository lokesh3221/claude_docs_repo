import { useState, useCallback, useRef } from "react";
import { v4 as uuidv4 } from "uuid";
import {
  AgentStreamEvent,
  AgentError,
  InvestigationSummary,
} from "../lib/api-client";
import type { ChatClient } from "../lib/create-client";
import { configureAmplify, createClient } from "../lib/create-client";

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  status?: string;
  timestamp: Date;
  isStreaming?: boolean;
  investigation?: InvestigationSummary;
}

function toolStatus(toolName: string): string {
  switch (toolName) {
    case "diagnose":
      return "Analyzing dependency graph…";
    case "analyze_service_metadata":
      return "Fetching live AWS resource config…";
    case "analyze_cloudtrail":
      return "Auditing CloudTrail for changes…";
    case "analyze_cloudwatch":
      return "Scanning CloudWatch logs…";
    case "analyze_vpc_flow_logs":
      return "Inspecting VPC flow logs…";
    default:
      return `Running ${toolName}…`;
  }
}

function toolStartStatus(
  toolName: string,
  input?: Record<string, unknown>
): string {
  if (toolName === "analyze_service_metadata" && input) {
    const services = Array.isArray(input.service_names)
      ? (input.service_names as string[]).join(", ")
      : "?";
    return `Checking metadata for ${services}…`;
  }
  if (toolName === "analyze_cloudtrail" && input) {
    const services = Array.isArray(input.service_names)
      ? (input.service_names as string[]).join(", ")
      : "?";
    const tf = typeof input.time_frame === "string" ? input.time_frame : "?";
    return `Auditing CloudTrail (${services}, last ${tf})…`;
  }
  if (toolName === "analyze_cloudwatch" && input) {
    const lg = typeof input.log_group === "string" ? input.log_group : "?";
    const tf = typeof input.time_frame === "string" ? input.time_frame : "?";
    return `Scanning ${lg} over last ${tf}…`;
  }
  if (toolName === "analyze_vpc_flow_logs" && input) {
    const tf = typeof input.time_frame === "string" ? input.time_frame : "?";
    const services = Array.isArray(input.suspect_services)
      ? (input.suspect_services as string[])
      : [];
    const tail = services.length ? ` between ${services.join(", ")}` : "";
    return `Inspecting VPC flow logs over last ${tf}${tail}…`;
  }
  return toolStatus(toolName);
}

interface UseChatReturn {
  messages: Message[];
  isStreaming: boolean;
  error: string | null;
  sendMessage: (text: string) => Promise<void>;
  clearError: () => void;
  startNewConversation: () => void;
}

export function useChat(): UseChatReturn {
  const [messages, setMessages] = useState<Message[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const sessionIdRef = useRef(uuidv4());
  const clientRef = useRef<ChatClient | null>(null);

  const getClient = useCallback(async () => {
    await configureAmplify();
    if (!clientRef.current) {
      clientRef.current = createClient();
    }
    return clientRef.current;
  }, []);

  const setMsg = (id: string, updater: (m: Message) => Message) =>
    setMessages((prev) => prev.map((m) => (m.id === id ? updater(m) : m)));

  const sendMessage = useCallback(
    async (text: string) => {
      setError(null);

      const userMsg: Message = {
        id: uuidv4(),
        role: "user",
        content: text,
        timestamp: new Date(),
      };

      const assistantMsgId = uuidv4();
      const assistantMsg: Message = {
        id: assistantMsgId,
        role: "assistant",
        content: "",
        timestamp: new Date(),
        isStreaming: true,
      };

      setMessages((prev) => [...prev, userMsg, assistantMsg]);
      setIsStreaming(true);

      try {
        const client = await getClient();
        await client.streamMessage(
          { prompt: text, sessionId: sessionIdRef.current },
          (event: AgentStreamEvent) => {
            if (event.type === "tool-use") {
              setMsg(assistantMsgId, (m) => ({
                ...m,
                status: toolStatus(event.toolName ?? ""),
              }));
            } else if (event.type === "tool-start") {
              setMsg(assistantMsgId, (m) => ({
                ...m,
                status: toolStartStatus(event.toolName ?? "", event.input),
              }));
            } else if (event.type === "tool-result") {
              setMsg(assistantMsgId, (m) => {
                const costPart =
                  typeof event.costUsd === "number"
                    ? ` ($${event.costUsd.toFixed(4)})`
                    : "";
                let status: string | undefined =
                  event.toolName
                    ? `${event.toolName} complete${costPart}`
                    : undefined;
                if (
                  event.toolName === "analyze_service_metadata" &&
                  event.isConclusive
                ) {
                  status = "Metadata conclusive — skipping CloudWatch";
                }
                return { ...m, status };
              });
            } else if (event.type === "tool-error") {
              setMsg(assistantMsgId, (m) => ({
                ...m,
                status: `${event.toolName} failed: ${event.error ?? "unknown"}`,
              }));
            } else if (event.type === "budget-exceeded") {
              setMsg(assistantMsgId, (m) => ({
                ...m,
                status: `Session budget exhausted — ${event.reason ?? ""}`,
              }));
            } else if (event.type === "investigation-summary") {
              setMsg(assistantMsgId, (m) => ({
                ...m,
                investigation: event.investigation,
              }));
            } else if (event.type === "text-delta" && event.text) {
              setMsg(assistantMsgId, (m) => ({
                ...m,
                status: undefined,
                content: m.content + event.text,
              }));
            } else if (event.type === "completion") {
              setMsg(assistantMsgId, (m) => ({
                ...m,
                status: undefined,
                isStreaming: false,
              }));
            } else if (event.type === "error") {
              setError(event.error || "An error occurred");
              setMsg(assistantMsgId, (m) => ({
                ...m,
                status: undefined,
                isStreaming: false,
                content: m.content || "Error occurred",
              }));
            }
          }
        );
      } catch (err) {
        const message =
          err instanceof AgentError
            ? err.message
            : err instanceof Error
              ? err.message
              : err &&
                  typeof err === "object" &&
                  "message" in err &&
                  typeof (err as { message: unknown }).message === "string"
                ? (err as { message: string }).message
                : "Failed to send message";
        setError(message);
        setMsg(assistantMsgId, (m) => ({
          ...m,
          status: undefined,
          isStreaming: false,
          content: m.content || message,
        }));
      } finally {
        setIsStreaming(false);
      }
    },
    [getClient]
  );

  const clearError = useCallback(() => setError(null), []);

  const startNewConversation = useCallback(() => {
    sessionIdRef.current = uuidv4();
    setMessages([]);
    setError(null);
    clientRef.current = null;
  }, []);

  return {
    messages,
    isStreaming,
    error,
    sendMessage,
    clearError,
    startNewConversation,
  };
}
