import { useTheme } from '@/contexts';

const ThemeToggle = () => {
  const { theme, toggleTheme } = useTheme();

  return (
    <button
      onClick={toggleTheme}
      aria-label={theme === 'light' ? 'Switch to dark mode' : 'Switch to light mode'}
      className="w-[34px] h-[34px] rounded-sm border border-bd dark:border-dark-bd bg-transparent text-[15px] leading-none flex items-center justify-center cursor-pointer transition-all hover:border-pr hover:bg-pr-soft"
    >
      {theme === 'light' ? 'Dark' : 'Light'}
    </button>
  );
};

export default ThemeToggle;
