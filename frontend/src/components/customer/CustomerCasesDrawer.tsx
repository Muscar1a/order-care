import React, { useEffect, useState } from 'react';
import {
  FileText,
  X,
  RefreshCw,
  Clock,
  ArrowRight,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  HelpCircle,
  Loader2,
  Package,
  Layers,
  Trash2,
} from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { supportApi, actionsApi } from '../../api';
import type { SupportCase, ActionRequest } from '../../types';
import { StatusBadge } from '../common/StatusBadge';
import { CurrencyDisplay } from '../common/CurrencyDisplay';

interface CustomerCasesDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  onSelectOrder?: (orderId: string) => void;
}

export const CustomerCasesDrawer: React.FC<CustomerCasesDrawerProps> = ({
  isOpen,
  onClose,
  onSelectOrder,
}) => {
  const { t } = useLanguage();

  const [supportCases, setSupportCases] = useState<SupportCase[]>([]);
  const [actionRequests, setActionRequests] = useState<ActionRequest[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isWithdrawing, setIsWithdrawing] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'all' | 'actions' | 'support'>('all');
  const [feedbackMessage, setFeedbackMessage] = useState<string | null>(null);

  const loadData = async () => {
    try {
      setIsLoading(true);
      setFeedbackMessage(null);
      const [cases, requests] = await Promise.all([
        supportApi.listCustomerSupportCases().catch(() => []),
        actionsApi.listCustomerActionRequests().catch(() => []),
      ]);
      setSupportCases(cases);
      setActionRequests(requests);
    } catch {
      // Keep existing data on transient error
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      loadData();
    }
  }, [isOpen]);

  // Handle withdrawing a pending action request
  const handleWithdraw = async (requestId: string) => {
    if (!window.confirm(t('Bạn có chắc chắn muốn rút lại yêu cầu này?', 'Are you sure you want to withdraw this request?'))) {
      return;
    }
    try {
      setIsWithdrawing(requestId);
      await actionsApi.withdrawRequest(requestId);
      setFeedbackMessage(t('Đã rút lại yêu cầu thành công.', 'Request withdrawn successfully.'));
      await loadData();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : 'Lỗi rút yêu cầu');
    } finally {
      setIsWithdrawing(null);
    }
  };

  if (!isOpen) return null;

  const totalCount = supportCases.length + actionRequests.length;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/60 backdrop-blur-xs transition-opacity animate-in fade-in"
      role="dialog"
      aria-modal="true"
      aria-label={t('Theo dõi hồ sơ & yêu cầu xử lý', 'Track Support Cases & Requests')}
    >
      {/* Backdrop */}
      <div className="fixed inset-0" onClick={onClose} aria-hidden="true" />

      {/* Drawer */}
      <div className="relative z-10 w-full max-w-md bg-white h-full shadow-2xl border-l border-slate-200 flex flex-col overflow-hidden animate-in slide-in-from-right duration-200">
        {/* Header */}
        <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/70">
          <div className="flex items-center space-x-2.5">
            <div className="w-8 h-8 rounded-lg bg-indigo-100 text-indigo-700 flex items-center justify-center shrink-0">
              <FileText className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-slate-900">
                {t('Theo dõi hồ sơ xử lý (M3-05)', 'My Cases & Requests')}
              </h2>
              <p className="text-[11px] text-slate-500 font-mono">
                {totalCount} {t('hồ sơ đã ghi nhận trên máy chủ', 'cases recorded on server')}
              </p>
            </div>
          </div>

          <div className="flex items-center space-x-1">
            <button
              type="button"
              onClick={loadData}
              disabled={isLoading}
              className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200/60 transition-colors"
              title={t('Làm mới danh sách', 'Refresh')}
            >
              <RefreshCw className={`w-4 h-4 ${isLoading ? 'animate-spin' : ''}`} />
            </button>
            <button
              type="button"
              onClick={onClose}
              className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200/60 transition-colors"
              title={t('Đóng', 'Close')}
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Tab Filters */}
        <div className="px-5 pt-3 pb-2 border-b border-slate-100 flex items-center space-x-1 text-xs">
          <button
            type="button"
            onClick={() => setActiveTab('all')}
            className={`px-3 py-1 rounded-lg font-medium transition-colors cursor-pointer ${
              activeTab === 'all'
                ? 'bg-indigo-50 text-indigo-700 font-semibold'
                : 'text-slate-500 hover:text-slate-700'
            }`}
          >
            {t('Tất cả', 'All')} ({totalCount})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('actions')}
            className={`px-3 py-1 rounded-lg font-medium transition-colors cursor-pointer ${
              activeTab === 'actions'
                ? 'bg-amber-50 text-amber-800 font-semibold'
                : 'text-slate-500 hover:text-slate-700'
            }`}
          >
            {t('Hủy / Hoàn tiền', 'Action Requests')} ({actionRequests.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('support')}
            className={`px-3 py-1 rounded-lg font-medium transition-colors cursor-pointer ${
              activeTab === 'support'
                ? 'bg-blue-50 text-blue-700 font-semibold'
                : 'text-slate-500 hover:text-slate-700'
            }`}
          >
            {t('Khiếu nại / Giao trễ', 'Support Cases')} ({supportCases.length})
          </button>
        </div>

        {/* Feedback alert */}
        {feedbackMessage && (
          <div className="mx-4 mt-2 p-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center justify-between">
            <span>{feedbackMessage}</span>
            <button onClick={() => setFeedbackMessage(null)} className="text-emerald-600 font-bold">×</button>
          </div>
        )}

        {/* List Content */}
        <div className="flex-1 overflow-y-auto p-4 space-y-3">
          {isLoading ? (
            <div className="py-20 flex flex-col items-center justify-center text-slate-400 space-y-2">
              <Loader2 className="w-6 h-6 animate-spin text-indigo-600" />
              <span className="text-xs">{t('Đang tải hồ sơ từ máy chủ...', 'Loading cases from server...')}</span>
            </div>
          ) : totalCount === 0 ? (
            <div className="py-20 text-center text-slate-400 space-y-2">
              <Package className="w-8 h-8 mx-auto text-slate-300" />
              <p className="text-xs font-medium text-slate-600">
                {t('Bạn chưa có hồ sơ khiếu nại hay yêu cầu nào.', 'No support cases or action requests yet.')}
              </p>
              <p className="text-[11px] text-slate-400 max-w-xs mx-auto">
                {t(
                  'Mọi yêu cầu hủy đơn, hoàn tiền hoặc báo giao trễ sẽ được lưu trữ vĩnh viễn tại đây để theo dõi.',
                  'All cancellation, refund, or late delivery requests will be preserved here across sessions.'
                )}
              </p>
            </div>
          ) : (
            <>
              {/* Action Requests Section */}
              {(activeTab === 'all' || activeTab === 'actions') && actionRequests.map((req) => (
                <div
                  key={req.request_id}
                  className="p-3.5 rounded-xl border border-amber-200 bg-amber-50/30 text-xs space-y-2"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-bold text-amber-950">{req.request_id}</span>
                    <StatusBadge status={req.status} />
                  </div>

                  <div className="flex items-center justify-between text-slate-600">
                    <span className="uppercase font-semibold text-amber-800">
                      {req.action_type === 'cancel' ? t('Yêu cầu hủy đơn', 'Cancellation') : t('Đề nghị hoàn tiền', 'Refund')}
                    </span>
                    <CurrencyDisplay centavos={req.amount_centavos} className="font-bold text-slate-900" />
                  </div>

                  <div className="text-[11px] text-slate-500">
                    <span className="text-slate-400">{t('Đơn:', 'Order:')} </span>
                    <button
                      type="button"
                      onClick={() => {
                        onSelectOrder?.(req.order_id);
                        onClose();
                      }}
                      className="font-mono text-blue-600 underline font-semibold cursor-pointer"
                    >
                      {req.order_id}
                    </button>
                  </div>

                  {/* Next Step Guidance */}
                  <div className="p-2 rounded-lg bg-white/80 border border-amber-200/80 text-[11px] text-slate-700 leading-snug">
                    <span className="font-semibold text-amber-900">{t('Bước tiếp theo:', 'Next Step:')} </span>
                    {req.status === 'pending_approval' && t('Đang chờ Người duyệt thẩm định hồ sơ (Tối đa 24 giờ).', 'Awaiting approver review (SLA 24 hours).')}
                    {req.status === 'approved' && t('Đã được duyệt — Giao dịch hoàn tiền mô phỏng đang chờ thực thi.', 'Approved — Awaiting simulated financial refund execution.')}
                    {req.status === 'rejected' && t('Đề nghị đã bị từ chối thẩm định.', 'Request rejected by reviewer.')}
                    {req.status === 'withdrawn' && t('Yêu cầu đã được bạn rút lại.', 'Request withdrawn by customer.')}
                    {req.status === 'expired' && t('Yêu cầu đã hết hạn duyệt.', 'Approval window expired.')}
                  </div>

                  {/* Withdraw button for pending requests */}
                  {req.status === 'pending_approval' && (
                    <div className="pt-1 flex justify-end">
                      <button
                        type="button"
                        onClick={() => handleWithdraw(req.request_id)}
                        disabled={isWithdrawing === req.request_id}
                        className="inline-flex items-center space-x-1 px-2.5 py-1 bg-white border border-rose-300 hover:bg-rose-50 text-rose-700 rounded-lg text-[11px] font-semibold transition-colors cursor-pointer"
                      >
                        {isWithdrawing === req.request_id ? (
                          <Loader2 className="w-3 h-3 animate-spin" />
                        ) : (
                          <Trash2 className="w-3 h-3" />
                        )}
                        <span>{t('Rút yêu cầu', 'Withdraw')}</span>
                      </button>
                    </div>
                  )}
                </div>
              ))}

              {/* Support Cases Section */}
              {(activeTab === 'all' || activeTab === 'support') && supportCases.map((cs) => (
                <div
                  key={cs.case_id}
                  className="p-3.5 rounded-xl border border-blue-200 bg-blue-50/30 text-xs space-y-2"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-bold text-blue-950">{cs.case_id}</span>
                    <StatusBadge status={cs.status} />
                  </div>

                  <div className="text-slate-600">
                    <span className="font-semibold text-blue-900 block">
                      {cs.issue_type === 'late_delivery'
                        ? t('Khiếu nại giao trễ hạn', 'Late Delivery Dispute')
                        : cs.issue_type === 'delivered_not_received'
                        ? t('Báo nhận chưa được hàng', 'Not Received Dispute')
                        : cs.issue_type}
                    </span>
                  </div>

                  <div className="text-[11px] text-slate-500">
                    <span className="text-slate-400">{t('Đơn:', 'Order:')} </span>
                    <button
                      type="button"
                      onClick={() => {
                        onSelectOrder?.(cs.order_id);
                        onClose();
                      }}
                      className="font-mono text-blue-600 underline font-semibold cursor-pointer"
                    >
                      {cs.order_id}
                    </button>
                  </div>

                  {/* Next Step Guidance */}
                  <div className="p-2 rounded-lg bg-white/80 border border-blue-200/80 text-[11px] text-slate-700 leading-snug">
                    <span className="font-semibold text-blue-900">{t('Bước tiếp theo:', 'Next Step:')} </span>
                    {cs.status === 'open' && t('Hồ sơ đang nằm trong hàng đợi chờ nhân viên tiếp nhận.', 'Queued for support agent assignment.')}
                    {cs.status === 'in_progress' && t('Nhân viên hỗ trợ đang tiến hành kiểm tra với đơn vị vận chuyển.', 'Agent is currently investigating with carrier.')}
                    {cs.status === 'waiting_customer' && t('Đang chờ phản hồi thêm thông tin từ khách hàng.', 'Waiting for additional customer info.')}
                    {cs.status === 'resolved' && t('Hồ sơ đã được xử lý thỏa đáng.', 'Case resolved successfully.')}
                  </div>
                </div>
              ))}
            </>
          )}
        </div>

        {/* Footer */}
        <div className="p-4 border-t border-slate-100 bg-slate-50 flex items-center justify-between">
          <span className="text-[11px] text-slate-400">
            {t('Dữ liệu lưu trữ bất biến sau tải lại trang', 'Persisted across reloads')}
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
