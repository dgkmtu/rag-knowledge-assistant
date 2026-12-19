import { useEffect, useRef } from 'react'

import type {
  DocumentContentResponse,
} from '../../types/search'

interface DocumentContentModalProps {
  name: string
  content: DocumentContentResponse | null
  error: string | null
  onClose: () => void
}

export default function DocumentContentModal({
  name,
  content,
  error,
  onClose,
}: DocumentContentModalProps) {
  const dialogRef = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = dialogRef.current

    if (dialog && !dialog.open) {
      dialog.showModal()
    }
  }, [])

  return (
    <dialog
      ref={dialogRef}
      className="document-modal"
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
      aria-label={name}
    >
      <div className="document-modal-header">
        <h2>{name}</h2>

        <button
          type="button"
          className="secondary-button"
          onClick={onClose}
        >
          閉じる
        </button>
      </div>

      {!content && !error && (
        <p>文書を取得しています...</p>
      )}

      {error && (
        <div className="error-message" role="alert">
          {error}
        </div>
      )}

      {content && (
        <>
          <div className="document-metadata">
            バージョン：{content.version_no}
            {' / '}
            ファイル名：{content.file_name}
          </div>

          <div className="document-full-content">
            {content.content}
          </div>
        </>
      )}
    </dialog>
  )
}