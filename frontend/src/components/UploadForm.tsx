import { useRef, useState, type FormEvent } from 'react'
import { ApiError, uploadDocument, type Document } from '../api/documents'

const GENERIC_ERROR = 'Upload failed. Please try again.'

type Props = {
  onUploaded: (document: Document) => void
}

function UploadForm({ onUploaded }: Props) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    if (!file || uploading) return
    setError(null)
    setUploading(true)
    try {
      const document = await uploadDocument(file)
      onUploaded(document)
      setFile(null)
      if (inputRef.current) inputRef.current.value = ''
    } catch (e) {
      setError(e instanceof ApiError && e.detail ? e.detail : GENERIC_ERROR)
    } finally {
      setUploading(false)
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <label>
        Choose a file
        <input
          ref={inputRef}
          type="file"
          accept=".txt,.md"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
        />
      </label>
      <button type="submit" disabled={!file || uploading}>
        {uploading ? 'Uploading…' : 'Upload'}
      </button>
      {error && <p role="alert">{error}</p>}
    </form>
  )
}

export default UploadForm
