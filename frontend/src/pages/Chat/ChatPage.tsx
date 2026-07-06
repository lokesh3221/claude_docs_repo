import { useState, useEffect, useRef, useCallback, forwardRef } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../contexts/AuthContext";
import { useChat, Message } from "../../hooks/useChat";
import { mdToHtml } from "../../utils/markdown";
import { MESH_GRADIENT_FULL } from "../../utils/gradients";

function useTheme() {
  const [theme, setTheme] = useState<"light" | "dark">(() =>
    document.body.classList.contains("dark") ? "dark" : "light"
  );
  const toggle = useCallback(() => {
    const next = theme === "light" ? "dark" : "light";
    document.body.classList.toggle("dark", next === "dark");
    localStorage.setItem("rca-theme", next);
    setTheme(next);
  }, [theme]);
  return { theme, toggle };
}

const EMPTY_CARDS = [
  { title: "Service Down", text: "A service is throwing 5xx errors or pods are crashing.", desc: "Investigate root cause for service failures and restarts." },
  { title: "Latency Spike", text: "P99 latency has spiked significantly after a deployment.", desc: "Trace latency through the full service dependency chain." },
  { title: "Auth Failures", text: "Authentication service is returning login failures.", desc: "Diagnose auth degradation and upstream root causes." },
  { title: "Data Pipeline", text: "Data ingestion or processing pipeline is failing.", desc: "Find root cause of pipeline failures and blast radius." },
];

const SUGGESTIONS = [
  "Service returning 503s",
  "Pods restarting in loop",
  "Latency spike after deploy",
  "Auth failures in logs",
  "DB connection timeouts",
  "API gateway 429 errors",
];

function TypingDots() {
  return (
    <div className="inline-flex gap-1 py-0.5">
      <span className="w-[7px] h-[7px] rounded-full bg-mu animate-[typingBounce_1.3s_infinite]" />
      <span className="w-[7px] h-[7px] rounded-full bg-mu animate-[typingBounce_1.3s_0.2s_infinite]" />
      <span className="w-[7px] h-[7px] rounded-full bg-mu animate-[typingBounce_1.3s_0.4s_infinite]" />
    </div>
  );
}

function ThemeToggle({ theme, onToggle }: { theme: string; onToggle: () => void }) {
  return (
    <button
      type="button"
      onClick={onToggle}
      className="w-[34px] h-[34px] rounded-sm border border-bd dark:border-dark-bd bg-transparent text-[11px] font-semibold leading-none flex items-center justify-center cursor-pointer transition-all hover:border-pr hover:bg-pr-soft text-tx-2 dark:text-dark-tx2"
    >
      {theme === "light" ? "🌙" : "☀️"}
    </button>
  );
}

function ChatBubble({ role, content, status, isStreaming }: { role: "user" | "assistant"; content: string; status?: string; isStreaming?: boolean }) {
  const isUser = role === "user";
  const time = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

  return (
    <div className={`flex flex-col mb-2.5 animate-[fadeUp_.2s_ease-out] px-6 ${isUser ? "items-end" : "items-start"}`}>
      <div className={`flex items-end gap-2.5 ${isUser ? "flex-row-reverse" : ""}`}>
        <div
          className={`w-[30px] h-[30px] rounded-sm flex items-center justify-center text-[11px] font-bold shrink-0 ${
            isUser
              ? "bg-bg-input dark:bg-dark-input border border-bd dark:border-dark-bd text-tx-2 dark:text-dark-tx2"
              : "bg-pr-gradient text-white shadow-[0_4px_18px_rgba(124,92,252,.35)]"
          }`}
        >
          {isUser ? "U" : "AI"}
        </div>

        <div
          className={`max-w-[600px] px-4 py-[11px] rounded-[14px] text-[13.5px] leading-[1.7] break-words ${
            isUser
              ? "bg-pr-gradient text-white rounded-br-[3px] shadow-[0_4px_18px_rgba(124,92,252,.35)] whitespace-pre-wrap"
              : "bg-bot dark:bg-dark-bot text-tx dark:text-dark-tx border border-bd dark:border-dark-bd rounded-bl-[3px] shadow"
          }`}
        >
          {role === "assistant" ? (
            isStreaming && !content ? (
              status ? (
                <span className="text-[12px] text-mu dark:text-dark-mu italic animate-pulse">{status}</span>
              ) : (
                <TypingDots />
              )
            ) : (
              <span dangerouslySetInnerHTML={{ __html: mdToHtml(content) }} />
            )
          ) : (
            <span>{content}</span>
          )}
        </div>
      </div>
      <div className={`text-[10px] text-mu dark:text-dark-mu mt-1 ${isUser ? "pr-10" : "pl-10"}`}>{time}</div>
    </div>
  );
}

