import React, { useState, useEffect } from 'react';
import {
  ShieldAlert,
  CheckCircle2,
  XCircle,
  AlertCircle,
  FileText,
  DollarSign,
  Clock,
  RefreshCw,
  Send,
  Loader2,
  ExternalLink,
} from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { actionsApi, ordersApi } from '../../api';
import type { ActionRequest, Order } from '../../types';
import { StatusBadge } from '../common/StatusBadge';
import { CurrencyDisplay } from '../common/CurrencyDisplay';

export const ApproverView: React.FC = () => {
  const { t } = useLanguage();

  const [requests, setRequests] = useState<ActionRequest[]>([]);
  const [selectedRequest, setSelectedRequest] = useState<ActionRequest | null>(null);
  const [relatedOrder, setRelatedOrder] = useState<Order | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [decisionReason, setDecisionReason] = useState('');
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadRequests = async () => {
    try {
      setIsLoading(true);
      setErrorMessage(null);
      const list = await actionsApi.listApprovals();
      setRequests(list);
      if (list.length > 0 && (!selectedRequest || !list.find((r) => r.request_id === selectedRequest.request_id))) {
        setSelectedRequest(list[0]);
      }
    } catch (err: unknown) {
      setErrorMessage(err instanceof Error ? err.message : 'Lỗi tải danh sách phê duyệt.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadRequests();
  }, []);

  useEffect(() => {
    const loadOrder = async () => {
      if (!selectedRequest) {
        setRelatedOrder(null);
        return;
      }
      try {
        const o = await ordersApi.getOrder(selectedRequest.order_id);
        setRelatedOrder(o);
      } catch {
        setRelatedOrder(null);
      }
    };
    loadOrder();
  }, [selectedRequest]);

  const handleDecision = async (decision: 'approved' | 'rejected') => {
    if (!selectedRequest) return;
    if (!decisionReason.trim()) {
      setErrorMessage(t('Vui lòng nhập lý do phê duyệt hoặc từ chối.', 'Please provide a reason for the decision.'));
      return;
    }

    try {
      setIsSubmitting(true);
      setErrorMessage(null);
      await actionsApi.submitDecision(
        selectedRequest.request_id,
        decision,
        decisionReason.trim(),
        selectedRequest.version || 1
      );
      setSuccessMessage(
        t(
          `Đã ghi nhận quyết định '${decision === 'approved' ? 'Phê duyệt' : 'Từ chối'}' cho yêu cầu ${selectedRequest.request_id}.`,
          `Successfully recorded '${decision}' for request ${selectedRequest.request_id}.`
        )
      );
      setDecisionReason('');
      await loadRequests();
    } catch (err: unknown) {
      setErrorMessage(err instanceof Error ? err.message : 'Lỗi xử lý phê duyệt.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleExecute = async () => {
    if (!selectedRequest) return;
    try {
      setIsSubmitting(true);
      setErrorMessage(null);
      await actionsApi.executeAction(selectedRequest.request_id);
      setSuccessMessage(t('Đã thực thi thành công giao dịch hoàn tiền mô phỏng.', 'Successfully executed simulated refund.'));
      await loadRequests();
    } catch (err: unknown) {
      setErrorMessage(err instanceof Error ? err.message : 'Lỗi thực thi giao dịch.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="w-full max-w-screen-2xl 2xl:max-w-(--breakpoint-2xl) mx-auto px-4 sm:px-6 lg:px-8 py-6">
      {/* Page Title & Refresh */}
      <div className="flex items-center justify-between pb-6">
        <div>
          <div className="flex items-center space-x-2">
            <div className="w-8 h-8 rounded-lg bg-purple-600 text-white flex items-center justify-center shadow-xs">
              <ShieldAlert className="w-5 h-5" />
            </div>
            <h1 className="text-xl font-bold text-slate-900">
              {t('Màn hình Phê duyệt Tài chính (Approver)', 'Financial Approvals Review')}
            </h1>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            {t(
              'Cơ chế Human-in-the-Loop: Mọi khoản hoàn tiền hoặc hủy đơn nhạy cảm bắt buộc phải được người duyệt kiểm tra bằng chứng trước khi chi tiền.',
              'Human-in-the-Loop Safeguard: Financial actions require explicit approver sign-off with evidence verification.'
            )}
          </p>
        </div>

        <button
          onClick={loadRequests}
          disabled={isLoading}
          className="flex items-center space-x-1.5 px-3 py-2 bg-white border border-slate-200 rounded-xl text-xs font-semibold text-slate-700 hover:bg-slate-50 transition-colors shadow-2xs"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
          <span>{t('Làm mới', 'Reload')}</span>
        </button>
      </div>

      {successMessage && (
        <div className="mb-4 p-3 bg-emerald-50 border border-emerald-300 rounded-xl text-xs text-emerald-800 flex items-center justify-between">
          <span>{successMessage}</span>
          <button onClick={() => setSuccessMessage(null)} className="text-emerald-700 hover:text-emerald-900 font-bold">×</button>
        </div>
      )}

      {errorMessage && (
        <div className="mb-4 p-3 bg-rose-50 border border-rose-300 rounded-xl text-xs text-rose-800 flex items-center justify-between">
          <span>{errorMessage}</span>
          <button onClick={() => setErrorMessage(null)} className="text-rose-700 hover:text-rose-900 font-bold">×</button>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column: Filtered List of Requests */}
        <div className="lg:col-span-5 bg-white rounded-2xl shadow-xs border border-slate-200 p-4">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100 mb-3">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-600">
              {t('Yêu cầu cần thẩm định', 'Pending Requests')}
            </span>
            <span className="text-xs font-mono bg-purple-50 text-purple-700 px-2 py-0.5 rounded-full font-bold">
              {requests.length}
            </span>
          </div>

          {isLoading ? (
            <div className="py-12 flex flex-col items-center justify-center space-y-2 text-slate-400">
              <Loader2 className="w-6 h-6 animate-spin text-purple-600" />
              <span className="text-xs">{t('Đang tải danh sách...', 'Loading requests...')}</span>
            </div>
          ) : requests.length === 0 ? (
            <div className="py-12 text-center text-xs text-slate-400">
              {t('Hiện không có yêu cầu nào chờ phê duyệt.', 'No pending approval requests.')}
            </div>
          ) : (
            <div className="space-y-2.5 max-h-[550px] overflow-y-auto pr-1">
              {requests.map((req) => {
                const isSelected = selectedRequest?.request_id === req.request_id;
                return (
                  <div
                    key={req.request_id}
                    onClick={() => setSelectedRequest(req)}
                    className={`p-3.5 rounded-xl border text-left cursor-pointer transition-all ${
                      isSelected
                        ? 'border-purple-500 bg-purple-50/30 shadow-xs'
                        : 'border-slate-200 hover:border-slate-300 bg-white'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="font-mono text-xs font-bold text-slate-900">{req.request_id}</span>
                      <StatusBadge status={req.status} />
                    </div>

                    <div className="flex items-center justify-between text-xs text-slate-600 mb-2">
                      <span className="font-semibold uppercase tracking-wider text-purple-700 text-[11px]">
                        {req.action_type === 'cancel' ? t('Hủy đơn', 'Cancel') : t('Hoàn tiền', 'Refund')}
                      </span>
                      <CurrencyDisplay centavos={req.amount_centavos} />
                    </div>

                    <div className="text-[11px] text-slate-500 truncate mb-2">
                      <strong>{t('Lý do:', 'Reason:')}</strong> {req.reason}
                    </div>

                    <div className="flex items-center justify-between pt-2 border-t border-slate-100 text-[10px] text-slate-400">
                      <span>{t('Đơn:', 'Order:')} {req.order_id.substring(0, 14)}...</span>
                      <span>{new Date(req.created_at_utc).toLocaleDateString()}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Right Column: Detailed Proposal vs Evidence Diff */}
        <div className="lg:col-span-7 bg-white rounded-2xl shadow-xs border border-slate-200 p-6 space-y-6">
          {selectedRequest ? (
            <>
              {/* Request Header */}
              <div className="flex items-start justify-between pb-4 border-b border-slate-100">
                <div>
                  <div className="flex items-center space-x-2">
                    <h2 className="text-lg font-bold text-slate-900 font-mono">{selectedRequest.request_id}</h2>
                    <StatusBadge status={selectedRequest.status} />
                  </div>
                  <div className="text-xs text-slate-500 mt-1">
                    {t('Thời điểm tạo:', 'Created at:')} {new Date(selectedRequest.created_at_utc).toLocaleString()}
                  </div>
                </div>
                <div className="text-right">
                  <span className="text-xs text-slate-500 block">{t('Số tiền đề xuất', 'Proposed Amount')}</span>
                  <CurrencyDisplay centavos={selectedRequest.amount_centavos} className="text-xl text-purple-700 font-extrabold" />
                </div>
              </div>

              {/* Proposal vs Evidence Comparison Grid */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {/* Proposal Side */}
                <div className="p-4 rounded-xl bg-purple-50/50 border border-purple-200 space-y-2.5">
                  <span className="text-xs font-bold uppercase tracking-wider text-purple-900 block">
                    {t('Đề xuất của khách hàng', 'Customer Proposal')}
                  </span>
                  <div className="text-xs space-y-1">
                    <span className="text-slate-500 block">{t('Thao tác yêu cầu:', 'Requested Action:')}</span>
                    <strong className="text-slate-900 uppercase font-semibold">{selectedRequest.action_type}</strong>
                  </div>
                  <div className="text-xs space-y-1">
                    <span className="text-slate-500 block">{t('Lý do yêu cầu:', 'Stated Reason:')}</span>
                    <p className="p-2 bg-white rounded-lg border border-purple-100 text-slate-800 italic">
                      "{selectedRequest.reason}"
                    </p>
                  </div>
                  <div className="text-xs space-y-1">
                    <span className="text-slate-500 block">{t('Điều khoản trích dẫn:', 'Cited Clause:')}</span>
                    <span className="font-mono font-semibold text-purple-700">{selectedRequest.policy_clause_id} ({selectedRequest.policy_version})</span>
                  </div>
                </div>

                {/* Evidence Side (Live Order State) */}
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2.5">
                  <span className="text-xs font-bold uppercase tracking-wider text-slate-800 block">
                    {t('Bằng chứng thực tế trên đơn', 'Order Evidence Diff')}
                  </span>
                  {relatedOrder ? (
                    <div className="text-xs space-y-2">
                      <div className="flex justify-between">
                        <span className="text-slate-500">{t('Trạng thái đơn:', 'Order Status:')}</span>
                        <StatusBadge status={relatedOrder.order_status} />
                      </div>
                      <div className="flex justify-between">
                        <span className="text-slate-500">{t('Khách hàng ID:', 'Customer ID:')}</span>
                        <span className="font-mono text-slate-700">
                          {relatedOrder.customer_id ? `${relatedOrder.customer_id.substring(0, 16)}...` : '-'}
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-slate-500">{t('Nguồn dữ liệu:', 'Data Source:')}</span>
                        <span className="font-mono text-slate-700">{relatedOrder.source_type || 'raw'}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-slate-500">{t('Ngày mua:', 'Purchase Date:')}</span>
                        <span className="text-slate-700">{new Date(relatedOrder.order_purchase_timestamp).toLocaleDateString()}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-slate-500">{t('Hạn giao dự kiến:', 'Est. Delivery:')}</span>
                        <span className="text-slate-700">{new Date(relatedOrder.order_estimated_delivery_date).toLocaleDateString()}</span>
                      </div>
                    </div>
                  ) : (
                    <div className="py-4 text-center text-xs text-slate-400">
                      {t('Đang truy vấn dữ liệu đơn hàng...', 'Querying order state...')}
                    </div>
                  )}
                </div>
              </div>

              {/* Decision Section */}
              {selectedRequest.status === 'pending_approval' || selectedRequest.status === 'pending' ? (
                <div className="pt-4 border-t border-slate-100 space-y-4">
                  <label className="block text-xs font-bold text-slate-700">
                    {t('Lý do quyết định (Bắt buộc):', 'Decision Reason (Required):')}
                  </label>
                  <textarea
                    rows={3}
                    value={decisionReason}
                    onChange={(e) => setDecisionReason(e.target.value)}
                    placeholder={t('Nhập căn cứ phê duyệt hoặc từ chối...', 'Explain decision rationale...')}
                    className="w-full p-3 text-xs rounded-xl border border-slate-300 focus:outline-hidden focus:ring-2 focus:ring-purple-500 transition-colors"
                  />

                  <div className="flex items-center space-x-3">
                    <button
                      onClick={() => handleDecision('approved')}
                      disabled={isSubmitting}
                      className="flex-1 py-2.5 px-4 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-bold shadow-xs flex items-center justify-center space-x-2 transition-colors disabled:opacity-50"
                    >
                      <CheckCircle2 className="w-4 h-4" />
                      <span>{t('Đồng ý phê duyệt (Approve)', 'Approve Action')}</span>
                    </button>

                    <button
                      onClick={() => handleDecision('rejected')}
                      disabled={isSubmitting}
                      className="flex-1 py-2.5 px-4 bg-rose-600 hover:bg-rose-700 text-white rounded-xl text-xs font-bold shadow-xs flex items-center justify-center space-x-2 transition-colors disabled:opacity-50"
                    >
                      <XCircle className="w-4 h-4" />
                      <span>{t('Từ chối đề nghị (Reject)', 'Reject Action')}</span>
                    </button>
                  </div>
                </div>
              ) : selectedRequest.status === 'approved' ? (
                <div className="pt-4 border-t border-slate-100 p-4 rounded-xl bg-emerald-50 border border-emerald-200 space-y-3">
                  <div className="flex items-center space-x-2 text-emerald-800">
                    <CheckCircle2 className="w-5 h-5 text-emerald-600" />
                    <span className="font-bold text-sm">
                      {t('Yêu cầu đã được phê duyệt hợp lệ!', 'Request Approved!')}
                    </span>
                  </div>
                  <p className="text-xs text-emerald-700 leading-relaxed">
                    {t(
                      'Bằng chứng và đề xuất đã được thẩm định. Bạn có thể kích hoạt tiến trình thực thi giao dịch hoàn tiền mô phỏng.',
                      'All evidence is verified. You can now execute the simulated refund transaction.'
                    )}
                  </p>
                  <button
                    onClick={handleExecute}
                    disabled={isSubmitting}
                    className="py-2.5 px-4 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-bold shadow-xs flex items-center justify-center space-x-2 transition-colors"
                  >
                    <DollarSign className="w-4 h-4" />
                    <span>{t('Thực thi hoàn tiền mô phỏng (Execute Refund)', 'Execute Simulated Refund')}</span>
                  </button>
                </div>
              ) : (
                <div className="pt-4 border-t border-slate-100 p-3 bg-slate-50 rounded-xl text-xs text-slate-500">
                  {t('Hồ sơ đã được xử lý xong.', 'This request has been finalized.')}
                </div>
              )}
            </>
          ) : (
            <div className="py-24 text-center text-slate-400 space-y-2">
              <ShieldAlert className="w-8 h-8 mx-auto text-slate-300" />
              <div className="text-xs">{t('Chọn một yêu cầu bên trái để xem đối chiếu.', 'Select a request to inspect evidence.')}</div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
