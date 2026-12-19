import type { FormEvent } from 'react'
import type { SearchType } from '../../types/search'

interface SearchFormProps {
  query: string
  searchType: SearchType
  loading: boolean
  onQueryChange: (query: string) => void
  onSearchTypeChange: (searchType: SearchType) => void
  onSearch: () => void
}

export default function SearchForm({
  query,
  searchType,
  loading,
  onQueryChange,
  onSearchTypeChange,
  onSearch,
}: SearchFormProps) {
  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    onSearch()
  }

  return (
    <form
      className="search-form"
      onSubmit={handleSubmit}
    >
      <label htmlFor="search-query">
        検索キーワード
      </label>

      <div className="search-form-row">
        <input
          id="search-query"
          type="text"
          value={query}
          maxLength={1000}
          placeholder="検索したい内容を入力してください"
          disabled={loading}
          onChange={(event) =>
            onQueryChange(event.target.value)
          }
        />

        <select
          aria-label="検索方式"
          value={searchType}
          disabled={loading}
          onChange={(event) =>
            onSearchTypeChange(
              event.target.value as SearchType,
            )
          }
        >
          <option value="keyword">
            キーワード検索
          </option>

          <option value="vector">
            ベクトル検索
          </option>

          <option value="hybrid">
            ハイブリッド検索
          </option>
        </select>

        <button
          type="submit"
          className="primary-button"
          disabled={loading || !query.trim()}
        >
          {loading ? '検索中...' : '検索'}
        </button>
      </div>
    </form>
  )
}