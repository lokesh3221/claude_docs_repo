import { MeshGradient } from '@/components';
import { MESH_GRADIENT_FULL } from '@/utils';
import { EMPTY_CARDS } from '@/constants';

const EmptyState = ({ onCardClick }) => {
  const handleCardClick = (text) => () => onCardClick(text);

  return (
    <div className="w-full h-full flex flex-col items-center justify-center gap-2.5 text-center pb-10 relative z-[1]">
      <MeshGradient gradient={MESH_GRADIENT_FULL} />

      <div className="relative z-[1] flex flex-col items-center gap-2.5">
        <div className="w-14 h-14 bg-pr-gradient rounded-[18px] flex items-center justify-center text-[26px] mb-1.5 shadow-[0_8px_32px_rgba(124,92,252,.45),0_0_0_8px_rgba(124,92,252,.08)]">
          AI
        </div>
        <h2 className="text-[24px] font-bold text-tx dark:text-dark-tx tracking-[-0.5px]">
          How can we <em className="not-italic text-pr">assist</em> you today?
        </h2>
        <p className="text-[13px] text-tx-2 dark:text-dark-tx2 max-w-[300px] leading-relaxed">
          Click &quot;New Chat&quot; or pick a topic below to get started.
        </p>

        <div className="flex gap-3 flex-wrap justify-center mt-2 max-w-[700px]">
          {EMPTY_CARDS.map((card) => (
            <button
              key={card.title}
              onClick={handleCardClick(card.text)}
              className="flex-[1_1_140px] max-w-[160px] p-3.5 pb-3 rounded-[12px] border border-bd dark:border-dark-bd bg-bg-card dark:bg-dark-card cursor-pointer text-left font-sans transition-all shadow hover:border-pr hover:shadow-[0_6px_24px_rgba(124,92,252,.18)] hover:-translate-y-0.5"
            >
              <div className="text-[12.5px] font-semibold text-tx dark:text-dark-tx mb-[5px] flex items-start justify-between gap-1">
                {card.title}
                <span className="text-xs text-mu opacity-50 shrink-0">↗</span>
              </div>
              <div className="text-[10.5px] text-tx-2 dark:text-dark-tx2 leading-[1.55]">{card.desc}</div>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
};

export default EmptyState;
