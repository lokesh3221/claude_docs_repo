import { getFooterText } from '@/config/env';

const Footer = ({ bordered }) => {
  const currentYear = new Date().getFullYear();
  const footerText = getFooterText();

  return (
    <footer className={`relative z-[1] text-center py-2.5 px-10 pb-3.5 shrink-0 ${bordered ? 'border-t border-bd dark:border-dark-bd bg-white/15 dark:bg-dark-bg/20 backdrop-blur-sm' : ''}`}>
      <p className="text-[11.5px] text-mu flex items-center justify-center gap-2 dark:text-dark-mu">
        <span>{footerText}</span>
        <span className="w-[3px] h-[3px] rounded-full bg-mu opacity-40" aria-hidden="true" />
        <span>{currentYear}</span>
      </p>
    </footer>
  );
};

export default Footer;
