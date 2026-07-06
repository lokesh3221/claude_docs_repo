import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '@/contexts';
import { LoadingFallback } from '@/components';

const AuthGuard = ({ children }) => {
  const { isLoading, isAuthenticated } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return <LoadingFallback />;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return children;
};

export default AuthGuard;
