import { Link } from 'react-router-dom';

const TopBar = ({ title, subtitle, backTo, centerLabel, centerTag, actions }) => {
  return (
    <header className="relative z-[100] h-12 flex items-center justify-between px-10 bg-white/85 backdrop-blur-[16px] border-b border-bd dark:bg-[rgba(18,20,31,.88)] dark:border-dark-bd transition-colors duration-200">
      {/* left */}
      <div className="flex items-center gap-2.5">
        <div className="w-7 h-7 bg-pr-gradient rounded-sm flex items-center justify-center shadow-pr-sm shrink-0">
          <svg viewBox="0 0 24 24" className="w-3.5 h-3.5 fill-white">
            <path d="M20 8h-3L14.5 3h-5L7 8H4C2.9 8 2 8.9 2 10v3c0 .74.4 1.38 1 1.72V17c0 .55.45 1 1 1h1c.55 0 1-.45 1-1v-1h12v1c0 .55.45 1 1 1h1c.55 0 1-.45 1-1v-2.28c.6-.34 1-.98 1-1.72v-3c0-1.1-.9-2-2-2zm-15 4.5c-.83 0-1.5-.67-1.5-1.5S4.17 9.5 5 9.5s1.5.67 1.5 1.5-.67 1.5-1.5 1.5zm8.5-4.5H9l1.5-3h3L15 8zm4.5 4.5c-.83 0-1.5-.67-1.5-1.5s.67-1.5 1.5-1.5 1.5.67 1.5 1.5-.67 1.5-1.5 1.5z" />
          </svg>
        </div>
        <div className="flex flex-col leading-tight">
          <span className="text-[12.5px] font-bold text-tx tracking-tight dark:text-dark-tx">{title}</span>
          <span className="text-[9px] font-medium text-mu uppercase tracking-wider dark:text-dark-mu">{subtitle}</span>
        </div>
      </div>

      {/* center */}
      {centerLabel && (
        <div className="absolute left-1/2 -translate-x-1/2 flex items-center gap-2">
          <span className="text-xs font-semibold text-tx dark:text-dark-tx">{centerLabel}</span>
          {centerTag && (
            <span className="text-[10px] font-medium text-pr bg-pr-soft px-2 py-0.5 rounded-full dark:bg-dark-pr-soft">
              {centerTag}
            </span>
          )}
        </div>
      )}

      {/* right */}
      <div className="flex items-center gap-2.5">
        {backTo != null && (
          <Link
            to={backTo}
            className="flex items-center gap-1.5 text-xs font-medium text-tx-2 px-3 py-[5px] rounded-sm border border-bd bg-transparent transition-all hover:border-pr hover:text-pr hover:bg-pr-soft dark:text-dark-tx2 dark:border-dark-bd dark:hover:text-pr"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" className="w-3 h-3">
              <path d="M15 18l-6-6 6-6" />
            </svg>
            Back
          </Link>
        )}
        {actions}
      </div>
    </header>
  );
};

export default TopBar;
