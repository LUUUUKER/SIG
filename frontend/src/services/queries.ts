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
 * - useArticleCollections(id)、useSetArticleCollections()、useCollectionMutations()、useCollectionItemMutations()（2f）：
 *   文章所在文件夹（null 时不请求）、"收藏到…"一次设定、文件夹新建 / 修改 / 删除、备注修改与移出 / 撤销移出。
 *   成功后刷新文件夹列表、所有文件夹的文章、所有"文章所在文件夹"；不做乐观更新，提示条由界面层负责。
 *   Article memberships, set-membership, folder CRUD, note edits and remove / undo; refresh all collection
 *   data on success, no optimistic updates.
 * - useProposedActions()（3c-2）：执行 sig 确认卡里的一项操作，以及全部执行完后刷新领域、信息源、信息流。
 *   Run one action from sig's confirmation card, and refresh the affected data once all have run.
 * - 内部 / Internal: invalidateDomainData(queryClient)（2e-2 起也刷新信息源：归档会解除标签）、
 *   invalidateCollectionData(queryClient)（2f）。
 */
import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { executeAction } from '../lib/proposalActions'
import { useApi } from './apiContext'
import type {
  Article,
  CollectionChanges,
  CollectionDraft,
  CollectionItem,
  DomainChanges,
  DomainDraft,
  EventQuery,
  ProposedAction,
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
  articleCollections: (articleId: string | null) => ['articleCollections', articleId] as const,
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
 * 4. onSettled：触发重新获取该文件夹、文件夹列表（数量会变）与这篇文章所在文件夹（2f），但不等待——否则调用方的提示条会被推迟。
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
    onSettled: (_result, _error, { collectionId, article }) => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.collectionItems(collectionId) }) // 步骤 4 / Step 4
      void queryClient.invalidateQueries({ queryKey: queryKeys.collections })
      void queryClient.invalidateQueries({ queryKey: queryKeys.articleCollections(article.id) })
    },
  })
}

/**
 * 刷新收藏相关数据 / Refresh all collection data.
 * 文件夹列表（数量）、所有文件夹的文章、所有"文章所在文件夹"；不等待完成。/ Not awaited.
 */
function invalidateCollectionData(queryClient: QueryClient): void {
  for (const queryKey of [queryKeys.collections, ['collectionItems'], ['articleCollections']]) {
    void queryClient.invalidateQueries({ queryKey })
  }
}

/** 文章所在的文件夹 ID；articleId 为 null 时不请求 / Folder ids of an article; disabled when null. */
export function useArticleCollections(articleId: string | null) {
  const api = useApi()
  return useQuery({
    queryKey: queryKeys.articleCollections(articleId),
    queryFn: () => api.getArticleCollections(articleId as string),
    enabled: articleId !== null,
    staleTime: 0,
  })
}

interface SetArticleCollectionsVariables {
  articleId: string
  collectionIds: string[]
}

/**
 * "收藏到…"：一次设定文章所在文件夹 / Set an article's folders at once.
 * 调用 / Usage: mutateAsync({ articleId, collectionIds })；成功后刷新收藏相关数据（◆ 与篇数随之更新）。
 */
export function useSetArticleCollections() {
  const api = useApi()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ articleId, collectionIds }: SetArticleCollectionsVariables) =>
      api.setArticleCollections(articleId, collectionIds),
    onSuccess: () => invalidateCollectionData(queryClient),
  })
}

interface UpdateCollectionVariables {
  collectionId: string
  changes: CollectionChanges
}

/**
 * 文件夹管理操作 / Folder mutations.
 * 输出 / Output: { create, update, remove }，均为 useMutation；成功后刷新收藏相关数据。
 * 调用 / Usage: create.mutateAsync(draft)、update.mutateAsync({ collectionId, changes })、remove.mutate(id)。
 */
export function useCollectionMutations() {
  const api = useApi()
  const queryClient = useQueryClient()
  const onSuccess = () => invalidateCollectionData(queryClient)

  return {
    create: useMutation({ mutationFn: (draft: CollectionDraft) => api.createCollection(draft), onSuccess }),
    update: useMutation({
      mutationFn: ({ collectionId, changes }: UpdateCollectionVariables) => api.updateCollection(collectionId, changes),
      onSuccess,
    }),
    remove: useMutation({ mutationFn: (collectionId: string) => api.deleteCollection(collectionId), onSuccess }),
  }
}

interface CollectionItemVariables {
  collectionId: string
  articleId: string
}

interface CollectionItemNoteVariables extends CollectionItemVariables {
  note: string
}

/**
 * 文件夹内单篇收藏的操作 / Mutations on one saved item.
 * 输出 / Output: { updateNote, remove, restore }，均为 useMutation；成功后刷新收藏相关数据。
 * - updateNote.mutateAsync({ collectionId, articleId, note })：改备注。/ edit the note.
 * - remove.mutate({ collectionId, articleId })：移出该文件夹。/ remove from the folder.
 * - restore.mutate({ collectionId, articleId, note })：撤销移出，重新加入并带回备注。/ undo a removal.
 */
export function useCollectionItemMutations() {
  const api = useApi()
  const queryClient = useQueryClient()
  const onSuccess = () => invalidateCollectionData(queryClient)

  return {
    updateNote: useMutation({
      mutationFn: ({ collectionId, articleId, note }: CollectionItemNoteVariables) =>
        api.updateCollectionNote(collectionId, articleId, note),
      onSuccess,
    }),
    remove: useMutation({
      mutationFn: ({ collectionId, articleId }: CollectionItemVariables) =>
        api.removeFromCollection(collectionId, articleId),
      onSuccess,
    }),
    restore: useMutation({
      mutationFn: ({ collectionId, articleId, note }: CollectionItemNoteVariables) =>
        api.saveToCollection(collectionId, articleId, note),
      onSuccess,
    }),
  }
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

/**
 * 执行确认卡里的操作（3c-2）/ Run actions from a confirmation card (3c-2).
 * 输出 / Output
 * - run(action)：执行一项，失败时抛出错误。/ run one action; rejects on failure.
 * - refresh()：刷新受影响的数据（不等待），一张卡全部执行完后调用一次。/ refresh affected data, once per card.
 */
export function useProposedActions() {
  const api = useApi()
  const queryClient = useQueryClient()
  return {
    run: (action: ProposedAction) => executeAction(api, action),
    refresh: () => invalidateDomainData(queryClient),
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
