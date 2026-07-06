import { forwardRef } from 'react';

const ChatInput = forwardRef(({ inputValue, setInputValue, onKeyDown, onSend, disabled, sessionActive }, ref) => {
  const handleChange = (e) => setInputValue(e.target.value);

  return (
    <div className="bg-bg-main dark:bg-dark-main border-t border-bd dark:border-dark-bd px-6 pt-3 pb-4 shrink-0">
      <div className="flex items-center gap-2.5 bg-bg-input dark:bg-dark-input border-[1.5px] border-bd dark:border-dark-bd rounded-[50px] px-[18px] py-1.5 transition-[border-color,box-shadow] focus-within:border-pr focus-within:shadow-[0_0_0_3px_rgba(124,92,252,.1)]">
        <input
          ref={ref}
          data-testid="chat-input"
          value={inputValue}
          onChange={handleChange}
          onKeyDown={onKeyDown}
          disabled={disabled}
          placeholder={sessionActive ? 'Type your message…' : 'Start a session to chat'}
          className="flex-1 bg-transparent border-none outline-none font-sans text-[13.5px] text-tx dark:text-dark-tx py-1 placeholder:text-mu dark:placeholder:text-dark-mu disabled:cursor-not-allowed"
        />
        <button
          data-testid="send-btn"
          onClick={onSend}
          disabled={disabled || !inputValue.trim()}
          className="w-9 h-9 bg-pr-gradient border-none rounded-full text-white cursor-pointer flex items-center justify-center transition-[opacity,transform] shrink-0 shadow-[0_3px_10px_rgba(124,92,252,.4)] hover:opacity-90 active:scale-[.91] disabled:bg-bg-input disabled:dark:bg-dark-input disabled:shadow-none disabled:cursor-not-allowed"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" className="w-[15px] h-[15px]">
            <path d="M22 2L11 13" /><path d="M22 2l-7 20-4-9-9-4 20-7z" />
          </svg>
        </button>
      </div>
      <p className="text-[10.5px] text-mu dark:text-dark-mu mt-1.5 text-center">
        {sessionActive ? 'Press Enter to send' : 'Session inactive'}
      </p>
    </div>
  );
});

ChatInput.displayName = 'ChatInput';

export default ChatInput;
