import React, { useEffect, useState } from 'react';
import {
  BookOpen,
  X,
  Calendar,
  Layers,
  ShieldCheck,
  Globe,
  Loader2,
  AlertCircle,
  ExternalLink,
  History,
} from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { policiesApi } from '../../api';
import type { PolicyClause } from '../../types';

interface PolicyClauseDrawerProps {
  clauseId: string | null;
  policyVersion?: string;
  usedClauses?: string[];
  onSelectClause: (clauseId: string, version?: string) => void;
  onClose: () => void;
}

export const PolicyClauseDrawer: React.FC<PolicyClauseDrawerProps> = ({
  clauseId,
  policyVersion = 'DEMO-1.0',
  usedClauses = [],
  onSelectClause,
  onClose,
}) => {
  const { lang, t } = useLanguage();
  const [activeClause, setActiveClause] = useState<PolicyClause | null>(null);
  const [viewLanguage, setViewLanguage] = useState<'vi' | 'en'>(lang);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Synchronize internal language with global context initially
  useEffect(() => {
    setViewLanguage(lang);
  }, [lang]);

  // Load clause data whenever clauseId, policyVersion or viewLanguage changes
  useEffect(() => {
    if (!clauseId) return;

    let isMounted = true;
    const fetchClause = async () => {
      try {
        setIsLoading(true);
        setErrorMessage(null);
        const data = await policiesApi.getClause(policyVersion, clauseId, viewLanguage);
        if (isMounted) {
          setActiveClause(data);
        }
      } catch (err: unknown) {
        if (isMounted) {
          const msg =
            err instanceof Error
              ? err.message
              : t('Không thể tải điều khoản hoặc bạn không có quyền truy cập.', 'Failed to load clause or unauthorized.');
          setErrorMessage(msg);
          setActiveClause(null);
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    };

    fetchClause();
    return () => {
      isMounted = false;
    };
  }, [clauseId, policyVersion, viewLanguage, t]);

  // Close on Escape key press
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [onClose]);

  if (!clauseId) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/60 backdrop-blur-xs transition-opacity animate-in fade-in"
      role="dialog"
      aria-modal="true"
      aria-label={t('Chi tiết điều khoản chính sách', 'Policy Clause Details')}
    >
      {/* Backdrop click area */}
      <div
        className="fixed inset-0"
        onClick={onClose}
        aria-hidden="true"
      />

      {/* Drawer content */}
      <div className="relative z-10 w-full max-w-lg bg-white h-full shadow-2xl border-l border-slate-200 flex flex-col overflow-hidden animate-in slide-in-from-right duration-200">
        {/* Header */}
        <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/70">
          <div className="flex items-center space-x-2.5">
            <div className="w-8 h-8 rounded-lg bg-blue-100 text-blue-700 flex items-center justify-center shrink-0">
              <BookOpen className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-slate-900 leading-snug">
                {t('Chính sách Order Care', 'Order Care Policy')}
              </h2>
              <div className="flex items-center space-x-2 text-[11px] text-slate-500 font-mono">
                <span>{t('Phiên bản:', 'Version:')} {policyVersion}</span>
                <span>•</span>
                <span className="inline-flex items-center text-emerald-600 gap-0.5">
                  <ShieldCheck className="w-3 h-3" />
                  {t('Chính thức', 'Verified')}
                </span>
              </div>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200/60 transition-colors cursor-pointer"
            title={t('Đóng (Esc)', 'Close (Esc)')}
            aria-label={t('Đóng', 'Close')}
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {isLoading ? (
            <div className="py-20 flex flex-col items-center justify-center text-slate-400 space-y-3">
              <Loader2 className="w-7 h-7 animate-spin text-blue-600" />
              <p className="text-xs">{t('Đang truy xuất điều khoản chính sách...', 'Fetching policy clause...')}</p>
            </div>
          ) : errorMessage ? (
            <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs space-y-2">
              <div className="flex items-center space-x-2 font-bold text-rose-900">
                <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
                <span>{t('Không thể mở điều khoản', 'Unable to open clause')}</span>
              </div>
              <p className="leading-relaxed">{errorMessage}</p>
              <button
                type="button"
                onClick={() => setViewLanguage(viewLanguage)}
                className="mt-2 px-3 py-1 bg-white border border-rose-300 hover:bg-rose-100/50 text-rose-800 rounded-lg text-xs font-medium transition-colors cursor-pointer"
              >
                {t('Thử lại', 'Retry')}
              </button>
            </div>
          ) : activeClause ? (
            <>
              {/* Clause Identification Bar */}
              <div className="flex items-center justify-between pb-3 border-b border-slate-100 flex-wrap gap-2">
                <div className="flex items-center space-x-2">
                  <span className="px-2.5 py-1 rounded-md bg-blue-600 text-white font-mono text-xs font-bold tracking-wide shadow-xs">
                    {activeClause.clause_id}
                  </span>
                  {activeClause.rule_id && activeClause.rule_id !== activeClause.clause_id && (
                    <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 font-mono text-[11px] border border-slate-200">
                      {t('Quy tắc:', 'Rule:')} {activeClause.rule_id}
                    </span>
                  )}
                  <span className="px-2 py-0.5 rounded-md bg-indigo-50 text-indigo-700 text-[11px] font-medium uppercase border border-indigo-100">
                    {activeClause.topic}
                  </span>
                </div>

                {/* In-drawer language switch */}
                <div className="inline-flex rounded-lg border border-slate-200 p-0.5 bg-slate-50 text-xs">
                  <button
                    type="button"
                    onClick={() => setViewLanguage('vi')}
                    className={`px-2 py-0.5 rounded-md font-semibold transition-colors cursor-pointer ${
                      viewLanguage === 'vi'
                        ? 'bg-white text-blue-600 shadow-2xs'
                        : 'text-slate-500 hover:text-slate-700'
                    }`}
                  >
                    VI
                  </button>
                  <button
                    type="button"
                    onClick={() => setViewLanguage('en')}
                    className={`px-2 py-0.5 rounded-md font-semibold transition-colors cursor-pointer ${
                      viewLanguage === 'en'
                        ? 'bg-white text-blue-600 shadow-2xs'
                        : 'text-slate-500 hover:text-slate-700'
                    }`}
                  >
                    EN
                  </button>
                </div>
              </div>

              {/* Title & Validity Dates */}
              <div className="space-y-1.5">
                <h3 className="font-bold text-slate-900 text-base leading-snug">
                  {activeClause.title}
                </h3>
                <div className="flex items-center space-x-1.5 text-[11px] text-slate-400">
                  <Calendar className="w-3.5 h-3.5" />
                  <span>
                    {t('Thời gian hiệu lực:', 'Effective:')}{' '}
                    <strong className="text-slate-600 font-normal">
                      {new Date(activeClause.effective_from).toLocaleDateString()} —{' '}
                      {new Date(activeClause.effective_to).toLocaleDateString()}
                    </strong>
                  </span>
                </div>
              </div>

              {/* Text Content */}
              <div className="p-4 rounded-xl bg-slate-50/80 border border-slate-200/90 text-slate-800 text-xs sm:text-sm leading-relaxed whitespace-pre-wrap font-sans shadow-inner">
                {activeClause.text_content}
              </div>

              {/* Legal & Compliance note */}
              <div className="p-3 rounded-xl bg-blue-50/60 border border-blue-100 text-[11px] text-blue-900 leading-relaxed flex items-start space-x-2">
                <ShieldCheck className="w-4 h-4 text-blue-600 shrink-0 mt-0.5" />
                <span>
                  {t(
                    'Điều khoản này được lưu trữ bất biến và ký mã SHA-256 đối chiếu quy chế dịch vụ khách hàng DEMO-1.0.',
                    'This clause is stored immutably and verified against DEMO-1.0 customer service regulations.'
                  )}
                </span>
              </div>
            </>
          ) : null}

          {/* Referenced Clauses in Current Conversation (M3-03 History) */}
          {usedClauses.length > 0 && (
            <div className="pt-4 border-t border-slate-100 space-y-2">
              <div className="flex items-center space-x-1.5 text-xs font-bold text-slate-700">
                <History className="w-3.5 h-3.5 text-slate-400" />
                <span>{t('Điều khoản từng dùng trong hội thoại:', 'Clauses used in this conversation:')}</span>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {usedClauses.map((code) => {
                  const isActive = code === clauseId;
                  return (
                    <button
                      key={code}
                      type="button"
                      onClick={() => onSelectClause(code, policyVersion)}
                      className={`px-2.5 py-1 rounded-lg text-xs font-mono font-semibold transition-all cursor-pointer ${
                        isActive
                          ? 'bg-blue-600 text-white shadow-xs'
                          : 'bg-slate-100 hover:bg-slate-200 text-slate-700 border border-slate-200'
                      }`}
                    >
                      {code}
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="p-4 border-t border-slate-100 bg-slate-50 flex items-center justify-between">
          <span className="text-[11px] text-slate-400">
            {t('Truy xuất bảo mật qua máy chủ', 'Securely retrieved via server')}
          </span>
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-1.5 bg-slate-200 hover:bg-slate-300 text-slate-800 rounded-xl text-xs font-semibold transition-colors cursor-pointer"
          >
            {t('Đóng', 'Close')}
          </button>
        </div>
      </div>
    </div>
  );
};
