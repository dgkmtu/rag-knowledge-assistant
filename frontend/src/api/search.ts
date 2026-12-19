import { apiRequest } from './client'
import { SEARCH_API_BASE } from '../constants'

import type {
  SearchRequest,
  SearchResponse,
  DocumentContentResponse,
} from '../types/search'

export async function searchDocuments(
    request: SearchRequest,
): Promise<SearchResponse> {
    return apiRequest<SearchResponse>(
        `${SEARCH_API_BASE}/search`,
        {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(request),
        },
    )
}

export async function getDocumentContent(
    userId: string,
    documentId: string,
    versionId: string,
): Promise<DocumentContentResponse> {
    const params = new URLSearchParams({
        user_id: userId,
    })

    return apiRequest<DocumentContentResponse>(
        `${SEARCH_API_BASE}/documents/${documentId}/versions/${versionId}/content?${params}`,
        {
            method: 'GET',
        },
    )
}