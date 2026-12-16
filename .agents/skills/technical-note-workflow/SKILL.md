---
name: technical-note-workflow
description: 编写和维护项目或课程 README、中文学习笔记、代码练习讲解和技术排查复盘。适用于重排目录与大纲、补充案例、核对代码链接、优化 Markdown 或 Notion 排版，以及审核后发布到 Notion。
---

# 技术笔记工作流

让初学者能循序渐进地读懂主线，也让复习者能找到完整、准确的依据。先呈现关键问题和判断，再用分层与按需折叠保留原理、案例和验证方法，让读者决定读多深。

先判断任务类型（README、学习笔记或技术复盘）、改动范围和目标载体。已有文档以当前版本为准。用户指定局部改动时，从相关阶段进入并保留其余内容；用户只要预案时，给预案。向 Notion 写入前取得用户对待发布内容的明确批准。

工程内已有的源码和资料优先用相对路径连接，运行页面和外部资料用网址。验收跳转时以读者实际使用的入口为准。

## 按交付物选用规范

根据当前任务读取对应规范。局部修改只处理指定部分。

- [项目与课程 README](references/conventions/readme.md) 关注使用入口、可复制命令、效果验证和日常维护。
- [学习笔记](references/conventions/learning-note.md) 关注理解、练习与自查。
- [技术复盘](references/conventions/technical-review.md) 关注问题复现、原因证据与回归验证。

## 按工作阶段查阅流程

1. 核对素材时读 [01-source.md](references/workflow/01-source.md)，确认现状、证据和可改范围。
2. 组织内容或修改目录时读 [02-outline.md](references/workflow/02-outline.md)，选用相应大纲。
3. 写作或调整排版时读 [03-writing.md](references/workflow/03-writing.md)，共用内容规则，再按 Notion 或其他格式落版。
4. 交付时读 [04-delivery.md](references/workflow/04-delivery.md)，检查内容与实际预览，按目标格式完成交付。

跨文档的流程问题记入对应阶段，特定文档的写法记入对应规范，记录现象、解决办法与验证边界。已有条目优先就地更新。
