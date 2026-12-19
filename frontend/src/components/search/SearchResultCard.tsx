import type { SearchResult } from '../../types/search'

interface SearchResultCardProps {
  result: SearchResult
  selected: boolean
  selectionDisabled: boolean
  onToggle: (versionId: string) => void
  onViewContent: (result: SearchResult) => void
}

export default function SearchResultCard({
  result,
  selected,
  selectionDisabled,
  onToggle,
  onViewContent,
}: SearchResultCardProps) {
  return (
    <article
      className={`search-result-card ${
        selected ? 'selected' : ''
      }`}
    >
      <div className="search-result-header">
        <label className="document-selection">
          <input
            type="checkbox"
            checked={selected}
            disabled={selectionDisabled}
            onChange={() => onToggle(result.version_id)}
          />

          <span>
            {result.rank}. {result.name}
          </span>
        </label>

        <span className="search-score">
          Score: {result.score.toFixed(6)}
        </span>
      </div>

      {result.heading && (
        <div className="search-result-heading">
          {result.heading}
        </div>
      )}

      <p className="search-result-content">
        {result.content}
      </p>

      <div className="search-result-actions">
        <button
          type="button"
          className="secondary-button"
          onClick={() => onViewContent(result)}
        >
          文書全文を確認
        </button>
      </div>
    </article>
  )
}