import { request } from "@utils";

const API_PATH = "/rag/document";

const DocumentAPI = {
  listDocument(query: DocumentPageQuery) {
    return request<ApiResponse<PageResult<DocumentTable>>>({
      url: `${API_PATH}/list`,
      method: "get",
      params: query,
    });
  },

  uploadDocument(body: FormData) {
    return request<ApiResponse<DocumentTable>>({
      url: `${API_PATH}/upload`,
      method: "post",
      data: body,
      headers: { "Content-Type": "multipart/form-data" },
    });
  },

  deleteDocument(body: number[]) {
    return request<ApiResponse>({
      url: `${API_PATH}/delete`,
      method: "delete",
      data: body,
    });
  },

  getDocumentContent(id: number) {
    return request<ApiResponse<DocumentContent>>({
      url: `${API_PATH}/content/${id}`,
      method: "get",
    });
  },

  reindexDocument(id: number) {
    return request<ApiResponse<DocumentTable>>({
      url: `${API_PATH}/reindex/${id}`,
      method: "post",
    });
  },

  searchDocument(body: { query: string; top_k?: number }) {
    return request<ApiResponse<DocumentSearchHit[]>>({
      url: `${API_PATH}/search`,
      method: "post",
      data: body,
    });
  },
};

export default DocumentAPI;

export interface DocumentPageQuery extends PageQuery {
  keyword?: string;
  title?: string;
  filename?: string;
  status?: number;
}

export interface DocumentTable extends BaseType {
  title?: string;
  filename?: string;
  stored_name?: string;
  content_type?: string;
  file_size?: number;
  storage_path?: string;
  file_url?: string;
  status?: number;
  error_message?: string;
  description?: string;
  chunk_count?: number;
  parsed_text?: string;
}

export interface DocumentContent {
  id: number;
  title: string;
  filename: string;
  status: number;
  content: string;
  error_message?: string | null;
}

export interface DocumentSearchHit {
  document_id: number;
  title: string;
  filename: string;
  chunk_index: number;
  content: string;
  score: number;
}
