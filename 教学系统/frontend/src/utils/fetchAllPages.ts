interface Page<T> {
  count: number
  results: T[]
  next?: string | null
}

// 学生、课程和成绩接口的实际每页条数可能不同。只返回完整、无重复的记录集。
export async function fetchAllPages<T extends { id: number }>(
  fetchPage: (params: { page: number; page_size: number }) => Promise<Page<T>>,
): Promise<T[]> {
  const rows: T[] = []
  const ids = new Set<number>()
  let total: number | undefined

  for (let page = 1; ; page++) {
    const response = await fetchPage({ page, page_size: 100 })
    if (!Number.isSafeInteger(response?.count) || response.count < 0 || !Array.isArray(response.results)) {
      throw new Error('分页数据格式异常，请刷新重试。')
    }
    const { count, results, next } = response
    total ??= count
    if (count !== total || rows.length + results.length > total) {
      throw new Error('读取期间记录总数发生变化，请刷新重试。')
    }
    for (const row of results) {
      if (!Number.isSafeInteger(row?.id) || ids.has(row.id)) {
        throw new Error('记录编号缺失或重复，请刷新重试。')
      }
      ids.add(row.id)
      rows.push(row)
    }

    const hasMore = rows.length < total
    if (next !== undefined && Boolean(next) !== hasMore) {
      throw new Error('分页信息与记录总数不一致，请刷新重试。')
    }
    if (!hasMore) return rows
    if (!results.length) throw new Error('未能读取全部记录，请刷新重试。')
  }
}
