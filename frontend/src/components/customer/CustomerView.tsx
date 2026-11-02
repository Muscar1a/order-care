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
} from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { useLanguage } from '../../context/LanguageContext';
import { ordersApi, conversationsApi, policiesApi, quotesApi, actionsApi } from '../../api';
import type { Order, Conversation, Message, PolicyClause, ActionQuote, TurnExecutionAudit } from '../../types';
import { StatusBadge } from '../common/StatusBadge';
import { CurrencyDisplay } from '../common/CurrencyDisplay';

export const CustomerView: React.FC = () => {
  const { t } = useLanguage();

  const [orders, setOrders] = useState<Order[]>([]);
  const [selectedOrderId, setSelectedOrderId] = useState<string | null>(null);
  const [activeConversation, setActiveConversation] = useState<Conversation | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputMessage, setInputMessage] = useState('');
  const [isLoadingOrders, setIsLoadingOrders] = useState(true);
  const [isSending, setIsSending] = useState(false);

  // Proposal quote confirmation card (M3-04)
  const [activeQuote, setActiveQuote] = useState<ActionQuote | null>(null);
  const [isConfirmingQuote, setIsConfirmingQuote] = useState(false);
  const [quoteConfirmSuccess, setQuoteConfirmSuccess] = useState<string | null>(null);

  // Policy modal/drawer (M3-03)
  const [selectedClause, setSelectedClause] = useState<PolicyClause | null>(null);
  const [isLoadingClause, setIsLoadingClause] = useState(false);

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
        if (res.orders && res.orders.length > 0) {
          setSelectedOrderId(res.orders[0].order_id);
        }
      } catch (err) {
        console.error('Failed to load orders:', err);
      } finally {
        setIsLoadingOrders(false);
      }
    };
    loadOrders();
  }, []);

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

      const asstMsg: Message = {
        ...res.assistant_message,
        thought: res.thought,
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

  const handleOpenClause = async (clauseId: string, version = 'DEMO-1.0') => {
    try {
      setIsLoadingClause(true);
      const clause = await policiesApi.getClause(version, clauseId);
      setSelectedClause(clause);
    } catch (err) {
      console.error('Failed to load clause:', err);
    } finally {
      setIsLoadingClause(false);
    }
  };

  const handleConfirmQuoteAction = async () => {
    if (!activeQuote) return;
    try {
      setIsConfirmingQuote(true);
      if (activeQuote.action_type === 'cancel') {
        await actionsApi.createCancelRequest(activeQuote.confirmation_token);
      } else {
        await actionsApi.createRefundRequest(activeQuote.confirmation_token);
      }
      setQuoteConfirmSuccess(
        t(
          `Đã gửi thành công yêu cầu ${activeQuote.action_type === 'cancel' ? 'hủy đơn' : 'hoàn tiền'} tới máy chủ. Hồ sơ đang chờ người duyệt thẩm định.`,
          `Successfully submitted ${activeQuote.action_type} request to server. Awaiting reviewer approval.`
        )
      );
      setActiveQuote(null);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : 'Lỗi xác nhận đề nghị.');
    } finally {
      setIsConfirmingQuote(false);
    }
  };

  const selectedOrder = orders.find((o) => o.order_id === selectedOrderId);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column: Order Selector Card (FR-24) */}
        <div className="lg:col-span-4 space-y-4">
          <div className="bg-white rounded-2xl shadow-xs border border-slate-200 p-4">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div className="flex items-center space-x-2">
                <Package className="w-5 h-5 text-blue-600" />
                <h2 className="font-bold text-slate-900 text-sm">
                  {t('Đơn hàng của bạn', 'My Orders')}
                </h2>
              </div>
              <span className="text-xs text-slate-400 font-mono">
                {orders.length} {t('đơn', 'orders')}
              </span>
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
            ) : (
              <div className="space-y-2.5 mt-3 max-h-[500px] overflow-y-auto pr-1">
                {orders.map((order) => {
                  const isSelected = order.order_id === selectedOrderId;
                  const totalCentavos = order.items.reduce(
                    (sum, i) => sum + i.price_centavos + i.freight_value_centavos,
                    0
                  );

                  return (
                    <div
                      key={order.order_id}
                      onClick={() => setSelectedOrderId(order.order_id)}
                      className={`p-3 rounded-xl border text-left cursor-pointer transition-all ${
                        isSelected
                          ? 'border-blue-500 bg-blue-50/40 shadow-xs'
                          : 'border-slate-200 hover:border-slate-300 bg-white'
                      }`}
                    >
                      <div className="flex items-center justify-between mb-1.5">
                        <span className="font-mono text-xs font-bold text-slate-900 truncate max-w-[170px]">
                          {order.order_id}
                        </span>
                        <StatusBadge status={order.order_status} />
                      </div>

                      <div className="flex items-center justify-between text-xs text-slate-500">
                        <CurrencyDisplay centavos={totalCentavos} />
                        <span className="text-[11px]">
                          {new Date(order.order_purchase_timestamp).toLocaleDateString()}
                        </span>
                      </div>

                      <div className="mt-2 pt-2 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-400">
                        <span>{t('Dự kiến giao:', 'Est. delivery:')}</span>
                        <span className="font-medium text-slate-600">
                          {new Date(order.order_estimated_delivery_date).toLocaleDateString()}
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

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
                'Mọi thao tác hủy đơn và hoàn tiền đều tự động đối chiếu các điều khoản chính sách DEMO-1.0 trước khi tạo đề nghị.',
                'Cancellations and refunds automatically verify DEMO-1.0 policy clauses before issuing quotes.'
              )}
            </p>
            <div className="flex flex-wrap gap-1.5 pt-1">
              {['POL-01', 'POL-02', 'CANC-01', 'REF-01', 'DISP-01'].map((code) => (
                <button
                  key={code}
                  onClick={() => handleOpenClause(code)}
                  className="px-2 py-1 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-md text-[11px] font-mono border border-slate-700 transition-colors"
                >
                  {code}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Center Column: Chat Conversation Stream (M3-02) */}
        <div className="lg:col-span-8 flex flex-col bg-white rounded-2xl shadow-xs border border-slate-200 h-[640px]">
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
                <div className="text-[11px] text-slate-500 flex items-center space-x-1.5">
                  <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
                  <span>
                    {selectedOrder
                      ? `${t('Đang gắn với đơn', 'Focused on')}: ${selectedOrder.order_id.substring(0, 14)}...`
                      : t('Chưa chọn đơn hàng', 'No order selected')}
                  </span>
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

                return (
                  <div
                    key={msg.message_id || index}
                    className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}
                  >
                    <div
                      className={`max-w-[85%] sm:max-w-[80%] rounded-2xl p-4 text-sm leading-relaxed ${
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
                          <ReactMarkdown
                            remarkPlugins={[remarkGfm]}
                            components={{
                              p: ({ children }) => <p className="mb-2 last:mb-0 leading-relaxed">{children}</p>,
                              strong: ({ children }) => <strong className="font-semibold text-slate-900">{children}</strong>,
                              em: ({ children }) => <em className="italic">{children}</em>,
                              code: ({ node, className, children, ...props }: any) => {
                                const text = String(children).replace(/\n$/, '');
                                if (/^(POL|REF|CANC|NOTIF)-\d+$/i.test(text.trim())) {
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
                              ul: ({ children }) => <ul className="list-disc pl-5 mb-2 space-y-1">{children}</ul>,
                              ol: ({ children }) => <ol className="list-decimal pl-5 mb-2 space-y-1">{children}</ol>,
                              li: ({ children }) => <li className="leading-relaxed">{children}</li>,
                            }}
                          >
                            {msg.content}
                          </ReactMarkdown>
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
            <div className="mx-4 mb-2 p-3.5 rounded-xl bg-gradient-to-r from-amber-50 to-orange-50 border border-amber-300 text-amber-950 shadow-sm animate-in fade-in slide-in-from-bottom-2">
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center space-x-2">
                  <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
                  <span className="font-bold text-xs uppercase tracking-wider text-amber-900">
                    {t('Đề nghị thao tác tài chính tạm thời', 'Temporary Financial Action Quote')}
                  </span>
                </div>
                <span className="text-[11px] font-mono bg-amber-200/60 px-2 py-0.5 rounded text-amber-800">
                  {activeQuote.action_type.toUpperCase()}
                </span>
              </div>

              <div className="grid grid-cols-2 gap-2 text-xs mb-3">
                <div>
                  <span className="text-amber-700/80 block">{t('Số tiền đề xuất:', 'Proposed Amount:')}</span>
                  <CurrencyDisplay centavos={activeQuote.amount_centavos} className="text-sm text-amber-950 font-bold" />
                </div>
                <div>
                  <span className="text-amber-700/80 block">{t('Điều khoản căn cứ:', 'Policy Basis:')}</span>
                  <button
                    onClick={() => handleOpenClause(activeQuote.policy_clause_id)}
                    className="font-mono text-blue-700 underline font-semibold"
                  >
                    {activeQuote.policy_clause_id}
                  </button>
                </div>
              </div>

              <div className="flex items-center space-x-2">
                <button
                  onClick={handleConfirmQuoteAction}
                  disabled={isConfirmingQuote}
                  className="flex-1 py-1.5 px-3 bg-amber-600 hover:bg-amber-700 text-white rounded-lg text-xs font-semibold shadow-xs flex items-center justify-center space-x-1.5 transition-colors"
                >
                  {isConfirmingQuote ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <>
                      <span>{t('Xác nhận đề nghị (Gửi máy chủ)', 'Confirm Proposal (Submit to Server)')}</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </>
                  )}
                </button>
                <button
                  onClick={() => setActiveQuote(null)}
                  className="py-1.5 px-3 bg-white border border-amber-300 hover:bg-amber-100/50 text-amber-900 rounded-lg text-xs font-semibold transition-colors"
                >
                  {t('Hủy', 'Dismiss')}
                </button>
              </div>
            </div>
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

      {/* Policy Modal / Drawer (M3-03) */}
      {selectedClause && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4 animate-in fade-in">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-2xl border border-slate-200 space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div className="flex items-center space-x-2">
                <BookOpen className="w-5 h-5 text-blue-600" />
                <h3 className="font-bold text-slate-900 text-base">
                  {selectedClause.clause_id} — {selectedClause.title}
                </h3>
              </div>
              <button
                onClick={() => setSelectedClause(null)}
                className="p-1 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="space-y-2 text-xs">
              <div className="flex items-center justify-between text-slate-500">
                <span>{t('Phiên bản chính sách:', 'Policy Version:')} <strong>{selectedClause.policy_version}</strong></span>
                <span>{t('Chủ đề:', 'Topic:')} <strong className="uppercase">{selectedClause.topic}</strong></span>
              </div>
              <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 text-slate-800 leading-relaxed max-h-60 overflow-y-auto whitespace-pre-wrap font-sans">
                {selectedClause.text_content}
              </div>
            </div>

            <div className="pt-2 flex justify-end">
              <button
                onClick={() => setSelectedClause(null)}
                className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-800 rounded-xl text-xs font-semibold transition-colors"
              >
                {t('Đóng', 'Close')}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
