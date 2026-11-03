import React, { useState, useEffect } from 'react';
import { AuthProvider, useAuth } from './context/AuthContext';
import { LanguageProvider } from './context/LanguageContext';
import { DemoBanner } from './components/common/DemoBanner';
import { Navbar } from './components/common/Navbar';
import { LoginView } from './components/auth/LoginView';
import { CustomerView } from './components/customer/CustomerView';
import { ShoppingView } from './components/shopping/ShoppingView';
import { ApproverView } from './components/approver/ApproverView';
import { AgentView } from './components/agent/AgentView';
import { OpsView } from './components/ops/OpsView';
import { Loader2 } from 'lucide-react';

const AppContent: React.FC = () => {
  const { user, role, isLoading } = useAuth();
  const [currentView, setCurrentView] = useState<string>('shopping');
  const [targetOrderId, setTargetOrderId] = useState<string | undefined>(undefined);

  // Sync initial view to role once user logs in
  useEffect(() => {
    if (user && role) {
      if (role === 'approver') setCurrentView('approver');
      else if (role === 'support_agent' || role === 'agent') setCurrentView('agent');
      else setCurrentView('shopping');
    }
  }, [user, role]);

  if (isLoading) {
    return (
      <div className="min-h-screen bg-slate-50 flex flex-col items-center justify-center space-y-3">
        <Loader2 className="w-8 h-8 animate-spin text-blue-600" />
        <span className="text-xs text-slate-500 font-medium">Đang khởi tạo ứng dụng Order Care...</span>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col font-sans selection:bg-blue-100 text-slate-900">
      {/* Top Persistent Demo Banner (PRD §12.1) */}
      <DemoBanner />

      {/* Navigation Header */}
      <Navbar currentView={currentView} onNavigate={(v) => setCurrentView(v)} />

      {/* Main View Router */}
      <main className="flex-1">
        {!user || currentView === 'login' ? (
          <LoginView
            onSuccess={(targetRole) => {
              if (targetRole === 'approver') setCurrentView('approver');
              else if (targetRole === 'agent') setCurrentView('agent');
              else setCurrentView('shopping');
            }}
          />
        ) : currentView === 'shopping' ? (
          <ShoppingView
            onNavigateToOrder={(orderId) => {
              setTargetOrderId(orderId);
              setCurrentView('customer');
            }}
            onNavigateToSupport={() => setCurrentView('customer')}
          />
        ) : currentView === 'customer' ? (
          <CustomerView
            initialOrderId={targetOrderId}
            onNavigateToShopping={() => setCurrentView('shopping')}
          />
        ) : currentView === 'approver' ? (
          <ApproverView />
        ) : currentView === 'agent' ? (
          <AgentView />
        ) : currentView === 'ops' ? (
          <OpsView />
        ) : (
          <ShoppingView
            onNavigateToOrder={(orderId) => {
              setTargetOrderId(orderId);
              setCurrentView('customer');
            }}
            onNavigateToSupport={() => setCurrentView('customer')}
          />
        )}
      </main>

      {/* Footer */}
      <footer className="border-t border-slate-200 bg-white py-4 px-6 text-center text-xs text-slate-400">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-2">
          <span>Order Care • Dual-Language Agentic AI Order Management</span>
          <span>FastAPI + PostgreSQL + pgvector + React 19 + Tailwind CSS</span>
        </div>
      </footer>
    </div>
  );
};

export const App: React.FC = () => {
  return (
    <AuthProvider>
      <LanguageProvider>
        <AppContent />
      </LanguageProvider>
    </AuthProvider>
  );
};

export default App;
