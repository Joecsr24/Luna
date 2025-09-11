// Copyright (c) 2025 Bytedance Ltd. and/or its affiliates
// SPDX-License-Identifier: MIT

"use client";

// import { GithubOutlined } from "@ant-design/icons";
import dynamic from "next/dynamic";
// import Link from "next/link";
// import { useTranslations } from "next-intl";
import { Suspense } from "react";

// import { Button } from "~/components/ui/button";

import { Logo } from "../../components/deer-flow/logo";
import { ThemeToggle } from "../../components/deer-flow/theme-toggle";
// import { Tooltip } from "../../components/deer-flow/tooltip";
import { SettingsDialog } from "../settings/dialogs/settings-dialog";

const Main = dynamic(() => import("./main"), {
  ssr: false,
  loading: () => (
    <div className="flex h-full w-full items-center justify-center">
      Loading DeerFlow...
    </div>
  ),
});

/**
 * HomePage 组件
 * 目的：提供聊天页面的顶层容器，包含顶部导航（Logo、主题切换、设置）与主要内容 Main（动态加载）。
 * 输入：无显式 props。
 * 输出：返回整个聊天页面的 JSX 结构。
 */
export default function HomePage() {
  // 原：未使用的国际化 hook
  // const t = useTranslations("chat.page");

  return (
    <div className="flex h-screen w-screen justify-center overscroll-none">
      <header className="fixed top-0 left-0 flex h-12 w-full items-center justify-between px-4">
        <Logo />
        <div className="flex items-center">

          <ThemeToggle />
          <Suspense>
            <SettingsDialog />
          </Suspense>
        </div>
      </header>
      <Main />
    </div>
  );
}
