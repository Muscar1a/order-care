import React from 'react';
import {
  CheckCircle2,
  Clock,
  XCircle,
  AlertCircle,
  Truck,
  PackageCheck,
  RefreshCw,
} from 'lucide-react';

interface StatusBadgeProps {
  status: string;
  className?: string;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status, className = '' }) => {
  const norm = (status || '').toLowerCase().trim();

  let label = status;
  let bg = 'bg-slate-100 text-slate-700 border-slate-200';
  let Icon = Clock;

  switch (norm) {
    case 'delivered':
    case 'eligible':
    case 'approved':
    case 'executed':
    case 'resolved':
      label = norm === 'delivered' ? 'Đã giao hàng' : norm === 'eligible' ? 'Đủ điều kiện' : norm === 'approved' ? 'Đã duyệt' : norm === 'executed' ? 'Đã hoàn tất' : 'Đã giải quyết';
      bg = 'bg-emerald-50 text-emerald-700 border-emerald-200';
      Icon = CheckCircle2;
      break;

    case 'processing':
    case 'pending':
    case 'open':
    case 'issued':
    case 'in_progress':
      label = norm === 'processing' ? 'Đang xử lý' : norm === 'pending' ? 'Chờ duyệt' : norm === 'issued' ? 'Đã phát hành' : norm === 'open' ? 'Đang mở' : 'Đang xử lý';
      bg = 'bg-blue-50 text-blue-700 border-blue-200';
      Icon = Clock;
      break;

    case 'shipped':
      label = 'Đang vận chuyển';
      bg = 'bg-purple-50 text-purple-700 border-purple-200';
      Icon = Truck;
      break;

    case 'canceled':
    case 'ineligible':
    case 'rejected':
    case 'superseded':
    case 'expired':
    case 'closed':
      label = norm === 'canceled' ? 'Đã hủy' : norm === 'ineligible' ? 'Không đủ điều kiện' : norm === 'rejected' ? 'Từ chối' : norm === 'expired' ? 'Hết hạn' : norm === 'superseded' ? 'Bị thay thế' : 'Đã đóng';
      bg = 'bg-rose-50 text-rose-700 border-rose-200';
      Icon = XCircle;
      break;

    default:
      bg = 'bg-slate-100 text-slate-700 border-slate-200';
      Icon = AlertCircle;
      break;
  }

  return (
    <span
      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium border ${bg} ${className}`}
    >
      <Icon className="w-3.5 h-3.5 shrink-0" />
      <span>{label}</span>
    </span>
  );
};
