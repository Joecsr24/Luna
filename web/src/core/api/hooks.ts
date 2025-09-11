// Copyright (c) 2025 Bytedance Ltd. and/or its affiliates
// SPDX-License-Identifier: MIT

import { useEffect, useRef, useState } from "react";

import { env } from "~/env";

import type { DeerFlowConfig } from "../config";
import { useReplay } from "../replay";

import { fetchReplayTitle } from "./chat";
import { resolveServiceURL } from "./resolve-service-url";

/**
 * useReplayMetadata
 *
 * 用途：
 * - 在回放（replay）模式下，异步获取会话标题并同步到 document.title。
 *
 * 输入：
 * - 无（从 useReplay() 获取上下文 isReplay）。
 *
 * 输出：
 * - {
 *     title: string | null; // 回放标题，拉取失败时为错误文案或 null
 *     isLoading: React.MutableRefObject<boolean>; // 加载状态（Ref），注意：返回的是 Ref 对象而非 boolean 值
 *     hasError: boolean; // 是否发生错误
 *   }
 */
export function useReplayMetadata() {
  const { isReplay } = useReplay();
  const [title, setTitle] = useState<string | null>(null);
  const isLoading = useRef(false);
  const [error, setError] = useState<boolean>(false);
  useEffect(() => {
    if (!isReplay) {
      return;
    }
    if (title || isLoading.current) {
      return;
    }
    isLoading.current = true;
    fetchReplayTitle()
      .then((title) => {
        setError(false);
        setTitle(title ?? null);
        if (title) {
          document.title = `${title} - DeerFlow`;
        }
      })
      .catch(() => {
        setError(true);
        setTitle("Error: the replay is not available.");
        document.title = "DeerFlow";
      })
      .finally(() => {
        isLoading.current = false;
      });
  }, [isLoading, isReplay, title]);
  return { title, isLoading, hasError: error };
}

/**
 * useConfig
 *
 * 用途：
 * - 拉取后端服务配置（DeerFlowConfig），并在首次加载时提供 loading 状态。
 *
 * 输入：
 * - 无（内部读取环境变量 env.NEXT_PUBLIC_STATIC_WEBSITE_ONLY）。
 *
 * 输出：
 * - {
 *     config: DeerFlowConfig | null; // 成功时为配置对象，失败或静态模式下为 null
 *     loading: boolean; // 是否处于加载中
 *   }
 */
export function useConfig(): {
  config: DeerFlowConfig | null;
  loading: boolean;
} {
  const [loading, setLoading] = useState(true);
  const [config, setConfig] = useState<DeerFlowConfig | null>(null);

  useEffect(() => {
    if (env.NEXT_PUBLIC_STATIC_WEBSITE_ONLY) {
      setLoading(false);
      return;
    }
    // 原始代码：传入以 "./" 开头的路径，可能与统一 URL 解析策略不一致
    // fetch(resolveServiceURL("./config"))
    fetch(resolveServiceURL("config"))
      .then((res) => res.json())
      .then((config) => {
        setConfig(config);
        setLoading(false);
      })
      .catch((err) => {
        console.error("Failed to fetch config", err);
        setConfig(null);
        setLoading(false);
      });
  }, []);

  return { config, loading };
}
