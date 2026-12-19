export interface GenerationRequest {
  user_id: string
  search_id: string
  version_ids: string[]
}

export interface GenerationReference {
  document_id: string
  version_id: string
  name: string
  excerpt: string
}

export interface GenerationResponse {
  generation_id: string
  search_id: string
  answer: string
  references: GenerationReference[]
  missing_information: string[]
  warnings: string[]
  elapsed_ms: number
}

export type FeedbackType = 'GOOD' | 'BAD'

export interface FeedbackRequest {
  user_id: string
  feedback: FeedbackType
}

export interface FeedbackResponse {
  generation_id: string
  feedback: FeedbackType
}
