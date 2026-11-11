import React, { useState, useEffect } from 'react';
import {
  Activity,
  CheckCircle2,
  AlertTriangle,
  Server,
  Zap,
  Clock,
  ShieldCheck,
  RefreshCw,
  Cpu,
} from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { systemApi, actionsApi, supportApi } from '../../api';

export const OpsView: React.FC = () => {
  const { t } = useLanguage();

  const [systemOk, setSystemOk] = useState<boolean | null>(null);
  const [totalCases, setTotalCases] = useState<number>(0);
  const [totalApprovals, setTotalApprovals] = useState<number>(0);
  const [isLoading, setIsLoading] = useState(true);

  const checkHealth = async () => {
    try {
      setIsLoading(true);
      const res = await systemApi.getStatus();
      setSystemOk(res.status === 'ok');

      const cases = await supportApi.listAgentSupportCases().catch(() => []);
      setTotalCases(cases.length);

      const approvals = await actionsApi.listApprovals().catch(() => []);
      setTotalApprovals(approvals.length);
    } catch {
      setSystemOk(false);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    checkHealth();
  }, []);

  return (
    <div className="w-full max-w-screen-2xl 2xl:max-w-(--breakpoint-2xl) mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between pb-4 border-b border-slate-200">
        <div className="flex items-center space-x-2">
          <div className="w-8 h-8 rounded-lg bg-amber-600 text-white flex items-center justify-center shadow-xs">
            <Activity className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-900">
              {t('Bảng điều khiển Vận hành & Giám sát (Ops)', 'Operations & Telemetry Dashboard')}
            </h1>
            <p className="text-xs text-slate-500">PRD §11.2, §11.4, NFR-01, NFR-02, NFR-06</p>
          </div>
        </div>

        <button
          onClick={checkHealth}
          disabled={isLoading}
          className="flex items-center space-x-1.5 px-3 py-1.5 bg-white border border-slate-200 rounded-xl text-xs font-semibold text-slate-700 hover:bg-slate-50 transition-colors shadow-2xs"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
          <span>{t('Kiểm tra sức khỏe', 'Check Health')}</span>
        </button>
      </div>

      {/* KPI Cards Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* System Health */}
        <div className="p-4 rounded-2xl bg-white border border-slate-200 shadow-xs space-y-2">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>{t('Trạng thái hệ thống', 'System Health')}</span>
            <Server className="w-4 h-4 text-slate-400" />
          </div>
          <div className="flex items-center space-x-2">
            {systemOk ? (
              <>
                <CheckCircle2 className="w-5 h-5 text-emerald-600" />
                <span className="font-bold text-slate-900 text-base">Operational</span>
              </>
            ) : (
              <>
                <AlertTriangle className="w-5 h-5 text-rose-600" />
                <span className="font-bold text-rose-700 text-base">Degraded / Offline</span>
              </>
            )}
          </div>
          <div className="text-[11px] text-slate-400 font-mono">GET /system/status</div>
        </div>

        {/* Total Support Cases */}
        <div className="p-4 rounded-2xl bg-white border border-slate-200 shadow-xs space-y-2">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>{t('Hồ sơ khiếu nại', 'Support Cases')}</span>
            <Activity className="w-4 h-4 text-emerald-500" />
          </div>
          <div className="font-extrabold text-2xl text-slate-900">{totalCases}</div>
          <div className="text-[11px] text-slate-400">{t('Tổng số ca đã ghi nhận', 'Total logged tickets')}</div>
        </div>

        {/* Pending Approvals */}
        <div className="p-4 rounded-2xl bg-white border border-slate-200 shadow-xs space-y-2">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>{t('Yêu cầu tài chính', 'Pending Approvals')}</span>
            <ShieldCheck className="w-4 h-4 text-purple-500" />
          </div>
          <div className="font-extrabold text-2xl text-purple-700">{totalApprovals}</div>
          <div className="text-[11px] text-slate-400">{t('Đang chờ thẩm định HITL', 'Awaiting human review')}</div>
        </div>

        {/* Latency Benchmark */}
        <div className="p-4 rounded-2xl bg-white border border-slate-200 shadow-xs space-y-2">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>{t('Độ trễ trung bình', 'P95 Target')}</span>
            <Clock className="w-4 h-4 text-blue-500" />
          </div>
          <div className="font-extrabold text-2xl text-blue-700">&lt; 15s</div>
          <div className="text-[11px] text-slate-400">{t('Hạn cứng lượt: 30s', 'Hard turn timeout: 30s')}</div>
        </div>
      </div>

      {/* Constraints & Governance Matrix */}
      <div className="bg-white rounded-2xl shadow-xs border border-slate-200 p-6 space-y-4">
        <h2 className="text-sm font-bold uppercase tracking-wider text-slate-800">
          {t('Chỉ số kiểm soát tác tử — Giới hạn cứng một lượt (FR-18)', 'Turn Limits & Guardrails (FR-18)')}
        </h2>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          {[
            { label: 'Max Model Calls', value: '6 calls' },
            { label: 'Max Tool Calls', value: '8 calls' },
            { label: 'Timeout', value: '30.0s' },
            { label: 'Max In Tokens', value: '12,000' },
            { label: 'Max Out Tokens', value: '2,000' },
            { label: 'Max Message Len', value: '4,000 chars' },
          ].map((item, idx) => (
            <div key={idx} className="p-3 bg-slate-50 rounded-xl border border-slate-200 text-center">
              <span className="text-[11px] text-slate-500 block truncate">{item.label}</span>
              <strong className="text-sm font-bold text-slate-900 font-mono mt-0.5 block">{item.value}</strong>
            </div>
          ))}
        </div>
      </div>

      {/* Telemetry Architecture Overview */}
      <div className="bg-slate-900 text-white rounded-2xl p-6 shadow-md space-y-3">
        <div className="flex items-center space-x-2 text-amber-400">
          <Cpu className="w-5 h-5" />
          <h2 className="text-sm font-bold uppercase tracking-wider">
            {t('Kiến trúc cách ly & Nhật ký kiểm toán (M2-11, FR-20)', 'Audit Tracing & Token Governance')}
          </h2>
        </div>
        <p className="text-xs text-slate-300 leading-relaxed max-w-3xl">
          {t(
            'Mỗi lượt trao đổi đều được gán một trace_id duy nhất và lưu trữ trong bảng audit_events với tổng số token đầu vào/đầu ra, thời gian thực thi, công cụ được gọi và mã lỗi. Hệ thống tuyệt đối không lưu trữ suy luận nội bộ (chain-of-thought) hoặc bí mật để bảo đảm quyền riêng tư và tuân thủ NFR-06.',
            'Every agent turn is traced with unique trace_id into audit_events table with input/output token counts, execution latency, and error codes. Chain-of-thought and secrets are stripped per NFR-06.'
          )}
        </p>
      </div>
    </div>
  );
};
