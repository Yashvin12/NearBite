import type { ProposalRecord } from "@/types/owner";

export interface ChatbotCouponBadge {
  code: string;
  title?: string | null;
  discount_type?: string | null;
  discount_value?: number | null;
}

export interface ChatbotSuggestedMess {
  id?: number | null;
  slug?: string | null;
  name: string;
  effective_price?: number | null;
  original_price?: number | null;
  applied_coupon?: ChatbotCouponBadge | null;
  distance_km?: number | null;
  is_open?: boolean | null;
  locality?: string | null;
  rating?: number | null;
  dietary?: string | null;
  monthly_price?: number | null;
  address?: string | null;
  contact?: string | null;
  opening_time?: string | null;
  closing_time?: string | null;
  signature_thali_name?: string | null;
  verified_item_count?: number | null;
}

export interface ChatbotMessagePayload {
  message: string;
  session_id?: string;
  locality?: string;
  lat?: number;
  lng?: number;
  mess_id?: number;
}

export interface ChatbotMessageResponse {
  session_id: string;
  reply: string;
  suggested_messes: ChatbotSuggestedMess[];
  quick_replies: string[];
  source: "n8n" | "local_fallback";
  response_type?: string | null;
  is_mock_data: boolean;
  proposal?: ProposalRecord | null;
}

export interface ChatbotConversationMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  createdAt: string;
  suggestedMesses?: ChatbotSuggestedMess[];
  quickReplies?: string[];
  isMockData?: boolean;
  responseType?: string | null;
  source?: "n8n" | "local_fallback";
}

export interface ChatbotRetryState {
  message: string;
  error: string;
  status?: number;
}
