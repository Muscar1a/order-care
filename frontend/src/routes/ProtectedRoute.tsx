import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { Loader2 } from 'lucide-react';

interface ProtectedRouteProps {
  allowedRoles?: string[];
  children: React.ReactElement;
}

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({ allowedRoles, children }) => {
  const { user, role, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="min-h-[50vh] flex flex-col items-center justify-center space-y-3">
        <Loader2 className="w-8 h-8 animate-spin text-blue-600" />
        <span className="text-xs text-slate-500 font-medium">Đang xác thực quyền truy cập...</span>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (allowedRoles && allowedRoles.length > 0) {
    const currentRole = role || 'customer';
    const isAllowed = allowedRoles.includes(currentRole) || 
      (allowedRoles.includes('agent') && currentRole === 'support_agent') ||
      (allowedRoles.includes('support_agent') && currentRole === 'agent');

    if (!isAllowed) {
      if (currentRole === 'approver') return <Navigate to="/approver" replace />;
      if (currentRole === 'support_agent' || currentRole === 'agent') return <Navigate to="/agent" replace />;
      if (currentRole === 'operator') return <Navigate to="/ops" replace />;
      return <Navigate to="/shopping" replace />;
    }
  }

  return children;
};
