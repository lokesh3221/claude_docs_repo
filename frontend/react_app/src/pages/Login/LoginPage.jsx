import { useState, useRef } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { useAuth, useTheme } from '@/contexts';
import { ErrorMessage } from '@/components';
import { MESH_GRADIENT_LOGIN } from '@/utils';
import { getBrandName } from '@/config/env';
import SignInForm from './SignInForm';
import NewPasswordForm from './NewPasswordForm';

const LoginPage = () => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showNewPasswordForm, setShowNewPasswordForm] = useState(false);
  const [error, setError] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [challengeUser, setChallengeUser] = useState(null);

  const passwordRef = useRef(null);
  const navigate = useNavigate();
  const location = useLocation();
  const { login, completeNewPasswordChallenge } = useAuth();
  const { theme } = useTheme();
  const isDark = theme === 'dark';

  const redirectTo = location.state?.from?.pathname || '/';

  const isSignInDisabled = !email.trim() || !password || isSubmitting;
  const isSetPasswordDisabled =
    !newPassword || newPassword.length < 8 || newPassword !== confirmPassword || isSubmitting;

  const handleSignIn = async () => {
    if (isSignInDisabled) return;
    setError(null);
    setIsSubmitting(true);
    try {
      const result = await login(email.trim(), password);
      if (result.challengeName === 'NEW_PASSWORD_REQUIRED') {
        setChallengeUser(result.user);
        setShowNewPasswordForm(true);
      } else {
        navigate(redirectTo, { replace: true });
      }
    } catch (err) {
      setError(err.message || 'Sign in failed.');
    } finally {
      setIsSubmitting(false);
    }
  }

  const handleSetPassword = async () => {
    if (isSetPasswordDisabled) return;
    if (newPassword !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }
    setError(null);
    setIsSubmitting(true);
    try {
      await completeNewPasswordChallenge(challengeUser, newPassword);
      navigate(redirectTo, { replace: true });
    } catch (err) {
      setError(err.message || 'Failed to set password.');
    } finally {
      setIsSubmitting(false);
    }
  }

  const handleEmailKeyDown = (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      passwordRef.current?.focus();
    }
  };

  const handlePasswordKeyDown = (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      handleSignIn();
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-6 bg-bg dark:bg-dark-bg relative">
      {/* bg gradient */}
      <div
        className="fixed inset-0 z-0 pointer-events-none"
        style={{
          background: isDark ? MESH_GRADIENT_LOGIN.dark : MESH_GRADIENT_LOGIN.light,
        }}
      />

      <div className="relative z-10 bg-sf dark:bg-[#12141f] border border-bd dark:border-dark-bd rounded-[20px] px-[44px] py-10 w-full max-w-[400px] shadow shadow-pr">
        <h1 className="text-[22px] font-bold text-tx dark:text-dark-tx tracking-[-0.5px] mb-1.5">
          Sign in to {getBrandName()}
        </h1>
        <p className="text-[13px] text-tx-2 dark:text-dark-tx2 mb-7">
          Enter your credentials to access the platform.
        </p>

        {!showNewPasswordForm ? (
          <SignInForm
            email={email}
            setEmail={setEmail}
            password={password}
            setPassword={setPassword}
            passwordRef={passwordRef}
            onEmailKeyDown={handleEmailKeyDown}
            onPasswordKeyDown={handlePasswordKeyDown}
            onSubmit={handleSignIn}
            isDisabled={isSignInDisabled}
            isSubmitting={isSubmitting}
          />
        ) : (
          <NewPasswordForm
            newPassword={newPassword}
            setNewPassword={setNewPassword}
            confirmPassword={confirmPassword}
            setConfirmPassword={setConfirmPassword}
            onSubmit={handleSetPassword}
            isDisabled={isSetPasswordDisabled}
            isSubmitting={isSubmitting}
          />
        )}

        {error && <div className="mt-3.5"><ErrorMessage message={error} /></div>}
      </div>
    </div>
  );
};

export default LoginPage;
