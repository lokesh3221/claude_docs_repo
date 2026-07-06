import { createContext, useContext, useState, useEffect, useCallback, useRef, useMemo } from 'react';
import {
  CognitoUserPool,
  CognitoUser,
  AuthenticationDetails,
} from 'amazon-cognito-identity-js';
import { useConfig } from '@/contexts/ConfigContext';

const AuthContext = createContext(null);

const ERROR_MESSAGES = {
  UserNotFoundException: 'Invalid email or password.',
  NotAuthorizedException: 'Invalid email or password.',
  PasswordResetRequiredException: 'Password reset required. Contact admin.',
  LimitExceededException: 'Too many failed attempts. Try again later.',
  UserNotConfirmedException: 'Account not confirmed. Contact admin.',
};

export const mapCognitoError = (err) => {
  const code = err?.code || err?.name || '';
  return ERROR_MESSAGES[code] || 'Authentication service unavailable.';
};

export const AuthProvider = ({ children }) => {
  const config = useConfig();

  const userPool = useMemo(() => {
    return new CognitoUserPool({
      UserPoolId: config.VITE_COGNITO_USER_POOL_ID,
      ClientId: config.VITE_COGNITO_CLIENT_ID,
    });
  }, [config.VITE_COGNITO_USER_POOL_ID, config.VITE_COGNITO_CLIENT_ID]);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [user, setUser] = useState(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    const currentUser = userPool.getCurrentUser();
    if (!currentUser) {
      setIsLoading(false);
      return;
    }

    currentUser.getSession((err, session) => {
      if (!mountedRef.current) return;
      if (err || !session || !session.isValid()) {
        setIsAuthenticated(false);
        setUser(null);
      } else {
        setIsAuthenticated(true);
        setUser(currentUser);
      }
      setIsLoading(false);
    });

    return () => {
      mountedRef.current = false;
    };
  }, [userPool]);

  const login = useCallback((email, password) => {
    return new Promise((resolve, reject) => {
      const authDetails = new AuthenticationDetails({
        Username: email,
        Password: password,
      });

      const cognitoUser = new CognitoUser({
        Username: email,
        Pool: userPool,
      });

      cognitoUser.authenticateUser(authDetails, {
        onSuccess: (session) => {
          setIsAuthenticated(true);
          setUser(cognitoUser);
          resolve({ challengeName: null });
        },
        onFailure: (err) => {
          reject(new Error(mapCognitoError(err)));
        },
        newPasswordRequired: (userAttributes) => {
          resolve({
            challengeName: 'NEW_PASSWORD_REQUIRED',
            user: cognitoUser,
          });
        },
      });
    });
  }, [userPool]);

  const completeNewPasswordChallenge = useCallback((cognitoUser, newPassword) => {
    return new Promise((resolve, reject) => {
      cognitoUser.completeNewPasswordChallenge(newPassword, {}, {
        onSuccess: (session) => {
          setIsAuthenticated(true);
          setUser(cognitoUser);
          resolve();
        },
        onFailure: (err) => {
          reject(new Error(mapCognitoError(err)));
        },
      });
    });
  }, []);

  const logout = useCallback(() => {
    const currentUser = userPool.getCurrentUser();
    if (currentUser) {
      currentUser.signOut();
    }
    setIsAuthenticated(false);
    setUser(null);
  }, [userPool]);

  const getIdToken = useCallback(() => {
    const currentUser = userPool.getCurrentUser();
    if (!currentUser) return Promise.resolve(null);

    return new Promise((resolve, reject) => {
      currentUser.getSession((err, session) => {
        if (err || !session || !session.isValid()) {
          resolve(null);
        } else {
          resolve(session.getIdToken().getJwtToken());
        }
      });
    });
  }, [userPool]);

  const value = {
    isAuthenticated,
    isLoading,
    user,
    login,
    completeNewPasswordChallenge,
    logout,
    getIdToken,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
