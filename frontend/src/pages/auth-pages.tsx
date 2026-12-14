import { ArrowRight, Eye, EyeOff, LockKeyhole, Waves } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ApiError } from '../api/client';
import { Brand } from '../components/brand';
import { useToast } from '../components/toast-provider';
import { Button, TextField } from '../components/ui/primitives';
import { hasCompletedOnboarding, useAuthStore } from '../state/auth-store';

function authMessage(error: unknown): string {
  if (!(error instanceof ApiError)) return 'The sign-in service could not be reached. Check your connection and try again.';
  if (error.status === 401) return 'Email or password was not accepted. Check your details and try again.';
  if (error.status === 429) return 'There have been several attempts. Wait a moment before trying again.';
  if (error.status === 0) return error.message;
  return 'Sign-in could not be completed. Try again in a moment.';
}

function AuthStory({ registration = false }: { registration?: boolean }) {
  return (
    <section className="auth-story" aria-label="About AI Smart Water Guardian">
      <Brand light />
      <div className="auth-story__copy">
        <Waves className="auth-story__symbol" size={29} strokeWidth={1.5} aria-hidden="true" />
        <h1>{registration ? <>A considered<br />way to monitor.</> : <>Water insight,<br /><em>with clarity.</em></>}</h1>
        <p>Monitor water at home or across industrial sites.</p>
      </div>
      <div className="auth-story__image" aria-hidden="true" />
      <p className="auth-story__footnote">See readings, service history and alerts in one place.</p>
    </section>
  );
}

function PasswordField({ label = 'Password', name, value, onChange, error, autoComplete, minimumLength }: {
  label?: string;
  name?: string;
  value: string;
  onChange: (value: string) => void;
  error?: string;
  autoComplete: string;
  minimumLength?: number;
}) {
  const [visible, setVisible] = useState(false);
  return (
    <TextField
      label={label}
      name={name || (label === 'Current password' ? 'current-password' : 'password')}
      type={visible ? 'text' : 'password'}
      autoComplete={autoComplete}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      required
      minLength={minimumLength}
      maxLength={128}
      error={error}
      trailing={
        <button type="button" className="field__toggle" aria-label={visible ? 'Hide password' : 'Show password'} onClick={() => setVisible((current) => !current)}>
          {visible ? <EyeOff size={18} /> : <Eye size={18} />}
        </button>
      }
    />
  );
}

export function LoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const sessionMessage = useAuthStore(state => state.sessionMessage);
  const signIn = useAuthStore((state) => state.signIn);
  const navigate = useNavigate();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError('');
    setBusy(true);
    try {
      await signIn(email.trim(), password);
      navigate(hasCompletedOnboarding(useAuthStore.getState().onboarding) ? '/overview' : '/welcome', { replace: true });
    } catch (reason) {
      setError(authMessage(reason));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-layout">
      <AuthStory />
      <section className="auth-panel" aria-labelledby="login-title">
        <div className="auth-panel__mobile-brand"><Brand /></div>
        <div className="auth-form-wrap">
          <div className="auth-heading">
            <span className="auth-heading__icon"><LockKeyhole size={19} aria-hidden="true" /></span>
            <p className="auth-eyebrow">Welcome back</p>
            <h2 id="login-title">Sign in to your workspace</h2>
            <p>Use your account email and password to continue.</p>
          </div>
          {sessionMessage && !error && <p role="status" className="inline-error">{sessionMessage}</p>}
          <form className="auth-form" onSubmit={(event) => void submit(event)}>
            <TextField label="Email address" type="email" name="email" autoComplete="email" inputMode="email" required value={email} onChange={(event) => setEmail(event.target.value)} />
            <PasswordField value={password} onChange={setPassword} autoComplete="current-password" />
            {error && <p className="form-error" role="alert">{error}</p>}
            <Button className="auth-submit" type="submit" busy={busy}>
              <span>{busy ? 'Signing in' : 'Sign in'}</span><ArrowRight size={17} aria-hidden="true" />
            </Button>
          </form>
          <p className="auth-alternate">New to Water Guardian? <Link to="/register">Create an account</Link></p>
          <p className="auth-privacy">Using a shared device? Sign out when you finish.</p>
        </div>
      </section>
    </main>
  );
}

export function RegistrationPage() {
  const [displayName, setDisplayName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const register = useAuthStore((state) => state.register);
  const navigate = useNavigate();
  const { pushToast } = useToast();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError('');
    if (password !== confirmation) {
      setError('The passwords do not match.');
      return;
    }
    if (password.length < 12) {
      setError('Use at least 12 characters for your password.');
      return;
    }
    setBusy(true);
    try {
      await register(email.trim(), displayName.trim(), password);
      pushToast({ kind: 'success', title: 'Account created', description: 'Sign in to set up your site.' });
      navigate('/login', { replace: true, state: { registered: true } });
    } catch (reason) {
      setError(reason instanceof ApiError && reason.status === 409 ? 'An account with this email already exists. Sign in instead.' : 'Account creation could not be completed. Check your details and try again.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-layout auth-layout--register">
      <AuthStory registration />
      <section className="auth-panel" aria-labelledby="register-title">
        <div className="auth-panel__mobile-brand"><Brand /></div>
        <div className="auth-form-wrap">
          <div className="auth-heading">
            <span className="auth-heading__icon"><Waves size={20} aria-hidden="true" /></span>
            <p className="auth-eyebrow">Create your profile</p>
            <h2 id="register-title">A workspace for your water system.</h2>
            <p>Start with the details you use to sign in.</p>
          </div>
          <form className="auth-form" onSubmit={(event) => void submit(event)}>
            <TextField label="Your name" name="display_name" type="text" autoComplete="name" maxLength={160} required value={displayName} onChange={(event) => setDisplayName(event.target.value)} />
            <TextField label="Email address" name="email" type="email" autoComplete="email" inputMode="email" required value={email} onChange={(event) => setEmail(event.target.value)} />
            <PasswordField label="Create password" value={password} onChange={setPassword} autoComplete="new-password" minimumLength={12} />
            <PasswordField label="Confirm password" name="password_confirmation" value={confirmation} onChange={setConfirmation} autoComplete="new-password" minimumLength={12} />
            {error && <p className="form-error" role="alert">{error}</p>}
            <p className="auth-role-note">After registration, create your home site or request approval for an industrial site.</p>
            <Button className="auth-submit" type="submit" busy={busy}><span>{busy ? 'Creating account' : 'Create account'}</span><ArrowRight size={17} aria-hidden="true" /></Button>
          </form>
          <p className="auth-alternate">Already have an account? <Link to="/login">Sign in</Link></p>
        </div>
      </section>
    </main>
  );
}

export function AuthLoadingPage() {
  return (
    <main className="auth-loading" role="status" aria-live="polite">
      <img src="/brand/logo-mark.png" alt="" width="60" height="60" />
      <p>Restoring your secure session</p>
    </main>
  );
}
