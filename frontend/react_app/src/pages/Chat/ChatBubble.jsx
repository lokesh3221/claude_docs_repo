import { mdToHtml } from '@/utils';

const ChatBubble = ({ role, text, time }) => {
  const isUser = role === 'user';

  return (
    <div className={`flex flex-col mb-2.5 animate-[fadeUp_.2s_ease-out] ${isUser ? 'items-end' : 'items-start'}`}>
      <div className={`flex items-end gap-2.5 ${isUser ? 'flex-row-reverse' : ''}`}>
        {/* Avatar */}
        <div
          className={`w-[30px] h-[30px] rounded-sm flex items-center justify-center text-[15px] shrink-0 ${
            isUser
              ? 'bg-bg-input dark:bg-dark-input border border-bd dark:border-dark-bd'
              : 'bg-pr-gradient shadow-pr-sm'
          }`}
        >
          {isUser ? 'U' : 'AI'}
        </div>

        {/* Bubble */}
        <div
          className={`max-w-[580px] px-4 py-[11px] rounded-[14px] text-[13.5px] leading-[1.7] break-words ${
            isUser
              ? 'bg-pr-gradient text-white rounded-br-[3px] shadow-pr-sm whitespace-pre-wrap'
              : 'bg-bot dark:bg-dark-bot text-tx dark:text-dark-tx border border-bd dark:border-dark-bd rounded-bl-[3px] shadow'
          }`}
        >
          {role === 'bot' ? (
            <span dangerouslySetInnerHTML={{ __html: mdToHtml(text) }} />
          ) : (
            <span>{text}</span>
          )}
        </div>
      </div>

      {/* Timestamp */}
      {time && (
        <div className={`text-[10px] text-mu dark:text-dark-mu mt-1 ${isUser ? 'pr-10' : 'pl-10'}`}>
          {time}
        </div>
      )}
    </div>
  );
};

export default ChatBubble;
