import type { Document } from '../api/documents'
import { formatSize } from './formatSize'

type Props = {
  documents: Document[]
  deletingIds: ReadonlySet<number>
  onDelete: (doc: Document) => void
}

function DocumentList({ documents, deletingIds, onDelete }: Props) {
  return (
    <ul>
      {documents.map((doc) => (
        <li key={doc.id}>
          <span>{doc.filename}</span> · {formatSize(doc.sizeBytes)} ·{' '}
          {new Date(doc.uploadedAt).toLocaleString()}{' '}
          <button
            type="button"
            aria-label={`Delete ${doc.filename}`}
            disabled={deletingIds.has(doc.id)}
            onClick={() => onDelete(doc)}
          >
            Delete
          </button>
        </li>
      ))}
    </ul>
  )
}

export default DocumentList
