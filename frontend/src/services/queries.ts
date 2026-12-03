/**
 * 概览 / Overview
 * TanStack Query 钩子：页面读取与修改数据的唯一入口。加载中、失败、重试、缓存都由 TanStack Query 管理。
 * TanStack Query hooks: the only way pages read or change data. Loading, errors, retries and caching
 * are handled by TanStack Query.
 *
 * 包含 / Contents
 * - queryKeys：缓存键。/ cache keys.
 * - REFRESH_POLL_MS：更新进行中的轮询间隔。/ polling interval while a refresh runs.
 * - useDomains()、useFeed()、useArticle(id)、useArticleAnalysis(id)：读取。/ reads.
 * - useCollections()、useSystemCollection()、useCollectionItems(id)：收藏夹读取；"稍后阅读"即系统文件夹。
 *   Collection reads; "稍后阅读" is the system folder.
 * - useToggleCollectionItem()：收藏 / 取消（先改界面，失败回滚）；提示条由 features/feed/useSaveToggle 负责，
 *   数据层不依赖状态层。/ Optimistic save/unsave with rollback; toasts live in the feature layer.
 * - useStartRefresh()、useRefreshRun(runId)：发起更新（带 auto / manual）与轮询状态。/ start and poll a refresh.
 * - useEventSearch(query)：活动搜索（query 为 null 时不请求）。/ event search, disabled when null.
 * - useAllDomains()、useDomainMutations()（2e-1）：管理页读取全部领域（含已归档），以及新建 / 修改 / 归档 /
 *   恢复 / 重排。成功后刷新所有受领域影响的数据：左栏领域、全部领域、信息流、文章详情、收藏列表（文章里带领域名）。
 *   不做乐观更新：管理操作以服务器结果为准；提示条由界面层负责。
 *   Management reads (including archived) and domain mutations. On success they refresh everything a domain
 *   change can affect. No optimistic updates; toasts live in the feature layer.
 * - useSources()、useSourceMutations()（2e-2）：信息源列表与新建 / 修改 / 删除；成功后刷新信息源列表。
 *   Source list and create / update / delete; refresh the list on success.
 * - 内部 / Internal: invalidateDomainData(queryClient)（2e-2 起也刷新信息源：归档会解除标签）。
 */
import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { useApi } from './apiContext'
import type {
  Article,
  CollectionItem,
  DomainChanges,
  DomainDraft,
  EventQuery,
  RefreshTrigger,
  SourceChanges,
  SourceDraft,
} from './types'

export const REFRESH_POLL_MS = 1_000

export const queryKeys = {
  domains: ['domains'] as const,
  domainsAll: ['domainsAll'] as const,
  sources: ['sources'] as const,
  feed: ['feed'] as const,
  article: (articleId: string) => ['article', articleId] as const,
  analysis: (articleId: string) => ['analysis', articleId] as const,
  collections: ['collections'] as const,
  collectionItems: (collectionId: string | null) => ['collectionItems', collectionId] as const,
  refreshRun: (runId: string | null) => ['refreshRun', runId] as const,
  events: (query: EventQuery | null) => ['events', query] as const,
}

/** 启用中的领域 / Active domains. */
export function useDomains() {
  const api = useApi()
  return useQuery({ queryKey: queryKeys.domains, queryFn: () => api.getDomains() })
}

/** 全部领域（启用在前、已归档在后，管理页用）/ All domains, archived last, for the management page. */
export function useAllDomains() {
  const api = useApi()
  return useQuery({ queryKey: queryKeys.domainsAll, queryFn: () => api.listAllDomains() })
}

/**
 * 刷新受领域变化影响的数据 / Refresh data a domain change can affect.
 * 不等待完成，避免推迟调用方的提示条。/ Not awaited, so callers' toasts are not delayed.
 */
function invalidateDomainData(queryClient: QueryClient): void {
  const affectedKeys = [
    queryKeys.domains,
    queryKeys.domainsAll,
    queryKeys.sources,
    queryKeys.feed,
    ['article'],
    ['collectionItems'],
  ]
  for (const queryKey of affectedKeys) void queryClient.invalidateQueries({ queryKey })
}

