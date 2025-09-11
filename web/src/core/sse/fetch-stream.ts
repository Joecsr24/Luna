// Copyright (c) 2025 Bytedance Ltd. and/or its affiliates
// SPDX-License-Identifier: MIT

import { type StreamEvent } from "./StreamEvent";

/**
 * 以流式方式请求后端事件源（SSE-like）
 *
 * 用途：对接返回以 "\n\n" 分隔事件块的 HTTP 接口（通常为流式生成/推理接口）。
 * 输入：
 * - url: string —— 完整请求 URL（建议用 resolveServiceURL 生成）
 * - init: RequestInit —— fetch 的初始化参数（会与默认的 POST/json 头合并）
 * 输出：
 * - AsyncIterable<StreamEvent> —— 可异步迭代的事件流，每个事件包含 event、data
 */
export async function* fetchStream(
  url: string,
  init: RequestInit,
): AsyncIterable<StreamEvent> {
  let response: Response;
  let reader: ReadableStreamDefaultReader<string> | undefined;
  
  try {
    response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
      },
      ...init,
    });
    
    if (response.status !== 200) {
      const errorText = await response.text().catch(() => "Unknown error");
      const requestId = response.headers.get("x-request-id");
      // 原始抛错：
      // throw new Error(`Failed to fetch from ${url}: ${response.status} - ${errorText}`);
      // 增强：附带 x-request-id 便于后端排查
      throw new Error(
        `Failed to fetch from ${url}: ${response.status} - ${errorText}` +
          (requestId ? ` (x-request-id: ${requestId})` : ""),
      );
    }
    
    // Read from response body, event by event. An event always ends with a '\n\n'.
    reader = response.body
      ?.pipeThrough(new TextDecoderStream())
      .getReader();
      
    if (!reader) {
      throw new Error("Response body is not readable");
    }
    
    let buffer = "";
    let consecutiveErrors = 0;
    const maxConsecutiveErrors = 3;
    
    while (true) {
      try {
        const { done, value } = await reader.read();
        
        if (done) {
          // Process any remaining buffer content before closing
          if (buffer.trim()) {
            const event = parseEvent(buffer);
            if (event) {
              yield event;
            }
          }
          break;
        }
        
        // Reset error counter on successful read
        consecutiveErrors = 0;
        buffer += value;
        
        while (true) {
          const index = buffer.indexOf("\n\n");
          if (index === -1) {
            break;
          }
          const chunk = buffer.slice(0, index);
          buffer = buffer.slice(index + 2);
          const event = parseEvent(chunk);
          if (event) {
            yield event;
          }
        }
      } catch (readError) {
        consecutiveErrors++;
        console.error(`Stream read error (${consecutiveErrors}/${maxConsecutiveErrors}):`, readError);
        
        if (consecutiveErrors >= maxConsecutiveErrors) {
          // 原始写法（会触发 @typescript-eslint/restrict-template-expressions）
          // throw new Error(`Too many consecutive read errors: ${readError}`);
          const reason = readError instanceof Error ? readError.message : String(readError);
          throw new Error(`Too many consecutive read errors from ${url}: ${reason}`);
        }
        
        // Wait a bit before retrying
        await new Promise(resolve => setTimeout(resolve, 100));
      }
    }
  } catch (error) {
    console.error("fetchStream error:", error);
    throw error;
  } finally {
    // Ensure reader is properly closed
    if (reader) {
      try {
        await reader.cancel();
      } catch (cancelError) {
        console.warn("Error canceling reader:", cancelError);
      }
    }
  }
}

function parseEvent(chunk: string) {
  let resultEvent = "message";
  let resultData: string | null = null;
  for (const line of chunk.split("\n")) {
    const pos = line.indexOf(": ");
    if (pos === -1) {
      continue;
    }
    const key = line.slice(0, pos);
    const value = line.slice(pos + 2);
    if (key === "event") {
      resultEvent = value;
    } else if (key === "data") {
      resultData = value;
    }
  }
  if (resultEvent === "message" && resultData === null) {
    return undefined;
  }
  return {
    event: resultEvent,
    data: resultData,
  } as StreamEvent;
}
