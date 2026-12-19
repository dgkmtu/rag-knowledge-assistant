import { useState } from 'react'

import { OPERATOR_USER_ID } from '../../constants'
import { updateFeedback } from '../../api/generation'

import type {
  FeedbackType,
} from '../../types/generation'

interface FeedbackButtonsProps {
  generationId: string
}

export default function FeedbackButtons({
  generationId,
}: FeedbackButtonsProps) {
  const [feedback, setFeedback] =
    useState<FeedbackType | null>(null)

  const [loading, setLoading] =
    useState(false)

  const [error, setError] =
    useState<string | null>(null)

  async function handleFeedback(
    value: FeedbackType,
  ) {
    if (loading || value === feedback) {
      return
    }

    setLoading(true)
    setError(null)

    try {
      const response = await updateFeedback(
        generationId,
        {
          user_id: OPERATOR_USER_ID,
          feedback: value,
        },
      )

      setFeedback(response.feedback)

    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : 'フィードバックの登録に失敗しました。',
      )

    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="feedback-section">
      <h3>この回答は役に立ちましたか？</h3>

      <div className="feedback-buttons">
        <button
          type="button"
          className={`feedback-button good ${
            feedback === 'GOOD' ? 'selected' : ''
          }`}
          aria-pressed={feedback === 'GOOD'}
          disabled={loading}
          onClick={() => handleFeedback('GOOD')}
        >
          👍 GOOD
        </button>

        <button
          type="button"
          className={`feedback-button bad ${
            feedback === 'BAD' ? 'selected' : ''
          }`}
          aria-pressed={feedback === 'BAD'}
          disabled={loading}
          onClick={() => handleFeedback('BAD')}
        >
          👎 BAD
        </button>
      </div>

      {loading && (
        <p className="feedback-message" role="status">
          フィードバックを登録しています...
        </p>
      )}

      {!loading && !error && feedback && (
        <p
          className="feedback-success"
          role="status"
        >
          フィードバックを登録しました。
        </p>
      )}

      {error && (
        <div className="error-message" role="alert">
          {error}
        </div>
      )}
    </section>
  )
}
