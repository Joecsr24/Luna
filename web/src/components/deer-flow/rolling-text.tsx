// Copyright (c) 2025 Bytedance Ltd. and/or its affiliates
// SPDX-License-Identifier: MIT

import { motion, AnimatePresence } from "framer-motion";

import { cn } from "~/lib/utils";

/**
 * RollingText 组件
 * 输入：
 *  - className?: string 自定义样式类名
 *  - children?: string | string[] 显示的文本内容（可为单个字符串或字符串数组）
 * 输出：
 *  - 返回一个可在进入/退出时具备过渡动画的文本容器
 * 目的：
 *  - 使用 Framer Motion 的 AnimatePresence/Motion 实现文字滚动/切换动画
 *  - 为动画子节点提供稳定的 key，避免 React 在内部 children 列表上触发 key 警告
 */
export function RollingText({
  className,
  children,
}: {
  className?: string;
  children?: string | string[];
}) {
  return (
    <span
      className={cn(
        "relative flex h-[2em] items-center overflow-hidden",
        className,
      )}
    >
      <AnimatePresence mode="popLayout">
        {/* 原始代码：未设置 key，可能在 AnimatePresence 内部被视为 children 数组，触发 key 警告 */}
        {/*
        <motion.div
          className="absolute w-fit"
          style={{ transition: "all 0.3s ease-in-out" }}
          initial={{ y: "100%", opacity: 0 }}
          animate={{ y: "0%", opacity: 1 }}
          exit={{ y: "-100%", opacity: 0 }}
          transition={{ duration: 0.3, ease: "easeInOut" }}
        >
          {children}
        </motion.div>
        */}
        {/* 修复：为动画子节点提供稳定且唯一的 key（基于文本内容） */}
        <motion.div
          key={Array.isArray(children) ? children.join("|") : String(children)}
          className="absolute w-fit"
          style={{ transition: "all 0.3s ease-in-out" }}
          initial={{ y: "100%", opacity: 0 }}
          animate={{ y: "0%", opacity: 1 }}
          exit={{ y: "-100%", opacity: 0 }}
          transition={{ duration: 0.3, ease: "easeInOut" }}
        >
          {children}
        </motion.div>
      </AnimatePresence>
    </span>
  );
}
