import { useRef, useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../../contexts/AuthContext";
import { MESH_GRADIENT_LOGIN } from "../../utils/gradients";
import LoadingFallback from "../../components/LoadingFallback";
import NewPasswordForm from "./NewPasswordForm";
import SignInForm from "./SignInForm";
import TotpForm from "./TotpForm";
import type { SignInChallenge } from "../../contexts/AuthContext";

function useLoginTheme() {
  const [theme] = useState<"light" | "dark">(() =>
    document.body.classList.contains("dark") ? "dark" : "light"
  );
  return theme;
}

export default function LoginPage() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [totpCode, setTotpCode] = useState("");
  const [challenge, setChallenge] = useState<SignInChallenge>({
    challengeName: null,
  });
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const passwordRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();
  const location = useLocation();
  const theme = useLoginTheme();
  const isDark = theme === "dark";

  const {
    isLoading,
    isAuthenticated,
    requiresLogin,
    login,
    completeNewPassword,
    completeTotpChallenge,
  } = useAuth();

  const redirectTo =
    (location.state as { from?: { pathname?: string } } | null)?.from?.pathname ||
    "/";

  if (!requiresLogin) {
    return <Navigate to="/" replace />;
  }

  if (isLoading) {
    return <LoadingFallback />;
  }

  if (isAuthenticated) {
    return <Navigate to={redirectTo} replace />;
  }

  const isSignInDisabled = !username.trim() || !password || isSubmitting;
  const isSetPasswordDisabled =
    !newPassword ||
    newPassword.length < 14 ||
    newPassword !== confirmPassword ||
    isSubmitting;
  const isTotpDisabled = totpCode.length !== 6 || isSubmitting;

  const applyChallenge = (result: SignInChallenge) => {
    setChallenge(result);
    if (result.challengeName === null) {
      navigate(redirectTo, { replace: true });
    }
  };

  const handleSignIn = async () => {
    if (isSignInDisabled) return;
    setError(null);
    setIsSubmitting(true);
    try {
      applyChallenge(await login(username, password));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in failed.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleSetPassword = async () => {
    if (isSetPasswordDisabled) return;
    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    setError(null);
    setIsSubmitting(true);
    try {

      applyChallenge(await completeNewPassword(newPassword));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to set password.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleTotpSubmit = async () => {
    if (isTotpDisabled) return;
    setError(null);
    setIsSubmitting(true);
    try {
      await completeTotpChallenge(totpCode);
      navigate(redirectTo, { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Verification failed.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleUsernameKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter") {
      e.preventDefault();
      passwordRef.current?.focus();
    }
  };

  const handlePasswordKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter") {
      e.preventDefault();
      void handleSignIn();
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-6 bg-bg dark:bg-dark-bg relative">
      <div
        className="fixed inset-0 z-0 pointer-events-none"
        style={{
          background: isDark ? MESH_GRADIENT_LOGIN.dark : MESH_GRADIENT_LOGIN.light,
        }}
      />

      <div className="relative z-10 bg-sf dark:bg-[#12141f] border border-bd dark:border-dark-bd rounded-[20px] px-[44px] py-10 w-full max-w-[400px] shadow shadow-pr">
        <h1 className="text-[22px] font-bold text-tx dark:text-dark-tx tracking-[-0.5px] mb-1.5">
          Sign in to RCA Bot
        </h1>
        {challenge.challengeName === "NEW_PASSWORD_REQUIRED" ? (
          <NewPasswordForm
            newPassword={newPassword}
            setNewPassword={setNewPassword}
            confirmPassword={confirmPassword}
            setConfirmPassword={setConfirmPassword}
            onSubmit={() => void handleSetPassword()}
            isDisabled={isSetPasswordDisabled}
            isSubmitting={isSubmitting}
          />
        ) : challenge.challengeName === "TOTP_SETUP" ? (
          <TotpForm
            setupUri={challenge.setupUri}
            sharedSecret={challenge.sharedSecret}
            code={totpCode}
            setCode={setTotpCode}
            onSubmit={() => void handleTotpSubmit()}
            isDisabled={isTotpDisabled}
            isSubmitting={isSubmitting}
          />
        ) : challenge.challengeName === "TOTP_CODE" ? (
          <TotpForm
            code={totpCode}
            setCode={setTotpCode}
            onSubmit={() => void handleTotpSubmit()}
            isDisabled={isTotpDisabled}
            isSubmitting={isSubmitting}
          />
        ) : (
          <SignInForm
            username={username}
            setUsername={setUsername}
            password={password}
            setPassword={setPassword}
            passwordRef={passwordRef}
            onUsernameKeyDown={handleUsernameKeyDown}
            onPasswordKeyDown={handlePasswordKeyDown}
            onSubmit={() => void handleSignIn()}
            isDisabled={isSignInDisabled}
            isSubmitting={isSubmitting}
          />
        )}

        {error && (
          <div className="mt-3.5 text-[12.5px] text-red-500" role="alert">
            {error}
          </div>
        )}
      </div>
    </div>
  );
}
