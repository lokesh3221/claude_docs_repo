const LoadingOverlay = ({ visible, title, subtitle, icon }) => {
  if (!visible) return null;

  return (
    <div
      className="fixed inset-0 z-[999] flex items-center justify-center bg-black/65 backdrop-blur-[10px] animate-[overlayIn_0.2s_ease]"
      role="status"
      aria-live="polite"
    >
      <div className="relative overflow-hidden rounded-[22px] border border-bd bg-sf px-14 py-12 text-center shadow-lg dark:border-dark-bd dark:bg-dark-sf">
        {/* glow */}
        <div className="pointer-events-none absolute inset-0 rounded-[22px] shadow-[inset_0_0_60px_rgba(124,92,252,0.08)]" />

        {/* spinner */}
        <div className="relative mx-auto mb-6 h-[88px] w-[88px]">
          <div className="h-[88px] w-[88px] rounded-full border-[6px] border-bd border-t-pr border-r-pr/50 animate-spin dark:border-dark-bd dark:border-t-pr dark:border-r-pr/50" />
          <div className="absolute inset-0 flex items-center justify-center text-2xl">
            {icon}
          </div>
        </div>

        {/* text */}
        <p className="relative z-[1] mb-2 text-[18px] font-bold tracking-[-0.3px] text-tx dark:text-dark-tx">
          {title}
        </p>
        <p className="relative z-[1] text-[13px] text-tx-2 dark:text-dark-tx2">
          {subtitle}
        </p>
      </div>
    </div>
  );
};

export default LoadingOverlay;
