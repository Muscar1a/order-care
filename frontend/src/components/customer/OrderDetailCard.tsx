import React, { useState } from 'react';
import {
  Copy,
  Check,
  Calendar,
  Truck,
  Package,
  AlertTriangle,
  X,
  CreditCard,
  Layers,
  ArrowRight,
  Database,
  ShoppingBag,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import type { Order } from '../../types';
import { StatusBadge } from '../common/StatusBadge';
import { CurrencyDisplay } from '../common/CurrencyDisplay';

interface OrderDetailCardProps {
  order: Order;
  onClearSelection?: () => void;
  onQuickQuery?: (prompt: string) => void;
  className?: string;
}

const FIELD_LABELS: Record<string, { vi: string; en: string }> = {
  order_delivered_carrier_date: {
    vi: 'Ngày bàn giao vận chuyển (chưa phát sinh)',
    en: 'Carrier delivery date (pending)',
  },
  order_delivered_customer_date: {
    vi: 'Ngày khách nhận hàng (chưa phát sinh)',
    en: 'Customer receipt date (pending)',
  },
  dataset_release_id: {
    vi: 'Mã phiên bản Olist gốc (đơn tạo mới)',
    en: 'Original Olist release ID',
  },
  order_approved_at: {
    vi: 'Thời điểm duyệt thanh toán',
    en: 'Payment approval date',
  },
};

export const OrderDetailCard: React.FC<OrderDetailCardProps> = ({
  order,
  onClearSelection,
  onQuickQuery,
  className = '',
}) => {
  const { t, lang } = useLanguage();
  const [copied, setCopied] = useState(false);
  const [isItemsOpen, setIsItemsOpen] = useState(false);

  const handleCopyId = (e: React.MouseEvent) => {
    e.stopPropagation();
    navigator.clipboard.writeText(order.order_id);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  // Tính tổng tiền sản phẩm và phí vận chuyển
  const itemsTotalCentavos =
    order.money?.items_total_centavos ??
    order.items.reduce((sum, item) => sum + item.price_centavos, 0);
  const freightTotalCentavos =
    order.money?.freight_total_centavos ??
    order.items.reduce((sum, item) => sum + item.freight_value_centavos, 0);
  const totalOrderCentavos =
    order.money?.order_total_centavos ??
    itemsTotalCentavos + freightTotalCentavos;

  // Kiểm tra trễ hạn giao
  const estDate = new Date(order.order_estimated_delivery_date);
  const deliveredDate = order.order_delivered_customer_date
    ? new Date(order.order_delivered_customer_date)
    : null;
  const now = new Date();
  const isDelayed = deliveredDate
    ? deliveredDate > estDate
    : order.order_status !== 'canceled' && now > estDate;

  // Tính số ngày trễ (nếu có)
  const diffTime = deliveredDate
    ? deliveredDate.getTime() - estDate.getTime()
    : now.getTime() - estDate.getTime();
  const delayDays = Math.max(0, Math.ceil(diffTime / (1000 * 60 * 60 * 24)));

  const isShopOrder = order.order_id.startsWith('ord_shop_');
  const isScenario = Boolean(order.scenario_id);

  return (
    <div
      className={`bg-white rounded-2xl border border-blue-200/90 shadow-sm p-4 sm:p-5 transition-all relative overflow-hidden ${className}`}
      role="region"
      aria-label={t('Chi tiết đơn hàng đang chọn', 'Selected order details')}
    >
      {/* Background Accent */}
      <div className="absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-blue-600 via-indigo-500 to-sky-400" />

      {/* Header: Mã đơn + Trạng thái + Nút sao chép */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3.5 border-b border-slate-100">
        <div className="space-y-1 min-w-0">
          <div className="flex items-center space-x-2">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              {t('Mã đơn hàng (Order ID)', 'Order ID')}
            </span>
            {isScenario ? (
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-semibold bg-indigo-50 text-indigo-700 border border-indigo-200/80">
                <Layers className="w-3 h-3" />
                {t('Kịch bản mô phỏng', 'Synthetic Scenario')}
              </span>
            ) : isShopOrder ? (
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-semibold bg-blue-50 text-blue-700 border border-blue-200/80">
                <ShoppingBag className="w-3 h-3 text-blue-600" />
                {t('Đơn hàng trực tuyến', 'Online Order')}
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200/80">
                <Database className="w-3 h-3" />
                {t('Dữ liệu lưu trữ', 'Archived Dataset')}
              </span>
            )}
          </div>

          <div className="flex items-center space-x-2">
            <span
              className="font-mono text-xs sm:text-sm font-bold text-slate-900 break-all select-all"
              title={order.order_id}
            >
              {order.order_id}
            </span>
            <button
              type="button"
              onClick={handleCopyId}
              className="p-1 rounded-md text-slate-400 hover:text-blue-600 hover:bg-blue-50 transition-colors shrink-0 cursor-pointer"
              title={t('Sao chép mã đơn hàng', 'Copy order ID')}
              aria-label={t('Sao chép mã đơn hàng', 'Copy order ID')}
            >
              {copied ? (
                <Check className="w-4 h-4 text-emerald-600" />
              ) : (
                <Copy className="w-4 h-4" />
              )}
            </button>
            {copied && (
              <span className="text-[10px] text-emerald-600 font-medium animate-in fade-in">
                {t('Đã chép!', 'Copied!')}
              </span>
            )}
          </div>
        </div>

        {/* Trạng thái đơn hàng */}
        <div className="flex items-center space-x-2 shrink-0">
          <StatusBadge status={order.order_status} />
          {onClearSelection && (
            <button
              type="button"
              onClick={onClearSelection}
              className="p-1 text-slate-400 hover:text-slate-600 hover:bg-slate-100 rounded-lg transition-colors cursor-pointer"
              title={t('Bỏ chọn đơn hàng', 'Clear order selection')}
              aria-label={t('Bỏ chọn đơn hàng', 'Clear order selection')}
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>
      </div>

      {/* Grid: Lộ trình thời gian & Dòng tiền */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 py-3.5 text-xs">
        {/* Cột trái: Mốc thời gian & Trạng thái giao */}
        <div className="space-y-2">
          <div className="text-[11px] font-semibold text-slate-500 flex items-center space-x-1.5">
            <Calendar className="w-3.5 h-3.5 text-slate-400" />
            <span>{t('Lộ trình thời gian (Timestamps)', 'Fulfillment Timeline')}</span>
          </div>

          <div className="space-y-1.5 pl-2 border-l-2 border-slate-200">
            <div className="flex items-center justify-between text-slate-600">
              <span className="text-slate-400">{t('Ngày đặt:', 'Purchased:')}</span>
              <span className="font-mono text-slate-800">
                {new Date(order.order_purchase_timestamp).toLocaleDateString()}
              </span>
            </div>

            <div className="flex items-center justify-between text-slate-600">
              <span className="text-slate-400">{t('Duyệt thanh toán:', 'Approved:')}</span>
              <span className="font-mono">
                {order.order_approved_at ? (
                  new Date(order.order_approved_at).toLocaleDateString()
                ) : (
                  <em className="text-slate-400 not-italic">{t('(Chưa duyệt)', '(Unapproved)')}</em>
                )}
              </span>
            </div>

            <div className="flex items-center justify-between text-slate-600">
              <span className="text-slate-400">{t('Giao đơn vị VC:', 'Carrier:')}</span>
              <span className="font-mono">
                {order.order_delivered_carrier_date ? (
                  new Date(order.order_delivered_carrier_date).toLocaleDateString()
                ) : (
                  <em className="text-slate-400 not-italic">{t('(Chưa bàn giao)', '(Not with carrier)')}</em>
                )}
              </span>
            </div>

            <div className="flex items-center justify-between text-slate-600">
              <span className="text-slate-400">{t('Dự kiến giao:', 'Est. Delivery:')}</span>
              <span className="font-mono font-medium text-slate-800">
                {new Date(order.order_estimated_delivery_date).toLocaleDateString()}
              </span>
            </div>

            <div className="flex items-center justify-between text-slate-600">
              <span className="text-slate-400">{t('Khách nhận thực tế:', 'Delivered Date:')}</span>
              <span className="font-mono">
                {order.order_delivered_customer_date ? (
                  new Date(order.order_delivered_customer_date).toLocaleDateString()
                ) : (
                  <em className="text-slate-400 not-italic font-medium text-amber-600">
                    {t('(Đang giao hàng)', '(In transit / Pending)')}
                  </em>
                )}
              </span>
            </div>
          </div>

          {/* Cảnh báo giao trễ nếu vượt hạn */}
          {isDelayed && delayDays > 0 && (
            <div className="flex items-center space-x-1.5 p-2 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-[11px] font-medium animate-in fade-in">
              <AlertTriangle className="w-3.5 h-3.5 shrink-0 text-rose-600" />
              <span>
                {t(
                  `Đơn hàng giao trễ ${delayDays} ngày so với dự kiến.`,
                  `Order is ${delayDays} days past estimated delivery.`
                )}
              </span>
            </div>
          )}
        </div>

        {/* Cột phải: Dòng tiền & Thanh toán */}
        <div className="space-y-2">
          <div className="text-[11px] font-semibold text-slate-500 flex items-center space-x-1.5">
            <Package className="w-3.5 h-3.5 text-slate-400" />
            <span>{t('Chi tiết dòng tiền & Thanh toán', 'Financials & Payment')}</span>
          </div>

          <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200/80 space-y-1.5">
            <div className="flex items-center justify-between text-slate-600">
              <span>{t('Tiền sản phẩm:', 'Items subtotal:')}</span>
              <CurrencyDisplay centavos={itemsTotalCentavos} />
            </div>

            <div className="flex items-center justify-between text-slate-600">
              <span>{t('Phí vận chuyển:', 'Freight:')}</span>
              <CurrencyDisplay centavos={freightTotalCentavos} />
            </div>

            <div className="pt-1.5 border-t border-slate-200 flex items-center justify-between font-bold text-slate-900 text-xs sm:text-sm">
              <span>{t('Tổng thanh toán:', 'Total Amount:')}</span>
              <CurrencyDisplay centavos={totalOrderCentavos} className="text-blue-700 font-bold" />
            </div>
          </div>

          {/* Phương thức thanh toán */}
          {order.payments && order.payments.length > 0 && (
            <div className="flex items-center justify-between text-[11px] text-slate-500 px-1">
              <div className="flex items-center space-x-1">
                <CreditCard className="w-3.5 h-3.5 text-slate-400" />
                <span>{t('Phương thức:', 'Payment method:')}</span>
              </div>
              <span className="font-medium text-slate-700 uppercase">
                {order.payments[0].payment_type} ({order.payments[0].payment_installments}x)
              </span>
            </div>
          )}

          {/* Cảnh báo trường dữ liệu khuyết thiếu bất thường */}
          {(() => {
            const anomalies = (order.missing_fields || []).filter((f) => {
              if (f === 'dataset_release_id') return false;
              if (
                order.order_status === 'processing' ||
                order.order_status === 'created' ||
                order.order_status === 'approved'
              ) {
                if (
                  f === 'order_delivered_carrier_date' ||
                  f === 'order_delivered_customer_date'
                ) {
                  return false;
                }
              }
              return true;
            });

            if (anomalies.length === 0) return null;

            return (
              <div className="flex items-start space-x-1.5 p-2 rounded-lg bg-amber-50 border border-amber-200 text-amber-900 text-[11px]">
                <AlertTriangle className="w-3.5 h-3.5 shrink-0 text-amber-600 mt-0.5" />
                <span>
                  <strong>{t('Dữ liệu khuyết thiếu:', 'Data anomalies:')}</strong>{' '}
                  {anomalies
                    .map((f) =>
                      FIELD_LABELS[f]
                        ? lang === 'vi'
                          ? FIELD_LABELS[f].vi
                          : FIELD_LABELS[f].en
                        : f
                    )
                    .join(', ')}
                </span>
              </div>
            );
          })()}
        </div>
      </div>

      {/* Danh sách mặt hàng trong đơn (Items List - Collapsible) */}
      <div className="py-2.5 border-t border-slate-100">
        <button
          type="button"
          onClick={() => setIsItemsOpen((prev) => !prev)}
          className="w-full flex items-center justify-between p-2 rounded-xl hover:bg-slate-50 transition-colors text-left cursor-pointer group"
          aria-expanded={isItemsOpen}
        >
          <div className="flex items-center space-x-2 min-w-0">
            <div className="w-6 h-6 rounded-lg bg-blue-50 group-hover:bg-blue-100 text-blue-600 flex items-center justify-center transition-colors shrink-0">
              <ShoppingBag className="w-3.5 h-3.5" />
            </div>
            <div className="flex items-center space-x-1.5 flex-wrap">
              <span className="text-xs font-semibold text-slate-800">
                {t('Danh sách sản phẩm trong đơn', 'Order Items')}
              </span>
              <span className="text-[10px] font-bold text-blue-600 bg-blue-50 px-1.5 py-0.2 rounded-full border border-blue-200/60">
                {order.items.length}
              </span>
            </div>
          </div>

          <div className="flex items-center space-x-1.5 text-slate-400 group-hover:text-blue-600 transition-colors shrink-0">
            <span className="text-[11px] font-medium hidden sm:inline">
              {isItemsOpen ? t('Thu gọn', 'Collapse') : t('Xem chi tiết', 'Show details')}
            </span>
            {isItemsOpen ? (
              <ChevronUp className="w-4 h-4 text-slate-500 group-hover:text-blue-600 transition-transform" />
            ) : (
              <ChevronDown className="w-4 h-4 text-slate-500 group-hover:text-blue-600 transition-transform" />
            )}
          </div>
        </button>

        {/* Danh sách mở rộng */}
        {isItemsOpen && (
          <div className="mt-2 space-y-1.5 max-h-56 overflow-y-auto pr-1 animate-in fade-in duration-150">
            {order.items.map((item) => {
              const displayName =
                lang === 'vi'
                  ? item.product_name_vi || item.product_name || `Sản phẩm ${item.product_id.substring(0, 8)}`
                  : item.product_name_en || item.product_name || `Product ${item.product_id.substring(0, 8)}`;
              const categoryName =
                lang === 'vi'
                  ? item.category_name_vi || item.category
                  : item.category_name_en || item.category;

              return (
                <div
                  key={item.order_item_id}
                  className="flex items-center justify-between p-2.5 rounded-xl bg-slate-50/80 hover:bg-slate-100/80 border border-slate-200/80 transition-colors gap-2"
                >
                  <div className="flex items-center space-x-2.5 min-w-0">
                    <div className="w-6 h-6 rounded-md bg-blue-100 text-blue-700 font-bold text-xs flex items-center justify-center shrink-0">
                      #{item.order_item_id}
                    </div>
                    <div className="min-w-0">
                      <p className="text-xs font-semibold text-slate-800 truncate" title={displayName}>
                        {displayName}
                      </p>
                      <div className="flex items-center space-x-2 text-[10px] text-slate-400">
                        {categoryName && (
                          <span className="px-1.5 py-0.2 rounded bg-white border border-slate-200 text-slate-600 font-medium">
                            {categoryName}
                          </span>
                        )}
                        <span className="font-mono text-[9px] text-slate-400 truncate max-w-[120px]">
                          ID: {item.product_id.substring(0, 8)}...
                        </span>
                      </div>
                    </div>
                  </div>

                  <div className="text-right shrink-0">
                    <CurrencyDisplay
                      centavos={item.price_centavos}
                      className="text-xs font-bold text-slate-900"
                    />
                    {item.freight_value_centavos > 0 && (
                      <div className="text-[10px] text-slate-400">
                        +{t('VC:', 'Ship:')} <CurrencyDisplay centavos={item.freight_value_centavos} className="text-slate-500" />
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Quick Action Buttons for Customers */}
      {onQuickQuery && (
        <div className="pt-3 border-t border-slate-100 flex flex-wrap gap-2 items-center">
          <span className="text-[11px] font-semibold text-slate-400 mr-1">
            {t('Câu hỏi nhanh:', 'Quick actions:')}
          </span>

          <button
            type="button"
            onClick={() =>
              onQuickQuery(
                t(
                  `Kiểm tra lộ trình và tiến độ của đơn hàng ${order.order_id}`,
                  `Check status and delivery progress for order ${order.order_id}`
                )
              )
            }
            className="inline-flex items-center space-x-1 px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-medium transition-colors cursor-pointer"
          >
            <Truck className="w-3 h-3 text-blue-600" />
            <span>{t('Hỏi tiến độ', 'Check Status')}</span>
          </button>

          <button
            type="button"
            onClick={() =>
              onQuickQuery(
                t(
                  `Đơn hàng ${order.order_id} của tôi có đủ điều kiện hoàn tiền không?`,
                  `Is my order ${order.order_id} eligible for refund?`
                )
              )
            }
            className="inline-flex items-center space-x-1 px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-medium transition-colors cursor-pointer"
          >
            <ArrowRight className="w-3 h-3 text-emerald-600" />
            <span>{t('Hỏi điều kiện hoàn tiền', 'Check Refund')}</span>
          </button>

          <button
            type="button"
            onClick={() =>
              onQuickQuery(
                t(
                  `Tôi muốn yêu cầu hủy đơn hàng ${order.order_id}`,
                  `I want to request cancellation for order ${order.order_id}`
                )
              )
            }
            className="inline-flex items-center space-x-1 px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-medium transition-colors cursor-pointer"
          >
            <X className="w-3 h-3 text-rose-600" />
            <span>{t('Hỏi hủy đơn', 'Cancel Request')}</span>
          </button>
        </div>
      )}
    </div>
  );
};
