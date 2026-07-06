import SystemMessage from './SystemMessage';
import ChatBubble from './ChatBubble';

const MessageBubble = ({ message }) => {
  const { role, text, time, cls, icon } = message;

  if (role === 'system') {
    return <SystemMessage text={text} cls={cls} icon={icon} />;
  }

  return <ChatBubble role={role} text={text} time={time} />;
};

export default MessageBubble;
