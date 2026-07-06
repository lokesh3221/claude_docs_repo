
export interface AgentRequest {
  prompt: string;
  sessionId: string;
}

export type AgentStreamEventType =
  | "text-delta"
  | "tool-use"
  | "tool-start"
  | "tool-result"
  | "tool-error"
  | "budget-exceeded"
  | "investigation-summary"
  | "completion"
  | "error";

export interface SubagentCall {
  subagent: string;
  cost_usd: number;
  summary: string;
}

export interface InvestigationSummary {
  sessionId: string;
  spentUsd: number;
  budgetUsd: number;
  findings: Array<Record<string, unknown>>;
  calls: SubagentCall[];
}

export interface AgentStreamEvent {
  type: AgentStreamEventType;
  text?: string;
  toolName?: string;
  subagent?: string;
  input?: Record<string, unknown>;
  summary?: string;
  costUsd?: number;
  sessionSpentUsd?: number;
  sessionBudgetUsd?: number;
  reason?: string;
  investigation?: InvestigationSummary;
  fullMessage?: string;
  error?: string;
  isConclusive?: boolean;
}

export class AgentError extends Error {
  constructor(
    message: string,
    public code: string,
    public statusCode?: number
  ) {
    super(message);
    this.name = "AgentError";
  }
}

const INACTIVITY_TIMEOUT_MS = 660_000;

export class LocalAgentClient {
  async streamMessage(
    request: AgentRequest,
    onEvent: (event: AgentStreamEvent) => void
  ): Promise<void> {
    const controller = new AbortController();
    let inactivityTimer: ReturnType<typeof setTimeout> | undefined;
    const resetInactivity = () => {
      if (inactivityTimer) clearTimeout(inactivityTimer);
      inactivityTimer = setTimeout(() => controller.abort(), INACTIVITY_TIMEOUT_MS);
    };
    resetInactivity();

    try {
      const response = await fetch("/api/invocations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: request.prompt, session_id: request.sessionId }),
        signal: controller.signal,
      });

      if (!response.ok) {
        const errText = await response.text().catch(() => "");
        let message = `Server returned ${response.status}`;
        try {
          const parsed = JSON.parse(errText) as { error?: string };
          if (parsed.error) message = parsed.error;
        } catch {
          if (errText) message = errText.slice(0, 500);
        }
        throw new AgentError(message, "SERVER_ERROR", response.status);
      }

      const reader = response.body?.getReader();
      if (!reader) throw new AgentError("No response body", "NO_BODY");

      const decoder = new TextDecoder();
      let buffer = "";
      let fullMessage = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        resetInactivity();

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";

        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          const data = line.slice(6).trim();
          if (!data) continue;

          if (data === "[DONE]") {
            onEvent({ type: "completion", fullMessage });
            return;
          }

          let parsed: Record<string, unknown>;
          try {
            parsed = JSON.parse(data);
          } catch {
            continue;
          }

          if (parsed.type === "text-delta" && typeof parsed.text === "string") {
            fullMessage += parsed.text;
            onEvent({ type: "text-delta", text: parsed.text });
            continue;
          }

          if (parsed.type === "tool-use") {
            onEvent({ type: "tool-use", toolName: String(parsed.tool ?? "diagnose") });
            continue;
          }

          if (parsed.type === "tool-start") {
            onEvent({
              type: "tool-start",
              toolName: String(parsed.tool ?? ""),
              subagent: parsed.subagent ? String(parsed.subagent) : undefined,
              input: (parsed.input as Record<string, unknown>) ?? undefined,
            });
            continue;
          }

          if (parsed.type === "tool-result") {
            onEvent({
              type: "tool-result",
              toolName: String(parsed.tool ?? ""),
              subagent: parsed.subagent ? String(parsed.subagent) : undefined,
              summary: typeof parsed.summary === "string" ? parsed.summary : undefined,
              costUsd: typeof parsed.cost_usd === "number" ? parsed.cost_usd : undefined,
              sessionSpentUsd:
                typeof parsed.session_spent_usd === "number" ? parsed.session_spent_usd : undefined,
              sessionBudgetUsd:
                typeof parsed.session_budget_usd === "number" ? parsed.session_budget_usd : undefined,
              isConclusive:
                typeof parsed.is_conclusive === "boolean" ? parsed.is_conclusive : undefined,
            });
            continue;
          }

          if (parsed.type === "tool-error") {
            onEvent({
              type: "tool-error",
              toolName: String(parsed.tool ?? ""),
              error: typeof parsed.error === "string" ? parsed.error : "tool failed",
            });
            continue;
          }

          if (parsed.type === "budget-exceeded") {
            onEvent({
              type: "budget-exceeded",
              toolName: String(parsed.tool ?? ""),
              reason: typeof parsed.reason === "string" ? parsed.reason : undefined,
            });
            continue;
          }

          if (parsed.type === "investigation-summary") {
            const calls = Array.isArray(parsed.calls)
              ? (parsed.calls as SubagentCall[])
              : [];
            const findings = Array.isArray(parsed.findings)
              ? (parsed.findings as Array<Record<string, unknown>>)
              : [];
            onEvent({
              type: "investigation-summary",
              investigation: {
                sessionId: String(parsed.session_id ?? ""),
                spentUsd: typeof parsed.spent_usd === "number" ? parsed.spent_usd : 0,
                budgetUsd: typeof parsed.budget_usd === "number" ? parsed.budget_usd : 0,
                findings,
                calls,
              },
            });
            continue;
          }

          if (parsed.type === "error") {
            throw new AgentError(String(parsed.text ?? "Agent error"), "AGENT_ERROR");
          }
        }
      }

      if (fullMessage) {
        onEvent({ type: "completion", fullMessage });
      }
    } catch (err: unknown) {
      const e = err as { name?: string; message?: string };
      if (e.name === "AbortError")
        throw new AgentError(
          `Request timed out (no SSE for ${INACTIVITY_TIMEOUT_MS / 1000}s)`,
          "TIMEOUT",
          408
        );
      if (err instanceof AgentError) throw err;
      throw new AgentError(e.message || "Stream failed", "STREAM_ERROR");
    } finally {
      if (inactivityTimer) clearTimeout(inactivityTimer);
    }
  }
}
