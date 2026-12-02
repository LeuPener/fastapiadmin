import { request } from "@utils";

const API_PATH = "/rag/evaluation";

const EvaluationAPI = {
  listCase(query: EvalCasePageQuery) {
    return request<ApiResponse<PageResult<EvalCaseTable>>>({
      url: `${API_PATH}/case/list`,
      method: "get",
      params: query,
    });
  },

  createCase(body: EvalCaseForm) {
    return request<ApiResponse<EvalCaseTable>>({
      url: `${API_PATH}/case/create`,
      method: "post",
      data: body,
    });
  },

  updateCase(id: number, body: EvalCaseForm) {
    return request<ApiResponse<EvalCaseTable>>({
      url: `${API_PATH}/case/update/${id}`,
      method: "put",
      data: body,
    });
  },

  deleteCase(body: number[]) {
    return request<ApiResponse>({
      url: `${API_PATH}/case/delete`,
      method: "delete",
      data: body,
    });
  },

  importCase(body: { cases: EvalCaseForm[] }) {
    return request<ApiResponse<EvalCaseTable[]>>({
      url: `${API_PATH}/case/import`,
      method: "post",
      data: body,
    });
  },

  runEval(body: EvalRunRequest) {
    return request<ApiResponse<EvalRunTable>>({
      url: `${API_PATH}/run`,
      method: "post",
      data: body,
    });
  },

  listRun(query: PageQuery) {
    return request<ApiResponse<PageResult<EvalRunTable>>>({
      url: `${API_PATH}/run/list`,
      method: "get",
      params: query,
    });
  },

  getRunDetail(id: number) {
    return request<ApiResponse<EvalRunTable>>({
      url: `${API_PATH}/run/detail/${id}`,
      method: "get",
    });
  },
};

export default EvaluationAPI;

export interface GoldTarget {
  document_id: number;
  chunk_index?: number | null;
}

export interface EvalCasePageQuery extends PageQuery {
  keyword?: string;
  enabled?: boolean;
}

export interface EvalCaseForm {
  question: string;
  gold_targets?: GoldTarget[];
  reference_answer?: string | null;
  enabled?: boolean;
  remark?: string | null;
}

export interface EvalCaseTable extends BaseType {
  question?: string;
  gold_targets?: GoldTarget[] | null;
  reference_answer?: string | null;
  enabled?: boolean;
  remark?: string | null;
}

export type EvalMode = "retrieval" | "generation" | "both";

export interface EvalRunRequest {
  modes?: EvalMode;
  top_k?: number;
  judge_enabled?: boolean;
  case_ids?: number[] | null;
}

export interface EvalRunItem {
  id: number;
  case_id?: number | null;
  question: string;
  hit?: boolean | null;
  rank?: number | null;
  retrieved?: Record<string, unknown>[] | null;
  generated_answer?: string | null;
  context_summary?: string | null;
  reference_answer?: string | null;
  faithfulness?: number | null;
  relevancy?: number | null;
  correctness?: number | null;
  judge_error?: string | null;
}

export interface EvalRunTable extends BaseType {
  modes?: string;
  top_k?: number;
  judge_enabled?: boolean;
  case_count?: number;
  hit_at_k?: number | null;
  mrr?: number | null;
  faithfulness_avg?: number | null;
  relevancy_avg?: number | null;
  correctness_avg?: number | null;
  status?: string;
  error_message?: string | null;
  config_snapshot?: Record<string, unknown> | null;
  items?: EvalRunItem[] | null;
}
