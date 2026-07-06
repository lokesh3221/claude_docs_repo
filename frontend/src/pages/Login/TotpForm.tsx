type Props = {

  setupUri?: string;
  sharedSecret?: string;
  code: string;
  setCode: (v: string) => void;
  onSubmit: () => void;
  isDisabled: boolean;
  isSubmitting: boolean;
};

const inputClass =
  "w-full px-4 py-3 font-sans text-sm text-tx dark:text-dark-tx bg-bg dark:bg-[#0d0f1a] border-[1.5px] border-bd dark:border-dark-bd rounded-[10px] outline-none transition-all placeholder:text-mu dark:placeholder:text-dark-mu focus:border-pr focus:shadow-[0_0_0_3px_rgba(124,92,252,0.12)]";

export default function TotpForm({
  setupUri,
  sharedSecret,
  code,
  setCode,
  onSubmit,
  isDisabled,
  isSubmitting,
}: Props) {
  const isSetup = Boolean(setupUri || sharedSecret);

  return (
    <div>
      {isSetup ? (
        <div className="mb-4">
          <p className="text-[13px] text-tx-2 dark:text-dark-tx2 mb-3">
            Multi-factor authentication is required. Add this account to an
            authenticator app (Google Authenticator, 1Password, Authy …), then
            enter the 6-digit code it shows.
          </p>
          {setupUri && (
            <a
              href={setupUri}
              className="block text-[12.5px] text-pr underline mb-2 break-all"
            >
              Open in authenticator app
            </a>
          )}
          {sharedSecret && (
            <div className="mb-2">
              <label className="block text-[11px] font-semibold text-mu dark:text-dark-mu uppercase tracking-[.6px] mb-1">
                Or enter this key manually
              </label>
              <code className="block text-[12px] break-all select-all bg-bg dark:bg-[#0d0f1a] border border-bd dark:border-dark-bd rounded-[8px] px-3 py-2 text-tx dark:text-dark-tx">
                {sharedSecret}
              </code>
            </div>
          )}
        </div>
      ) : (
        <p className="text-[13px] text-tx-2 dark:text-dark-tx2 mb-4">
          Enter the 6-digit code from your authenticator app.
        </p>
      )}

      <div className="mb-4">
        <label className="block text-[11px] font-semibold text-mu dark:text-dark-mu uppercase tracking-[.6px] mb-2">
          Authenticator Code
        </label>
        <input
          type="text"
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={6}
          value={code}
          onChange={(e) => setCode(e.target.value.replace(/[^0-9]/g, ""))}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              onSubmit();
            }
          }}
          placeholder="123456"
          className={inputClass}
        />
      </div>
      <button
        type="button"
        onClick={onSubmit}
        disabled={isDisabled}
        className="w-full py-3.5 font-sans text-sm font-bold text-white border-none rounded-[10px] bg-pr-gradient cursor-pointer shadow-[0_4px_18px_rgba(124,92,252,.35)] transition-all hover:opacity-90 active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed"
      >
        {isSubmitting ? "Verifying…" : isSetup ? "Verify & Sign In" : "Sign In"}
      </button>
    </div>
  );
}
