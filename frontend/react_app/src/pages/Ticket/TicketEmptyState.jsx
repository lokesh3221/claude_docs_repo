import { TICKET_HINTS } from '@/constants';

const TicketEmptyState = () => {
  return (
    <div className="text-center px-8 animate-[fadeIn_.4s_ease_both]">
      <div className="w-20 h-20 mx-auto mb-5 rounded-full bg-white/45 dark:bg-dark-card/50 border-2 border-dashed border-pr/30 flex items-center justify-center text-[30px] shadow">
        ?
      </div>
      <h2 className="text-base font-bold text-tx dark:text-dark-tx mb-2 tracking-[-0.2px]">
        Classification Results
      </h2>
      <p className="text-[12.5px] text-tx-2 dark:text-dark-tx2 leading-[1.6] mb-6">
        Submit your issue description on the left<br />to see the AI classification here.
      </p>

      <div className="flex flex-col gap-2 text-left">
        {TICKET_HINTS.map((hint) => (
          <div
            key={hint.text}
            className="flex items-center gap-2.5 px-3.5 py-3 rounded-[10px] bg-white/35 dark:bg-dark-card/35 border border-white/50 dark:border-white/[.06] backdrop-blur-sm text-xs text-tx-2 dark:text-dark-tx2"
          >
            <span className="w-7 h-7 rounded-[7px] bg-pr-soft border border-pr/[.18] flex items-center justify-center text-[13px] shrink-0">
              {hint.icon}
            </span>
            {hint.text}
          </div>
        ))}
      </div>
    </div>
  );
};

export default TicketEmptyState;
