// Copyright (c) 2025 Bytedance Ltd. and/or its affiliates
// SPDX-License-Identifier: MIT

import { BadgeInfo } from "lucide-react";
// import { useLocale, useTranslations } from "next-intl"; // 原始：包含未使用的 useTranslations
import { useLocale } from "next-intl";

import { Markdown } from "~/components/deer-flow/markdown";

import aboutEn from "./about-en.md";
import aboutZh from "./about-zh.md";
import type { Tab } from "./types";

/**
 * AboutTab 组件
 * 目的：在设置页中展示项目的 About 信息，支持中英文切换。
 * 输入：无显式 props（作为 Tab 组件导出）。
 * 输出：返回基于当前语言选择的 Markdown 内容。
 */
export const AboutTab: Tab = () => {
  const locale = useLocale();
  // 原：未使用的 t 变量
  // const t = useTranslations("settings.about");

  const aboutContent = locale === "zh" ? aboutZh : aboutEn;

  return <Markdown>{aboutContent}</Markdown>;
};
AboutTab.icon = BadgeInfo;
AboutTab.displayName = "About";
