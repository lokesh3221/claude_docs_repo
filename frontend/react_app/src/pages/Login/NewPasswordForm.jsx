const NewPasswordForm = ({ newPassword, setNewPassword, confirmPassword, setConfirmPassword, onSubmit, isDisabled, isSubmitting }) => {
  const handleNewPasswordChange = (e) => setNewPassword(e.target.value);
  const handleConfirmPasswordChange = (e) => setConfirmPassword(e.target.value);

  return (
    <div>
      <p className="text-[13px] text-tx-2 dark:text-dark-tx2 mb-4">
        Set a new password for your account.
      </p>
      <div className="mb-4">
        <label className="block text-[11px] font-semibold text-mu dark:text-dark-mu uppercase tracking-[.6px] mb-2">
          New Password
        </label>
        <input
          type="password"
          value={newPassword}
          onChange={handleNewPasswordChange}
          placeholder="Min 8 chars, upper, lower, number"
          autoComplete="new-password"
          className="w-full px-4 py-3 font-sans text-sm text-tx dark:text-dark-tx bg-bg dark:bg-[#0d0f1a] border-[1.5px] border-bd dark:border-dark-bd rounded-[10px] outline-none transition-all placeholder:text-mu dark:placeholder:text-dark-mu focus:border-pr focus:shadow-[0_0_0_3px_rgba(124,92,252,0.12)]"
        />
      </div>
      <div className="mb-4">
        <label className="block text-[11px] font-semibold text-mu dark:text-dark-mu uppercase tracking-[.6px] mb-2">
          Confirm New Password
        </label>
        <input
          type="password"
          value={confirmPassword}
          onChange={handleConfirmPasswordChange}
          placeholder="••••••••"
          autoComplete="new-password"
          className="w-full px-4 py-3 font-sans text-sm text-tx dark:text-dark-tx bg-bg dark:bg-[#0d0f1a] border-[1.5px] border-bd dark:border-dark-bd rounded-[10px] outline-none transition-all placeholder:text-mu dark:placeholder:text-dark-mu focus:border-pr focus:shadow-[0_0_0_3px_rgba(124,92,252,0.12)]"
        />
      </div>
      <button
        type="button"
        onClick={onSubmit}
        disabled={isDisabled}
        className="w-full py-3.5 font-sans text-sm font-bold text-white border-none rounded-[10px] bg-pr-gradient cursor-pointer shadow-[0_4px_18px_rgba(124,92,252,.35)] transition-all hover:opacity-90 active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed"
      >
        {isSubmitting ? 'Setting password…' : 'Set Password & Sign In'}
      </button>
    </div>
  );
};

export default NewPasswordForm;
