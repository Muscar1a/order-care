import React, { useState, useEffect } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Loader2,
  X,
  Clock,
  ShieldCheck,
  FileText,
  Copy,
  Check,
} from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import type { ActionQuote } from '../../types';
import { CurrencyDisplay } from '../common/CurrencyDisplay';

interface ActionQuoteCardProps {
  quote: ActionQuote;
  onConfirm: () => Promise<void>;
  onDismiss: () => void;
  onOpenClause: (clauseId: string, version?: string) => void;
  isConfirming: boolean;
}

export const ActionQuoteCard: React.FC<ActionQuoteCardProps> = ({
  quote,
  onConfirm,
  onDismiss,
  onOpenClause,
  isConfirming,
}) => {
  const { t } = useLanguage();
  const [copiedOrderId, setCopiedOrderId] = useState(false);

  // 15-minute countdown timer (PRD §8.2, POL-01)
  const [secondsRemaining, setSecondsRemaining] = useState(900);

  useEffect(() => {
    const timer = setInterval(() => {
      setSecondsRemaining((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  const formatCountdown = (secs: number) => {
    const mins = Math.floor(secs / 60);
    const s = secs % 60;
    return `${mins}:${s < 10 ? '0' : ''}${s}`;
  };

  const handleCopyOrder = () => {
    navigator.clipboard.writeText(quote.order_id);
    setCopiedOrderId(true);
    setTimeout(() => setCopiedOrderId(false), 2000);
  };

  const isExpired = secondsRemaining <= 0;

  return (
    <div
      className="mx-4 mb-3 p-4 rounded-2xl bg-gradient-to-r from-amber-50 via-orange-50 to-amber-50 border border-amber-300 shadow-md animate-in fade-in slide-in-from-bottom-2"
      role="region"
      aria-label={t('Thẻ đề nghị thao tác tài chính tạm thời', 'Temporary Financial Action Quote')}
    >
      {/* Header */}
      <div className="flex items-center justify-between pb-2.5 border-b border-amber-200/80 gap-2">
        <div className="flex items-center space-x-2">
          <div className="w-7 h-7 rounded-lg bg-amber-500 text-white flex items-center justify-center shrink-0 shadow-2xs">
            <AlertTriangle className="w-4 h-4" />
          </div>
          <div>
            <h4 className="font-bold text-xs uppercase tracking-wider text-amber-950">
              {t('Đề nghị thao tác tài chính tạm thời', 'Financial Action Quote')}
            </h4>
            <span className="text-[10px] text-amber-700 font-medium">
              {t('Yêu cầu xác nhận từ khách hàng — Chưa trừ tiền máy chủ', 'Customer Confirmation Required — Safe')}
            </span>
          </div>
        </div>

        <div className="flex items-center space-x-2 shrink-0">
          {/* 15m expiration countdown */}
          <div
            className={`inline-flex items-center space-x-1 px-2 py-0.5 rounded-full text-[11px] font-mono font-semibold ${
              isExpired
                ? 'bg-rose-100 text-rose-800 border border-rose-300'
                : 'bg-amber-200/80 text-amber-900 border border-amber-300'
            }`}
            title={t('Thời hạn hiệu lực của mã xác nhận đề nghị (15 phút)', 'Quote confirmation valid for 15 minutes')}
          >
            <Clock className="w-3 h-3" />
            <span>{isExpired ? t('Hết hạn', 'Expired') : formatCountdown(secondsRemaining)}</span>
          </div>

          <span className="text-[11px] font-mono font-bold bg-amber-600 text-white px-2 py-0.5 rounded-md uppercase">
            {quote.action_type === 'cancel' ? t('Hủy đơn', 'Cancel') : t('Hoàn tiền', 'Refund')}
          </span>
        </div>
      </div>

      {/* Grid: Order, Amount, Policy, Impact */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 py-3 text-xs">
        {/* Left: Order ID & Amount */}
        <div className="space-y-2 bg-white/70 p-2.5 rounded-xl border border-amber-200/70">
          <div className="flex items-center justify-between">
            <span className="text-amber-800/80 text-[11px]">{t('Mã đơn áp dụng:', 'Target Order:')}</span>
            <div className="flex items-center space-x-1">
              <span className="font-mono text-slate-800 font-bold truncate max-w-[150px]">
                {quote.order_id}
              </span>
              <button
                type="button"
                onClick={handleCopyOrder}
                className="p-0.5 text-slate-400 hover:text-blue-600 cursor-pointer"
                title={t('Sao chép mã đơn', 'Copy order ID')}
              >
                {copiedOrderId ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3" />}
              </button>
            </div>
          </div>

          <div className="flex items-center justify-between pt-1 border-t border-amber-100">
            <span className="text-amber-800/80 text-[11px] font-medium">{t('Số tiền đề xuất:', 'Amount:')}</span>
            <CurrencyDisplay
              centavos={quote.amount_centavos}
              className="text-sm font-extrabold text-amber-950"
            />
          </div>
        </div>

        {/* Right: Policy clause basis & Reason */}
        <div className="space-y-1.5 bg-white/70 p-2.5 rounded-xl border border-amber-200/70">
          <div className="flex items-center justify-between">
            <span className="text-amber-800/80 text-[11px]">{t('Căn cứ điều khoản:', 'Policy Basis:')}</span>
            <button
              type="button"
              onClick={() => onOpenClause(quote.policy_clause_id, quote.policy_version)}
              className="font-mono text-blue-700 underline font-semibold hover:text-blue-900 cursor-pointer"
              title={t('Nhấn để xem văn bản điều khoản', 'Click to read clause')}
            >
              {quote.policy_clause_id} ({quote.policy_version})
            </button>
          </div>

          <div className="text-[11px] text-amber-900 leading-snug">
            <span className="text-amber-700/80 block text-[10px] uppercase font-semibold">
              {t('Lý do nghiệp vụ:', 'Reason:')}
            </span>
            <span className="italic">{quote.reason}</span>
          </div>
        </div>
      </div>

      {/* Business Impact Disclaimer */}
      <div className="mb-3 p-2 rounded-lg bg-amber-100/60 border border-amber-200 text-[11px] text-amber-900 leading-relaxed flex items-start space-x-1.5">
        <ShieldCheck className="w-3.5 h-3.5 text-amber-700 shrink-0 mt-0.5" />
        <span>
          {quote.action_type === 'cancel'
            ? t(
                'Tác động: Đơn hàng sẽ lập tức chuyển sang trạng thái chờ duyệt hủy. Tiền thanh toán sẽ được hoàn về sau khi người duyệt phê duyệt.',
                'Impact: Order will enter pending approval state. Funds will be refunded once approved by reviewer.'
              )
            : t(
                'Tác động: Khoản hoàn tiền mô phỏng sẽ gửi tới người duyệt. Tổng tiền hoàn bảo đảm không vượt quá số tiền thực nhận.',
                'Impact: Simulated refund proposal will be reviewed. Cumulative refunds cannot exceed captured funds.'
              )}
        </span>
      </div>

      {/* Actions: Confirm (Direct to Server) vs Dismiss */}
      <div className="flex items-center space-x-2">
        <button
          type="button"
          onClick={onConfirm}
          disabled={isConfirming || isExpired}
          className="flex-1 py-2 px-4 bg-amber-600 hover:bg-amber-700 disabled:bg-slate-300 text-white rounded-xl text-xs font-bold shadow-xs flex items-center justify-center space-x-2 transition-all cursor-pointer disabled:cursor-not-allowed"
        >
          {isConfirming ? (
            <>
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
              <span>{t('Đang gửi trực tiếp tới máy chủ...', 'Submitting to server...')}</span>
            </>
          ) : (
            <>
              <span>{t('Xác nhận đề nghị (Gửi máy chủ)', 'Confirm Proposal (Direct to Server)')}</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </>
          )}
        </button>

        <button
          type="button"
          onClick={onDismiss}
          disabled={isConfirming}
          className="py-2 px-3.5 bg-white border border-amber-300 hover:bg-amber-100/50 text-amber-900 rounded-xl text-xs font-semibold transition-colors cursor-pointer"
        >
          {t('Từ chối', 'Dismiss')}
        </button>
      </div>
    </div>
  );
};
