import React, { useState, useEffect, useRef } from 'react';
import {
  Send,
  Package,
  BookOpen,
  Calendar,
  AlertTriangle,
  FileText,
  Clock,
  Sparkles,
  ArrowRight,
  Loader2,
  X,
  RefreshCw,
  Search,
  Copy,
  Check,
  ShoppingBag,
} from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { useLanguage } from '../../context/LanguageContext';
import { ordersApi, conversationsApi, policiesApi, quotesApi, actionsApi } from '../../api';
import type { Order, Conversation, Message, PolicyClause, ActionQuote, TurnExecutionAudit } from '../../types';
import { StatusBadge } from '../common/StatusBadge';
import { CurrencyDisplay } from '../common/CurrencyDisplay';
import { OrderDetailCard } from './OrderDetailCard';
import { OrderItemsChatCard } from './OrderItemsChatCard';
import { PolicyClauseDrawer } from './PolicyClauseDrawer';
import { ActionQuoteCard } from './ActionQuoteCard';
import { CustomerCasesDrawer } from './CustomerCasesDrawer';

interface CustomerViewProps {
  initialOrderId?: string;
  onNavigateToShopping?: () => void;
}

export const CustomerView: React.FC<CustomerViewProps> = ({
  initialOrderId,
  onNavigateToShopping,
}) => {
  const { t } = useLanguage();

  const [orders, setOrders] = useState<Order[]>([]);
  const [selectedOrderId, setSelectedOrderId] = useState<string | null>(initialOrderId || null);
  const [orderSearchQuery, setOrderSearchQuery] = useState('');
  const [copiedListOrderId, setCopiedListOrderId] = useState<string | null>(null);
  const [activeConversation, setActiveConversation] = useState<Conversation | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputMessage, setInputMessage] = useState('');
  const [isLoadingOrders, setIsLoadingOrders] = useState(true);
  const [isSending, setIsSending] = useState(false);

  // Proposal quote confirmation card (M3-04)
  const [activeQuote, setActiveQuote] = useState<ActionQuote | null>(null);
  const [isConfirmingQuote, setIsConfirmingQuote] = useState(false);
  const [quoteConfirmSuccess, setQuoteConfirmSuccess] = useState<string | null>(null);

  // Case tracking drawer (M3-05)
  const [isCasesDrawerOpen, setIsCasesDrawerOpen] = useState(false);

  // Policy drawer (M3-03)
  const [openedClauseId, setOpenedClauseId] = useState<string | null>(null);
  const [openedPolicyVersion, setOpenedPolicyVersion] = useState<string>('AMAZON-1.0');
  const [usedPolicyClauses, setUsedPolicyClauses] = useState<string[]>([]);

  // Latest audit trace
  const [lastAudit, setLastAudit] = useState<TurnExecutionAudit | null>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  // Load orders on mount
  useEffect(() => {
    const loadOrders = async () => {
      try {
        setIsLoadingOrders(true);
        const res = await ordersApi.listOrders(20);
        setOrders(res.orders || []);
        if (initialOrderId) {
          setSelectedOrderId(initialOrderId);
        } else if (res.orders && res.orders.length > 0) {
          setSelectedOrderId(res.orders[0].order_id);
        }
      } catch (err) {
        console.error('Failed to load orders:', err);
      } finally {
        setIsLoadingOrders(false);
      }
    };
    loadOrders();
  }, [initialOrderId]);

  useEffect(() => {
    if (initialOrderId) {
      setSelectedOrderId(initialOrderId);
    }
  }, [initialOrderId]);

  // Initialize or load conversation when selected order changes
  useEffect(() => {
    const initConversation = async () => {
      try {
        const conv = await conversationsApi.createConversation(selectedOrderId || undefined);
        setActiveConversation(conv);
        setMessages(conv.messages || []);
      } catch (err) {
        console.error('Failed to init conversation:', err);
      }
    };
    initConversation();
  }, [selectedOrderId]);

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputMessage.trim() || isSending || !activeConversation) return;

    const userText = inputMessage.trim();
    setInputMessage('');
    setIsSending(true);

    const tempUserMsg: Message = {
      message_id: `msg_temp_${Date.now()}`,
      conversation_id: activeConversation.conversation_id,
      sender_role: 'customer',
      content: userText,
      message_order: messages.length + 1,
      created_at_utc: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, tempUserMsg]);

    try {
      const idempotencyKey = `idemp_${Date.now()}_${Math.random().toString(36).substring(2, 8)}`;
      const res = await conversationsApi.chat(
        activeConversation.conversation_id,
        userText,
        idempotencyKey
      );

      // Check if get_order was called with a successful order result
      let orderAttachment: Order | undefined;
      for (const call of res.tool_calls_made || []) {
        if (call.tool === 'get_order' && call.result?.status === 'success' && call.result?.order) {
          orderAttachment = call.result.order as unknown as Order;
          break;
        }
      }

      const asstMsg: Message = {
        ...res.assistant_message,
        thought: res.thought,
        orderAttachment,
      };

      setMessages((prev) => [
        ...prev.filter((m) => m.message_id !== tempUserMsg.message_id),
        res.user_message,
        asstMsg,
      ]);
      setLastAudit(res.audit);

      // Check if any tool issued an eligible quote
      for (const call of res.tool_calls_made || []) {
        if (call.tool === 'check_action_eligibility' && call.result?.quote) {
          const q = call.result.quote as ActionQuote;
          setActiveQuote(q);
        }
      }
    } catch (err) {
      console.error('Failed to send message:', err);
      const errorMsg: Message = {
        message_id: `msg_err_${Date.now()}`,
        conversation_id: activeConversation.conversation_id,
        sender_role: 'assistant',
        content: t(
          'Hệ thống đang gặp sự cố kết nối hoặc kiểm tra dữ liệu. Quý khách vui lòng thử lại sau ít phút.',
          'Connection or data validation error. Please try again shortly.'
        ),
        message_order: messages.length + 2,
        created_at_utc: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setIsSending(false);
    }
  };

  const handleOpenClause = (clauseId: string, version = 'AMAZON-1.0') => {
    setOpenedClauseId(clauseId);
    setOpenedPolicyVersion(version);
    setUsedPolicyClauses((prev) => (prev.includes(clauseId) ? prev : [...prev, clauseId]));
  };

  // Track clauses referenced in the active conversation
  useEffect(() => {
    const clauseRegex = /\b(AMZ-[A-Z0-9-]+|POL-[A-Z0-9-]+|CANC-\d+|REF-\d+|NOTIF-\d+|ACC-\d+|STAT-\d+|DEL-\d+|DISP-\d+|APP-\d+)\b/gi;
    const found = new Set<string>(usedPolicyClauses);
    for (const msg of messages) {
      if (msg.sender_role === 'assistant') {
        const matches = msg.content.match(clauseRegex);
        if (matches) {
          matches.forEach((c) => found.add(c.toUpperCase()));
        }
      }
    }
    if (activeQuote?.policy_clause_id) {
      found.add(activeQuote.policy_clause_id.toUpperCase());
    }
    const arr = Array.from(found);
    if (arr.length !== usedPolicyClauses.length) {
      setUsedPolicyClauses(arr);
    }
  }, [messages, activeQuote]);

  const reloadOrders = async () => {
    try {
      const res = await ordersApi.listOrders(20);
      setOrders(res.orders || []);
    } catch (err) {
      console.error('Failed to reload orders:', err);
    }
  };

  const handleConfirmQuoteAction = async () => {
    if (!activeQuote) return;
    try {
      setIsConfirmingQuote(true);
      const isAutoCancel = activeQuote.policy_clause_id === 'AMZ-ORD-CANCEL-PRE';
      if (activeQuote.action_type === 'cancel') {
        await actionsApi.createCancelRequest(activeQuote.confirmation_token);
      } else {
        await actionsApi.createRefundRequest(activeQuote.confirmation_token);
      }
      setQuoteConfirmSuccess(
        isAutoCancel
          ? t(
              'Đã tự động hủy đơn và hoàn tiền thành công theo chính sách sàn.',
              'Order canceled and refunded automatically per policy.'
            )
          : t(
              `Đã gửi thành công yêu cầu ${activeQuote.action_type === 'cancel' ? 'hủy đơn' : 'hoàn tiền'} tới máy chủ. Hồ sơ đang chờ người duyệt thẩm định.`,
              `Successfully submitted ${activeQuote.action_type} request to server. Awaiting reviewer approval.`
            )
      );
      setActiveQuote(null);
      await reloadOrders();
    } catch (err: unknown) {
      let msg = 'Lỗi xác nhận đề nghị.';
      if (err instanceof Error) {
        msg = err.message;
      } else if (typeof err === 'object' && err !== null) {
        const anyErr = err as any;
        msg = anyErr.message || anyErr.detail || JSON.stringify(err);
      } else if (typeof err === 'string') {
        msg = err;
      }
      alert(msg);
    } finally {
      setIsConfirmingQuote(false);
    }
  };

  const handleCopyListOrderId = (e: React.MouseEvent, orderId: string) => {
    e.stopPropagation();
    navigator.clipboard.writeText(orderId);
    setCopiedListOrderId(orderId);
    setTimeout(() => setCopiedListOrderId(null), 2000);
  };

  const filteredOrders = orders.filter((order) => {
    if (!orderSearchQuery.trim()) return true;
    const q = orderSearchQuery.toLowerCase().trim();
    return (
      order.order_id.toLowerCase().includes(q) ||
      order.order_status.toLowerCase().includes(q)
    );
  });

  const selectedOrder = orders.find((o) => o.order_id === selectedOrderId);

  const resolveOrderForMessage = (msg: Message): Order | undefined => {
    if (msg.orderAttachment) return msg.orderAttachment;
    if (msg.sender_role !== 'assistant') return undefined;

    // Check if message content explicitly refers to an order ID in user's orders
    for (const ord of orders) {
      if (ord.items && ord.items.length > 0 && msg.content.includes(ord.order_id)) {
        const isDiscussingOrder = /Danh sách mặt hàng|mặt hàng|sản phẩm|chi tiết về đơn hàng|thông tin về đơn hàng|order details|order items/i.test(
          msg.content
        );
        if (isDiscussingOrder) {
          return ord;
        }
      }
    }
    return undefined;
  };

  const splitMessageContentForCard = (
    content: string,
    hasOrder: boolean
  ): { before: string; after: string; hasReplaced: boolean } => {
    if (!hasOrder) {
      return { before: content, after: '', hasReplaced: false };
    }

    const itemsPattern = /(?:\n[-*•]\s*(?:Các mặt hàng trong đơn|Danh sách mặt hàng|Danh sách sản phẩm|Mặt hàng trong đơn|Chi tiết mặt hàng|Order items|Items in order)[\s\S]*?)(?=\n[-*•]\s*(?:Ghi chú|Lưu ý|Chính sách|Gợi ý|Note)|(?:\n\n[^\n*-•])|$)/i;
    const match = content.match(itemsPattern);

    if (match && match.index !== undefined) {
      const before = content.substring(0, match.index).trim();
      let after = content.substring(match.index + match[0].length).trim();

      // Clean up repetitive suggestions mentioning "thẻ sản phẩm (Product UI Card)"
      after = after
        .replace(/[-*•]\s*Bạn có muốn xem chi tiết từng mặt hàng ở thẻ sản phẩm[\s\S]*?(?=\n[-*•]|$)/gi, '')
        .trim();

      return { before, after, hasReplaced: true };
    }

    return { before: content, after: '', hasReplaced: false };
  };

  const markdownComponents = {
    p: ({ children }: any) => <p className="mb-2 last:mb-0 leading-relaxed">{children}</p>,
    strong: ({ children }: any) => <strong className="font-semibold text-slate-900">{children}</strong>,
    em: ({ children }: any) => <em className="italic">{children}</em>,
    code: ({ node, className, children, ...props }: any) => {
      const text = String(children).replace(/\n$/, '');
      if (/^(AMZ-[A-Z0-9-]+|POL-[A-Z0-9-]+|(POL|REF|CANC|NOTIF|ACC|STAT|DEL|DISP|APP)-\d+)$/i.test(text.trim())) {
        return (
          <button
            type="button"
            onClick={() => handleOpenClause(text.trim())}
            className="inline-flex items-center px-1.5 py-0.5 rounded-md bg-blue-100 hover:bg-blue-200 text-blue-800 font-mono text-xs font-semibold underline transition-colors cursor-pointer"
            title={t('Bấm để xem chi tiết điều khoản', 'Click to view clause details')}
          >
            {text}
          </button>
        );
      }
      return (
        <code className="px-1.5 py-0.5 rounded-md bg-slate-200/90 text-slate-800 font-mono text-xs" {...props}>
          {children}
        </code>
      );
    },
    a: ({ href, children, ...props }: any) => {
      const match = href?.match(/\/policies\/([^/]+)\/clauses\/([^/]+)/);
      if (match) {
        const [, version, clauseId] = match;
        return (
          <button
            type="button"
            onClick={() => handleOpenClause(clauseId, version)}
            className="inline-flex items-center text-blue-600 hover:text-blue-800 underline font-semibold cursor-pointer"
            title={t('Bấm để xem chi tiết điều khoản', 'Click to view clause details')}
          >
            {children}
          </button>
        );
      }
      return (
        <a href={href} target="_blank" rel="noopener noreferrer" className="text-blue-600 underline" {...props}>
          {children}
        </a>
      );
    },
    ul: ({ children }: any) => <ul className="list-disc pl-5 mb-2 space-y-1">{children}</ul>,
    ol: ({ children }: any) => <ol className="list-decimal pl-5 mb-2 space-y-1">{children}</ol>,
    li: ({ children }: any) => <li className="leading-relaxed">{children}</li>,
  };

  return (
    <div className="w-full max-w-screen-2xl 2xl:max-w-(--breakpoint-2xl) mx-auto px-4 sm:px-6 lg:px-8 py-4 sm:py-6">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 xl:gap-6 items-start">
        {/* Left Column: Order Selector & Order Detail Card (FR-24) */}
        <div className="lg:col-span-5 xl:col-span-4 space-y-4">
          {/* Support Cases & Requests Tracker Link (M3-05) */}
          <div className="flex items-center justify-between p-3 rounded-2xl bg-gradient-to-r from-indigo-50 to-blue-50 border border-indigo-100 shadow-2xs">
            <div className="flex items-center space-x-2.5">
              <div className="w-8 h-8 rounded-xl bg-indigo-600 text-white flex items-center justify-center shadow-xs shrink-0">
                <FileText className="w-4 h-4" />
              </div>
              <div>
                <h3 className="font-bold text-xs text-indigo-950">
                  {t('Hồ sơ & Yêu cầu xử lý (M3-05)', 'My Cases & Requests')}
                </h3>
                <p className="text-[11px] text-indigo-700/80">
                  {t('Theo dõi trạng thái sau khi tải lại trang', 'Track requests across sessions')}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setIsCasesDrawerOpen(true)}
              className="px-3 py-1.5 bg-white hover:bg-indigo-50 text-indigo-700 border border-indigo-200 rounded-xl text-xs font-semibold transition-all shadow-2xs flex items-center space-x-1 cursor-pointer"
            >
              <span>{t('Xem hồ sơ', 'View Cases')}</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          {/* Order List & Filter */}
          <div className="bg-white rounded-2xl shadow-xs border border-slate-200 p-4">
            <div className="flex items-center justify-between pb-2 border-b border-slate-100">
              <div className="flex items-center space-x-2">
                <Package className="w-5 h-5 text-blue-600" />
                <h2 className="font-bold text-slate-900 text-sm">
                  {t('Đơn hàng của bạn', 'My Orders')}
                </h2>
              </div>
              <div className="flex items-center space-x-2">
                {onNavigateToShopping && (
                  <button
                    type="button"
                    onClick={onNavigateToShopping}
                    className="flex items-center space-x-1 text-xs font-semibold text-indigo-600 hover:text-indigo-800 bg-indigo-50 hover:bg-indigo-100 px-2.5 py-1 rounded-xl border border-indigo-200/60 shadow-2xs transition-all cursor-pointer"
                  >
                    <ShoppingBag className="w-3.5 h-3.5" />
                    <span>{t('Mua sắm', 'Store')}</span>
                  </button>
                )}
                <span className="text-xs text-slate-500 font-mono bg-slate-100 px-2 py-0.5 rounded-full">
                  {filteredOrders.length}/{orders.length} {t('đơn', 'orders')}
                </span>
              </div>
            </div>

            {/* Search Filter Box */}
            <div className="relative mt-2.5">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5 pointer-events-none" />
              <input
                type="text"
                value={orderSearchQuery}
                onChange={(e) => setOrderSearchQuery(e.target.value)}
                placeholder={t('Tìm kiếm mã đơn hoặc trạng thái...', 'Filter by order ID or status...')}
                className="w-full pl-9 pr-8 py-1.5 text-xs rounded-xl border border-slate-200 focus:outline-hidden focus:ring-2 focus:ring-blue-500 focus:border-blue-500 bg-slate-50/50"
              />
              {orderSearchQuery && (
                <button
                  type="button"
                  onClick={() => setOrderSearchQuery('')}
                  className="absolute right-2.5 top-2 text-slate-400 hover:text-slate-600"
                  title={t('Xóa tìm kiếm', 'Clear search')}
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>

            {isLoadingOrders ? (
              <div className="py-8 flex flex-col items-center justify-center text-slate-400 space-y-2">
                <Loader2 className="w-6 h-6 animate-spin text-blue-500" />
                <span className="text-xs">{t('Đang tải danh sách đơn...', 'Loading orders...')}</span>
              </div>
            ) : orders.length === 0 ? (
              <div className="py-8 text-center text-xs text-slate-400">
                {t('Chưa có đơn hàng nào trong hệ thống.', 'No orders available.')}
              </div>
            ) : filteredOrders.length === 0 ? (
              <div className="py-6 text-center text-xs text-slate-500 space-y-2">
                <p>{t(`Không tìm thấy đơn hàng khớp với "${orderSearchQuery}".`, `No orders match "${orderSearchQuery}".`)}</p>
                <button
                  type="button"
                  onClick={() => setOrderSearchQuery('')}
                  className="text-blue-600 underline text-xs font-medium"
                >
                  {t('Xem tất cả đơn hàng', 'Show all orders')}
                </button>
              </div>
            ) : (
              <div className="space-y-2 mt-2.5 max-h-52 overflow-y-auto pr-1">
                {filteredOrders.map((order) => {
                  const isSelected = order.order_id === selectedOrderId;
                  const totalCentavos =
                    order.money?.order_total_centavos ??
                    order.items.reduce(
                      (sum, i) => sum + i.price_centavos + i.freight_value_centavos,
                      0
                    );

                  return (
                    <div
                      key={order.order_id}
                      onClick={() => setSelectedOrderId(order.order_id)}
                      role="button"
                      tabIndex={0}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') {
                          e.preventDefault();
                          setSelectedOrderId(order.order_id);
                        }
                      }}
                      className={`p-2.5 rounded-xl border text-left cursor-pointer transition-all outline-hidden focus-visible:ring-2 focus-visible:ring-blue-500 ${
                        isSelected
                          ? 'border-blue-500 bg-blue-50/50 shadow-xs ring-1 ring-blue-500/30'
                          : 'border-slate-200 hover:border-slate-300 bg-white'
                      }`}
                    >
                      <div className="flex items-center justify-between mb-1 gap-2">
                        <div className="flex items-center space-x-1.5 min-w-0">
                          <span
                            className="font-mono text-xs font-bold text-slate-900 truncate max-w-[140px] sm:max-w-[180px]"
                            title={order.order_id}
                          >
                            {order.order_id}
                          </span>
                          <button
                            type="button"
                            onClick={(e) => handleCopyListOrderId(e, order.order_id)}
                            className="p-1 rounded-md text-slate-400 hover:text-blue-600 hover:bg-blue-50 transition-colors shrink-0 cursor-pointer"
                            title={t('Sao chép mã đơn', 'Copy order ID')}
                            aria-label={t('Sao chép mã đơn', 'Copy order ID')}
                          >
                            {copiedListOrderId === order.order_id ? (
                              <Check className="w-3.5 h-3.5 text-emerald-600" />
                            ) : (
                              <Copy className="w-3.5 h-3.5" />
                            )}
                          </button>
                        </div>
                        <StatusBadge status={order.order_status} />
                      </div>

                      <div className="flex items-center justify-between text-[11px] text-slate-500">
                        <CurrencyDisplay centavos={totalCentavos} />
                        <span>
                          {order.order_purchase_timestamp
                            ? new Date(order.order_purchase_timestamp).toLocaleDateString()
                            : '-'}
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Full Selected Order Detail Card (FR-24) */}
          {selectedOrder ? (
            <OrderDetailCard
              order={selectedOrder}
              onClearSelection={() => setSelectedOrderId(null)}
              onQuickQuery={(prompt) => setInputMessage(prompt)}
            />
          ) : (
            <div className="bg-slate-50 rounded-2xl border border-dashed border-slate-200 p-5 text-center text-xs text-slate-400 space-y-1">
              <Package className="w-6 h-6 mx-auto text-slate-300" />
              <p className="font-medium text-slate-600">
                {t('Chưa chọn đơn hàng cụ thể', 'No order currently selected')}
              </p>
              <p>
                {t(
                  'Chọn một đơn ở danh sách phía trên để xem lộ trình, kiểm tra giao trễ và dòng tiền chi tiết.',
                  'Select an order above to review timeline, delivery SLA, and financial breakdown.'
                )}
              </p>
            </div>
          )}

          {/* Quick Policy Reference Card */}
          <div className="bg-slate-900 text-white rounded-2xl p-4 shadow-md space-y-3">
            <div className="flex items-center space-x-2 text-blue-400">
              <BookOpen className="w-4 h-4" />
              <span className="text-xs font-bold uppercase tracking-wider">
                {t('Chính sách áp dụng', 'Active Policies')}
              </span>
            </div>
            <p className="text-xs text-slate-300 leading-relaxed">
              {t(
                'Mọi thao tác hủy đơn và hoàn tiền đều tự động đối chiếu các điều khoản chính sách AMAZON-1.0 trước khi tạo đề nghị.',
                'Cancellations and refunds automatically verify AMAZON-1.0 policy clauses before issuing quotes.'
              )}
            </p>
            <div className="flex flex-wrap gap-1.5 pt-1">
              {['POL-01', 'POL-02', 'CANC-01', 'REF-01', 'DISP-01'].map((code) => (
                <button
                  key={code}
                  onClick={() => handleOpenClause(code)}
                  className="px-2 py-1 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-md text-[11px] font-mono border border-slate-700 transition-colors cursor-pointer"
                >
                  {code}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Center Column: Chat Conversation Stream (M3-02) */}
        <div className="lg:col-span-7 xl:col-span-8 flex flex-col bg-white rounded-2xl shadow-xs border border-slate-200 h-[calc(100vh-8rem)] min-h-[620px] max-h-[880px] sticky top-20">
          {/* Header */}
          <div className="px-5 py-3.5 border-b border-slate-100 flex items-center justify-between bg-slate-50/50 rounded-t-2xl">
            <div className="flex items-center space-x-3">
              <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center text-white shadow-xs">
                <Sparkles className="w-4 h-4" />
              </div>
              <div>
                <h3 className="text-sm font-bold text-slate-900">
                  {t('Trợ lý AI Order Care', 'Order Care Assistant')}
                </h3>
                <div className="text-[11px] text-slate-500 flex items-center space-x-1.5 flex-wrap">
                  <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
                  {selectedOrder ? (
                    <span className="inline-flex items-center space-x-1">
                      <span>{t('Đang gắn đơn:', 'Focused on:')}</span>
                      <span className="font-mono font-bold text-slate-800">
                        {selectedOrder.order_id.substring(0, 14)}...
                      </span>
                      <button
                        type="button"
                        onClick={(e) => handleCopyListOrderId(e, selectedOrder.order_id)}
                        className="p-1 rounded-md text-slate-400 hover:text-blue-600 hover:bg-slate-100 transition-colors cursor-pointer"
                        title={t('Sao chép mã đơn', 'Copy order ID')}
                      >
                        {copiedListOrderId === selectedOrder.order_id ? (
                          <Check className="w-3 h-3 text-emerald-600" />
                        ) : (
                          <Copy className="w-3 h-3" />
                        )}
                      </button>
                    </span>
                  ) : (
                    <span>{t('Chưa chọn đơn hàng', 'No order selected')}</span>
                  )}
                </div>
              </div>
            </div>

            {lastAudit && (
              <div className="hidden sm:flex items-center space-x-2 text-[11px] font-mono text-slate-500 bg-white px-2.5 py-1 rounded-lg border border-slate-200">
                <span>Calls: {lastAudit.model_calls}</span>
                <span>•</span>
                <span>Tools: {lastAudit.tool_calls}</span>
                <span>•</span>
                <span>{lastAudit.duration_seconds}s</span>
              </div>
            )}
          </div>

          {/* Messages Stream */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {messages.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-center max-w-md mx-auto p-6 space-y-3">
                <div className="w-12 h-12 rounded-2xl bg-blue-50 text-blue-600 flex items-center justify-center shadow-inner">
                  <Sparkles className="w-6 h-6" />
                </div>
                <h4 className="font-bold text-slate-900 text-sm">
                  {t('Xin chào! Tôi có thể giúp gì cho đơn hàng của bạn?', 'Hello! How can I assist with your order?')}
                </h4>
                <p className="text-xs text-slate-500">
                  {t(
                    'Bạn có thể hỏi về tiến độ giao hàng, kiểm tra điều kiện hủy đơn, hoàn tiền hoặc tra cứu chính sách bảo hành.',
                    'Ask about delivery timeline, cancel/refund eligibility, or warranty policies.'
                  )}
                </p>
                <div className="flex flex-wrap gap-2 justify-center pt-2">
                  {[
                    t('Đơn hàng của tôi khi nào giao?', 'When will my order arrive?'),
                    t('Tôi muốn hủy đơn hàng này', 'I want to cancel this order'),
                    t('Chính sách hoàn tiền như thế nào?', 'What is the refund policy?'),
                  ].map((preset, idx) => (
                    <button
                      key={idx}
                      onClick={() => setInputMessage(preset)}
                      className="text-[11px] bg-slate-100 hover:bg-slate-200 text-slate-700 px-3 py-1.5 rounded-full transition-colors"
                    >
                      {preset}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((msg, index) => {
                const isUser = msg.sender_role === 'customer';
                const resolvedOrder = !isUser ? resolveOrderForMessage(msg) : undefined;
                const hasOrderCard = Boolean(resolvedOrder && resolvedOrder.items && resolvedOrder.items.length > 0);
                const { before, after, hasReplaced } = splitMessageContentForCard(msg.content, hasOrderCard);

                return (
                  <div
                    key={msg.message_id || index}
                    className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}
                  >
                    <div
                      className={`${
                        hasOrderCard ? 'max-w-[95%] sm:max-w-[88%]' : 'max-w-[85%] sm:max-w-[80%]'
                      } rounded-2xl p-4 text-sm leading-relaxed ${
                        isUser
                          ? 'bg-blue-600 text-white rounded-br-xs shadow-xs'
                          : 'bg-slate-100 text-slate-900 rounded-bl-xs border border-slate-200/80 shadow-2xs'
                      }`}
                    >
                      {/* Render nội dung: Markdown cho phản hồi của tác tử */}
                      {isUser ? (
                        <div className="whitespace-pre-wrap">{msg.content}</div>
                      ) : (
                        <div className="text-slate-900 leading-relaxed font-sans space-y-2">
                          {before && (
                            <ReactMarkdown
                              remarkPlugins={[remarkGfm]}
                              components={markdownComponents}
                            >
                              {before}
                            </ReactMarkdown>
                          )}

                          {/* Thẻ sản phẩm UI tùy biến (Order Items Chat Card) thay thế các gạch đầu dòng */}
                          {hasOrderCard && resolvedOrder && (
                            <div className={hasReplaced ? 'my-2.5' : 'mt-3'}>
                              <OrderItemsChatCard
                                order={resolvedOrder}
                                onSelectOrder={(oid) => setSelectedOrderId(oid)}
                              />
                            </div>
                          )}

                          {after && (
                            <ReactMarkdown
                              remarkPlugins={[remarkGfm]}
                              components={markdownComponents}
                            >
                              {after}
                            </ReactMarkdown>
                          )}
                        </div>
                      )}

                      <div
                        className={`text-[10px] mt-2 font-mono ${
                          isUser ? 'text-blue-200 text-right' : 'text-slate-400'
                        }`}
                      >
                        {new Date(msg.created_at_utc).toLocaleTimeString([], {
                          hour: '2-digit',
                          minute: '2-digit',
                        })}
                      </div>
                    </div>
                  </div>
                );
              })
            )}

            {isSending && (
              <div className="flex justify-start">
                <div className="bg-slate-100 rounded-2xl rounded-bl-xs px-4 py-3 border border-slate-200 flex items-center space-x-2 text-xs text-slate-600 shadow-2xs">
                  <Loader2 className="w-3.5 h-3.5 animate-spin text-blue-600" />
                  <span className="font-medium">
                    {t(
                      'Tôi đang kiểm tra và đối chiếu chính sách...',
                      'Checking and verifying policies...'
                    )}
                  </span>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Action Quote Proposal Card (M3-04) */}
          {activeQuote && (
            <ActionQuoteCard
              quote={activeQuote}
              onConfirm={handleConfirmQuoteAction}
              onDismiss={() => setActiveQuote(null)}
              onOpenClause={handleOpenClause}
              isConfirming={isConfirmingQuote}
            />
          )}

          {quoteConfirmSuccess && (
            <div className="mx-4 mb-2 p-3 rounded-xl bg-emerald-50 border border-emerald-300 text-emerald-800 text-xs flex items-center justify-between">
              <span>{quoteConfirmSuccess}</span>
              <button onClick={() => setQuoteConfirmSuccess(null)}>
                <X className="w-4 h-4 text-emerald-600" />
              </button>
            </div>
          )}

          {/* Input Box */}
          <form onSubmit={handleSendMessage} className="p-3.5 border-t border-slate-100 flex items-center space-x-2">
            <input
              type="text"
              value={inputMessage}
              onChange={(e) => setInputMessage(e.target.value)}
              placeholder={t('Nhập tin nhắn cần hỗ trợ...', 'Type your question or request...')}
              className="flex-1 px-4 py-2 text-sm rounded-xl border border-slate-300 focus:outline-hidden focus:ring-2 focus:ring-blue-500 focus:border-blue-500 transition-all"
              disabled={isSending}
            />
            <button
              type="submit"
              disabled={isSending || !inputMessage.trim()}
              className="p-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-xl shadow-xs disabled:opacity-40 transition-all shrink-0"
              title={t('Gửi tin nhắn', 'Send message')}
            >
              <Send className="w-4 h-4" />
            </button>
          </form>
        </div>
      </div>

      {/* Policy Drawer (M3-03) */}
      <PolicyClauseDrawer
        clauseId={openedClauseId}
        policyVersion={openedPolicyVersion}
        usedClauses={usedPolicyClauses}
        onSelectClause={(cid, ver) => handleOpenClause(cid, ver || 'AMAZON-1.0')}
        onClose={() => setOpenedClauseId(null)}
      />

      {/* Case Tracking Drawer (M3-05) */}
      <CustomerCasesDrawer
        isOpen={isCasesDrawerOpen}
        onClose={() => setIsCasesDrawerOpen(false)}
        onSelectOrder={(oid) => setSelectedOrderId(oid)}
      />
    </div>
  );
};