interface UpdateDomainVariables {
  domainId: string
  changes: DomainChanges
}

/**
 * 领域管理操作 / Domain mutations.
 * 输出 / Output: { create, update, archive, restore, reorder }，均为 useMutation；成功后 invalidateDomainData。
 * 调用 / Usage: create.mutateAsync(draft)、update.mutateAsync({ domainId, changes })、archive.mutate(id)、
 *               restore.mutate(id)、reorder.mutate(orderedIds)。
 */
export function useDomainMutations() {
  const api = useApi()
  const queryClient = useQueryClient()
  const onSuccess = () => invalidateDomainData(queryClient)

  return {
    create: useMutation({ mutationFn: (draft: DomainDraft) => api.createDomain(draft), onSuccess }),
    update: useMutation({
      mutationFn: ({ domainId, changes }: UpdateDomainVariables) => api.updateDomain(domainId, changes),
      onSuccess,
    }),
    archive: useMutation({ mutationFn: (domainId: string) => api.archiveDomain(domainId), onSuccess }),
    restore: useMutation({ mutationFn: (domainId: string) => api.restoreDomain(domainId), onSuccess }),
    reorder: useMutation({ mutationFn: (orderedIds: string[]) => api.reorderDomains(orderedIds), onSuccess }),
  }
}

/** 信息流 / Feed. */
export function useFeed() {
  const api = useApi()
  return useQuery({ queryKey: queryKeys.feed, queryFn: () => api.getFeed() })
}

/** 单篇文章 / One article. */
export function useArticle(articleId: string) {
  const api = useApi()
  return useQuery({
    queryKey: queryKeys.article(articleId),
    queryFn: () => api.getArticle(articleId),
  })
}

/** 深度分析（进入详情才请求）/ Deep analysis, requested only on the detail page. */
export function useArticleAnalysis(articleId: string) {
  const api = useApi()
  return useQuery({
    queryKey: queryKeys.analysis(articleId),
    queryFn: () => api.getArticleAnalysis(articleId),
  })
}

/** 收藏文件夹 / Collections. */
export function useCollections() {
  const api = useApi()
  return useQuery({ queryKey: queryKeys.collections, queryFn: () => api.listCollections() })
}

/**
 * 系统文件夹（稍后阅读）/ The system folder.
 * 输出 / Output: { systemCollection, query }；文件夹列表加载完成前 systemCollection 为 undefined。
 *                systemCollection is undefined until the folder list has loaded.
 */
export function useSystemCollection() {
  const query = useCollections()
  const systemCollection = query.data?.find((collection) => collection.isSystem)
  return { systemCollection, query }
}

/** 文件夹里的文章；collectionId 为 null 时不请求 / Items in a folder; disabled when null. */
export function useCollectionItems(collectionId: string | null) {
  const api = useApi()
  return useQuery({
    queryKey: queryKeys.collectionItems(collectionId),
    queryFn: () => api.listCollectionItems(collectionId as string),
    enabled: collectionId !== null,
  })
}

interface ToggleCollectionItemVariables {
  collectionId: string
  article: Article
  saved: boolean
}

/**
 * 收藏 / 取消收藏 / Save or unsave.
 * 输出 / Output: useMutation；调用 mutate({ collectionId, article, saved })。
 * 步骤 / Steps
 * 1. onMutate：暂停该文件夹的请求，记下旧列表，立即把界面改成目标状态（乐观更新）。
 *    Pause that folder's fetches, snapshot it, and apply the target state immediately.
 * 2. mutationFn：saved 为 true 调 saveToCollection，否则 removeFromCollection。
 * 3. onError：恢复旧列表。/ Restore the snapshot.
 * 4. onSettled：触发重新获取该文件夹与文件夹列表（数量会变），但不等待——否则调用方的提示条会被推迟。
 *    Refetch the folder and the folder list without awaiting, so the caller's toasts are not delayed.
 */
