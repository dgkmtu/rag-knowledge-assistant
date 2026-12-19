import { useState } from 'react'

import { OPERATOR_USER_ID } from '../constants'

import {
  searchDocuments,
  getDocumentContent,
} from '../api/search'

import { generateAnswer } from '../api/generation'

import type {
  SearchType,
  SearchResult,
  SearchResponse,
  DocumentContentResponse,
} from '../types/search'

import type {
  GenerationResponse,
} from '../types/generation'

import SearchForm from '../components/search/SearchForm'
import SearchResultCard from '../components/search/SearchResultCard'
import DocumentContentModal from '../components/common/DocumentContentModal'
import GenerationResult from '../components/generation/GenerationResult'

interface DocumentPreview {
  name: string
  content: DocumentContentResponse | null
  error: string | null
}

export default function OperatorPage() {
  const [query, setQuery] = useState('')

  const [searchType, setSearchType] =
    useState<SearchType>('hybrid')

  const [searchResponse, setSearchResponse] =
    useState<SearchResponse | null>(null)

  const [loading, setLoading] = useState(false)

  const [error, setError] =
    useState<string | null>(null)

  const [selectedVersionIds, setSelectedVersionIds] =
    useState<string[]>([])

  const [preview, setPreview] =
    useState<DocumentPreview | null>(null)

  const [generationResponse, setGenerationResponse] =
    useState<GenerationResponse | null>(null)

  const [generating, setGenerating] =
    useState(false)

  const [generationError, setGenerationError] =
    useState<string | null>(null)

  async function handleSearch() {
    const trimmedQuery = query.trim()

    if (!trimmedQuery || loading || generating) {
      return
    }

    setLoading(true)
    setError(null)
    setSearchResponse(null)
    setSelectedVersionIds([])
    setPreview(null)

    setGenerationResponse(null)
    setGenerationError(null)

    try {
      const response = await searchDocuments({
        user_id: OPERATOR_USER_ID,
        query: trimmedQuery,
        search_type: searchType,
      })

      setSearchResponse(response)

    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : '検索に失敗しました。',
      )

    } finally {
      setLoading(false)
    }
  }

  function handleToggleDocument(versionId: string) {
    if (generating) {
      return
    }

    setSelectedVersionIds((previous) => {
      if (previous.includes(versionId)) {
        return previous.filter(
          (id) => id !== versionId,
        )
      }

      if (previous.length >= 3) {
        return previous
      }

      return [...previous, versionId]
    })

    setGenerationResponse(null)
    setGenerationError(null)
  }

  async function handleViewContent(
    result: SearchResult,
  ) {
    const pending: DocumentPreview = {
      name: result.name,
      content: null,
      error: null,
    }

    setPreview(pending)

    try {
      const content = await getDocumentContent(
        OPERATOR_USER_ID,
        result.document_id,
        result.version_id,
      )

      setPreview((current) =>
        current === pending
          ? { ...pending, content }
          : current,
      )

    } catch (error) {
      setPreview((current) =>
        current === pending
          ? {
              ...pending,
              error:
                error instanceof Error
                  ? error.message
                  : '文書の取得に失敗しました。',
            }
          : current,
      )
    }
  }

  async function handleGenerate() {
    if (
      !searchResponse ||
      selectedVersionIds.length === 0 ||
      generating ||
      loading
    ) {
      return
    }

    setGenerating(true)
    setGenerationError(null)
    setGenerationResponse(null)

    try {
      const response = await generateAnswer({
        user_id: OPERATOR_USER_ID,
        search_id: searchResponse.search_id,
        version_ids: selectedVersionIds,
      })

      setGenerationResponse(response)

    } catch (error) {
      setGenerationError(
        error instanceof Error
          ? error.message
          : '回答生成に失敗しました。',
      )

    } finally {
      setGenerating(false)
    }
  }

  return (
    <section className="operator-page">
      <h1>ナレッジ検索</h1>

      <fieldset
        className="search-form-fieldset"
        disabled={generating}
      >
        <SearchForm
          query={query}
          searchType={searchType}
          loading={loading}
          onQueryChange={setQuery}
          onSearchTypeChange={setSearchType}
          onSearch={handleSearch}
        />
      </fieldset>

      {error && (
        <div className="error-message" role="alert">
          {error}
        </div>
      )}

      {searchResponse && (
        <div className="operator-workspace">
          <section className="search-results">
            <div className="search-results-header">
              <h2>
                検索結果（{searchResponse.results.length}件）
              </h2>

              <span className="elapsed-time">
                検索時間：{searchResponse.elapsed_ms} ms
              </span>
            </div>

            <p className="search-executed-query">
              検索キーワード：{searchResponse.query}
            </p>

            {searchResponse.results.length === 0 && (
              <p>該当する文書が見つかりませんでした。</p>
            )}

            {searchResponse.results.map((result) => (
              <SearchResultCard
                key={result.chunk_id}
                result={result}
                selected={selectedVersionIds.includes(
                  result.version_id,
                )}
                selectionDisabled={
                  generating ||
                  (
                    selectedVersionIds.length >= 3 &&
                    !selectedVersionIds.includes(
                      result.version_id,
                    )
                  )
                }
                onToggle={handleToggleDocument}
                onViewContent={handleViewContent}
              />
            ))}

            {searchResponse.results.length > 0 && (
              <div className="selection-summary">
                <span>
                  選択中の文書：
                  {selectedVersionIds.length} / 3件
                </span>

                <button
                  type="button"
                  className="primary-button"
                  disabled={
                    selectedVersionIds.length === 0 ||
                    generating
                  }
                  onClick={handleGenerate}
                >
                  {generating
                    ? '回答生成中...'
                    : '回答を生成する'}
                </button>
              </div>
            )}
          </section>

          <section
            className="generation-panel"
            aria-busy={generating}
          >
            {generating && (
              <div
                className="generation-placeholder"
                role="status"
              >
                <h2>回答生成中...</h2>
                <p>選択した文書をもとに回答を生成しています。</p>
              </div>
            )}

            {generationError && (
              <div className="error-message" role="alert">
                {generationError}
              </div>
            )}

            {generationResponse && (
              <GenerationResult
                response={generationResponse}
              />
            )}

            {!generating &&
              !generationError &&
              !generationResponse && (
                <div className="generation-placeholder">
                  <h2>回答生成</h2>
                  <p>
                    検索結果から文書を選択し、
                    回答を生成してください。
                  </p>
                </div>
              )}
          </section>
        </div>
      )}

      {preview && (
        <DocumentContentModal
          name={preview.name}
          content={preview.content}
          error={preview.error}
          onClose={() => setPreview(null)}
        />
      )}
    </section>
  )
}