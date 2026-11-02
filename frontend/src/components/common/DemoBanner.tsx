import React from 'react';
import { AlertTriangle, ShieldCheck } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';

export const DemoBanner: React.FC = () => {
  const { t } = useLanguage();

  return (
    <aside aria-label={t('Chế độ trình diễn', 'Demo Mode')} className="bg-amber-500/10 border-b border-amber-500/20 px-4 py-2 text-xs text-amber-900 font-medium flex items-center justify-between">
      <div className="flex items-center space-x-2 mx-auto">
        <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
        <span>
          <strong className="font-semibold uppercase tracking-wider text-amber-700 mr-1.5">
            {t('Trình diễn', 'Demo Environment')}:
          </strong>
          {t(
            'Mọi giao dịch và thao tác tài chính đều là mô phỏng. Dữ liệu đối chiếu bảo đảm an toàn trên máy chủ.',
            'All transactions and financial operations are simulated. Data verification is strictly enforced on server.'
          )}
        </span>
      </div>
      <div className="hidden md:flex items-center space-x-1 text-amber-700/80 text-[11px]">
        <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
        <span>Order Care v1.0 • PRD P0 Ready</span>
      </div>
    </aside>
  );
};