export function useToggleCollectionItem() {
  const api = useApi()
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: async ({ collectionId, article, saved }: ToggleCollectionItemVariables): Promise<void> => {
      if (saved) await api.saveToCollection(collectionId, article.id) // 步骤 2 / Step 2
      else await api.removeFromCollection(collectionId, article.id)
    },
    onMutate: async ({ collectionId, article, saved }: ToggleCollectionItemVariables) => {
      const itemsKey = queryKeys.collectionItems(collectionId)
      await queryClient.cancelQueries({ queryKey: itemsKey }) // 步骤 1 / Step 1
      const previousItems = queryClient.getQueryData<CollectionItem[]>(itemsKey)
      queryClient.setQueryData<CollectionItem[]>(itemsKey, (current = []) => {
        const withoutArticle = current.filter((item) => item.article.id !== article.id)
        return saved ? [{ article, addedAt: new Date().toISOString(), note: '' }, ...withoutArticle] : withoutArticle
      })
      return { previousItems }
    },
    onError: (_error, { collectionId }, context) => {
      queryClient.setQueryData(queryKeys.collectionItems(collectionId), context?.previousItems) // 步骤 3 / Step 3
    },
    onSettled: (_result, _error, { collectionId }) => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.collectionItems(collectionId) }) // 步骤 4 / Step 4
      void queryClient.invalidateQueries({ queryKey: queryKeys.collections })
    },
  })
}

/** 全部信息源 / All sources. */
export function useSources() {
  const api = useApi()
  return useQuery({ queryKey: queryKeys.sources, queryFn: () => api.listSources() })
}

interface UpdateSourceVariables {
  sourceId: string
  changes: SourceChanges
}

/**
 * 信息源管理操作 / Source mutations.
 * 输出 / Output: { create, update, remove }，均为 useMutation；成功后（不等待）刷新信息源列表。
 * 调用 / Usage: create.mutateAsync(draft)、update.mutateAsync / mutate({ sourceId, changes })、remove.mutate(id)。
 */
export function useSourceMutations() {
  const api = useApi()
  const queryClient = useQueryClient()
  const onSuccess = () => void queryClient.invalidateQueries({ queryKey: queryKeys.sources })

  return {
    create: useMutation({ mutationFn: (draft: SourceDraft) => api.createSource(draft), onSuccess }),
    update: useMutation({
      mutationFn: ({ sourceId, changes }: UpdateSourceVariables) => api.updateSource(sourceId, changes),
      onSuccess,
    }),
    remove: useMutation({ mutationFn: (sourceId: string) => api.deleteSource(sourceId), onSuccess }),
  }
}

/** 发起后台更新 / Start a background refresh. */
export function useStartRefresh() {
  const api = useApi()
  return useMutation({ mutationFn: (trigger: RefreshTrigger) => api.startRefresh(trigger) })
}

/**
 * 更新状态 / Refresh run status.
 * 输入 / Input: runId；null 时不请求。/ null disables the query.
 * 输出 / Output: useQuery；状态为 running 时每秒轮询一次，结束后停止。
 *                Polls every second while running and stops afterwards.
 */
export function useRefreshRun(runId: string | null) {
  const api = useApi()
  return useQuery({
    queryKey: queryKeys.refreshRun(runId),
    queryFn: () => api.getRefreshStatus(runId as string),
    enabled: runId !== null,
    staleTime: 0,
    refetchInterval: (query) => (query.state.data?.status === 'running' ? REFRESH_POLL_MS : false),
  })
}

/**
 * 活动搜索 / Event search.
 * 输入 / Input: query；null（尚未提交）时不请求。/ null (not submitted yet) disables it.
 */
export function useEventSearch(query: EventQuery | null) {
  const api = useApi()
  return useQuery({
    queryKey: queryKeys.events(query),
    queryFn: () => api.searchEvents(query as EventQuery),
    enabled: query !== null,
  })
}
