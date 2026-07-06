const PILL_STYLES = {
  warn: 'bg-wn/[.08] border-wn/30 text-wn',
  closed: 'bg-dn/[.08] border-dn/25 text-dn',
  default: 'bg-bg-input dark:bg-dark-input border-bd dark:border-dark-bd text-tx-2 dark:text-dark-tx2',
};

const SystemMessage = ({ text, cls, icon }) => {
  const pillStyle = PILL_STYLES[cls] || PILL_STYLES.default;

  return (
    <div className="flex justify-center my-2">
      <div className={`inline-flex items-center gap-1.5 px-3.5 py-1 rounded-full text-[11px] border ${pillStyle}`}>
        {icon && <span>{icon}</span>}
        {text}
      </div>
    </div>
  );
};

export default SystemMessage;
