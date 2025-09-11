// Copyright (c) 2025 Bytedance Ltd. and/or its affiliates
// SPDX-License-Identifier: MIT

import { PythonOutlined } from "@ant-design/icons";
import { motion } from "framer-motion";
import { LRUCache } from "lru-cache";
// import { BookOpenText, FileText, PencilRuler, Search } from "lucide-react"; // 原：引入 BookOpenText 未使用，注释保留
import { FileText, PencilRuler, Search } from "lucide-react";
import { useTranslations } from "next-intl";
import { useTheme } from "next-themes";
import { useMemo, Fragment } from "react";
import SyntaxHighlighter from "react-syntax-highlighter";
import { docco } from "react-syntax-highlighter/dist/esm/styles/hljs";
import { dark } from "react-syntax-highlighter/dist/esm/styles/prism";

import { FavIcon } from "~/components/deer-flow/fav-icon";
import Image from "~/components/deer-flow/image";
import { LoadingAnimation } from "~/components/deer-flow/loading-animation";
import { Markdown } from "~/components/deer-flow/markdown";
import { RainbowText } from "~/components/deer-flow/rainbow-text";
import { Tooltip } from "~/components/deer-flow/tooltip";
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "~/components/ui/accordion";
import { Skeleton } from "~/components/ui/skeleton";
import { findMCPTool } from "~/core/mcp";
import type { ToolCallRuntime } from "~/core/messages";
import { useMessage, useStore } from "~/core/store";
import { parseJSON } from "~/core/utils";
import { cn } from "~/lib/utils";

