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
} from '../types';

export const authApi = {
  async getDemoAccounts(): Promise<DemoAccount[]> {
    return apiFetch<DemoAccount[]>('/auth/demo-accounts');
  },

  async login(username: string, password: string): Promise<AuthMeOutput> {
    const res = await apiFetch<AuthMeOutput>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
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

  async submitDecision(requestId: string, decision: 'approved' | 'rejected', reason: string): Promise<void> {
    return apiFetch(`/action-requests/${requestId}/decision`, {
      method: 'POST',
      body: JSON.stringify({ decision, reason }),
    });
  },

  async executeAction(requestId: string): Promise<void> {
    return apiFetch(`/action-requests/${requestId}/execute`, {
      method: 'POST',
      body: JSON.stringify({}),
    });
  },
};

export const supportApi = {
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
  async getClause(version: string, clauseId: string): Promise<PolicyClause> {
    return apiFetch<PolicyClause>(`/policies/${version}/clauses/${clauseId}`);
  },
};

export const systemApi = {
  async getStatus(): Promise<{ status: string }> {
    return apiFetch<{ status: string }>('/system/status');
  },
};
