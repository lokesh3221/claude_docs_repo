
import { Amplify } from "aws-amplify";
import { AgentCoreClient, setAmplifyRegionForAgentCore } from "./agentcore-client";
import { LocalAgentClient } from "./api-client";

export type ChatClient = AgentCoreClient | LocalAgentClient;

let _amplifyConfigured = false;
let _runtimeArnFromConfig: string | undefined;
let _regionFromConfig: string | undefined;

async function loadRuntimeConfig(): Promise<Record<string, string>> {
  try {
    const res = await fetch("/config.json", { cache: "no-store" });
    const contentType = res.headers.get("content-type") ?? "";
    if (!res.ok) {
      return {};
    }
    if (!contentType.includes("application/json")) {
      console.warn(
        "/config.json returned non-JSON (SPA fallback?). Redeploy RcaBot-Frontend-{stage}."
      );
      return {};
    }
    const j = (await res.json()) as Record<string, string>;
    return j ?? {};
  } catch {
    return {};
  }
}

function supervisorArn(): string | undefined {
  const viteArn = (import.meta.env.VITE_AGENTCORE_RUNTIME_ARN as string | undefined)?.trim();
  return viteArn || _runtimeArnFromConfig?.trim() || undefined;
}

export async function configureAmplify(): Promise<void> {
  if (_amplifyConfigured) return;

  const cfg = await loadRuntimeConfig();
  _runtimeArnFromConfig =
    cfg.supervisorRuntimeArn || cfg.supervisor_runtime_arn || undefined;
  _regionFromConfig = cfg.region || undefined;

  const region =
    (import.meta.env.VITE_AWS_REGION as string | undefined) ||
    _regionFromConfig ||
    "ap-south-1";
  setAmplifyRegionForAgentCore(region);

  const userPoolId =
    (import.meta.env.VITE_COGNITO_USER_POOL_ID as string | undefined) ||
    cfg.userPoolId ||
    "";
  const userPoolClientId =
    (import.meta.env.VITE_COGNITO_CLIENT_ID as string | undefined) ||
    cfg.userPoolClientId ||
    "";
  const identityPoolId =
    (import.meta.env.VITE_COGNITO_IDENTITY_POOL_ID as string | undefined) ||
    cfg.identityPoolId ||
    "";

  if (userPoolId && userPoolClientId) {
    if (identityPoolId) {
      Amplify.configure({
        Auth: {
          Cognito: {
            userPoolId,
            userPoolClientId,
            identityPoolId,
            loginWith: { email: true },
          },
        },
      });
    } else {
      Amplify.configure({
        Auth: {
          Cognito: {
            userPoolId,
            userPoolClientId,
            loginWith: { email: true },
          },
        },
      });
    }
  } else if (isProductionBundle()) {
    console.error(
      "Missing Cognito settings in /config.json (userPoolId, userPoolClientId)."
    );
  }

  _amplifyConfigured = true;
}

export function isAgentCoreDeployment(): boolean {
  return Boolean(supervisorArn());
}

export function isProductionBundle(): boolean {
  return import.meta.env.PROD;
}

export function createClient(): ChatClient {
  const arn = supervisorArn();
  if (arn) {
    return new AgentCoreClient(arn);
  }
  if (isProductionBundle()) {
    throw new Error(
      "Missing supervisorRuntimeArn in /config.json. Redeploy RcaBot-Frontend-{stage}."
    );
  }
  return new LocalAgentClient();
}
