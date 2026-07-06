const ErrorMessage = ({ message }) => {
  if (!message) return null;

  return (
    <div
      role="alert"
      className="flex items-center gap-2 px-3.5 py-2.5 rounded-sm bg-[rgba(240,79,90,.08)] border-[1.5px] border-[rgba(240,79,90,.25)] text-dn text-[12.5px]"
    >
      <span aria-hidden="true">!</span>
      <span>{message}</span>
    </div>
  );
};

export default ErrorMessage;
