import React, { useState } from 'react';
import {
  ShoppingBag,
  ExternalLink,
  ChevronRight,
  Package,
  Layers,
  Copy,
  Check,
  CreditCard,
  Truck,
} from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import type { Order } from '../../types';
import { StatusBadge } from '../common/StatusBadge';
import { CurrencyDisplay } from '../common/CurrencyDisplay';

interface OrderItemsChatCardProps {
  order: Order;
  onSelectOrder?: (orderId: string) => void;
  className?: string;
}

export const OrderItemsChatCard: React.FC<OrderItemsChatCardProps> = ({
  order,
  onSelectOrder,
  className = '',
}) => {
  const { t, lang } = useLanguage();
  const [copied, setCopied] = useState(false);

  const handleCopyId = (e: React.MouseEvent) => {
    e.stopPropagation();
    navigator.clipboard.writeText(order.order_id);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const items = order.items || [];
  const itemsTotalCentavos =
    order.money?.items_total_centavos ??
    items.reduce((sum, item) => sum + item.price_centavos, 0);
  const freightTotalCentavos =
    order.money?.freight_total_centavos ??
    items.reduce((sum, item) => sum + item.freight_value_centavos, 0);
  const totalOrderCentavos =
    order.money?.order_total_centavos ??
    itemsTotalCentavos + freightTotalCentavos;

  const isShopOrder = order.order_id.startsWith('ord_shop_');
  const isScenario = Boolean(order.scenario_id);

  return (
    <div
      className={`bg-white rounded-2xl border border-blue-200/90 shadow-sm overflow-hidden text-slate-800 transition-all ${className}`}
      role="region"
      aria-label={t('Thẻ danh sách sản phẩm đơn hàng', 'Order items card')}
    >
      {/* Header Accent Bar */}
      <div className="h-1 bg-gradient-to-r from-blue-600 via-indigo-500 to-sky-400" />

      {/* Card Header */}
      <div className="p-3.5 sm:p-4 bg-gradient-to-b from-blue-50/40 to-white border-b border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
        <div className="flex items-center space-x-2.5 min-w-0">
          <div className="w-8 h-8 rounded-xl bg-blue-600 text-white flex items-center justify-center shadow-xs shrink-0">
            <ShoppingBag className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center space-x-1.5 flex-wrap">
              <span className="text-[11px] font-bold text-slate-900">
                {t('Sản phẩm trong đơn', 'Order Items')}
              </span>
              <span className="text-[10px] font-semibold text-blue-700 bg-blue-100/80 px-1.5 py-0.2 rounded-full">
                {items.length} {t('món', 'items')}
              </span>
              {isScenario ? (
                <span className="text-[10px] font-medium text-indigo-700 bg-indigo-50 px-1.5 py-0.2 rounded border border-indigo-200/60">
                  {t('Kịch bản mô phỏng', 'Scenario')}
                </span>
              ) : isShopOrder ? (
                <span className="text-[10px] font-medium text-emerald-700 bg-emerald-50 px-1.5 py-0.2 rounded border border-emerald-200/60">
                  {t('Đơn trực tuyến', 'Online')}
                </span>
              ) : null}
            </div>

            <div className="flex items-center space-x-1 mt-0.5">
              <span
                className="font-mono text-xs font-semibold text-slate-600 truncate max-w-[170px] sm:max-w-[220px]"
                title={order.order_id}
              >
                {order.order_id}
              </span>
              <button
                type="button"
                onClick={handleCopyId}
                className="p-1 rounded text-slate-400 hover:text-blue-600 hover:bg-blue-50 transition-colors cursor-pointer"
                title={t('Sao chép mã đơn', 'Copy order ID')}
              >
                {copied ? (
                  <Check className="w-3 h-3 text-emerald-600" />
                ) : (
                  <Copy className="w-3 h-3" />
                )}
              </button>
            </div>
          </div>
        </div>

        <div className="flex items-center space-x-2 self-start sm:self-auto shrink-0">
          <StatusBadge status={order.order_status} />
        </div>
      </div>

      {/* Items List */}
      <div className="p-3 sm:p-4 space-y-2 max-h-64 overflow-y-auto">
        {items.length === 0 ? (
          <div className="py-4 text-center text-xs text-slate-400">
            {t('Không có mặt hàng nào trong đơn này.', 'No items found for this order.')}
          </div>
        ) : (
          items.map((item, idx) => {
            const displayName =
              lang === 'vi'
                ? item.product_name_vi || item.product_name || `Mặt hàng #${item.order_item_id || idx + 1}`
                : item.product_name_en || item.product_name || `Item #${item.order_item_id || idx + 1}`;
            const categoryName =
              lang === 'vi'
                ? item.category_name_vi || item.category
                : item.category_name_en || item.category;

            return (
              <div
                key={item.order_item_id || idx}
                className="p-2.5 rounded-xl bg-slate-50 hover:bg-blue-50/40 border border-slate-200/80 transition-colors flex items-center justify-between gap-3"
              >
                <div className="flex items-center space-x-2.5 min-w-0">
                  <div className="w-6 h-6 rounded-lg bg-blue-100 text-blue-700 font-bold text-xs flex items-center justify-center shrink-0">
                    #{item.order_item_id || idx + 1}
                  </div>
                  <div className="min-w-0">
                    <p
                      className="text-xs font-semibold text-slate-900 truncate"
                      title={displayName}
                    >
                      {displayName}
                    </p>
                    <div className="flex items-center space-x-2 text-[10px] text-slate-500 mt-0.5">
                      {categoryName && (
                        <span className="px-1.5 py-0.2 rounded bg-white border border-slate-200 text-slate-600 font-medium truncate max-w-[130px]">
                          {categoryName}
                        </span>
                      )}
                      <span className="font-medium text-slate-600">
                        {t('SL: 1', 'Qty: 1')}
                      </span>
                      <span className="font-mono text-[9px] text-slate-400 truncate max-w-[80px]">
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
                      +{t('VC:', 'Ship:')}{' '}
                      <CurrencyDisplay
                        centavos={item.freight_value_centavos}
                        className="text-slate-500"
                      />
                    </div>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Financial Summary & Actions */}
      <div className="p-3 sm:p-4 bg-slate-50/80 border-t border-slate-100 space-y-2">
        <div className="flex items-center justify-between text-xs text-slate-600">
          <span>{t('Tiền hàng:', 'Items total:')}</span>
          <CurrencyDisplay centavos={itemsTotalCentavos} />
        </div>

        {freightTotalCentavos > 0 && (
          <div className="flex items-center justify-between text-xs text-slate-600">
            <span>{t('Phí vận chuyển:', 'Shipping fee:')}</span>
            <CurrencyDisplay centavos={freightTotalCentavos} />
          </div>
        )}

        <div className="pt-2 border-t border-slate-200 flex items-center justify-between text-xs sm:text-sm font-bold text-slate-900">
          <span>{t('Tổng thanh toán:', 'Total Amount:')}</span>
          <CurrencyDisplay
            centavos={totalOrderCentavos}
            className="text-blue-700 font-extrabold text-sm"
          />
        </div>

        {/* Footer Actions */}
        {onSelectOrder && (
          <div className="pt-2 flex items-center justify-end">
            <button
              type="button"
              onClick={() => onSelectOrder(order.order_id)}
              className="inline-flex items-center space-x-1 text-[11px] font-semibold text-blue-600 hover:text-blue-800 hover:underline cursor-pointer"
            >
              <span>{t('Xem chi tiết trên bảng điều khiển', 'View details on panel')}</span>
              <ChevronRight className="w-3.5 h-3.5" />
            </button>
          </div>
        )}
      </div>
    </div>
  );
};
