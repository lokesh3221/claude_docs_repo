import { SUGGESTIONS } from '@/constants';

const SuggestionBar = ({ visible, onSelect }) => {
  const handleSelect = (text) => () => onSelect(text);

  if (!visible) return null;

  return (
    <div
      data-testid="suggestion-bar"
      className="flex items-center justify-center gap-[7px] px-6 py-[7px] bg-bg-main dark:bg-dark-main border-t border-bd dark:border-dark-bd shrink-0 flex-nowrap overflow-hidden animate-[fadeUp_.25s_ease_both]"
    >
      {SUGGESTIONS.map((text, i) => (
        <button
          key={text}
          onClick={handleSelect(text)}
          className="px-3 py-[5px] rounded-full font-sans text-[11px] font-medium cursor-pointer border border-bd dark:border-dark-bd bg-bg-card dark:bg-dark-card text-tx-2 dark:text-dark-tx2 whitespace-nowrap text-center tracking-[.1px] transition-all hover:border-pr hover:text-pr hover:bg-pr-soft hover:shadow-[0_4px_16px_rgba(124,92,252,.15)] hover:-translate-y-0.5 shrink-0"
          style={{ animationDelay: `${i * 40}ms` }}
        >
          {text}
        </button>
      ))}
    </div>
  );
};

export default SuggestionBar;
