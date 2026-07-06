const SessionEndedBar = ({ onNewChat }) => {
  return (
    <div className="bg-bg-input dark:bg-dark-input border-t border-bd dark:border-dark-bd px-6 py-3.5 text-center shrink-0">
      <p className="text-[12.5px] text-tx-2 dark:text-dark-tx2 mb-2.5">
        This session has ended. Start a new chat to continue.
      </p>
      <button
        onClick={onNewChat}
        className="px-[18px] py-2 bg-pr-gradient text-white border-none rounded-sm font-sans text-[12.5px] font-medium cursor-pointer shadow-pr-sm"
      >
        New Chat
      </button>
    </div>
  );
};

export default SessionEndedBar;
