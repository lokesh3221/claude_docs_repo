const ResultDisplay = ({ data }) => {
  return (
    <div className="animate-[fadeIn_.45s_ease_both]">
      {/* Header badge */}
      <div className="flex items-center gap-2.5 mb-6">
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-ok/10 border-[1.5px] border-ok/30 text-[10.5px] font-bold text-[#16a35a] dark:text-ok uppercase tracking-wider">
          <span className="w-1.5 h-1.5 rounded-full bg-ok animate-[blink_1.4s_infinite]" />
          Classified
        </span>
        <span className="text-[11px] font-semibold text-mu dark:text-dark-mu uppercase tracking-wider">
          AI Result
        </span>
      </div>

      {/* Service Type card */}
      <div className="group relative overflow-hidden rounded-xl border-[1.5px] border-white/60 dark:border-white/[.06] bg-white/55 dark:bg-dark-card/45 backdrop-blur-[14px] p-[22px] px-6 mb-3.5 shadow transition-all duration-200 hover:-translate-y-0.5 hover:shadow-pr hover:border-pr/35">
        <div className="absolute top-0 left-0 w-1 h-full rounded-l-xl bg-pr-gradient" />
        <div className="text-[10px] font-bold text-pr uppercase tracking-[.8px] flex items-center gap-1.5 mb-2.5">
          Service Type
        </div>
        <div data-testid="service-type" className="text-[20px] font-bold text-tx dark:text-dark-tx tracking-[-0.4px] leading-[1.25]">
          {data.service_type || '—'}
        </div>
      </div>

      {/* Primary Category card */}
      <div className="group relative overflow-hidden rounded-xl border-[1.5px] border-white/60 dark:border-white/[.06] bg-white/55 dark:bg-dark-card/45 backdrop-blur-[14px] p-[22px] px-6 shadow transition-all duration-200 hover:-translate-y-0.5 hover:shadow-pr hover:border-pr/35">
        <div className="absolute top-0 left-0 w-1 h-full rounded-l-xl bg-gradient-to-b from-wn to-[#fcd34d]" />
        <div className="text-[10px] font-bold text-[#b45309] dark:text-wn uppercase tracking-[.8px] flex items-center gap-1.5 mb-2.5">
          Primary Category
        </div>
        <div data-testid="primary-category" className="text-[20px] font-bold text-tx dark:text-dark-tx tracking-[-0.4px] leading-[1.25]">
          {data.primary_category || '—'}
        </div>
      </div>
    </div>
  );
};

export default ResultDisplay;