export function ResearchActivitiesBlock({
  className,
  researchId,
}: {
  className?: string;
  researchId: string;
}) {
  const activityIds = useStore((state) =>
    state.researchActivityIds.get(researchId),
  )!;
  const ongoing = useStore((state) => state.ongoingResearchId === researchId);
  return (
    <>
      <ul className={cn("flex flex-col py-4", className)}>
        {activityIds
          .filter((_, i) => i !== 0)
          // .map((activityId, i) => { // 原签名：包含未使用的 i
          .map((activityId) => {
            const originalIndex = activityIds.indexOf(activityId);
            return (
              <motion.li
                key={activityId}
                style={{ transition: "all 0.4s ease-out" }}
                initial={{ opacity: 0, y: 24 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{
                  duration: 0.4,
                  ease: "easeOut",
                }}
              >
                {/* <ActivityMessage messageId={activityId} /> */}
                <ActivityMessage_LEGACY messageId={activityId} />
                {/* <ActivityListItem messageId={activityId} /> */}
                <ActivityListItem_LEGACY messageId={activityId} />
                {originalIndex !== activityIds.length - 1 && <hr className="my-8" />}
              </motion.li>
            );
          })}
      </ul>
      {ongoing && <LoadingAnimation className="mx-4 my-12" />}
    </>
  );
}

// function ActivityMessage({ messageId }: { messageId: string }) {
function ActivityMessage_LEGACY({ messageId }: { messageId: string }) {
  const message = useMessage(messageId);
  if (message?.agent && message.content) {
    if (message.agent !== "reporter" && message.agent !== "planner") {
      return (
        <div className="px-4 py-2">
          <Markdown animated checkLinkCredibility>
            {message.content}
          </Markdown>
        </div>
      );
    }
  }
  return null;
}

// function ActivityListItem({ messageId }: { messageId: string }) {
function ActivityListItem_LEGACY({ messageId }: { messageId: string }) {
  const message = useMessage(messageId);
  if (message) {
    if (!message.isStreaming && message.toolCalls?.length) {
      for (const toolCall of message.toolCalls) {
        if (toolCall.name === "web_search") {
          return <WebSearchToolCall key={toolCall.id} toolCall={toolCall} />;
        } else if (toolCall.name === "crawl_tool") {
          return <CrawlToolCall key={toolCall.id} toolCall={toolCall} />;
        } else if (toolCall.name === "python_repl_tool") {
          return <PythonToolCall key={toolCall.id} toolCall={toolCall} />;
        } else if (toolCall.name === "local_search_tool") {
          return <RetrieverToolCall key={toolCall.id} toolCall={toolCall} />;
        } else {
          return <MCPToolCall key={toolCall.id} toolCall={toolCall} />;
        }
      }
    }
  }
  return null;
}

const __pageCache = new LRUCache<string, string>({ max: 100 });
// 原类型定义：缺少 snippet/title 可选字段
// type SearchResult =
//   | {
//       type: "page";
//       title: string;
//       url: string;
//       content: string;
//     }
//   | {
//       type: "image";
//       image_url: string;
//       image_description: string;
//     };
// 新类型定义：补充可选字段，避免 TS 报错
export type SearchResult =
  | {
      type: "page";
      title?: string;
      url: string;
      content?: string;
      snippet?: string;
    }
  | {
      type: "image";
      image_url: string;
      image_description?: string;
      title?: string;
    };

/**
 * 组件用途：渲染研究活动列表（按消息拆分）。
 * 输入：
 * - className?: string — 外层容器额外 class。
 * - researchId: string — 研究活动会话 ID，用于从全局 store 获取活动消息 ID 列表。
 * 输出：无显式返回值（ReactNode），渲染活动消息与进度动画。
 */
// export function ResearchActivitiesBlock({
export function ResearchActivitiesBlock_LEGACY({
  className,
  researchId,
}: {
  className?: string;
  researchId: string;
}) {
  const activityIds = useStore((state) =>
    state.researchActivityIds.get(researchId),
  )!;
  const ongoing = useStore((state) => state.ongoingResearchId === researchId);
  return (
    <>
      <ul className={cn("flex flex-col py-4", className)}>
        {activityIds
          .filter((_, i) => i !== 0)
          // .map((activityId, i) => { // 原签名：包含未使用的 i
          .map((activityId) => {
            const originalIndex = activityIds.indexOf(activityId);
            return (
              <motion.li
                key={activityId}
                style={{ transition: "all 0.4s ease-out" }}
                initial={{ opacity: 0, y: 24 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{
                  duration: 0.4,
                  ease: "easeOut",
                }}
              >
                <ActivityMessage messageId={activityId} />
                <ActivityListItem messageId={activityId} />
                {originalIndex !== activityIds.length - 1 && <hr className="my-8" />}
              </motion.li>
            );
          })}
      </ul>
      {ongoing && <LoadingAnimation className="mx-4 my-12" />}
    </>
  );
}

/**
 * 组件用途：渲染非 reporter/planner 的消息 Markdown 内容。
 * 输入：
 * - messageId: string — 消息 ID。
 * 输出：无（ReactNode）。
 */
function ActivityMessage({ messageId }: { messageId: string }) {
  const message = useMessage(messageId);
  if (message?.agent && message.content) {
    if (message.agent !== "reporter" && message.agent !== "planner") {
      return (
        <div className="px-4 py-2">
          <Markdown animated checkLinkCredibility>
            {message.content}
          </Markdown>
        </div>
      );
    }
  }
  return null;
}

/**
 * 组件用途：根据 toolCall 类型路由到不同的 ToolCall 展示组件。
 * 输入：
 * - messageId: string — 消息 ID。
 * 输出：无（ReactNode）。
 */
function ActivityListItem({ messageId }: { messageId: string }) {
  const message = useMessage(messageId);
  if (message) {
    if (!message.isStreaming && message.toolCalls?.length) {
      for (const toolCall of message.toolCalls) {
        if (toolCall.name === "web_search") {
          return <WebSearchToolCall key={toolCall.id} toolCall={toolCall} />;
        } else if (toolCall.name === "crawl_tool") {
          return <CrawlToolCall key={toolCall.id} toolCall={toolCall} />;
        } else if (toolCall.name === "python_repl_tool") {
          return <PythonToolCall key={toolCall.id} toolCall={toolCall} />;
        } else if (toolCall.name === "local_search_tool") {
          return <RetrieverToolCall key={toolCall.id} toolCall={toolCall} />;
        } else {
          return <MCPToolCall key={toolCall.id} toolCall={toolCall} />;
        }
      }
    }
  }
  return null;
}

/**
 * 组件用途：渲染 Web 搜索工具的调用结果，包括页面与图片结果，以及加载骨架屏。
 * 输入：
 * - toolCall: ToolCallRuntime — 工具调用运行时对象，包含 args（如 query）与 result（搜索结果 JSON 字符串）。
 * 输出：无显式返回值（ReactNode），渲染搜索结果列表或加载中的骨架屏。
 */
function WebSearchToolCall({ toolCall }: { toolCall: ToolCallRuntime }) {
  const t = useTranslations("chat.research");
  const searching = useMemo(() => {
    return toolCall.result === undefined;
  }, [toolCall.result]);
  const searchResults = useMemo<SearchResult[]>(() => {
    let results: SearchResult[] | undefined = undefined;
    try {
      results = toolCall.result ? parseJSON(toolCall.result, []) : undefined;
    } catch {
      results = undefined;
    }
    if (Array.isArray(results)) {
      results.forEach((result) => {
        if (result.type === "page") {
          __pageCache.set(result.url, result.title ?? "");
        }
      });
    } else {
      results = [];
    }
    return results;
  }, [toolCall.result]);
  const pageResults = useMemo(
    () => searchResults?.filter((result) => result.type === "page"),
    [searchResults],
  );
  const imageResults = useMemo(
    () => searchResults?.filter((result) => result.type === "image"),
    [searchResults],
  );
  // 生成稳定的骨架屏 ID，避免使用数组索引 i 作为 key
  const searchSkeletonIds = useMemo(
    () => Array.from({ length: 6 }, (_, n) => `search-skeleton-${n + 1}`),
    [],
  );
  return (
    <section className="mt-4 pl-4">
      <div className="font-medium italic">
        <RainbowText
          className="flex items-center"
          animated={searchResults === undefined}
        >
          <Search size={16} className={"mr-2"} />
          <span>{t("searchingFor")}&nbsp;</span>
          <span className="max-w-[500px] overflow-hidden text-ellipsis whitespace-nowrap">
            {(toolCall.args as { query: string }).query}
          </span>
        </RainbowText>
      </div>
      <div className="pr-4">
        {pageResults && (
          <ul className="mt-2 flex flex-wrap gap-4">
            {searching &&
              searchSkeletonIds.map((id) => (
                <Fragment key={`search-skeleton-frag-${id}`}>
                  {/* 原实现：使用 i 作为 key，保留注释 */}
                  {/**
                  <li
                    key={`search-result-${i}`}
                    className="flex h-40 w-40 gap-2 rounded-md text-sm"
                  >
                    <Skeleton
                      className="to-accent h-full w-full rounded-md bg-gradient-to-tl from-slate-400"
                      style={{ animationDelay: `${i * 0.2}s` }}
                    />
                  </li>
                  */}
                  {/* 原实现：使用随机 key，不稳定，已替换 */}
                  {/**
                  <li
                    key={`search-result-skeleton-${Math.random().toString(36).slice(2, 8)}`}
                    className="flex h-40 w-40 gap-2 rounded-md text-sm"
                  >
                    <Skeleton
                      className="to-accent h-full w-full rounded-md bg-gradient-to-tl from-slate-400"
                    />
                  </li>
                  */}
                  <li
                    key={`search-result-skeleton-${id}`}
                    className="flex h-40 w-40 gap-2 rounded-md text-sm"
                  >
                    <Skeleton
                      className="to-accent h-full w-full rounded-md bg-gradient-to-tl from-slate-400"
                    />
                  </li>
                </Fragment>
              ))}
            {pageResults
              .filter((result) => result.type === "page")
              .map((searchResult) => (
                <Fragment key={`page-result-frag-${searchResult.url}`}>
                  {/* 改为基于 URL 的稳定 key */}
                  <li key={`page-result-${searchResult.url}`} className="flex items-start gap-4">
                    <div className="min-w-0 flex-1">
                      <h4 className="text-sm font-medium text-blue-600 hover:underline">
                        <a href={searchResult.url} target="_blank" rel="noopener noreferrer">
                          {searchResult.title ?? __pageCache.get(searchResult.url) ?? searchResult.url}
                        </a>
                      </h4>
                      <p className="text-sm text-muted-foreground line-clamp-2">
                        {searchResult.snippet ?? searchResult.content ?? ""}
                      </p>
                      <div className="mt-1 text-xs text-muted-foreground">
                        {new URL(searchResult.url).hostname}
                      </div>
                    </div>
                  </li>
                  <a
                    key={`page-${searchResult.url}`}
                    href={searchResult.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-sm text-blue-600 hover:underline"
                  >
                    {searchResult.title ?? __pageCache.get(searchResult.url) ?? searchResult.url}
                  </a>
                </Fragment>
              ))}
            {imageResults.map((searchResult) => (
              <Fragment key={`image-result-frag-${searchResult.image_url}`}>
                {/* 改为基于图片 URL 的稳定 key */}
                {/*
                <li key={`image-result-${searchResult.image_url}`} className="flex items-start gap-4">
                  <div className="min-w-0 flex-1">
                    <h4 className="text-sm font-medium text-blue-600 hover:underline">
                      <a href={searchResult.image_url} target="_blank" rel="noopener noreferrer">
                        {searchResult.title ?? searchResult.image_description ?? new URL(searchResult.image_url).hostname}
                      </a>
                    </h4>
                    <div className="mt-1 text-xs text-muted-foreground">
                      {new URL(searchResult.image_url).hostname}
                    </div>
                  </div>
                </li>
                <a
                  key={`image-${searchResult.image_url}`}
                  href={searchResult.image_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm text-blue-600 hover:underline"
                >
                  {searchResult.title ?? searchResult.image_description ?? new URL(searchResult.image_url).hostname}
                </a>
                */}
                {/* 新实现：在文字说明基础上，直接展示图片缩略图，点击可在新窗口打开原图 */}
                <li key={`image-card-${searchResult.image_url}`} className="w-40">
                  <a
                    href={searchResult.image_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="block"
                    title={searchResult.title ?? searchResult.image_description ?? new URL(searchResult.image_url).hostname}
                  >
                    <Image
                      className="h-40 w-40 overflow-hidden rounded-md bg-muted"
                      imageClassName="object-cover"
                      imageTransition
                      src={searchResult.image_url}
                      alt={
                        searchResult.title ??
                        searchResult.image_description ??
                        new URL(searchResult.image_url).hostname
                      }
                      fallback={<div className="h-40 w-40 rounded-md bg-slate-200" />}
                    />
                  </a>
                  <div className="mt-2">
                    <h4 className="text-xs font-medium line-clamp-2">
                      <a
                        href={searchResult.image_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="hover:underline"
                      >
                        {searchResult.title ?? searchResult.image_description ?? new URL(searchResult.image_url).hostname}
                      </a>
                    </h4>
                    <div className="mt-1 text-[10px] text-muted-foreground">
                      {new URL(searchResult.image_url).hostname}
                    </div>
                  </div>
                </li>
              </Fragment>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}

/**
 * 组件用途：渲染检索（Retriever）工具的调用结果，展示检索到的文档骨架与文档列表。
 * 输入：
 * - toolCall: ToolCallRuntime — 工具调用运行时对象，包含 args（如 keywords）与 result（文档数组 JSON 字符串）。
 * 输出：无显式返回值（ReactNode），渲染检索结果或加载中的骨架屏。
 */
function RetrieverToolCall({ toolCall }: { toolCall: ToolCallRuntime }) {
  const t = useTranslations("chat.research");
  const searching = useMemo(() => {
    return toolCall.result === undefined;
  }, [toolCall.result]);
  const documents = useMemo<
    Array<{ id: string; title: string; content: string }>
  >(() => {
    return toolCall.result ? parseJSON(toolCall.result, []) : [];
  }, [toolCall.result]);
  // 生成稳定的骨架屏 ID，避免使用数组索引 i 作为 key
  const retrievalSkeletonIds = useMemo(
    () => Array.from({ length: 2 }, (_, n) => `retrieval-skeleton-${n + 1}`),
    [],
  );
  return (
    <section className="mt-4 pl-4">
      <div className="font-medium italic">
        <RainbowText className="flex items-center" animated={searching}>
          <Search size={16} className={"mr-2"} />
          <span>{t("retrievingDocuments")}&nbsp;</span>
          <span className="max-w-[500px] overflow-hidden text-ellipsis whitespace-nowrap">
            {(toolCall.args as { keywords: string }).keywords}
          </span>
        </RainbowText>
      </div>
      <div className="pr-4">
        {documents && (
          <ul className="mt-2 flex flex-wrap gap-4">
            {searching &&
              retrievalSkeletonIds.map((id, idx) => (
                <Fragment key={`retrieval-skeleton-frag-${id}`}>
                  {/* 原实现：使用 i 作为 key，保留注释 */}
                  {/**
                  <li
                    key={`search-result-${i}`}
                    className="flex h-40 w-40 gap-2 rounded-md text-sm"
                  >
                    <Skeleton
                      className="to-accent h-full w-full rounded-md bg-gradient-to-tl from-slate-400"
                      style={{ animationDelay: `${i * 0.2}s` }}
                    />
                  </li>
                  */}
                  <li
                    key={`retrieval-skeleton-${id}`}
                    className="flex h-40 w-40 gap-2 rounded-md text-sm"
                  >
                    <Skeleton
                      className="to-accent h-full w-full rounded-md bg-gradient-to-tl from-slate-400"
                      style={{ animationDelay: `${idx * 0.2}s` }}
                    />
                  </li>
                </Fragment>
              ))}
            {documents.map((doc, i) => (
              <Fragment key={`doc-result-frag-${doc.id ?? doc.title ?? i}`}>
                {/* 原实现：使用 i 作为 key，保留注释 */}
                {/**
                <motion.li
                  key={`search-result-${i}`}
                  className="text-muted-foreground bg-accent flex max-w-40 gap-2 rounded-md px-2 py-1 text-sm"
                  initial={{ opacity: 0, y: 10, scale: 0.66 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  transition={{
                    duration: 0.2,
                    delay: i * 0.1,
                    ease: "easeOut",
                  }}
                >
                  <FileText size={32} />
                  {doc.title}
                </motion.li>
                */}
                <motion.li
                  key={`doc-${doc.id ?? doc.title ?? i}`}
                  className="text-muted-foreground bg-accent flex max-w-40 gap-2 rounded-md px-2 py-1 text-sm"
                  initial={{ opacity: 0, y: 10, scale: 0.66 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  transition={{
                    duration: 0.2,
                    delay: i * 0.1,
                    ease: "easeOut",
                  }}
                >
                  <FileText size={32} />
                  {doc.title}
                </motion.li>
              </Fragment>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}

/**
 * 组件用途：渲染网页抓取（Crawl）工具调用结果。展示抓取页面的标题、图标、预览摘要与主图。
 * 输入：
 * - toolCall: ToolCallRuntime — 工具调用运行时对象，args 可能包含 { url }，result 为抓取结果 JSON 字符串。
 * 输出：无显式返回值（ReactNode），渲染抓取卡片或骨架屏。
 */
function CrawlToolCall({ toolCall }: { toolCall: ToolCallRuntime }) {
  const t = useTranslations("chat.research");
  const searching = useMemo(() => toolCall.result === undefined, [toolCall.result]);
  const data = useMemo(() => {
    type CrawlResult = {
      url: string;
      title?: string;
      content?: string;
      image?: string;
      favicon?: string;
    };
    return toolCall.result ? (parseJSON<CrawlResult | null>(toolCall.result, null)) : null;
  }, [toolCall.result]);
  const url = (toolCall.args as { url?: string }).url ?? data?.url;
  const title = data?.title ?? (url ? __pageCache.get(url) : undefined);
  const hostname = useMemo(() => (url ? new URL(url).hostname : undefined), [url]);
  return (
    <section className="mt-4 pl-4">
      <div className="font-medium italic">
        <RainbowText className="flex items-center" animated={searching}>
          <Search size={16} className={"mr-2"} />
          <span>{t("crawlingPage") ?? "Crawling"}&nbsp;</span>
          <span className="max-w-[500px] overflow-hidden text-ellipsis whitespace-nowrap">
            {url ?? ""}
          </span>
        </RainbowText>
      </div>
      <div className="pr-4">
        <div className="bg-accent flex max-w-[600px] items-start gap-4 rounded-md p-3 text-sm">
          {searching ? (
            <Skeleton className="h-12 w-12 rounded" />
          ) : (
            <div className="h-12 w-12">
              {/* 使用 FavIcon 展示站点图标 */}
              {url && <FavIcon url={url} className="h-12 w-12" />}
            </div>
          )}
          <div className="min-w-0 flex-1">
            <h4 className="text-sm font-medium">
              {url ? (
                <a href={url} target="_blank" rel="noopener noreferrer" className="hover:underline">
                  {title ?? hostname ?? url}
                </a>
              ) : (
                <span>{title ?? "(untitled)"}</span>
              )}
            </h4>
            <div className="mt-1 text-xs text-muted-foreground">{hostname}</div>
            <p className="mt-2 line-clamp-3 whitespace-pre-wrap text-xs text-muted-foreground">
              {searching ? "" : data?.content?.slice(0, 240) ?? ""}
            </p>
          </div>
          {!searching && data?.image && (
            <div className="ml-2 h-16 w-16 overflow-hidden rounded">
              <Image src={data.image} alt={title ?? hostname ?? "image"} className="h-full w-full object-cover" />
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

function PythonToolCall({ toolCall }: { toolCall: ToolCallRuntime }) {
  const t = useTranslations("chat.research");
  const code = useMemo<string | undefined>(() => {
    return (toolCall.args as { code?: string }).code;
  }, [toolCall.args]);
  const { resolvedTheme } = useTheme();
  return (
    <section className="mt-4 pl-4">
      <div className="flex items-center">
        <PythonOutlined className={"mr-2"} />
        <RainbowText
          className="text-base font-medium italic"
          animated={toolCall.result === undefined}
        >
          {t("runningPythonCode")}
        </RainbowText>
      </div>
      <div>
        <div className="bg-accent mt-2 max-h-[400px] max-w-[calc(100%-120px)] overflow-y-auto rounded-md p-2 text-sm">
          <SyntaxHighlighter
            language="python"
            style={resolvedTheme === "dark" ? dark : docco}
            customStyle={{
              background: "transparent",
              border: "none",
              boxShadow: "none",
            }}
          >
            {code?.trim() ?? ""}
          </SyntaxHighlighter>
        </div>
      </div>
      {toolCall.result && <PythonToolCallResult result={toolCall.result} />}
    </section>
  );
}

function PythonToolCallResult({ result }: { result: string }) {
  const t = useTranslations("chat.research");
  const { resolvedTheme } = useTheme();
  const hasError = useMemo(
    () => result.includes("Error executing code:\n"),
    [result],
  );
  const error = useMemo(() => {
    if (hasError) {
      const parts = result.split("```\nError: ");
      if (parts.length > 1) {
        return parts[1]!.trim();
      }
    }
    return null;
  }, [result, hasError]);
  const stdout = useMemo(() => {
    if (!hasError) {
      const parts = result.split("```\nStdout: ");
      if (parts.length > 1) {
        return parts[1]!.trim();
      }
    }
    return null;
  }, [result, hasError]);
  return (
    <>
      <div className="mt-4 font-medium italic">
        {hasError ? t("errorExecutingCode") : t("executionOutput")}
      </div>
      <div className="bg-accent mt-2 max-h-[400px] max-w-[calc(100%-120px)] overflow-y-auto rounded-md p-2 text-sm">
        <SyntaxHighlighter
          language="plaintext"
          style={resolvedTheme === "dark" ? dark : docco}
          customStyle={{
            color: hasError ? "red" : "inherit",
            background: "transparent",
            border: "none",
            boxShadow: "none",
          }}
        >
          {error ?? stdout ?? "(empty)"}
        </SyntaxHighlighter>
      </div>
    </>
  );
}

function MCPToolCall({ toolCall }: { toolCall: ToolCallRuntime }) {
  const tool = useMemo(() => findMCPTool(toolCall.name), [toolCall.name]);
  const { resolvedTheme } = useTheme();
  return (
    <section className="mt-4 pl-4">
      <div className="w-fit overflow-y-auto rounded-md py-0">
        <Accordion type="single" collapsible className="w-full">
          <AccordionItem value="item-1">
            <AccordionTrigger>
              <Tooltip title={tool?.description}>
                <div className="flex items-center font-medium italic">
                  <PencilRuler size={16} className={"mr-2"} />
                  <RainbowText
                    className="pr-0.5 text-base font-medium italic"
                    animated={toolCall.result === undefined}
                  >
                    Running {toolCall.name ? toolCall.name + "()" : "MCP tool"}
                  </RainbowText>
                </div>
              </Tooltip>
            </AccordionTrigger>
            <AccordionContent>
              {toolCall.result && (
                <div className="bg-accent max-h-[400px] max-w-[560px] overflow-y-auto rounded-md text-sm">
                  <SyntaxHighlighter
                    language="json"
                    style={resolvedTheme === "dark" ? dark : docco}
                    customStyle={{
                      background: "transparent",
                      border: "none",
                      boxShadow: "none",
                    }}
                  >
                    {toolCall.result.trim()}
                  </SyntaxHighlighter>
                </div>
              )}
            </AccordionContent>
          </AccordionItem>
        </Accordion>
      </div>
    </section>
  );
}
