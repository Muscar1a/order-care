import React, { useState, useEffect } from 'react';
import {
  Headphones,
  CheckCircle2,
  Clock,
  FileText,
  Send,
  Loader2,
  RefreshCw,
  UserCheck,
} from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { supportApi } from '../../api';
import type { SupportCase } from '../../types';
import { StatusBadge } from '../common/StatusBadge';

export const AgentView: React.FC = () => {
  const { t } = useLanguage();

  const [cases, setCases] = useState<SupportCase[]>([]);
  const [selectedCase, setSelectedCase] = useState<SupportCase | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isUpdating, setIsUpdating] = useState(false);
  const [newNote, setNewNote] = useState('');
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const loadCases = async () => {
    try {
      setIsLoading(true);
      const list = await supportApi.listAgentSupportCases();
      setCases(list);
      if (list.length > 0 && (!selectedCase || !list.find((c) => c.case_id === selectedCase.case_id))) {
        setSelectedCase(list[0]);
      }
    } catch (err) {
      console.error('Failed to load support cases:', err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadCases();
  }, []);

  const handleAcknowledge = async () => {
    if (!selectedCase) return;
    try {
      setIsUpdating(true);
      const updated = await supportApi.updateSupportCase(
        selectedCase.case_id,
        'in_progress',
        selectedCase.notes ? `${selectedCase.notes}\n[Agent Acknowledged]` : '[Agent Acknowledged]'
      );
      setSelectedCase(updated);
      setSuccessMessage(t('Đã tiếp nhận hồ sơ thành công.', 'Case acknowledged.'));
      await loadCases();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : 'Lỗi cập nhật ca.');
    } finally {
      setIsUpdating(false);
    }
  };

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCase || !newNote.trim()) return;

    try {
      setIsUpdating(true);
      const updatedNotes = selectedCase.notes
        ? `${selectedCase.notes}\n[Note ${new Date().toLocaleTimeString()}]: ${newNote.trim()}`
        : `[Note ${new Date().toLocaleTimeString()}]: ${newNote.trim()}`;

      const updated = await supportApi.updateSupportCase(selectedCase.case_id, undefined, updatedNotes);
      setSelectedCase(updated);
      setNewNote('');
      setSuccessMessage(t('Đã thêm ghi chú nghiệp vụ.', 'Internal note added.'));
      await loadCases();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : 'Lỗi lưu ghi chú.');
    } finally {
      setIsUpdating(false);
    }
  };

  return (
    <div className="w-full max-w-screen-2xl 2xl:max-w-(--breakpoint-2xl) mx-auto px-4 sm:px-6 lg:px-8 py-6">
      {/* Header */}
      <div className="flex items-center justify-between pb-6">
        <div>
          <div className="flex items-center space-x-2">
            <div className="w-8 h-8 rounded-lg bg-emerald-600 text-white flex items-center justify-center shadow-xs">
              <Headphones className="w-5 h-5" />
            </div>
            <h1 className="text-xl font-bold text-slate-900">
              {t('Màn hình Nhân viên Hỗ trợ (Support Agent)', 'Support Agent Dashboard')}
            </h1>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            {t(
              'Theo dõi ca khiếu nại của khách hàng, đọc tóm tắt ngữ cảnh và ghi chú nghiệp vụ.',
              'Track customer support tickets, inspect issue summaries, and append internal progress notes.'
            )}
          </p>
        </div>

        <button
          onClick={loadCases}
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

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Cases List */}
        <div className="lg:col-span-5 bg-white rounded-2xl shadow-xs border border-slate-200 p-4">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100 mb-3">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-600">
              {t('Danh sách hồ sơ ca', 'Support Cases')}
            </span>
            <span className="text-xs font-mono bg-emerald-50 text-emerald-700 px-2 py-0.5 rounded-full font-bold">
              {cases.length}
            </span>
          </div>

          {isLoading ? (
            <div className="py-12 flex flex-col items-center justify-center space-y-2 text-slate-400">
              <Loader2 className="w-6 h-6 animate-spin text-emerald-600" />
              <span className="text-xs">{t('Đang tải danh sách ca...', 'Loading cases...')}</span>
            </div>
          ) : cases.length === 0 ? (
            <div className="py-12 text-center text-xs text-slate-400">
              {t('Hiện chưa có hồ sơ ca khiếu nại nào.', 'No open support cases.')}
            </div>
          ) : (
            <div className="space-y-2.5 max-h-[550px] overflow-y-auto pr-1">
              {cases.map((c) => {
                const isSelected = selectedCase?.case_id === c.case_id;
                return (
                  <div
                    key={c.case_id}
                    onClick={() => setSelectedCase(c)}
                    className={`p-3.5 rounded-xl border text-left cursor-pointer transition-all ${
                      isSelected
                        ? 'border-emerald-500 bg-emerald-50/30 shadow-xs'
                        : 'border-slate-200 hover:border-slate-300 bg-white'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="font-mono text-xs font-bold text-slate-900">{c.case_id}</span>
                      <StatusBadge status={c.status} />
                    </div>

                    <div className="text-xs font-semibold text-slate-700 capitalize mb-1">
                      {c.issue_type.replace(/_/g, ' ')}
                    </div>

                    <div className="text-[11px] text-slate-500 truncate mb-2">
                      {c.notes || t('(Chưa có ghi chú)', '(No notes)')}
                    </div>

                    <div className="flex items-center justify-between pt-2 border-t border-slate-100 text-[10px] text-slate-400">
                      <span>{t('Đơn:', 'Order:')} {c.order_id.substring(0, 14)}...</span>
                      <span>{new Date(c.created_at_utc).toLocaleDateString()}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Case Details & Notes */}
        <div className="lg:col-span-7 bg-white rounded-2xl shadow-xs border border-slate-200 p-6 space-y-6">
          {selectedCase ? (
            <>
              {/* Header */}
              <div className="flex items-start justify-between pb-4 border-b border-slate-100">
                <div>
                  <div className="flex items-center space-x-2">
                    <h2 className="text-lg font-bold text-slate-900 font-mono">{selectedCase.case_id}</h2>
                    <StatusBadge status={selectedCase.status} />
                  </div>
                  <div className="text-xs text-slate-500 mt-1">
                    {t('Ghi nhận lúc:', 'Logged at:')} {new Date(selectedCase.created_at_utc).toLocaleString()}
                  </div>
                </div>

                {selectedCase.status === 'open' && (
                  <button
                    onClick={handleAcknowledge}
                    disabled={isUpdating}
                    className="flex items-center space-x-1.5 px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-semibold shadow-xs transition-colors"
                  >
                    <UserCheck className="w-4 h-4" />
                    <span>{t('Tiếp nhận ca', 'Acknowledge')}</span>
                  </button>
                )}
              </div>

              {/* Case Metadata Grid */}
              <div className="grid grid-cols-2 gap-4 text-xs">
                <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 space-y-1">
                  <span className="text-slate-400 block">{t('Mã đơn hàng liên quan:', 'Linked Order:')}</span>
                  <span className="font-mono font-bold text-slate-800">{selectedCase.order_id}</span>
                </div>
                <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 space-y-1">
                  <span className="text-slate-400 block">{t('Phân loại sự vụ:', 'Issue Type:')}</span>
                  <span className="font-bold text-emerald-800 uppercase">{selectedCase.issue_type}</span>
                </div>
              </div>

              {/* Notes & History */}
              <div className="space-y-2">
                <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider">
                  {t('Lịch sử ghi chú nghiệp vụ:', 'Notes & Progression:')}
                </label>
                <div className="p-4 bg-slate-50 rounded-xl border border-slate-200 text-xs text-slate-800 leading-relaxed max-h-48 overflow-y-auto whitespace-pre-wrap font-mono">
                  {selectedCase.notes || t('(Chưa có ghi chú nào)', '(No notes recorded)')}
                </div>
              </div>

              {/* Append Note Form */}
              <form onSubmit={handleAddNote} className="space-y-3 pt-2 border-t border-slate-100">
                <label className="block text-xs font-bold text-slate-700">
                  {t('Thêm ghi chú tiến độ mới:', 'Add New Progress Note:')}
                </label>
                <div className="flex space-x-2">
                  <input
                    type="text"
                    value={newNote}
                    onChange={(e) => setNewNote(e.target.value)}
                    placeholder={t('Nhập ghi chú xử lý...', 'Enter update note...')}
                    className="flex-1 px-3.5 py-2 text-xs rounded-xl border border-slate-300 focus:outline-hidden focus:ring-2 focus:ring-emerald-500 transition-colors"
                    disabled={isUpdating}
                  />
                  <button
                    type="submit"
                    disabled={isUpdating || !newNote.trim()}
                    className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-semibold shadow-xs flex items-center space-x-1.5 transition-colors disabled:opacity-50"
                  >
                    <Send className="w-3.5 h-3.5" />
                    <span>{t('Lưu', 'Save')}</span>
                  </button>
                </div>
              </form>
            </>
          ) : (
            <div className="py-24 text-center text-slate-400 space-y-2">
              <Headphones className="w-8 h-8 mx-auto text-slate-300" />
              <div className="text-xs">{t('Chọn một ca hỗ trợ bên trái để xem chi tiết.', 'Select a case to inspect details.')}</div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
