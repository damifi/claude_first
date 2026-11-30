import { randomUUID } from 'node:crypto'
import { expect, test } from '@playwright/test'

const API = 'http://localhost:8000/api/documents'

type ApiDocument = { id: number; filename: string }

test.describe('documents', () => {
  // Unique per test (and per run) so parallel tests never touch each other's documents.
  let unique: string

  test.beforeEach(() => {
    unique = randomUUID().slice(0, 8)
  })

  // Runs even when an assertion failed: remove every document this test created.
  test.afterEach(async ({ request }) => {
    const response = await request.get(API)
    await expect(response, 'cleanup: listing documents failed').toBeOK()
    const docs = (await response.json()) as ApiDocument[]
    for (const doc of docs.filter((d) => d.filename.includes(unique))) {
      const res = await request.delete(`${API}/${doc.id}`)
      // 404 is fine: the test may already have deleted the document.
      expect(
        [204, 404],
        `cleanup: deleting document ${doc.id} returned ${res.status()}`,
      ).toContain(res.status())
    }
  })

  test('uploads, lists, persists across reload and deletes a document', async ({
    page,
  }) => {
    const filename = `e2e-${unique}.md`
    await page.goto('/')
    const documents = page.locator('section', {
      has: page.getByRole('heading', { name: 'Documents' }),
    })

    await page.getByLabel('Choose a file').setInputFiles({
      name: filename,
      mimeType: 'text/markdown',
      buffer: Buffer.from(`# E2E ${unique}\n\nunique content ${unique}\n`),
    })
    await page.getByRole('button', { name: 'Upload' }).click()
    await expect(documents.getByText(filename, { exact: true })).toBeVisible()

    await page.reload()
    await expect(documents.getByText(filename, { exact: true })).toBeVisible()

    page.once('dialog', (dialog) => dialog.accept())
    await page.getByRole('button', { name: `Delete ${filename}` }).click()
    await expect(documents.getByText(filename, { exact: true })).toHaveCount(0)

    await page.reload()
    await expect(page.getByRole('heading', { name: 'Documents' })).toBeVisible()
    await expect(page.getByText('Loading documents…')).toHaveCount(0)
    await expect(documents.getByText(filename, { exact: true })).toHaveCount(0)
  })

  test('shows the backend rejection when uploading a .pdf file', async ({
    page,
  }) => {
    const filename = `e2e-${unique}.pdf`
    await page.goto('/')

    await page.getByLabel('Choose a file').setInputFiles({
      name: filename,
      mimeType: 'application/pdf',
      buffer: Buffer.from(`%PDF-1.4 ${unique}`),
    })
    await page.getByRole('button', { name: 'Upload' }).click()

    await expect(page.getByRole('alert')).toHaveText(
      'Only .txt and .md files are supported',
    )
    await expect(page.getByText(filename)).toHaveCount(0)
  })

  test('shows an error when loading the document list fails with 500', async ({
    page,
  }) => {
    // Match by pathname (a '**/api/**' glob would also catch Vite's /src/api/*.ts modules).
    await page.route(
      (url) => url.pathname === '/api/documents',
      (route) =>
        route.request().method() === 'GET'
          ? route.fulfill({ status: 500, json: { detail: 'boom' } })
          : route.continue(),
    )
    await page.goto('/')

    await expect(page.getByRole('alert')).toHaveText(
      'Could not load documents.',
    )
  })
})
