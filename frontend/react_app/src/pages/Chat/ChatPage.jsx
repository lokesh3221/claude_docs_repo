import { useState, useRef, useEffect, useCallback, useMemo } from 'react';
import { useAuth } from '@/contexts';
import { TopBar, ThemeToggle } from '@/components';
import { useChatStream } from '@/network';
import { mdToHtml } from '@/utils';
import { getSessionFields } from '@/config/env';
import SessionModal from './SessionModal';
import MessageBubble from './MessageBubble';
import SuggestionBar from './SuggestionBar';
import TypingDots from './TypingDots';
import EmptyState from './EmptyState';
import ChatInput from './ChatInput';
import SessionEndedBar from './SessionEndedBar';

const ChatPage = () => {
  const { getIdToken } = useAuth();
  const { session, messages, isStreaming, streamText, startSession, endSession, sendMessage } =
    useChatStream({ getIdToken });

  const [inputValue, setInputValue] = useState('');
  const [showSessionModal, setShowSessionModal] = useState(false);
  const [showSuggestions, setShowSuggestions] = useState(false);

  const msgsEndRef = useRef(null);
  const inputRef = useRef(null);

  // scroll to bottom on new msgs
  useEffect(() => {
    if (msgsEndRef.current && typeof msgsEndRef.current.scrollIntoView === 'function') {
      msgsEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, streamText]);

  const handleStartSession = useCallback((params) => {
    startSession(params);
    setShowSessionModal(false);
    setShowSuggestions(true);
    setTimeout(() => inputRef.current?.focus(), 100);
  }, [startSession]);

  const handleSend = useCallback((text) => {
    const msg = (text || inputValue).trim();
    if (!msg) return;
    setShowSuggestions(false);
    setInputValue('');
    sendMessage(msg);
  }, [inputValue, sendMessage]);

  const handleSuggestionClick = (text) => {
    setInputValue(text);
    handleSend(text);
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleCardClick = (text) => {
    if (!session.active) {
      setShowSessionModal(true);
      return;
    }
    handleSend(text);
  };

  const handleOpenSessionModal = () => setShowSessionModal(true);
  const handleCloseSessionModal = () => setShowSessionModal(false);

  const handleConnectionToggle = () => {
    if (!session.active) {
      setShowSessionModal(true);
    } else {
      endSession();
    }
  };

  const handleSendClick = () => handleSend();

  const inputDisabled = !session.active || session.ended || isStreaming;

  const contextBadges = useMemo(() => {
    const fields = getSessionFields();
    const ctx = session.context || {};
    return fields
      .map((field) => {
        let value = ctx[field.key];
        if (!value && field.key === 'account_id') value = session.context?.account_id;
        if (!value && (field.key === 'mobile_number' || field.key === 'mobile')) {
          value = session.mobile;
        }
        return value ? { label: field.label || field.key, value } : null;
      })
      .filter(Boolean);
  }, [session.context, session.mobile]);

  return (
    <div className="h-screen flex overflow-hidden bg-bg dark:bg-dark-bg transition-colors duration-200">
      {/* Sidebar */}
      <aside className="w-[260px] min-w-[260px] bg-bg-side flex flex-col overflow-hidden">
        <div className="px-4 pt-5 pb-3.5">
          {/* Brand */}
          <div className="flex items-center gap-2.5 mb-4">
            <div className="w-[34px] h-[34px] bg-pr-gradient rounded-[10px] flex items-center justify-center text-base shrink-0 shadow-[0_4px_14px_rgba(124,92,252,.4)]">
              AI
            </div>
            <div>
              <div className="text-[15px] font-bold text-white tracking-tight">Support Chat</div>
              <div className="text-[10px] text-tx-side2 mt-px">AI Assistant </div>
            </div>
          </div>

          {/* New Chat button */}
          <button
            data-testid="new-chat-btn"
            onClick={handleOpenSessionModal}
            className="w-full px-[13px] py-[9px] bg-transparent text-tx-side border border-bd-side rounded-[10px] font-sans text-[12.5px] font-medium cursor-pointer flex items-center gap-2 transition-all hover:bg-bg-side2 hover:border-pr hover:text-white"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" className="w-[13px] h-[13px] opacity-70">
              <path d="M12 5v14M5 12h14" />
            </svg>
            New Chat
          </button>
        </div>
      </aside>

      {/* Main area */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden bg-bg-main dark:bg-dark-main">
        {/* TopBar */}
        <TopBar
          title="Support Chat"
          subtitle={session.sessionId || 'No active session'}
          backTo="/"
          actions={
            <div className="flex items-center gap-2">
              {/* Connection status pill */}
              <div className="flex items-center gap-1.5 text-[11.5px] font-medium px-3 py-[5px] rounded-full bg-bg-input dark:bg-dark-input text-tx-2 dark:text-dark-tx2 border border-bd dark:border-dark-bd whitespace-nowrap">
                <span
                  data-testid="conn-dot"
                  className={`w-[7px] h-[7px] rounded-full transition-colors ${
                    session.active ? 'bg-ok shadow-[0_0_0_2px_rgba(34,199,122,.2)]' : 'bg-mu'
                  }`}
                />
                <span data-testid="conn-text">{session.active ? 'Connected' : 'Disconnected'}</span>
              </div>

              {/* Connect / Disconnect button */}
              <button
                data-testid="conn-btn"
                onClick={handleConnectionToggle}
                className={`text-[11.5px] font-medium px-3.5 py-[5px] rounded-full border cursor-pointer transition-all whitespace-nowrap ${
                  session.active
                    ? 'bg-red-500/10 text-red-500 border-red-500/30 hover:bg-red-500/20'
                    : 'bg-pr/10 text-pr border-pr/30 hover:bg-pr/20'
                }`}
              >
                {session.active ? 'Disconnect' : 'Connect'}
              </button>

              {/* Dynamic session context badges */}
              {contextBadges.map((badge) => (
                <span
                  key={badge.label}
                  className="font-mono text-[9px] text-mu bg-bg-input dark:bg-dark-input px-2.5 py-[3px] rounded-[5px] border border-transparent whitespace-nowrap max-w-[130px] overflow-hidden text-ellipsis"
                  title={`${badge.label}: ${badge.value}`}
                >
                  {badge.label}: {badge.value}
                </span>
              ))}

              <ThemeToggle />
            </div>
          }
        />

        {/* Messages area */}
        <div className="flex-1 overflow-y-auto  flex flex-col gap-[2px] relative">
          {messages.length === 0 && !isStreaming ? (
            <EmptyState onCardClick={handleCardClick} />
          ) : (
            <>
              {messages.map((msg) => (
                <MessageBubble key={msg.id} message={msg} />
              ))}

              {/* Streaming bubble */}
              {isStreaming && (
                <div className="flex flex-col mb-2.5 items-start animate-[fadeUp_.2s_ease-out]">
                  <div className="flex items-end gap-2.5">
                    <div className="w-[30px] h-[30px] rounded-sm bg-pr-gradient flex items-center justify-center text-[15px] shrink-0 shadow-pr-sm">
                      AI
                    </div>
                    <div className="max-w-[580px] px-4 py-[11px] rounded-[14px] rounded-bl-[3px] text-[13.5px] leading-[1.7] break-words bg-bot dark:bg-dark-bot text-tx dark:text-dark-tx border border-bd dark:border-dark-bd shadow">
                      {streamText ? (
                        <span dangerouslySetInnerHTML={{ __html: mdToHtml(streamText) }} />
                      ) : (
                        <TypingDots />
                      )}
                    </div>
                  </div>
                </div>
              )}
            </>
          )}
          <div ref={msgsEndRef} />
        </div>

        {/* Suggestion bar */}
        <SuggestionBar visible={showSuggestions} onSelect={handleSuggestionClick} />

        {/* Input area */}
        {!session.ended ? (
          <ChatInput
            ref={inputRef}
            inputValue={inputValue}
            setInputValue={setInputValue}
            onKeyDown={handleKeyDown}
            onSend={handleSendClick}
            disabled={inputDisabled}
            sessionActive={session.active}
          />
        ) : (
          <SessionEndedBar onNewChat={handleOpenSessionModal} />
        )}
      </div>

      {/* Session Modal */}
      <SessionModal
        open={showSessionModal}
        onClose={handleCloseSessionModal}
        onStart={handleStartSession}
      />
    </div>
  );
};

export default ChatPage;
