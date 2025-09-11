// Copyright (c) 2025 Bytedance Ltd. and/or its affiliates
// SPDX-License-Identifier: MIT

import { env } from "~/env";

/**
 * 生成后端服务的完整 URL
 *
 * 用途：将相对路径与环境变量中的基础地址拼接为完整 URL，供 fetch/fetchStream 使用。
 * 输入：
 * - path: string —— 相对路径（推荐不以斜杠开头，如 "podcast/generate"），
 *          也兼容绝对 URL（如 "https://example.com/api"），以及误写成 "/https://..." 的情况。
 * 输出：
 * - 返回标准化后的完整 URL 字符串
 */
export function resolveServiceURL(path: string) {
  let BASE_URL = env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/";
  if (!BASE_URL.endsWith("/")) {
    BASE_URL += "/";
  }

  // 若 path 误写成 "/https://..." 或 "/http://..."，先做一次清洗，避免发起 GET /https 404
  let sanitizedPath = path;
  if (sanitizedPath.startsWith("/https://") || sanitizedPath.startsWith("/http://")) {
    sanitizedPath = sanitizedPath.slice(1);
  }

  // 原始写法：直接使用 path
  // return new URL(path, BASE_URL).toString();

  return new URL(sanitizedPath, BASE_URL).toString();
}
