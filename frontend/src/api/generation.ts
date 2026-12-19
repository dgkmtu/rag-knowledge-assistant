import { apiRequest } from './client'
import { GENERATION_API_BASE } from '../constants'

import type {
  GenerationRequest,
  GenerationResponse,
  FeedbackRequest,
  FeedbackResponse,
} from '../types/generation'

export async function generateAnswer(
  request: GenerationRequest,
): Promise<GenerationResponse> {
  return apiRequest<GenerationResponse>(
    `${GENERATION_API_BASE}/generations`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(request),
    },
  )
}

export async function updateFeedback(
  generationId: string,
  request: FeedbackRequest,
): Promise<FeedbackResponse> {
  return apiRequest<FeedbackResponse>(
    `${GENERATION_API_BASE}/generations/${generationId}/feedback`,
    {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(request),
    },
  )
}