import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import {
  confirmSignIn,
  getCurrentUser,
  signIn,
  signOut,
} from "aws-amplify/auth";
import {
  configureAmplify,
  isAgentCoreDeployment,
  isProductionBundle,
} from "../lib/create-client";

export type SignInChallenge =
  | { challengeName: null }
  | { challengeName: "NEW_PASSWORD_REQUIRED" }

  | { challengeName: "TOTP_SETUP"; setupUri: string; sharedSecret: string }

  | { challengeName: "TOTP_CODE" };

interface AuthContextValue {
  isAuthenticated: boolean;
  isLoading: boolean;
  requiresLogin: boolean;
  login: (username: string, password: string) => Promise<SignInChallenge>;
  completeNewPassword: (newPassword: string) => Promise<SignInChallenge>;
  completeTotpChallenge: (code: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

const ERROR_MESSAGES: Record<string, string> = {
  UserNotFoundException: "Invalid username or password.",
  NotAuthorizedException: "Invalid username or password.",
  PasswordResetRequiredException: "Password reset required. Contact your administrator.",
  LimitExceededException: "Too many failed attempts. Try again later.",
  UserNotConfirmedException: "Account not confirmed. Contact your administrator.",
};

function mapAuthError(err: unknown): string {
  if (err && typeof err === "object") {
    const code =
      ("name" in err && typeof err.name === "string" ? err.name : "") ||
      ("code" in err && typeof err.code === "string" ? err.code : "");
    if (code && ERROR_MESSAGES[code]) {
      return ERROR_MESSAGES[code];
    }
    if ("message" in err && typeof err.message === "string" && err.message) {
      return err.message;
    }
  }
  return "Sign in failed. Please try again.";
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [requiresLogin, setRequiresLogin] = useState(false);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;

    void (async () => {
      await configureAmplify();
      const requiresAuth = isProductionBundle() || isAgentCoreDeployment();
      setRequiresLogin(requiresAuth);

      if (!requiresAuth) {
        if (mountedRef.current) {
          setIsAuthenticated(true);
          setIsLoading(false);
        }
        return;
      }

      try {
        await getCurrentUser();
        if (mountedRef.current) {
          setIsAuthenticated(true);
        }
      } catch {
        if (mountedRef.current) {
          setIsAuthenticated(false);
        }
      } finally {
        if (mountedRef.current) {
          setIsLoading(false);
        }
      }
    })();

    return () => {
      mountedRef.current = false;
    };
  }, []);

  const login = useCallback(async (username: string, password: string) => {
    const trimmed = username.trim();
    if (isProductionBundle() && !import.meta.env.VITE_COGNITO_USER_POOL_ID) {
      const cfg = await fetch("/config.json", { cache: "no-store" })
        .then((r) => (r.ok && (r.headers.get("content-type") ?? "").includes("json") ? r.json() : null))
        .catch(() => null);
      if (!cfg?.userPoolId || !cfg?.userPoolClientId) {
        throw new Error(
          "Cognito is not configured. Redeploy the Frontend stack and reload the page."
        );
      }
      await configureAmplify();
    }
    let result;
    try {
      result = await signIn({ username: trimmed, password });
    } catch (err) {
      throw new Error(mapAuthError(err));
    }
    return mapSignInResult(result, trimmed);
  }, []);

  const mapSignInResult = (
    result: Awaited<ReturnType<typeof signIn>>,
    username?: string
  ): SignInChallenge => {
    const step = result.nextStep?.signInStep ?? "unknown";

    if (step === "CONFIRM_SIGN_IN_WITH_NEW_PASSWORD_REQUIRED") {
      return { challengeName: "NEW_PASSWORD_REQUIRED" } as const;
    }
    if (step === "CONTINUE_SIGN_IN_WITH_TOTP_SETUP") {
      const totpSetup = (
        result.nextStep as {
          totpSetupDetails?: {
            sharedSecret: string;
            getSetupUri: (appName: string, accountName?: string) => URL;
          };
        }
      ).totpSetupDetails;
      return {
        challengeName: "TOTP_SETUP",
        sharedSecret: totpSetup?.sharedSecret ?? "",
        setupUri: totpSetup?.getSetupUri("RCA Bot", username).toString() ?? "",
      } as const;
    }
    if (step === "CONFIRM_SIGN_IN_WITH_TOTP_CODE") {
      return { challengeName: "TOTP_CODE" } as const;
    }

    if (result.isSignedIn) {
      setIsAuthenticated(true);
      return { challengeName: null } as const;
    }

    throw new Error(`Sign-in step "${step}" is not supported.`);
  };

  const completeNewPassword = useCallback(async (newPassword: string) => {
    try {

      const result = await confirmSignIn({ challengeResponse: newPassword });
      return mapSignInResult(result);
    } catch (err) {
      throw new Error(mapAuthError(err));
    }
  }, []);

  const completeTotpChallenge = useCallback(async (code: string) => {
    try {
      const result = await confirmSignIn({ challengeResponse: code.trim() });
      if (!result.isSignedIn) {
        throw new Error("Invalid authenticator code. Try again.");
      }
      setIsAuthenticated(true);
    } catch (err) {
      throw new Error(mapAuthError(err));
    }
  }, []);

  const logout = useCallback(async () => {
    try {
      await signOut();
    } catch {

    }
    setIsAuthenticated(false);
  }, []);

  const value = useMemo(
    () => ({
      isAuthenticated,
      isLoading,
      requiresLogin,
      login,
      completeNewPassword,
      completeTotpChallenge,
      logout,
    }),
    [
      isAuthenticated,
      isLoading,
      requiresLogin,
      login,
      completeNewPassword,
      completeTotpChallenge,
      logout,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}
