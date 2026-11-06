export type Role = 'customer' | 'support_agent' | 'agent' | 'approver' | 'operator';

export interface Principal {
  principal_id: string;
  username: string;
  role: Role;
  full_name: string;
  customer_id_mapping: string | null;
}

export interface AuthMeOutput extends Principal {
  csrf_token: string;
}

export interface RegisterPayload {
  email: string;
  password: string;
  full_name: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface DemoAccount {
  principal_id: string;
  username: string;
  password?: string;
  role: Role;
  full_name: string;
  description: string;
}

export interface OrderItem {
  order_item_id: number;
  product_id: string;
  product_name?: string;
  product_name_vi?: string;
  product_name_en?: string;
  category?: string;
  category_name_vi?: string;
  category_name_en?: string;
  seller_id: string;
  price_centavos: number;
  freight_value_centavos: number;
}

export interface OrderPayment {
  payment_sequential: number;
  payment_type: string;
  payment_installments: number;
  payment_value_centavos: number;
}

export interface Order {
  order_id: string;
  customer_id?: string;
  order_status: string;
  order_purchase_timestamp: string;
  order_approved_at: string | null;
  order_delivered_carrier_date: string | null;
  order_delivered_customer_date: string | null;
  order_estimated_delivery_date: string;
  source_type?: 'raw' | 'synthetic' | 'unknown';
  dataset_release_id?: string | null;
  scenario_id?: string | null;
  business_time?: string | null;
  missing_fields?: string[];
  hidden_fields?: string[];
  data_quality?: 'ok' | 'needs_review';
  issues?: string[];
  money?: {
    currency?: string;
    items_total_centavos?: number | null;
    freight_total_centavos?: number | null;
    order_total_centavos?: number | null;
    paid_total_centavos?: number | null;
    difference_centavos?: number | null;
    paid_total_brl?: string | null;
    issues?: string[];
  };
  items: OrderItem[];
  payments: OrderPayment[];
}

export interface OrderPage {
  orders: Order[];
  next_cursor: string | null;
}

export interface Message {
  message_id: string;
  conversation_id: string;
  sender_role: 'customer' | 'assistant' | 'system';
  content: string;
  thought?: string | null;
  message_order: number;
  created_at_utc: string;
  orderAttachment?: Order;
}

export interface Conversation {
  conversation_id: string;
  selected_order_id: string | null;
  scenario_id: string | null;
  created_at_utc: string;
  updated_at_utc: string;
  messages: Message[];
}

export interface TurnExecutionAudit {
  trace_id: string;
  conversation_id: string;
  turn_id: string;
  model_calls: number;
  tool_calls: number;
  total_input_tokens: number;
  total_output_tokens: number;
  duration_seconds: number;
  tools_invoked: string[];
  error_codes: string[];
  status: string;
}

export interface ChatTurnOutput {
  conversation_id: string;
  user_message: Message;
  assistant_message: Message;
  trace_id: string;
  audit: TurnExecutionAudit;
  tool_calls_made: Array<{
    tool: string;
    arguments: Record<string, unknown>;
    status: string;
    result: Record<string, unknown>;
  }>;
  clarification_prompt: string | null;
  grounding_warning: string | null;
  thought?: string | null;
}

export interface PolicyClause {
  clause_id: string;
  rule_id: string;
  topic: string;
  language: 'vi' | 'en';
  title: string;
  text_content: string;
  policy_version: string;
  effective_from: string;
  effective_to: string;
}

export interface ActionQuote {
  quote_id: string;
  order_id: string;
  action_type: 'cancel' | 'refund';
  amount_centavos: number;
  currency: string;
  reason: string;
  policy_clause_id: string;
  policy_version: string;
  confirmation_token: string;
  expires_at_utc: string;
  status: string;
}

export interface SupportCase {
  case_id: string;
  order_id: string;
  principal_id: string;
  scenario_id: string | null;
  issue_type: string;
  source: string;
  status: 'open' | 'in_progress' | 'waiting_customer' | 'waiting_approval' | 'resolved' | 'closed';
  notes: string;
  created_at_utc: string;
  updated_at_utc: string;
}

export interface ActionRequest {
  request_id: string;
  order_id: string;
  action_type: 'cancel' | 'refund';
  amount_centavos: number;
  currency?: string;
  reason: string;
  policy_clause_id: string;
  policy_version: string;
  version?: number;
  status:
    | 'pending'
    | 'pending_approval'
    | 'approved'
    | 'rejected'
    | 'executed'
    | 'withdrawn'
    | 'expired'
    | 'needs_reconfirmation';
  created_at_utc: string;
  decided_at_utc?: string | null;
  decision_reason?: string | null;
  executed_at_utc?: string | null;
}

export interface ProductItem {
  product_id: string;
  category: string;
  category_name_vi: string;
  category_name_en: string;
  name_vi: string;
  name_en: string;
  description_vi: string;
  description_en: string;
  price_centavos: number;
  price_brl: string;
  freight_centavos: number;
  freight_brl: string;
  weight_g: number;
  length_cm: number;
  height_cm: number;
  width_cm: number;
  photos_qty: number;
  rating: number;
  review_count: number;
  badge?: string | null;
}

export interface CategoryItem {
  id: string;
  name_vi: string;
  name_en: string;
  count: number;
}

export interface ProductCatalogResponse {
  products: ProductItem[];
  categories: CategoryItem[];
  total: number;
}

export interface CartItem {
  product: ProductItem;
  quantity: number;
}

export interface CheckoutInput {
  items: {
    product_id: string;
    quantity: number;
  }[];
  payment_type: 'credit_card' | 'boleto' | 'voucher' | 'debit_card';
  shipping_address?: string;
}

export interface CheckoutOutput {
  order_id: string;
  order_status: string;
  items_count: number;
  items_total_centavos: number;
  freight_total_centavos: number;
  order_total_centavos: number;
  order_total_brl: string;
  estimated_delivery_date: string;
  purchase_timestamp: string;
  source_type: string;
}
