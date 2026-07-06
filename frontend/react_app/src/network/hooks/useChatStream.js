import { useState, useRef, useCallback } from 'react';
import { invoke } from '@/network/wsClient';
import { uid, nowTs } from '@/utils';
import { getEnv } from '@/config/env';

const INITIAL_SESSION = { active: false, sessionId: null, ended: false, mobile: '', context: {} };

export const useChatStream = ({ getIdToken }) => {
  const [session, setSession] = useState(INITIAL_SESSION);
  const [messages, setMessages] = useState([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamText, setStreamText] = useState('');
  const streamTextRef = useRef('');

  const startSession = useCallback(({ mobile, sessionId, context = {} }) => {
    setSession({
      active: true,
      sessionId,
      ended: false,
      mobile: mobile || context.mobile_number || context.mobile || '',
      context,
    });
    setMessages([]);
    setStreamText('');
    setIsStreaming(false);
  }, []);

  const endSession = useCallback(() => {
    setSession((prev) => ({ ...prev, active: false, ended: true }));
    setMessages((prev) => [
      ...prev,
      { id: uid(), role: 'system', text: 'Session ended.', time: nowTs(), cls: 'warn', icon: 'info' },
    ]);
  }, []);

  const sendMessage = useCallback((text) => {
    const msg = text.trim();
    if (!msg || !session.active || session.ended || isStreaming) return;

    const userMsg = { id: uid(), role: 'user', text: msg, time: nowTs() };
    setMessages((prev) => [...prev, userMsg]);

    setIsStreaming(true);
    setStreamText('');
    streamTextRef.current = '';

    invoke({
      wsBaseUrl: getEnv().VITE_WEBSOCKET_BASE_URL,
      sessionId: session.sessionId,
      text: msg,
      mobile: session.mobile,
      context: session.context,
      getIdToken,

      onToken: (token) => {
        streamTextRef.current += token;
        setStreamText(streamTextRef.current);
      },

      onDone: (metadata) => {
        const finalText = streamTextRef.current;
        const botMsg = { id: uid(), role: 'bot', text: finalText, time: nowTs() };
        setMessages((prev) => [...prev, botMsg]);
        setStreamText('');
        streamTextRef.current = '';
        setIsStreaming(false);

        if (metadata.close_session) {
          const caseNum = metadata.case_number || metadata.ticket_id || null;
          const sysText = caseNum
            ? `Session closed — Case #${caseNum} has been created.`
            : 'Session closed — ticket has been created.';
          const sysMsg = { id: uid(), role: 'system', text: sysText, time: nowTs(), cls: 'closed', icon: 'lock' };
          setMessages((prev) => [...prev, sysMsg]);
          setSession((prev) => ({ ...prev, active: false, ended: true }));
        }
      },

      onError: (errMsg) => {
        setStreamText('');
        streamTextRef.current = '';
        setIsStreaming(false);
        const errorMsg = { id: uid(), role: 'bot', text: `Error: ${errMsg}`, time: nowTs() };
        setMessages((prev) => [...prev, errorMsg]);
      },

      onAuthError: (errMsg) => {
        setStreamText('');
        streamTextRef.current = '';
        setIsStreaming(false);
        const errorMsg = { id: uid(), role: 'bot', text: errMsg, time: nowTs() };
        setMessages((prev) => [...prev, errorMsg]);
      },

      onClose: () => {
        if (streamTextRef.current && isStreaming) {
          const botMsg = { id: uid(), role: 'bot', text: streamTextRef.current, time: nowTs() };
          setMessages((prev) => [...prev, botMsg]);
          setStreamText('');
          streamTextRef.current = '';
          setIsStreaming(false);
        }
      },
    });
  }, [session, isStreaming, getIdToken]);

  return { session, messages, isStreaming, streamText, startSession, endSession, sendMessage };
}
