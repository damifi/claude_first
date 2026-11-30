import { useEffect, useState } from 'react'
import { deleteDocument, listDocuments, type Document } from '../api/documents'
import DocumentList from './DocumentList'
import UploadForm from './UploadForm'

function Documents() {
  const [documents, setDocuments] = useState<Document[] | null>(null)
  const [loadFailed, setLoadFailed] = useState(false)
  const [deletingIds, setDeletingIds] = useState<ReadonlySet<number>>(new Set())
  const [deleteError, setDeleteError] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    listDocuments(controller.signal)
      .then((docs) => {
        if (controller.signal.aborted) return
        setDocuments((prev) => [
          ...(prev ?? []).filter((p) => !docs.some((d) => d.id === p.id)),
          ...docs,
        ])
        setLoadFailed(false)
      })
      .catch(() => {
        if (controller.signal.aborted) return
        setLoadFailed(true)
      })
    return () => controller.abort()
  }, [])

  const handleDelete = async (doc: Document) => {
    if (!window.confirm(`Delete ${doc.filename}?`)) return
    setDeleteError(null)
    setDeletingIds((ids) => new Set(ids).add(doc.id))
    try {
      await deleteDocument(doc.id)
      setDocuments((docs) => docs?.filter((d) => d.id !== doc.id) ?? null)
    } catch {
      setDeleteError(`Could not delete ${doc.filename}.`)
    } finally {
      setDeletingIds((ids) => {
        const next = new Set(ids)
        next.delete(doc.id)
        return next
      })
    }
  }

  return (
    <section>
      <h2>Documents</h2>
      <UploadForm
        onUploaded={(doc) => setDocuments((docs) => [doc, ...(docs ?? [])])}
      />
      {deleteError && <p role="alert">{deleteError}</p>}
      {loadFailed && <p role="alert">Could not load documents.</p>}
      {loadFailed && !documents?.length ? null : documents === null ? (
        <p>Loading documents…</p>
      ) : documents.length === 0 ? (
        <p>No documents yet.</p>
      ) : (
        <DocumentList
          documents={documents}
          deletingIds={deletingIds}
          onDelete={handleDelete}
        />
      )}
    </section>
  )
}

export default Documents
