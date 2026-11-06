import { apiFetch, setCsrfToken } from './client';
import type {
  AuthMeOutput,
  DemoAccount,
  OrderPage,
  Order,
  Conversation,
  ChatTurnOutput,
  ActionQuote,
  SupportCase,
  ActionRequest,
  PolicyClause,
  ProductCatalogResponse,
  CheckoutInput,
  CheckoutOutput,
} from '../types';

export const authApi = {
  async register(email: string, passwordDigest: string, fullName: string): Promise<AuthMeOutput> {
    const res = await apiFetch<AuthMeOutput>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password: passwordDigest, full_name: fullName }),
    });
    setCsrfToken(res.csrf_token);
    return res;
  },

  async login(emailOrUsername: string, passwordDigest: string): Promise<AuthMeOutput> {
    const res = await apiFetch<AuthMeOutput>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email: emailOrUsername, password: passwordDigest }),
    });
    setCsrfToken(res.csrf_token);
    return res;
  },

  async logout(): Promise<void> {
    try {
      await apiFetch('/auth/logout', { method: 'POST' });
    } finally {
      setCsrfToken(null);
    }
  },

  async getMe(): Promise<AuthMeOutput> {
    const res = await apiFetch<AuthMeOutput>('/auth/me');
    setCsrfToken(res.csrf_token);
    return res;
  },
};

export const ordersApi = {
  async listOrders(limit = 20, after?: string): Promise<OrderPage> {
    const params = new URLSearchParams({ limit: limit.toString() });
    if (after) params.append('after', after);
    return apiFetch<OrderPage>(`/orders?${params.toString()}`);
  },

  async getOrder(orderId: string): Promise<Order> {
    return apiFetch<Order>(`/orders/${orderId}`);
  },

  async transitionStatus(orderId: string, newStatus: string): Promise<Order> {
    return apiFetch<Order>(`/orders/${orderId}/transition-status`, {
      method: 'POST',
      body: JSON.stringify({ new_status: newStatus }),
    });
  },
};

export const conversationsApi = {
  async createConversation(selectedOrderId?: string): Promise<Conversation> {
    return apiFetch<Conversation>('/conversations', {
      method: 'POST',
      body: JSON.stringify({ selected_order_id: selectedOrderId || null }),
    });
  },

  async getConversation(conversationId: string): Promise<Conversation> {
    return apiFetch<Conversation>(`/conversations/${conversationId}`);
  },

  async updateConversationOrder(conversationId: string, orderId: string): Promise<Conversation> {
    return apiFetch<Conversation>(`/conversations/${conversationId}`, {
      method: 'PATCH',
      body: JSON.stringify({ selected_order_id: orderId }),
    });
  },

  async chat(
    conversationId: string,
    content: string,
    idempotencyKey: string,
    scenarioId?: string,
    systemPrompt?: string
  ): Promise<ChatTurnOutput> {
    return apiFetch<ChatTurnOutput>(`/conversations/${conversationId}/chat`, {
      method: 'POST',
      body: JSON.stringify({
        content,
        idempotency_key: idempotencyKey,
        scenario_id: scenarioId || null,
        system_prompt: systemPrompt || null,
      }),
    });
  },
};

export const quotesApi = {
  async createQuote(orderId: string, actionType: 'cancel' | 'refund', reason: string): Promise<ActionQuote> {
    return apiFetch<ActionQuote>(`/orders/${orderId}/quotes`, {
      method: 'POST',
      body: JSON.stringify({ action_type: actionType, reason }),
    });
  },

  async confirmQuote(confirmationToken: string): Promise<ActionQuote> {
    return apiFetch<ActionQuote>('/quotes/confirm', {
      method: 'POST',
      body: JSON.stringify({ confirmation_token: confirmationToken }),
    });
  },
};

export const actionsApi = {
  async listApprovals(): Promise<ActionRequest[]> {
    return apiFetch<ActionRequest[]>('/approvals');
  },

  async listCustomerActionRequests(): Promise<ActionRequest[]> {
    return apiFetch<ActionRequest[]>('/customer/action-requests');
  },

  async getActionRequest(requestId: string): Promise<ActionRequest> {
    return apiFetch<ActionRequest>(`/action-requests/${requestId}`);
  },

  async createCancelRequest(confirmationToken: string): Promise<ActionRequest> {
    return apiFetch<ActionRequest>('/action-requests/cancel', {
      method: 'POST',
      body: JSON.stringify({ confirmation_token: confirmationToken }),
    });
  },

  async createRefundRequest(confirmationToken: string): Promise<ActionRequest> {
    return apiFetch<ActionRequest>('/action-requests/refund', {
      method: 'POST',
      body: JSON.stringify({ confirmation_token: confirmationToken }),
    });
  },

  async withdrawRequest(requestId: string): Promise<ActionRequest> {
    return apiFetch<ActionRequest>(`/action-requests/${requestId}/withdraw`, {
      method: 'POST',
    });
  },

  async submitDecision(
    requestId: string,
    decision: 'approved' | 'rejected',
    reason: string,
    requestVersion = 1
  ): Promise<void> {
    return apiFetch(`/action-requests/${requestId}/decision`, {
      method: 'POST',
      body: JSON.stringify({ decision, reason, request_version: requestVersion }),
    });
  },

  async executeAction(requestId: string, idempotencyKey?: string): Promise<void> {
    const key =
      idempotencyKey || `idemp_exec_${Date.now()}_${Math.random().toString(36).substring(2, 8)}`;
    return apiFetch(`/action-requests/${requestId}/execute`, {
      method: 'POST',
      body: JSON.stringify({ idempotency_key: key }),
    });
  },
};

export const supportApi = {
  async listCustomerSupportCases(): Promise<SupportCase[]> {
    return apiFetch<SupportCase[]>('/customer/support-cases');
  },

  async listAgentSupportCases(status?: string): Promise<SupportCase[]> {
    const params = new URLSearchParams();
    if (status) params.append('status', status);
    return apiFetch<SupportCase[]>(`/agent/support-cases?${params.toString()}`);
  },

  async getSupportCase(caseId: string): Promise<SupportCase> {
    return apiFetch<SupportCase>(`/support-cases/${caseId}`);
  },

  async updateSupportCase(caseId: string, status?: string, notes?: string): Promise<SupportCase> {
    return apiFetch<SupportCase>(`/support-cases/${caseId}`, {
      method: 'PATCH',
      body: JSON.stringify({ status: status || null, notes: notes || null }),
    });
  },
};

export const policiesApi = {
  async getClause(version: string, clauseId: string, language?: string): Promise<PolicyClause> {
    const query = language ? `?language=${encodeURIComponent(language)}` : '';
    return apiFetch<PolicyClause>(`/policies/${version}/clauses/${clauseId}${query}`);
  },
};

export const systemApi = {
  async getStatus(): Promise<{ status: string }> {
    return apiFetch<{ status: string }>('/system/status');
  },
};

export const catalogApi = {
  async getProducts(params?: {
    category?: string;
    search?: string;
    sort_by?: string;
  }): Promise<ProductCatalogResponse> {
    const sp = new URLSearchParams();
    if (params?.category) sp.append('category', params.category);
    if (params?.search) sp.append('search', params.search);
    if (params?.sort_by) sp.append('sort_by', params.sort_by);
    const qs = sp.toString() ? `?${sp.toString()}` : '';
    return apiFetch<ProductCatalogResponse>(`/products${qs}`);
  },

  async checkout(payload: CheckoutInput): Promise<CheckoutOutput> {
    return apiFetch<CheckoutOutput>('/customer/checkout', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },
};
