import { expect, test } from '@playwright/test'

test('shows backend and database as ok with the real stack', async ({
  page,
}) => {
  await page.goto('/')

  await expect(
    page.getByRole('heading', { name: 'Knowledge Q&A' }),
  ).toBeVisible()
  const status = page.getByRole('group', { name: 'Service status' })
  await expect(status.getByText('Backend: ok')).toBeVisible()
  await expect(status.getByText('Database: ok')).toBeVisible()
})

test('shows the database as unavailable when the backend reports 503', async ({
  page,
}) => {
  await page.route('**/api/health/db', (route) =>
    route.fulfill({ status: 503, json: { database: 'unavailable' } }),
  )
  await page.goto('/')

  const status = page.getByRole('group', { name: 'Service status' })
  await expect(status.getByText('Backend: ok')).toBeVisible()
  await expect(status.getByText('Database: unavailable')).toBeVisible()
})

test('shows the backend as unreachable when the API is down', async ({
  page,
}) => {
  // Match by pathname: a glob like '**/api/**' would also block Vite's /src/api/*.ts modules.
  await page.route(
    (url) => url.pathname.startsWith('/api/'),
    (route) => route.abort('connectionrefused'),
  )
  await page.goto('/')

  const status = page.getByRole('group', { name: 'Service status' })
  await expect(status.getByText('Backend: unreachable')).toBeVisible()
  await expect(status.getByText('Database: unknown')).toBeVisible()
})
