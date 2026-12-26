import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
const code = await readFile(new URL('../src/utils/employmentHub.js', import.meta.url), 'utf8')
const { calendarEvents, formatEmploymentDeadline } = await import('data:text/javascript;base64,' + Buffer.from(code).toString('base64'))

test('date-only deadlines remain date-only in calendar and labels', () => {
  const item = { id: 1, registrationEndDate: '2026-11-30' }
  const events = calendarEvents([item], '2026-11')
  assert.equal(events.length, 1)
  assert.equal(events[0].date, '2026-11-30')
  assert.equal(events[0].precision, 'date')
  assert.match(formatEmploymentDeadline(item), /具体时刻未明确/)
  assert.doesNotMatch(formatEmploymentDeadline(item), /00:00|23:59/)
})
test('exact deadlines override date fallback without duplicate events', () => {
  const item = { id: 1, registrationEnd: '2026-12-01T17:00:00+08:00', registrationEndDate: '2026-12-01' }
  assert.equal(calendarEvents([item], '2026-12').length, 1)
  assert.match(formatEmploymentDeadline(item), /17:00/)
})
test('rolling and source-specific uncertainty is visible', () => {
  assert.equal(formatEmploymentDeadline({ deadlineDisplay: '招满即止' }), '招满即止')
  assert.match(formatEmploymentDeadline({}), /原文及附件/)
})
