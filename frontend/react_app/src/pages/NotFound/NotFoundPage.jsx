import { Link } from 'react-router-dom';

const NotFoundPage = () => {
  return (
    <div className="h-screen flex flex-col items-center justify-center bg-bg dark:bg-dark-bg transition-colors duration-200 px-6 text-center">
      <h1 className="text-6xl font-bold text-pr mb-4">404</h1>
      <p className="text-xl font-semibold text-tx dark:text-dark-tx mb-2">
        Not Found
      </p>
      <p className="text-sm text-tx-2 dark:text-dark-tx2 mb-6">
        The page you're looking for doesn't exist or has been moved.
      </p>
      <Link
        to="/"
        className="inline-flex items-center gap-2 px-5 py-2.5 text-sm font-medium text-white bg-pr-gradient rounded-sm shadow-pr-sm hover:shadow-pr transition-shadow duration-200 no-underline"
      >
        ← Back to Home
      </Link>
    </div>
  );
};

export default NotFoundPage;
