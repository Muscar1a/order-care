import React from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { LoginView } from '../components/auth/LoginView';
import { useAuth } from '../context/AuthContext';
import { Navigate } from 'react-router-dom';

export const LoginPage: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { user, role } = useAuth();

  // If already logged in, redirect to appropriate page
  if (user) {
    if (role === 'approver') return <Navigate to="/approver" replace />;
    if (role === 'support_agent' || role === 'agent') return <Navigate to="/agent" replace />;
    if (role === 'operator') return <Navigate to="/ops" replace />;
    return <Navigate to="/shopping" replace />;
  }

  const handleLoginSuccess = (targetRole: string) => {
    const fromPath = (location.state as { from?: { pathname?: string } })?.from?.pathname;
    if (fromPath && fromPath !== '/login') {
      navigate(fromPath, { replace: true });
      return;
    }

    if (targetRole === 'approver') navigate('/approver', { replace: true });
    else if (targetRole === 'agent' || targetRole === 'support_agent') navigate('/agent', { replace: true });
    else if (targetRole === 'operator') navigate('/ops', { replace: true });
    else navigate('/shopping', { replace: true });
  };

  return <LoginView onSuccess={handleLoginSuccess} />;
};
