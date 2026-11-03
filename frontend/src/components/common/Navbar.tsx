import React, { useState } from 'react';
import {
  Bot,
  User,
  ShieldAlert,
  Headphones,
  Activity,
  LogOut,
  Globe,
  ChevronDown,
  Sparkles,
  ShoppingBag,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useLanguage } from '../../context/LanguageContext';

interface NavbarProps {
  currentView: string;
  onNavigate: (view: string) => void;
}

export const Navbar: React.FC<NavbarProps> = ({ currentView, onNavigate }) => {
  const { user, role, logout, demoLogin } = useAuth();
  const { lang, setLang, t } = useLanguage();
  const [showSwitchDropdown, setShowSwitchDropdown] = useState(false);

  const handleQuickSwitch = async (username: string) => {
    setShowSwitchDropdown(false);
    await demoLogin(username);
    if (username.startsWith('customer')) onNavigate('shopping');
    else if (username.startsWith('agent')) onNavigate('agent');
    else if (username.startsWith('approver')) onNavigate('approver');
  };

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

  return (
    <header className="bg-white border-b border-slate-200 sticky top-0 z-40 shadow-xs">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        {/* Brand Logo & Name */}
        <div className="flex items-center space-x-3 cursor-pointer" onClick={() => onNavigate('shopping')}>
          <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-blue-600 to-indigo-600 flex items-center justify-center text-white shadow-md shadow-blue-500/20">
            <Bot className="w-5 h-5" />
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <span className="font-bold text-slate-900 tracking-tight text-lg">Order Care</span>
              <span className="text-[10px] font-semibold bg-indigo-50 text-indigo-700 px-1.5 py-0.5 rounded-sm border border-indigo-200/60">
                Agentic AI
              </span>
            </div>
            <p className="text-xs text-slate-500 hidden sm:block">Customer Support & Human-in-the-Loop Safeguards</p>
          </div>
        </div>

        {/* View Navigation for Portfolio Reviewers */}
        <nav className="hidden md:flex items-center space-x-1 bg-slate-100 p-1 rounded-xl text-sm font-medium">
          <button
            onClick={() => onNavigate('shopping')}
            className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-lg transition-all ${
              currentView === 'shopping'
                ? 'bg-white text-indigo-600 shadow-xs font-semibold'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <ShoppingBag className="w-4 h-4" />
            <span>{t('Cửa hàng', 'Shopping')}</span>
          </button>

          <button
            onClick={() => onNavigate('customer')}
            className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-lg transition-all ${
              currentView === 'customer'
                ? 'bg-white text-blue-600 shadow-xs font-semibold'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Bot className="w-4 h-4" />
            <span>{t('Trợ lý & Đơn hàng', 'AI Support')}</span>
          </button>

          <button
            onClick={() => onNavigate('agent')}
            className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-lg transition-all ${
              currentView === 'agent'
                ? 'bg-white text-emerald-600 shadow-xs font-semibold'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Headphones className="w-4 h-4" />
            <span>{t('Nhân viên', 'Agent')}</span>
          </button>

          <button
            onClick={() => onNavigate('approver')}
            className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-lg transition-all ${
              currentView === 'approver'
                ? 'bg-white text-purple-600 shadow-xs font-semibold'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <ShieldAlert className="w-4 h-4" />
            <span>{t('Người duyệt', 'Approver')}</span>
          </button>

          <button
            onClick={() => onNavigate('ops')}
            className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-lg transition-all ${
              currentView === 'ops'
                ? 'bg-white text-amber-600 shadow-xs font-semibold'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Activity className="w-4 h-4" />
            <span>{t('Vận hành', 'Ops')}</span>
          </button>
        </nav>

        {/* Controls: Role Switcher, Language & Profile */}
        <div className="flex items-center space-x-3">
          {/* Quick Demo Switcher Dropdown */}
          <div className="relative">
            <button
              onClick={() => setShowSwitchDropdown(!showSwitchDropdown)}
              className="flex items-center space-x-1.5 text-xs font-medium bg-gradient-to-r from-blue-50 to-indigo-50 text-indigo-700 border border-indigo-200/80 px-2.5 py-1.5 rounded-lg hover:bg-indigo-100 transition-colors shadow-2xs"
            >
              <Sparkles className="w-3.5 h-3.5 text-indigo-600" />
              <span className="hidden sm:inline">{t('Chuyển vai trò Demo', 'Demo Switch')}</span>
              <ChevronDown className="w-3 h-3 text-indigo-500" />
            </button>

            {showSwitchDropdown && (
              <div className="absolute right-0 mt-2 w-64 bg-white rounded-xl shadow-xl border border-slate-200 py-2 z-50 animate-in fade-in zoom-in-95 duration-100">
                <div className="px-3 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  {t('Chọn vai trò trải nghiệm', 'Select Demo Persona')}
                </div>
                <button
                  onClick={() => handleQuickSwitch('customer_1')}
                  className="w-full text-left px-3 py-2 text-xs hover:bg-blue-50 flex items-center justify-between group"
                >
                  <div>
                    <div className="font-semibold text-slate-900 group-hover:text-blue-700">Khách hàng (Customer)</div>
                    <div className="text-[11px] text-slate-500">customer_1 • Ana Silva</div>
                  </div>
                  <User className="w-4 h-4 text-blue-500" />
                </button>
                <button
                  onClick={() => handleQuickSwitch('agent_1')}
                  className="w-full text-left px-3 py-2 text-xs hover:bg-emerald-50 flex items-center justify-between group"
                >
                  <div>
                    <div className="font-semibold text-slate-900 group-hover:text-emerald-700">Nhân viên CSKH (Agent)</div>
                    <div className="text-[11px] text-slate-500">agent_1 • Thiago Santos</div>
                  </div>
                  <Headphones className="w-4 h-4 text-emerald-500" />
                </button>
                <button
                  onClick={() => handleQuickSwitch('approver_1')}
                  className="w-full text-left px-3 py-2 text-xs hover:bg-purple-50 flex items-center justify-between group"
                >
                  <div>
                    <div className="font-semibold text-slate-900 group-hover:text-purple-700">Người phê duyệt (Approver)</div>
                    <div className="text-[11px] text-slate-500">approver_1 • Patricia Oliveira</div>
                  </div>
                  <ShieldAlert className="w-4 h-4 text-purple-500" />
                </button>
              </div>
            )}
          </div>

          {/* Language Toggle */}
          <button
            onClick={() => setLang(lang === 'vi' ? 'en' : 'vi')}
            className="flex items-center space-x-1 px-2 py-1 rounded-lg text-xs font-semibold border border-slate-200 text-slate-700 hover:bg-slate-100 transition-colors"
            title={t('Chuyển đổi ngôn ngữ', 'Switch language')}
          >
            <Globe className="w-3.5 h-3.5 text-slate-500" />
            <span>{lang.toUpperCase()}</span>
          </button>

          {/* User info & Logout */}
          {user ? (
            <div className="flex items-center space-x-2 border-l border-slate-200 pl-3">
              <div className="hidden sm:block text-right">
                <div className="text-xs font-semibold text-slate-800">{user.full_name || user.username}</div>
                <div className={`text-[10px] inline-block px-1.5 py-0.2 rounded-xs border font-medium ${badge.bg}`}>
                  {badge.label}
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
              onClick={() => onNavigate('login')}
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
