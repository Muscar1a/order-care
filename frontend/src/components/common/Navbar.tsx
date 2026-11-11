import React from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import {
  Bot,
  User,
  ShieldAlert,
  Headphones,
  Activity,
  LogOut,
  Globe,
  ShoppingBag,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useLanguage } from '../../context/LanguageContext';

export const Navbar: React.FC = () => {
  const { user, role, logout } = useAuth();
  const { lang, setLang, t } = useLanguage();
  const navigate = useNavigate();
  const location = useLocation();

  const getRoleBadge = (r: string | null) => {
    switch (r) {
      case 'customer':
        return { label: t('Khách hàng', 'Customer'), bg: 'bg-blue-100 text-blue-800 border-blue-200' };
      case 'support_agent':
      case 'agent':
        return { label: t('Nhân viên CSKH', 'Support Agent'), bg: 'bg-emerald-100 text-emerald-800 border-emerald-200' };
      case 'approver':
        return { label: t('Người phê duyệt', 'Financial Approver'), bg: 'bg-purple-100 text-purple-800 border-purple-200' };
      case 'operator':
        return { label: t('Vận hành', 'Operator'), bg: 'bg-amber-100 text-amber-800 border-amber-200' };
      default:
        return { label: t('Chưa đăng nhập', 'Guest'), bg: 'bg-slate-100 text-slate-800 border-slate-200' };
    }
  };

  const badge = getRoleBadge(role);

  const handleBrandClick = () => {
    if (role === 'approver') navigate('/approver');
    else if (role === 'support_agent' || role === 'agent') navigate('/agent');
    else if (role === 'operator') navigate('/ops');
    else navigate('/shopping');
  };

  const isCurrent = (path: string) => {
    if (path === '/shopping' && (location.pathname === '/shopping' || location.pathname === '/')) return true;
    return location.pathname.startsWith(path);
  };

  return (
    <header className="bg-white border-b border-slate-200 sticky top-0 z-40 shadow-xs">
      <div className="w-full max-w-screen-2xl 2xl:max-w-(--breakpoint-2xl) mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        {/* Brand Logo & Name */}
        <div
          className="flex items-center space-x-3 cursor-pointer"
          onClick={handleBrandClick}
        >
          <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-blue-600 to-indigo-600 flex items-center justify-center text-white shadow-md shadow-blue-500/20">
            <Bot className="w-5 h-5" />
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <span className="font-bold text-slate-900 tracking-tight text-lg">Order Care</span>
              <span className="text-[10px] font-semibold bg-indigo-50 text-indigo-700 px-1.5 py-0.5 rounded-sm border border-indigo-200/60">
                Production
              </span>
            </div>
            <p className="text-xs text-slate-500 hidden sm:block">Customer Support & Human-in-the-Loop Safeguards</p>
          </div>
        </div>

        {/* Role-Based Navigation (RBAC) */}
        {user && (
          <nav className="hidden md:flex items-center space-x-1 bg-slate-100 p-1 rounded-xl text-sm font-medium">
            {/* Customer Views */}
            {(!role || role === 'customer') && (
              <>
                <button
                  onClick={() => navigate('/shopping')}
                  className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-lg transition-all ${
                    isCurrent('/shopping')
                      ? 'bg-white text-indigo-600 shadow-xs font-semibold'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  <ShoppingBag className="w-4 h-4" />
                  <span>{t('Cửa hàng', 'Shopping')}</span>
                </button>

                <button
                  onClick={() => navigate('/customer')}
                  className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-lg transition-all ${
                    isCurrent('/customer')
                      ? 'bg-white text-blue-600 shadow-xs font-semibold'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  <Bot className="w-4 h-4" />
                  <span>{t('Trợ lý & Đơn hàng', 'AI Support')}</span>
                </button>
              </>
            )}

            {/* Support Agent Views */}
            {(role === 'support_agent' || role === 'agent') && (
              <button
                onClick={() => navigate('/agent')}
                className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-lg transition-all ${
                  isCurrent('/agent')
                    ? 'bg-white text-emerald-600 shadow-xs font-semibold'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <Headphones className="w-4 h-4" />
                <span>{t('Hồ sơ CSKH', 'Support Agent')}</span>
              </button>
            )}

            {/* Approver Views */}
            {role === 'approver' && (
              <button
                onClick={() => navigate('/approver')}
                className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-lg transition-all ${
                  isCurrent('/approver')
                    ? 'bg-white text-purple-600 shadow-xs font-semibold'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <ShieldAlert className="w-4 h-4" />
                <span>{t('Phê duyệt tài chính', 'Approvals')}</span>
              </button>
            )}

            {/* Operator Views */}
            {role === 'operator' && (
              <button
                onClick={() => navigate('/ops')}
                className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-lg transition-all ${
                  isCurrent('/ops')
                    ? 'bg-white text-amber-600 shadow-xs font-semibold'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <Activity className="w-4 h-4" />
                <span>{t('Vận hành hệ thống', 'System Ops')}</span>
              </button>
            )}
          </nav>
        )}

        {/* Controls: Language & Profile */}
        <div className="flex items-center space-x-3">
          {/* Language Toggle */}
          <button
            onClick={() => setLang(lang === 'vi' ? 'en' : 'vi')}
            className="flex items-center space-x-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold border border-slate-200 text-slate-700 hover:bg-slate-100 transition-colors"
            title={t('Chuyển đổi ngôn ngữ', 'Switch language')}
          >
            <Globe className="w-3.5 h-3.5 text-slate-500" />
            <span>{lang.toUpperCase()}</span>
          </button>

          {/* User info & Logout */}
          {user ? (
            <div className="flex items-center space-x-3 border-l border-slate-200 pl-3">
              <div className="flex items-center space-x-2">
                <div className="w-8 h-8 rounded-full bg-blue-100 text-blue-700 font-bold text-xs flex items-center justify-center shrink-0 border border-blue-200">
                  {user.full_name ? user.full_name.charAt(0).toUpperCase() : <User className="w-4 h-4" />}
                </div>
                <div className="hidden sm:block text-left">
                  <div className="text-xs font-semibold text-slate-800 leading-tight">
                    {user.full_name || user.username}
                  </div>
                  <div className={`text-[10px] inline-block px-1.5 py-0.2 rounded-xs border font-medium ${badge.bg}`}>
                    {badge.label}
                  </div>
                </div>
              </div>
              <button
                onClick={logout}
                className="p-1.5 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-lg transition-colors"
                title={t('Đăng xuất', 'Logout')}
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          ) : (
            <button
              onClick={() => navigate('/login')}
              className="text-xs font-semibold bg-blue-600 text-white px-3 py-1.5 rounded-lg hover:bg-blue-700 transition-colors shadow-2xs"
            >
              {t('Đăng nhập', 'Sign In')}
            </button>
          )}
        </div>
      </div>
    </header>
  );
};
