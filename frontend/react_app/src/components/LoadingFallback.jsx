const LoadingFallback = () => {
  return (
    <div
      className="flex min-h-screen items-center justify-center bg-bg dark:bg-dark-bg"
      role="status"
      aria-label="Loading"
    >
      <div className="h-10 w-10 rounded-full border-4 border-bd border-t-pr animate-spin dark:border-dark-bd dark:border-t-pr" />
    </div>
  );
};

export default LoadingFallback;
