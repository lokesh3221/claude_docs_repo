
import { fetchAuthSession } from "aws-amplify/auth";

import type {
  AgentRequest,
  AgentStreamEvent,
  InvestigationSummary,
  SubagentCall,
} from "./api-client";
import { AgentError } from "./api-client";

const INACTIVITY_TIMEOUT_MS = 660_000;

const RUNTIME_SESSION_KEY = "rca-runtime-session-id";

function resolveRegion(): string {
  return (
    (import.meta.env.VITE_AWS_REGION as string | undefined) ||
    (globalThis as { __RCA_AWS_REGION__?: string }).__RCA_AWS_REGION__ ||
    "ap-south-1"
  );
}

export function setAmplifyRegionForAgentCore(region: string): void {
  (globalThis as { __RCA_AWS_REGION__?: string }).__RCA_AWS_REGION__ = region;
}

function stableRuntimeSessionId(sessionId: string): string {
  const sid = sessionId.trim();
  const storageKey = `${RUNTIME_SESSION_KEY}:${sid}`;
  try {
    const existing = sessionStorage.getItem(storageKey);
    if (existing) {
      return existing;
    }
    const suffix = crypto.randomUUID().replace(/-/g, "");
    const runtimeId = `rca-${sid.replace(/-/g, "")}-${suffix}`.slice(0, 256);
    sessionStorage.setItem(storageKey, runtimeId);
    return runtimeId;
  } catch {
    return `rca-${sid.replace(/-/g, "")}-${crypto.randomUUID().replace(/-/g, "")}`.slice(
      0,
      256
    );
  }
}

async function getAccessToken(): Promise<string> {
  const session = await fetchAuthSession();
  let accessToken = session.tokens?.accessToken?.toString();
  if (accessToken) {
    const expMs = session.tokens?.accessToken?.payload?.exp;
    if (typeof expMs === "number") {
      const expiresInSec = expMs - Math.floor(Date.now() / 1000);
      if (expiresInSec > 300) {
        return accessToken;
      }
    } else {
      return accessToken;
    }
  }
  const refreshed = await fetchAuthSession({ forceRefresh: true });
  accessToken = refreshed.tokens?.accessToken?.toString();
  if (!accessToken) {
    throw new AgentError(
      "Not signed in — sign out, sign in again, then retry.",
      "NO_CREDENTIALS"
    );
  }
  return accessToken;
}

function parseAgentCoreError(status: number, body: string): string {
  let message = `AgentCore returned ${status}`;
  try {
    const parsed = JSON.parse(body) as { message?: string; error?: string };
    message = parsed.message || parsed.error || message;
  } catch {
    if (body.trim()) {
      message = body.trim().slice(0, 500);
    }
  }
  return message;
}

export class AgentCoreClient {
  constructor(private readonly runtimeArn: string) {}

