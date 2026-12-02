import { request } from "@utils";

const API_PATH = "/ai/usage";

export interface UsageRangeQuery {
  date_from?: string;
  date_to?: string;
}

export interface UsageSummary {
  call_count: number;
  total_tokens: number;
  prompt_tokens: number;
  completion_tokens: number;
  estimated_cost: number | null;
  currency: string | null;
  cost_available: boolean;
  chat_tokens: number;
  embedding_tokens: number;
  cost_hint: string | null;
}

export interface UsageTrendPoint {
  day: string;
  call_count: number;
  total_tokens: number;
  estimated_cost: number | null;
}

export interface UsageBreakdownItem {
  key: string;
  label: string;
  call_count: number;
  total_tokens: number;
  estimated_cost: number | null;
}

export interface UsageListItem {
  id: number;
  user_id: number | null;
  username: string | null;
  model: string;
  scene: string;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  estimated: boolean;
  estimated_cost: number | null;
  created_time: string;
}

export const AiUsageAPI = {
  summary(params: UsageRangeQuery) {
    return request<ApiResponse<UsageSummary>>({
      url: `${API_PATH}/summary`,
      method: "get",
      params,
    });
  },

  trend(params: UsageRangeQuery) {
    return request<ApiResponse<UsageTrendPoint[]>>({
      url: `${API_PATH}/trend`,
      method: "get",
      params,
    });
  },

  breakdown(params: UsageRangeQuery & { by: "model" | "user" }) {
    return request<ApiResponse<UsageBreakdownItem[]>>({
      url: `${API_PATH}/breakdown`,
      method: "get",
      params,
    });
  },

  list(params: UsageRangeQuery & PageQuery) {
    return request<ApiResponse<PageResult<UsageListItem>>>({
      url: `${API_PATH}/list`,
      method: "get",
      params,
    });
  },
};
