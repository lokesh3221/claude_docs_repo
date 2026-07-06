import { Link } from 'react-router-dom';
import { useAuth } from '@/contexts';
import { TopBar, ThemeToggle, Footer, MeshGradient, GridOverlay } from '@/components';
import { MESH_GRADIENT_HERO } from '@/utils';
import { MODULE_CARDS } from '@/constants/landing';
import { getBrandName, getAppTitle } from '@/config/env';

const ArrowIcon = () => {
  return (
    <svg viewBox="0 0 24 24" fill="none" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" className="w-3 h-3 stroke-tx-2 transition-colors group-hover:stroke-white dark:stroke-dark-tx2">
      <path d="M7 17L17 7M17 7H7M17 7v10" />
    </svg>
  );
};

const LandingPage = () => {
  const { logout } = useAuth();
  const brand = getBrandName();
  const appTitle = getAppTitle();

  return (
    <div className="h-screen flex flex-col overflow-hidden bg-bg dark:bg-dark-bg transition-colors duration-200">
      <TopBar
        title={brand}
        subtitle="API Platform"
        actions={
          <div className="flex items-center gap-2.5">
            <div className="flex items-center gap-1.5 px-3 py-1 rounded-full bg-ok/[.08] border border-ok/25 text-[11.5px] font-medium text-[#16a35a] dark:text-ok">
              <span className="w-1.5 h-1.5 rounded-full bg-ok shadow-[0_0_0_2px_rgba(34,199,122,0.25)] animate-pulse" />
              All systems operational
            </div>
            <button
              onClick={logout}
              className="h-[34px] px-3.5 text-xs font-medium text-tx-2 rounded-sm border border-bd bg-transparent cursor-pointer transition-all hover:text-pr hover:border-pr dark:text-dark-tx2 dark:border-dark-bd dark:hover:text-pr"
            >
              Sign out
            </button>
            <ThemeToggle />
          </div>
        }
      />

      <main className="flex-1 flex flex-col items-center justify-center px-10 pt-[48px] pb-2 relative overflow-hidden text-center">
        <MeshGradient gradient={MESH_GRADIENT_HERO} />
        <GridOverlay />

        <div className="relative z-[1] max-w-[900px] w-full">
          <div className="inline-flex items-center gap-[7px] px-4 py-1.5 rounded-full bg-pr-soft border border-pr/20 text-[11.5px] font-semibold text-pr uppercase tracking-[.4px] mb-2.5 animate-[fadeUp_.5s_ease_both]">
            <span className="w-[5px] h-[5px] rounded-full bg-pr" />
            Internal Tools Suite
          </div>

          <p className="text-[13px] font-medium text-tx-2 dark:text-dark-tx2 mb-1 tracking-[.2px] animate-[fadeUp_.5s_.08s_ease_both]">
            Hi, welcome to
          </p>
          <h1 className="text-[clamp(26px,3.8vw,40px)] font-bold text-tx dark:text-dark-tx tracking-[-1.2px] leading-[1.12] mb-3 animate-[fadeUp_.5s_.14s_ease_both]">
            {brand}{' '}
            <em className="not-italic text-pr bg-clip-text ">
              API Platform
            </em>
          </h1>
          <p className="text-[13.5px] text-tx-2 dark:text-dark-tx2 leading-[1.55] font-normal max-w-[500px] mx-auto mb-[22px] animate-[fadeUp_.5s_.2s_ease_both]">
            {appTitle} — classify tickets, run support chat, and manage resolutions in one place.
          </p>

          <div className="grid grid-cols-[repeat(auto-fill,minmax(240px,1fr))] gap-3.5 max-w-[860px] w-full mx-auto animate-[fadeUp_.5s_.28s_ease_both]">
            {MODULE_CARDS.map((card) => (
              <Link
                key={card.to}
                to={card.to}
                className="group relative flex flex-col text-left p-5 rounded-xl border border-bd dark:border-dark-bd bg-white/55 dark:bg-dark-card/45 backdrop-blur-[14px] shadow-sm hover:shadow-md hover:border-pr/30 transition-all duration-200"
              >
                <div className="flex items-center justify-between mb-3">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-pr">{card.tag}</span>
                  <span className="text-[10px] font-semibold text-ok px-2 py-0.5 rounded-full bg-ok/10 border border-ok/25">{card.status}</span>
                </div>
                <div className="w-10 h-10 rounded-lg bg-pr-soft text-pr flex items-center justify-center mb-3">{card.icon}</div>
                <h3 className="text-[15px] font-bold text-tx dark:text-dark-tx mb-1.5">{card.title}</h3>
                <p className="text-[12.5px] text-tx-2 dark:text-dark-tx2 leading-relaxed flex-1">{card.description}</p>
                <div className="mt-4 flex items-center gap-1.5 text-[11px] font-semibold text-tx-2 group-hover:text-pr transition-colors">
                  Open module <ArrowIcon />
                </div>
              </Link>
            ))}
          </div>
        </div>
      </main>

      <Footer bordered />
    </div>
  );
};

export default LandingPage;