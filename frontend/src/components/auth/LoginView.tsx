import React, { useState } from 'react';
import {
  Lock,
  User,
  ShieldCheck,
  Headphones,
  ArrowRight,
  Sparkles,
  AlertCircle,
  Loader2,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useLanguage } from '../../context/LanguageContext';

interface LoginViewProps {
  onSuccess: (role: string) => void;
}

export const LoginView: React.FC<LoginViewProps> = ({ onSuccess }) => {
  const { login, demoLogin, isLoading, error: authError } = useAuth();
  const { t } = useLanguage();

  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [localError, setLocalError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLocalError(null);
    if (!username.trim() || !password.trim()) {
      setLocalError(t('Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu.', 'Please enter both username and password.'));
      return;
    }

    try {
      await login(username, password);
      onSuccess(username.startsWith('agent') ? 'agent' : username.startsWith('approver') ? 'approver' : 'customer');
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : t('Đăng nhập thất bại.', 'Login failed.');
      setLocalError(msg);
    }
  };

  const handleQuickDemo = async (roleType: 'customer' | 'agent' | 'approver') => {
    setLocalError(null);
    const targetUser = roleType === 'customer' ? 'customer_1' : roleType === 'agent' ? 'agent_1' : 'approver_1';
    try {
      await demoLogin(targetUser);
      onSuccess(roleType);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : t('Đăng nhập demo thất bại.', 'Demo login failed.');
      setLocalError(msg);
    }
  };

  return (
    <div className="min-h-[calc(100vh-8rem)] flex items-center justify-center p-4">
      <div className="max-w-4xl w-full grid grid-cols-1 md:grid-cols-12 gap-8 items-center">
        {/* Left Column: Quick 1-Click Demo Personas for Portfolio */}
        <div className="md:col-span-7 space-y-4">
          <div className="space-y-2">
            <div className="inline-flex items-center space-x-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200">
              <Sparkles className="w-3.5 h-3.5 text-blue-600" />
              <span>{t('Dành cho nhà tuyển dụng & đánh giá viên', 'For Reviewers & Hiring Managers')}</span>
            </div>
            <h1 className="text-3xl font-extrabold text-slate-900 tracking-tight">
              {t('Khám phá hệ thống Order Care', 'Explore Order Care Demo')}
            </h1>
            <p className="text-sm text-slate-600">
              {t(
                'Hệ thống tích hợp tác tử AI ReAct với chính sách RAG, chống rò rỉ tài chính và phân quyền đa vai trò. Nhấp chọn vai trò bên dưới để trải nghiệm ngay lập tức:',
                'Integrated ReAct AI agent with RAG policies, zero-financial-leakage safeguards, and role-based access. Click below to experience immediately:'
              )}
            </p>
          </div>

          <div className="grid grid-cols-1 gap-3 pt-2">
            {/* Customer Demo Card */}
            <button
              onClick={() => handleQuickDemo('customer')}
              disabled={isLoading}
              className="text-left p-4 rounded-xl border border-slate-200 bg-white hover:border-blue-400 hover:shadow-md transition-all group flex items-start justify-between"
            >
              <div className="flex items-start space-x-3.5">
                <div className="w-10 h-10 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center shrink-0 group-hover:scale-105 transition-transform">
                  <User className="w-5 h-5" />
                </div>
                <div>
                  <div className="flex items-center space-x-2">
                    <span className="font-bold text-slate-900 group-hover:text-blue-600 text-sm">
                      {t('1. Khách hàng (Customer)', '1. Customer Persona')}
                    </span>
                    <span className="text-[10px] font-mono bg-slate-100 text-slate-600 px-1.5 py-0.5 rounded">
                      customer_1
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 mt-1">
                    {t(
                      'Trò chuyện với trợ lý AI, tra cứu đơn hàng, nhận trích dẫn chính sách pháp lý, yêu cầu hủy đơn hoặc hoàn tiền.',
                      'Chat with AI Assistant, lookup orders, view policy citations, and request refunds or cancellations.'
                    )}
                  </p>
                </div>
              </div>
              <ArrowRight className="w-4 h-4 text-slate-400 group-hover:text-blue-600 shrink-0 mt-2" />
            </button>

            {/* Agent Demo Card */}
            <button
              onClick={() => handleQuickDemo('agent')}
              disabled={isLoading}
              className="text-left p-4 rounded-xl border border-slate-200 bg-white hover:border-emerald-400 hover:shadow-md transition-all group flex items-start justify-between"
            >
              <div className="flex items-start space-x-3.5">
                <div className="w-10 h-10 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center shrink-0 group-hover:scale-105 transition-transform">
                  <Headphones className="w-5 h-5" />
                </div>
                <div>
                  <div className="flex items-center space-x-2">
                    <span className="font-bold text-slate-900 group-hover:text-emerald-600 text-sm">
                      {t('2. Nhân viên CSKH (Support Agent)', '2. Support Agent Persona')}
                    </span>
                    <span className="text-[10px] font-mono bg-slate-100 text-slate-600 px-1.5 py-0.5 rounded">
                      agent_1
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 mt-1">
                    {t(
                      'Quản lý danh sách hồ sơ khiếu nại, đọc lịch sử ca, bổ sung ghi chú nghiệp vụ và tiếp nhận giải quyết.',
                      'Review customer support cases, add internal resolution notes, and acknowledge ongoing issues.'
                    )}
                  </p>
                </div>
              </div>
              <ArrowRight className="w-4 h-4 text-slate-400 group-hover:text-emerald-600 shrink-0 mt-2" />
            </button>

            {/* Approver Demo Card */}
            <button
              onClick={() => handleQuickDemo('approver')}
              disabled={isLoading}
              className="text-left p-4 rounded-xl border border-slate-200 bg-white hover:border-purple-400 hover:shadow-md transition-all group flex items-start justify-between"
            >
              <div className="flex items-start space-x-3.5">
                <div className="w-10 h-10 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center shrink-0 group-hover:scale-105 transition-transform">
                  <ShieldCheck className="w-5 h-5" />
                </div>
                <div>
                  <div className="flex items-center space-x-2">
                    <span className="font-bold text-slate-900 group-hover:text-purple-600 text-sm">
                      {t('3. Người duyệt tài chính (Financial Approver)', '3. Financial Approver')}
                    </span>
                    <span className="text-[10px] font-mono bg-slate-100 text-slate-600 px-1.5 py-0.5 rounded">
                      approver_1
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 mt-1">
                    {t(
                      'Màn hình thẩm định Human-in-the-Loop: đối chiếu đề xuất tài chính cạnh bằng chứng và kích hoạt lệnh hoàn tiền.',
                      'Human-in-the-Loop review: compare refund proposals with evidence diffs and execute financial actions.'
                    )}
                  </p>
                </div>
              </div>
              <ArrowRight className="w-4 h-4 text-slate-400 group-hover:text-purple-600 shrink-0 mt-2" />
            </button>
          </div>
        </div>

        {/* Right Column: Traditional Login Form */}
        <div className="md:col-span-5 bg-white p-6 sm:p-8 rounded-2xl shadow-xl border border-slate-200">
          <div className="text-center mb-6">
            <div className="w-12 h-12 bg-blue-50 text-blue-600 rounded-xl flex items-center justify-center mx-auto mb-3 shadow-inner">
              <Lock className="w-6 h-6" />
            </div>
            <h2 className="text-xl font-bold text-slate-900">{t('Đăng nhập tài khoản', 'Sign In')}</h2>
            <p className="text-xs text-slate-500 mt-1">{t('Đăng nhập bằng tài khoản nội bộ hoặc tài khoản demo', 'Log in with custom or demo credentials')}</p>
          </div>

          {(localError || authError) && (
            <div className="mb-4 p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-700 flex items-start space-x-2">
              <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
              <span>{localError || authError}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                {t('Tên đăng nhập', 'Username')}
              </label>
              <input
                type="text"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="customer_1, agent_1, approver_1"
                className="w-full px-3.5 py-2 text-sm rounded-lg border border-slate-300 focus:outline-hidden focus:ring-2 focus:ring-blue-500 focus:border-blue-500 transition-colors"
                disabled={isLoading}
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                {t('Mật khẩu', 'Password')}
              </label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••••••"
                className="w-full px-3.5 py-2 text-sm rounded-lg border border-slate-300 focus:outline-hidden focus:ring-2 focus:ring-blue-500 focus:border-blue-500 transition-colors"
                disabled={isLoading}
              />
            </div>

            <button
              type="submit"
              disabled={isLoading}
              className="w-full py-2.5 px-4 bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold rounded-lg shadow-md hover:shadow-lg transition-all flex items-center justify-center space-x-2 disabled:opacity-50"
            >
              {isLoading ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>{t('Đang xác thực...', 'Authenticating...')}</span>
                </>
              ) : (
                <span>{t('Đăng nhập', 'Sign In')}</span>
              )}
            </button>
          </form>

          <div className="mt-6 pt-4 border-t border-slate-100 text-center">
            <span className="text-[11px] text-slate-400">
              {t('Mật khẩu mặc định cho các tài khoản demo:', 'Default password for all demo accounts:')}
              <code className="ml-1 text-slate-600 font-mono font-semibold">DemoPassword@2026!</code>
            </span>
          </div>
        </div>
      </div>
    </div>
  );
};