function EmptyState({ onCardClick, theme }: { onCardClick: (text: string) => void; theme: string }) {
  const bg = theme === "dark" ? MESH_GRADIENT_FULL.dark : MESH_GRADIENT_FULL.light;
  return (
    <div className="w-full h-full flex flex-col items-center justify-center gap-2.5 text-center pb-10 relative z-[1]">
      <div className="absolute inset-0 z-0 pointer-events-none" style={{ background: bg }} />
      <div className="relative z-[1] flex flex-col items-center gap-2.5">
        <div className="w-14 h-14 bg-pr-gradient rounded-[18px] flex items-center justify-center text-white text-[22px] font-bold mb-1.5 shadow-[0_8px_32px_rgba(124,92,252,.45),0_0_0_8px_rgba(124,92,252,.08)]">
          RCA
        </div>
        <h2 className="text-[24px] font-bold text-tx dark:text-dark-tx tracking-[-0.5px]">
          What <em className="not-italic text-pr">incident</em> should we diagnose?
        </h2>
        <p className="text-[13px] text-tx-2 dark:text-dark-tx2 max-w-[320px] leading-relaxed">
          Describe a failure and the agent will trace root cause, blast radius, and log groups to check.
        </p>
        <div className="flex gap-3 flex-wrap justify-center mt-2 max-w-[700px]">
          {EMPTY_CARDS.map((card) => (
            <button
              key={card.title}
              type="button"
              onClick={() => onCardClick(card.text)}
              className="flex-[1_1_140px] max-w-[165px] p-3.5 pb-3 rounded-[12px] border border-bd dark:border-dark-bd bg-bg-card dark:bg-dark-card cursor-pointer text-left font-sans transition-all shadow hover:border-pr hover:shadow-[0_6px_24px_rgba(124,92,252,.18)] hover:-translate-y-0.5"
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
}

function SuggestionBar({ onSelect }: { onSelect: (text: string) => void }) {
  return (
    <div className="flex items-center justify-center gap-[7px] px-6 py-[7px] bg-bg-main dark:bg-dark-main border-t border-bd dark:border-dark-bd shrink-0 flex-nowrap overflow-x-auto animate-[fadeUp_.25s_ease_both]">
      {SUGGESTIONS.map((text, i) => (
        <button
          key={text}
          type="button"
          onClick={() => onSelect(text)}
          className="px-3 py-[5px] rounded-full font-sans text-[11px] font-medium cursor-pointer border border-bd dark:border-dark-bd bg-bg-card dark:bg-dark-card text-tx-2 dark:text-dark-tx2 whitespace-nowrap tracking-[.1px] transition-all hover:border-pr hover:text-pr hover:bg-pr-soft hover:shadow-[0_4px_16px_rgba(124,92,252,.15)] hover:-translate-y-0.5 shrink-0"
          style={{ animationDelay: `${i * 40}ms` }}
        >
          {text}
        </button>
      ))}
    </div>
  );
}

const ChatInput = forwardRef<
  HTMLInputElement,
  { value: string; onChange: (v: string) => void; onSend: () => void; disabled: boolean }
>(({ value, onChange, onSend, disabled }, ref) => {
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      onSend();
    }
  };
  return (
    <div className="bg-bg-main dark:bg-dark-main border-t border-bd dark:border-dark-bd px-6 pt-3 pb-4 shrink-0">
      <div className="flex items-center gap-2.5 bg-bg-input dark:bg-dark-input border-[1.5px] border-bd dark:border-dark-bd rounded-[50px] px-[18px] py-1.5 transition-[border-color,box-shadow] focus-within:border-pr focus-within:shadow-[0_0_0_3px_rgba(124,92,252,.1)]">
        <input
          ref={ref}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={disabled}
          placeholder="Describe the incident…"
          className="flex-1 bg-transparent border-none outline-none font-sans text-[13.5px] text-tx dark:text-dark-tx py-1 placeholder:text-mu dark:placeholder:text-dark-mu disabled:cursor-not-allowed"
        />
        <button
          type="button"
          onClick={onSend}
          disabled={disabled || !value.trim()}
          className="w-9 h-9 bg-pr-gradient border-none rounded-full text-white cursor-pointer flex items-center justify-center transition-[opacity,transform] shrink-0 shadow-[0_3px_10px_rgba(124,92,252,.4)] hover:opacity-90 active:scale-[.91] disabled:opacity-30 disabled:shadow-none disabled:cursor-not-allowed"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" className="w-[15px] h-[15px]">
            <path d="M22 2L11 13" />
            <path d="M22 2l-7 20-4-9-9-4 20-7z" />
          </svg>
        </button>
      </div>
      <p className="text-[10.5px] text-mu dark:text-dark-mu mt-1.5 text-center">Press Enter to send · Shift+Enter for new line</p>
    </div>
  );
});
ChatInput.displayName = "ChatInput";

export default function ChatPage() {
  const { theme, toggle } = useTheme();
  const { messages, isStreaming, error, sendMessage, startNewConversation } = useChat();
  const { requiresLogin, logout } = useAuth();
  const navigate = useNavigate();

  const [input, setInput] = useState("");
  const [showSuggestions, setShowSuggestions] = useState(false);
  const msgsEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    msgsEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isStreaming]);

  const handleSignOut = async () => {
    await logout();
    startNewConversation();
    navigate("/login", { replace: true });
  };

  const handleSend = useCallback(
    (text?: string) => {
      const msg = (text ?? input).trim();
      if (!msg || isStreaming) return;
      setInput("");
      setShowSuggestions(false);
      void sendMessage(msg);
    },
    [input, isStreaming, sendMessage]
  );

  const handleNewConversation = () => {
    startNewConversation();
    setShowSuggestions(true);
    setTimeout(() => inputRef.current?.focus(), 100);
  };

  const isEmpty = messages.length === 0 && !isStreaming;
  const envLabel = "Production";

  return (
    <div className="h-screen flex overflow-hidden bg-bg dark:bg-dark-bg transition-colors duration-200">
      <aside className="w-[240px] min-w-[240px] bg-bg-side flex flex-col overflow-hidden border-r border-bd-side">
        <div className="px-4 pt-5 pb-3.5">
          <div className="flex items-center gap-2.5 mb-5">
            <div className="w-[34px] h-[34px] bg-pr-gradient rounded-[10px] flex items-center justify-center text-white text-[11px] font-bold shrink-0 shadow-[0_4px_14px_rgba(124,92,252,.4)]">
              RCA
            </div>
            <div>
              <div className="text-[14px] font-bold text-white tracking-tight">RCA Bot</div>
              <div className="text-[10px] text-tx-side2 mt-px">Incident Diagnostics</div>
            </div>
          </div>

          <button
            type="button"
            onClick={handleNewConversation}
            className="w-full px-[13px] py-[9px] bg-transparent text-tx-side border border-bd-side rounded-[10px] font-sans text-[12.5px] font-medium cursor-pointer flex items-center gap-2 transition-all hover:bg-bg-side2 hover:border-pr hover:text-white"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" className="w-[13px] h-[13px] opacity-70">
              <path d="M12 5v14M5 12h14" />
            </svg>
            New Conversation
          </button>
        </div>

        <div className="mt-auto px-4 pb-5">
          <div className="border-t border-bd-side pt-4">
            <div className="text-[10px] text-tx-side2 mb-1">Environment</div>
            <div className="text-[12px] font-medium text-tx-side">{envLabel}</div>
            <div className="text-[10px] text-tx-side2 mt-2">
              AgentCore supervisor · Cognito · DynamoDB sessions
            </div>
          </div>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0 overflow-hidden bg-bg-main dark:bg-dark-main relative">
        <header className="relative z-[100] h-12 flex items-center justify-between px-6 bg-white/85 backdrop-blur-[16px] border-b border-bd dark:bg-[rgba(18,20,31,.88)] dark:border-dark-bd transition-colors duration-200 shrink-0">
          <div className="flex items-center gap-2.5">
            <div className="w-[7px] h-[7px] rounded-full bg-ok shadow-[0_0_0_2px_rgba(34,199,122,.2)]" />
            <span className="text-[12px] font-medium text-tx-2 dark:text-dark-tx2">{envLabel}</span>
          </div>
          <div className="flex items-center gap-2">
            {requiresLogin && (
              <button
                type="button"
                onClick={() => void handleSignOut()}
                className="text-[11.5px] font-medium px-3 py-[5px] rounded-full border border-bd dark:border-dark-bd bg-transparent text-tx-2 dark:text-dark-tx2 cursor-pointer transition-all hover:border-pr hover:text-pr hover:bg-pr-soft whitespace-nowrap"
              >
                Sign out
              </button>
            )}
            <button
              type="button"
              onClick={handleNewConversation}
              className="text-[11.5px] font-medium px-3 py-[5px] rounded-full border border-bd dark:border-dark-bd bg-transparent text-tx-2 dark:text-dark-tx2 cursor-pointer transition-all hover:border-pr hover:text-pr hover:bg-pr-soft whitespace-nowrap"
            >
              New Chat
            </button>
            <ThemeToggle theme={theme} onToggle={toggle} />
          </div>
        </header>

        <div className="flex-1 overflow-y-auto flex flex-col gap-[2px] relative py-4">
          {isEmpty ? (
            <EmptyState onCardClick={handleSend} theme={theme} />
          ) : (
            <>
              {messages.map((msg: Message) => (
                <ChatBubble
                  key={msg.id}
                  role={msg.role}
                  content={msg.content}
                  status={msg.status}
                  isStreaming={msg.isStreaming}
                />
              ))}
            </>
          )}
          <div ref={msgsEndRef} />
        </div>

        {error && (
          <div className="mx-6 mb-2 px-4 py-2.5 rounded-[8px] bg-red-500/10 border border-red-500/25 text-[12.5px] text-red-500 animate-[fadeUp_.2s_ease-out]">
            {error}
          </div>
        )}

        {showSuggestions && !isStreaming && <SuggestionBar onSelect={handleSend} />}

        <ChatInput
          ref={inputRef}
          value={input}
          onChange={setInput}
          onSend={() => handleSend()}
          disabled={isStreaming}
        />
      </div>

    </div>
  );
}