  async streamMessage(
    request: AgentRequest,
    onEvent: (event: AgentStreamEvent) => void
  ): Promise<void> {
    const accessToken = await getAccessToken();

    const region = resolveRegion();
    const encodedArn = encodeURIComponent(this.runtimeArn);
    const url = `https://bedrock-agentcore.${region}.amazonaws.com/runtimes/${encodedArn}/invocations?qualifier=DEFAULT`;
    const sid = stableRuntimeSessionId(request.sessionId);

    const controller = new AbortController();
    let inactivityTimer: ReturnType<typeof setTimeout> | undefined;
    const resetInactivity = () => {
      if (inactivityTimer) clearTimeout(inactivityTimer);
      inactivityTimer = setTimeout(() => controller.abort(), INACTIVITY_TIMEOUT_MS);
    };
    resetInactivity();

    let response: Response;
    try {
      response = await fetch(url, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "text/event-stream",
          Authorization: `Bearer ${accessToken}`,
          "X-Amzn-Bedrock-AgentCore-Runtime-Session-Id": sid,
        },
        body: JSON.stringify({
          prompt: request.prompt,
          session_id: request.sessionId,
        }),
        signal: controller.signal,
      });
    } catch (err) {
      const msg =
        err instanceof Error ? err.message : "Network error calling AgentCore";
      throw new AgentError(msg, "NETWORK_ERROR");
    }

    if (!response.ok) {
      const errText = await response.text().catch(() => "");
      throw new AgentError(
        parseAgentCoreError(response.status, errText),
        "AGENTCORE_HTTP_ERROR",
        response.status
      );
    }

    const reader = response.body?.getReader();
    if (!reader) {
      throw new AgentError("No response body from AgentCore", "NO_BODY");
    }

    const decoder = new TextDecoder();
    let buffer = "";
    let fullMessage = "";

    try {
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

          const evType = parsed.type as string;

          if (evType === "text-delta" && typeof parsed.text === "string") {
            fullMessage += parsed.text;
            onEvent({ type: "text-delta", text: parsed.text });
            continue;
          }

          if (evType === "tool-use") {
            onEvent({
              type: "tool-use",
              toolName: String(parsed.tool ?? "diagnose"),
            });
            continue;
          }

          if (evType === "tool-start") {
            onEvent({
              type: "tool-start",
              toolName: String(parsed.tool ?? ""),
              subagent: parsed.subagent ? String(parsed.subagent) : undefined,
              input: (parsed.input as Record<string, unknown>) ?? undefined,
            });
            continue;
          }

          if (evType === "tool-result") {
            onEvent({
              type: "tool-result",
              toolName: String(parsed.tool ?? ""),
              subagent: parsed.subagent ? String(parsed.subagent) : undefined,
              summary:
                typeof parsed.summary === "string" ? parsed.summary : undefined,
              costUsd:
                typeof parsed.cost_usd === "number" ? parsed.cost_usd : undefined,
              sessionSpentUsd:
                typeof parsed.session_spent_usd === "number"
                  ? parsed.session_spent_usd
                  : undefined,
              sessionBudgetUsd:
                typeof parsed.session_budget_usd === "number"
                  ? parsed.session_budget_usd
                  : undefined,
              isConclusive:
                typeof parsed.is_conclusive === "boolean"
                  ? parsed.is_conclusive
                  : undefined,
            });
            continue;
          }

          if (evType === "tool-error") {
            onEvent({
              type: "tool-error",
              toolName: String(parsed.tool ?? ""),
              error:
                typeof parsed.error === "string" ? parsed.error : "tool failed",
            });
            continue;
          }

          if (evType === "budget-exceeded") {
            onEvent({
              type: "budget-exceeded",
              toolName: String(parsed.tool ?? ""),
              reason:
                typeof parsed.reason === "string" ? parsed.reason : undefined,
            });
            continue;
          }

          if (evType === "investigation-summary") {
            const calls = Array.isArray(parsed.calls)
              ? (parsed.calls as SubagentCall[])
              : [];
            const findings = Array.isArray(parsed.findings)
              ? (parsed.findings as Array<Record<string, unknown>>)
              : [];
            const summary: InvestigationSummary = {
              sessionId: String(parsed.session_id ?? ""),
              spentUsd:
                typeof parsed.spent_usd === "number" ? parsed.spent_usd : 0,
              budgetUsd:
                typeof parsed.budget_usd === "number" ? parsed.budget_usd : 0,
              findings,
              calls,
            };
            onEvent({ type: "investigation-summary", investigation: summary });
            continue;
          }

          if (evType === "error") {
            throw new AgentError(String(parsed.text ?? "Agent error"), "AGENT_ERROR");
          }
        }
      }

      if (fullMessage) {
        onEvent({ type: "completion", fullMessage });
      }
    } catch (err) {
      const e = err as { name?: string };
      if (e.name === "AbortError") {
        throw new AgentError(
          `Request timed out (no SSE for ${INACTIVITY_TIMEOUT_MS / 1000}s)`,
          "TIMEOUT",
          408
        );
      }
      if (err instanceof AgentError) throw err;
      throw new AgentError(
        err instanceof Error ? err.message : "Stream failed",
        "STREAM_ERROR"
      );
    } finally {
      if (inactivityTimer) clearTimeout(inactivityTimer);
    }
  }
}
