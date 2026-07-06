import type { KeyboardEvent, RefObject } from "react";

type Props = {
  username: string;
  setUsername: (v: string) => void;
  password: string;
  setPassword: (v: string) => void;
  passwordRef: RefObject<HTMLInputElement | null>;
  onUsernameKeyDown: (e: KeyboardEvent<HTMLInputElement>) => void;
  onPasswordKeyDown: (e: KeyboardEvent<HTMLInputElement>) => void;
  onSubmit: () => void;
  isDisabled: boolean;
  isSubmitting: boolean;
};

export default function SignInForm({
  username,
  setUsername,
  password,
  setPassword,
  passwordRef,
  onUsernameKeyDown,
  onPasswordKeyDown,
  onSubmit,
  isDisabled,
  isSubmitting,
}: Props) {
  return (
    <div>
      <div className="mb-4">
        <label className="block text-[11px] font-semibold text-mu dark:text-dark-mu uppercase tracking-[.6px] mb-2">
          Username
        </label>
        <input
          type="text"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          onKeyDown={onUsernameKeyDown}
          placeholder="you@company.com"
          autoComplete="username"
          className="w-full px-4 py-3 font-sans text-sm text-tx dark:text-dark-tx bg-bg dark:bg-[#0d0f1a] border-[1.5px] border-bd dark:border-dark-bd rounded-[10px] outline-none transition-all placeholder:text-mu dark:placeholder:text-dark-mu focus:border-pr focus:shadow-[0_0_0_3px_rgba(124,92,252,0.12)]"
        />
      </div>
      <div className="mb-4">
        <label className="block text-[11px] font-semibold text-mu dark:text-dark-mu uppercase tracking-[.6px] mb-2">
          Password
        </label>
        <input
          ref={passwordRef}
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          onKeyDown={onPasswordKeyDown}
          placeholder="••••••••"
          autoComplete="current-password"
          className="w-full px-4 py-3 font-sans text-sm text-tx dark:text-dark-tx bg-bg dark:bg-[#0d0f1a] border-[1.5px] border-bd dark:border-dark-bd rounded-[10px] outline-none transition-all placeholder:text-mu dark:placeholder:text-dark-mu focus:border-pr focus:shadow-[0_0_0_3px_rgba(124,92,252,0.12)]"
        />
      </div>
      <button
        type="button"
        onClick={onSubmit}
        disabled={isDisabled}
        className="w-full py-3.5 font-sans text-sm font-bold text-white border-none rounded-[10px] bg-pr-gradient cursor-pointer shadow-[0_4px_18px_rgba(124,92,252,.35)] transition-all hover:opacity-90 active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed"
      >
        {isSubmitting ? "Signing in…" : "Sign In"}
      </button>
    </div>
  );
}
