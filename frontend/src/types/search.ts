export type SearchType =
  | 'keyword'
  | 'vector'
  | 'hybrid'

export interface SearchRequest {
  user_id: string
  query: string
  search_type: SearchType
}

export interface SearchResult {
  rank: number
  document_id: string
  version_id: string
  name: string
  chunk_id: string
  heading: string
  content: string
  score: number
}

export interface SearchResponse {
  search_id: string
  query: string
  search_type: SearchType
  elapsed_ms: number
  results: SearchResult[]
}

export interface DocumentContentResponse {
  document_id: string
  version_id: string
  version_no: number
  name: string
  file_name: string
  file_type: string
  status: string
  is_active: boolean
  content: string
}