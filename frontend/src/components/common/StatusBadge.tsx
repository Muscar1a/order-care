import React from 'react';
import {
  CheckCircle2,
  Clock,
  XCircle,
  AlertCircle,
  Truck,
  FileCheck,
} from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';

interface StatusBadgeProps {
  status: string;
  className?: string;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status, className = '' }) => {
  const { t } = useLanguage();
  const norm = (status || '').toLowerCase().trim();

  let label = status;
  let bg = 'bg-slate-100 text-slate-700 border-slate-200';
  let Icon = Clock;

  switch (norm) {
    case 'delivered':
      label = t('Đã giao hàng', 'Delivered');
      bg = 'bg-emerald-50 text-emerald-700 border-emerald-200';
      Icon = CheckCircle2;
      break;

    case 'approved':
      label = t('Đã duyệt', 'Approved');
      bg = 'bg-emerald-50 text-emerald-700 border-emerald-200';
      Icon = CheckCircle2;
      break;

    case 'eligible':
      label = t('Đủ điều kiện', 'Eligible');
      bg = 'bg-emerald-50 text-emerald-700 border-emerald-200';
      Icon = CheckCircle2;
      break;

    case 'executed':
    case 'simulated_succeeded':
      label = t('Đã thực thi', 'Executed');
      bg = 'bg-emerald-50 text-emerald-700 border-emerald-200';
      Icon = CheckCircle2;
      break;

    case 'resolved':
      label = t('Đã xử lý', 'Resolved');
      bg = 'bg-emerald-50 text-emerald-700 border-emerald-200';
      Icon = CheckCircle2;
      break;

    case 'shipped':
      label = t('Đang vận chuyển', 'Shipped');
      bg = 'bg-purple-50 text-purple-700 border-purple-200';
      Icon = Truck;
      break;

    case 'invoiced':
      label = t('Đã xuất hóa đơn', 'Invoiced');
      bg = 'bg-indigo-50 text-indigo-700 border-indigo-200';
      Icon = FileCheck;
      break;

    case 'processing':
    case 'in_progress':
      label = t('Đang xử lý', 'Processing');
      bg = 'bg-blue-50 text-blue-700 border-blue-200';
      Icon = Clock;
      break;

    case 'pending':
    case 'pending_approval':
      label = t('Chờ phê duyệt', 'Pending Approval');
      bg = 'bg-amber-50 text-amber-700 border-amber-200';
      Icon = Clock;
      break;

    case 'open':
      label = t('Đang mở', 'Open');
      bg = 'bg-blue-50 text-blue-700 border-blue-200';
      Icon = Clock;
      break;

    case 'issued':
      label = t('Đã phát hành', 'Issued');
      bg = 'bg-sky-50 text-sky-700 border-sky-200';
      Icon = Clock;
      break;

    case 'canceled':
      label = t('Đã hủy', 'Canceled');
      bg = 'bg-rose-50 text-rose-700 border-rose-200';
      Icon = XCircle;
      break;

    case 'rejected':
      label = t('Bị từ chối', 'Rejected');
      bg = 'bg-rose-50 text-rose-700 border-rose-200';
      Icon = XCircle;
      break;

    case 'ineligible':
      label = t('Không đủ ĐK', 'Ineligible');
      bg = 'bg-rose-50 text-rose-700 border-rose-200';
      Icon = XCircle;
      break;

    case 'expired':
      label = t('Hết hạn', 'Expired');
      bg = 'bg-slate-100 text-slate-600 border-slate-300';
      Icon = AlertCircle;
      break;

    case 'superseded':
      label = t('Bị thay thế', 'Superseded');
      bg = 'bg-slate-100 text-slate-600 border-slate-300';
      Icon = AlertCircle;
      break;

    case 'closed':
      label = t('Đã đóng', 'Closed');
      bg = 'bg-slate-100 text-slate-600 border-slate-300';
      Icon = XCircle;
      break;

    default:
      label = status || t('Không rõ', 'Unknown');
      bg = 'bg-slate-100 text-slate-700 border-slate-200';
      Icon = AlertCircle;
      break;
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border ${bg} ${className}`}
      role="status"
      aria-label={`${t('Trạng thái', 'Status')}: ${label}`}
    >
      <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
};
