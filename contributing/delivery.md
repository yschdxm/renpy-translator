# 提交、评审与发版

## 提交前

使用项目已有分支约定，Agent 新分支以 `codex/` 开头。运行 `git status -sb`，一次只暂存一个可回退主题。实现和相应测试、迁移及必要说明可同提交。不要混入无关重排、构建输出、个人数据或凭据。

提交标题采用 [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) 的本项目子集。格式为 `type(scope): 中文摘要`，可以省略 scope。类型必须小写，英文冒号后一个空格。范围用小写模块名，允许数字、点、短横线、下划线和斜线。概括实际行为，避免“更新”“修复问题”等无法判断变更范围的描述。

| 类型 | 用途 | 合格示例 |
|---|---|---|
| feat、fix | 新功能、缺陷修复 | `fix(jobs): 重试时跳过已人工补译的条目` |
| perf、refactor | 性能优化、保持行为的重构 | `perf(prompts): 缩短关闭术语提取时的请求` |
| test、docs | 测试、文档 | `test(ui): 验证输入法选词不会提交搜索` |
| ci、build | 工作流、依赖与打包 | `ci: 汇总平台产物后再发布` |
| style、chore、revert | 格式整理、维护、撤回 | `chore(release): 准备 vX.Y.Z` |

界面行为改动按实际用途用 feat 或 fix，style 仅用于不改变行为的格式调整。破坏兼容时加 `!`，在正文用 `BREAKING CHANGE:` 描述影响、迁移和回退。复杂改动在正文说明原因、取舍和验证。新提交不沿用旧版无类型前缀的发版标题。

```sh
git diff --cached --stat
git diff --cached --check
git diff --cached
git commit -m "fix(jobs): 重试时跳过已人工补译的条目"
git log --oneline origin/master..HEAD
uv run --locked python scripts/check_delivery.py --base origin/master
```

先确认 `origin/master` 对应实际目标分支及提交，按需替换。预期有新提交时，检查 0 条不能作为通过依据。检查脚本走 `base..HEAD`，支持 `--head` 指定上界，跳过合并提交。CI 在 PR 检查基线至分支头，在 master 推送时检查新增范围。脚本只验证格式，摘要质量、原子性和风险由评审把关。整理已生成的历史前先核对引用与用户授权，保留备份，逐提交比较文件树。不要强推共享历史。

## PR 验收

说明用户问题、变更范围和不兼容项，附相应测试与实际结果。UI 变化附合成样本的深浅主题对照，数据库变化附升级和恢复记录，模型变化列实际请求范围与计量口径。把失败、跳过和未测项分别列明。修复后重跑受影响路径。远端合并限制还需仓库管理员在分支保护中选择必需检查。

## 发布候选

1. 从已验证提交创建候选。`pyproject.toml` 是程序版本来源，同步 `uv.lock` 和 `CHANGELOG.md`。新增 `## [vX.Y.Z] - YYYY-MM-DD` 最新版本小节，列用户可见变化、兼容性、备份需求与已知限制。未发布工作不要提前改正式版本。
2. 运行 [测试矩阵](testing.md) 及 `uv run --locked python scripts/check_delivery.py --tag vX.Y.Z`，替换为实际版本。检查版本一致、最新章节唯一且非空。先手动触发 build 工作流试构建，分支运行产物名使用 dev，手动运行不创建 Release。Windows 构建会检查解压后的便携 ZIP、静默安装和卸载时的数据保留。手动选择 `verify_engines` 可下载指定版本的官方 SDK，分别在 Windows 上执行合成游戏的建项、进程中断、恢复和成品试跑。
3. 在隔离目录测试全新安装及旧库副本。Windows 先检验便携包与安装包，再验证 macOS 和 Linux 各架构。核对应用版本、首次设置、托盘、原生窗口、路径选择、升级、日志、模拟翻译与重启续跑、导出包恢复和卸载保留数据。涉及引擎时用获准样本验证导出游戏实际启动。记录未具备的环境。
4. 获得明确发布授权后，才从验证过的提交创建并推送版本标签。推送 `v*` 触发 build。标签、程序版本和最新说明不一致时检查失败。构建依赖同一提交的 test 工作流。四个平台任务分别打包并执行隔离健康与恢复检查。
5. 全部平台成功后，独立 release 任务汇集 Windows 两件、macOS 一件和两种 Linux 架构各四件产物。校验 11 个文件名及非零大小后才访问 Release。仅发布任务申请内容写权限。重跑可能覆盖同名附件，先确认标签和已上传内容。发布后核对下载、版本说明和安装结果。工作流本身不能证明安装成功。

## README 爱发电与 Patreon 赞助墙

[赞助墙工作流](../.github/workflows/sponsors.yml)在 master 合入生成器或工作流改动时运行，也可手动运行，每小时第 13 和 43 分钟定时同步。首次上线先确认仓库允许 Actions 写入独立的 sponsors 分支。各语言 README 共用该分支的 sponsors.svg 和 patreon.svg，GitHub 图片缓存可能延迟刷新。

1. 在[爱发电开发者后台](https://ifdian.net/dashboard/dev)获取创作者 User ID 和 API Token，在 GitHub 仓库 Settings → Secrets and variables → Actions 中分别创建 `SPONSORKIT_AFDIAN_USER_ID` 和 `SPONSORKIT_AFDIAN_TOKEN`。未配置时只在首次运行创建爱心占位图，已有图片保持不变。
2. 仅展示当前有效的「几粒小麦」（15 元/月）和「一把小麦」（55 元/月）订阅者，按方案名称和标价匹配，调整档位时同步修改 scripts/sponsors/wall.js 中的 tiers。自选金额、商品和过期订阅不展示。发布前确认公开致谢范围，昵称和头像会保留在 Git 历史中。需要隐藏时，将相关 `user.user_id` 用英文逗号分隔存入可选 Secret `AFDIAN_HIDDEN_IDS`，重新运行只更新当前图片。
3. 在 [Patreon 开发者后台](https://www.patreon.com/portal/registration/register-clients)获取可读取本账号会员的 Creator's Access Token（`campaigns.members`），保存为仓库 Secret `SPONSORKIT_PATREON_TOKEN`。按[会员页](https://www.patreon.com/c/yschdxm/membership)同名两档的权益 ID 匹配，排除试用、赠送、隐藏身份和无有效付费权益的会员。重建档位时同步修改 scripts/sponsors/patreon.js。可在 `PATREON_HIDDEN_IDS` 中用英文逗号分隔需隐藏的 Patreon 用户 ID。
4. 手动运行 Sponsors，检查图片分支和 README。[爱发电](https://guide.afdian.com/creator/developer)和 [Patreon](https://docs.patreon.com/) 分别同步，只发布 SponsorKit 渲染的图片，禁止上传原始响应。请求失败时保留对应平台上一次图片。
5. 离线验证在 scripts/sponsors 下运行 `npm ci --ignore-scripts` 和 `npm test`。暂停更新可在 Actions 禁用该工作流，撤下展示需同步移除各语言 README 的图片引用。

## 失败与回退

停止分发有问题的候选，记录版本、提交、平台、错误编号和受影响操作。保留新数据及原包，在副本验证旧版本能否安全读取新增字段和译文。共享分支以独立 revert 提交撤回问题变更，修复后使用新版本，禁止移动正式标签。若格式不向后兼容，优先向前修复。不得用历史备份覆盖新产生的译文。

工作流依据 [GitHub 可复用工作流](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows) 与 [工作流语法](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)。
