const TypingDots = () => {
  return (
    <div className="inline-flex gap-1 py-0.5">
      <span className="w-[7px] h-[7px] rounded-full bg-mu animate-[typingBounce_1.3s_infinite]" />
      <span className="w-[7px] h-[7px] rounded-full bg-mu animate-[typingBounce_1.3s_0.2s_infinite]" />
      <span className="w-[7px] h-[7px] rounded-full bg-mu animate-[typingBounce_1.3s_0.4s_infinite]" />
    </div>
  );
};

export default TypingDots;
