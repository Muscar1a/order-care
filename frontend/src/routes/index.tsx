import React from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { RootLayout } from '../layouts/RootLayout';
import { ProtectedRoute } from './ProtectedRoute';
import { LoginPage } from '../pages/LoginPage';
import { ShoppingPage } from '../pages/ShoppingPage';
import { CustomerPage } from '../pages/CustomerPage';
import { ApproverPage } from '../pages/ApproverPage';
import { AgentPage } from '../pages/AgentPage';
import { OpsPage } from '../pages/OpsPage';
import { NotFoundPage } from '../pages/NotFoundPage';

export const AppRoutes: React.FC = () => {
  return (
    <Routes>
      <Route element={<RootLayout />}>
        {/* Public & Shopping route */}
        <Route path="/" element={<Navigate to="/shopping" replace />} />
        <Route path="/shopping" element={<ShoppingPage />} />
        <Route path="/login" element={<LoginPage />} />

        {/* Customer Support & Orders (Requires Auth) */}
        <Route
          path="/customer"
          element={
            <ProtectedRoute allowedRoles={['customer']}>
              <CustomerPage />
            </ProtectedRoute>
          }
        />

        {/* Support Agent Portal */}
        <Route
          path="/agent"
          element={
            <ProtectedRoute allowedRoles={['agent', 'support_agent']}>
              <AgentPage />
            </ProtectedRoute>
          }
        />

        {/* Financial Approver Portal */}
        <Route
          path="/approver"
          element={
            <ProtectedRoute allowedRoles={['approver']}>
              <ApproverPage />
            </ProtectedRoute>
          }
        />

        {/* Operations Portal */}
        <Route
          path="/ops"
          element={
            <ProtectedRoute allowedRoles={['operator']}>
              <OpsPage />
            </ProtectedRoute>
          }
        />

        {/* 404 Catch All */}
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
};
