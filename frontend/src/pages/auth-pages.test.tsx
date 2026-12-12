import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { ToastProvider } from '../components/toast-provider';
import { LoginPage, RegistrationPage } from './auth-pages';

function renderPage(page: ReactNode) {
  return render(<MemoryRouter><ToastProvider>{page}</ToastProvider></MemoryRouter>);
}

describe('authentication screens', () => {
  it('provides a labelled sign-in form and password visibility control', async () => {
    const user = userEvent.setup();
    renderPage(<LoginPage />);

    const password = screen.getByLabelText('Password');
    expect(screen.getByRole('heading', { name: 'Sign in to your workspace' })).toBeInTheDocument();
    expect(password).toHaveAttribute('type', 'password');
    await user.click(screen.getByRole('button', { name: 'Show password' }));
    expect(password).toHaveAttribute('type', 'text');
    expect(screen.getByRole('button', { name: 'Hide password' })).toBeInTheDocument();
  });

  it('explains that public registration does not assign administrative or site access', () => {
    renderPage(<RegistrationPage />);
    expect(screen.getByText(/do not receive administrator or site access automatically/i)).toBeInTheDocument();
  });
});
