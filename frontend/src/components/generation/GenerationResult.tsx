import type {
  GenerationResponse,
} from '../../types/generation'
import FeedbackButtons from './FeedbackButtons'

interface GenerationResultProps {
  response: GenerationResponse
}

export default function GenerationResult({
  response,
}: GenerationResultProps) {
  return (
    <div className="generation-result">
      <div className="generation-result-header">
        <h2>生成された回答</h2>

        <span className="elapsed-time">
          生成時間：{response.elapsed_ms} ms
        </span>
      </div>

      <div className="generation-answer">
        {response.answer}
      </div>

      <section className="generation-section">
        <h3>参照文書</h3>

        {response.references.length === 0 ? (
          <p>確認できた参照文書はありません。</p>
        ) : (
          response.references.map(
            (reference, index) => (
              <article
                key={`${reference.version_id}:${index}`}
                className="generation-reference"
              >
                <h4>{reference.name}</h4>

                <p>{reference.excerpt}</p>
              </article>
            ),
          )
        )}
      </section>

      {response.missing_information.length > 0 && (
        <section className="generation-section">
          <h3>不足している情報</h3>

          <ul>
            {response.missing_information.map(
              (information, index) => (
                <li key={index}>{information}</li>
              ),
            )}
          </ul>
        </section>
      )}

      {response.warnings.length > 0 && (
        <section className="generation-warnings">
          <h3>注意事項</h3>

          <ul>
            {response.warnings.map(
              (warning, index) => (
                <li key={index}>{warning}</li>
              ),
            )}
          </ul>
        </section>
      )}
      <FeedbackButtons
        key={response.generation_id}
        generationId={response.generation_id}
      />
    </div>
  )
}