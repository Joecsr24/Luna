// Copyright (c) 2025 Bytedance Ltd. and/or its affiliates
// SPDX-License-Identifier: MIT

import { cookies } from "next/headers";
import { getRequestConfig } from "next-intl/server";

// Can be imported from a shared config
const locales: Array<string> = ["zh", "en"];

/**
 * getRequestConfig
 * 目的：为 next-intl 提供当前请求的语言与文案字典（messages）。
 * 输入：无显式输入，内部会从请求 Cookie 中读取 `NEXT_LOCALE`。
 * 输出：返回包含 { messages, locale } 的配置对象，用于 <NextIntlClientProvider />。
 * 逻辑：
 *  1. 优先读取 Cookie 中的 `NEXT_LOCALE`；
 *  2. 若存在且合法（在 locales 列表中），使用该值；
 *  3. 否则回退到默认语言——此处设为 "zh"，以满足“首页及 /chat 默认中文”的需求。
 */
export default getRequestConfig(async () => {
  // Get locale from cookie
  const cookieStore = await cookies();
  const cookieLocale = cookieStore.get("NEXT_LOCALE")?.value;

  // 原始实现：没有 Cookie 或非法时回退到英文
  // const locale =
  //   cookieLocale && locales.includes(cookieLocale) ? cookieLocale : "en";

  // 新实现：没有 Cookie 或非法时回退到中文
  const locale =
    cookieLocale && locales.includes(cookieLocale) ? cookieLocale : "zh";

  return {
    messages: (await import(`../messages/${locale}.json`)).default,
    locale,
  };
});
