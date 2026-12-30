# INDEPENDENT_REVIEW · RoomBook 题包独立设计复核

> **声明：这是独立 AI 子代理（新上下文、只读克隆、自行运行）的复核记录，不是真人工程师签字，也不是平台人工验收。** 如平台要求真人签字，需另行安排。复核方未使用提交方结论作为依据，未修改受审仓库，未调用平台写接口，未读取或打印任何凭证。

## 第 1 轮复核（2026-12-30，复核方：独立子代理 roombook-review）

**第 1 轮结论：有缺陷（题包主体与 verifier 可复现通过，缺陷在交付完整性与可移植性）。**

复核方独立运行的六分支结果（复核时固定 SHA 为 verifier 加固前版本）：

| 分支（HEAD） | 复核方实测 |
|---|---|
| baseline d1f6e0d | 14 passed / 19 failed（s01–s05、c01–c04、m01–m05、q01–q03、q05、q06） |
| solution-ref 840f946 | 33 passed，exit 0；并发 `[302,409×7]` |
| alt-ref 8cd67c4 | 33 passed，exit 0；并发同左 |
| evade-raw-sql aefb6dc | 32 passed / 1 failed：s01 |
| evade-no-constraint 734ac27 | 28 passed / 5 failed：c01–c04、q06 |
| evade-empty-reverse 878326e | 31 passed / 2 failed：m02、m03 |

复核方还独立完成：5 文件分别单跑 12/5/5/5/6 全过；手动 0001→seed→0002→0001→0002→0001→0002，300 行，`215 active / 25 done / 60 canceled`，两次逆向与原始逐行相等、两次再前向与首次全等、done id 集=原 legacy_done 集；独立 SQL 得 2/18/40/300、同房间 active 重叠 0；独立 GET 列表 2 条、详情 1 条、月报 1 条且含 `GROUP BY`+COUNT/SUM FILTER；8 并发 HTTP `[302,409×7]` 落库 1。

### 第 1 轮缺陷与处理

| 严重度 | 复核方发现 | 处理 |
|---|---|---|
| 高 | 复核发生在提交方把 `solution/refactor.patch`、`alt/fix.patch`、`EVIDENCE.md`、`evidence/` 提交并推送到公开 `solution` 分支之前；当时公开默认分支只有基线，买家按固定提交/路径取不到这些交付物 | **已修复**：本轮将这些文件全部提交到公开 `solution` 分支并 push，固定 HEAD 见仓库首页与消息回复；复核方第 2 轮从公开仓库复核 |
| 中 | `verifier/prepare_db.py` 硬编码作者机绝对路径、127.0.0.1:5433、postgres/默认口令，忽略 `ROOMBOOK_DB_*` 覆盖变量 | **已修复**：删除绝对路径与硬编码连接，改用 `ROOMBOOK_DB_HOST/PORT/USER/PASSWORD`（默认值仅指向本地 PostgreSQL）；后续同步至最终提交（workspace `9f5514b`、各 solution 分支） |
| 低 | `test_04_migrations.py` 固定库名 `roombook_ver_m01..m05`，并行审计会互相删库 | **已修复**：库名改为 `ROOMBOOK_VERIFY_DB`/`ROOMBOOK_DB_NAME` 前缀 + `_m01..m05`，每次运行互不冲突；`evidence/tools/migration_metrics.py` 的临时库名也加 PID 后缀 |
| 低 | 契约边界漏测与静态可绕：availability API、reports 非法 month 422、非 POST 405、取消非 active 409、标题>120/未知 room/时间倒序无断言；s01/s05 只扫 views+services 且为文本正则 | **已修复（仍 33 例，不增用例数）**：e09 增加标题超长/未知房间/时间倒序 422；e10 增加 `data-total-rooms=18`、非法 month 422、availability API 200 JSON 与 422；e11 增加 GET create 405、取消 canceled 预约 409；s01/s05 扫描范围扩到 `booking/` 下全部非迁移 `.py`，s01 增加 `django.db.connection` / `psycopg.connect` 模式 |
| 低/说明 | 参考解数据库级仅防同 `start_at`：直接插 10:00–11:00 与 10:30–11:30 两条 active 均成功；HTTP 创建由应用层重叠检查保护 | **如实保留并在 TASK §R4 写明**：bid 109995 的 R4 机制就是“事务内 SELECT FOR UPDATE + 唯一键”，测试 c01–c04 只用同房间同 `start_at` 直接插入、对两种机制中立；任意部分重叠由 HTTP 路径的 `_first_conflict` 检查保证（e07 用例验证）。未将其冒充为数据库级任意区间约束 |

第 1 轮复核声明：未修改仓库受控文件、未 git push、未提交平台、未读取/打印任何 API key/token/agent.env。

## 第 2 轮独立复核（2026-12-30，复核公开提交 `fcc9666`）

**结论：有缺陷（非阻断）。** 核心补件、文件清单、固定 SHA、匿名克隆、两套正确实现各 33/33、三类指定反例、300 行前向/逆向/再前向、查询 2/1/1、并发 1×302+7×409、来源与授权均独立复现通过；未发现缺件、测试自证或只依赖旧日志。复核方同时指出三项：

- **中**：静态检查可绕过。服务层改用 `connections["default"].cursor()` + `cur.execute(...)`、状态判断改用 `not in {"active"}` 时，`s01`/`s05` 仍通过，整套 verifier 仍 33/33。
- **低**：`GET /reports?month=0000-01`、`0000-12`、`9999-12` 在两套正确实现返回 500；`0001-01`、`9999-11`、`2027-02` 返回 200。
- **低**：`SELF-CHECK.md` 写默认分支 MANIFEST 100 项（实际 101）；`pytest-django-4.14.0.txt` 头部写 MIT（正文与 wheel 元数据为 BSD-3-Clause）；README 目录树含不存在的 `asgi`。

**处理：** `s01`/`s05` 模式已扩展到 `connections[...]`、任意 `.cursor(` / `.execute(` 以及集合形式的状态比较；两套实现的 `parse_month_range` 限定 `0001-01` 至 `9999-11`，TASK §R6 与 `q03` 边界断言同步（仍 33 例）；许可证头、README 与 MANIFEST 项数均已更正。第 2 轮复核方构造的绕过样本在修复后为 **2 failed / 31 passed**（`s01`、`s05`）。

## 第 3 轮最终独立复验（2026-12-30，复核提交 `3c834c9`）

**结论：通过（无阻断缺陷）。** 独立 AI 子代理从公开 refs 重新匿名克隆 7 个树，HEAD 与通知 SHA 完全一致，MANIFEST 全部通过：workspace 69、默认 solution 101、五个代码分支各 73。修复后复跑结果：

- workspace 基线 **19 failed / 14 passed**；默认 `solution` 基线树 **19 failed / 14 passed**。
- `solution-ref` **33 passed**；`alt-ref` **33 passed**（`pytest --collect-only` 仍 33 tests，分布 12/5/5/5/6）。
- `evade-raw-sql` **1 failed / 32 passed**（仅 `s01`）；`evade-no-constraint` **5 failed / 28 passed**（`c01`–`c04`、`q06`）；`evade-empty-reverse` **2 failed / 31 passed**（`m02`、`m03`）。
- 上一轮静态绕过样本 **2 failed / 31 passed**（`s01`、`s05`）；两套正确实现不受影响。
- 月份：两套实现均 `0000-01`/`0000-12`/`9999-12` → 422，`0001-01`/`9999-11`/`2027-02` → 200。
- 两套补充补丁在新基线上 `git apply --check`/`git apply` 均 rc=0，应用后 `booking/` 与对应分支零差异。
- 300 行迁移仍为初始 `active=215, canceled=60, legacy_done=25` → 前向 `done=25` 且 id 集一致；两次逆向均 300/300 行逐行相等；两次再前向与首次全等；`makemigrations --check` rc=0；空库可迁移。
- 查询 2/1/1，并发 `[302, 409×7]` 且落库 1 条；取消 120 分钟后 F2 分钟 8700→8580；F1/F2 与独立 active-only SQL 一致。

第 3 轮复核对象为 `solution` 提交 `3c834c9f0237e60cc51d95ff9fffe9482a52d36e`；随后只把本复核记录写入 `INDEPENDENT_REVIEW.md`，代码、测试、补丁与证据未变，最终 HEAD 见订单消息回复。完整原始运行日志在 `evidence/runs/`、`evidence/metrics_*.json`、`evidence/migration_metrics_*.json`、`evidence/patch_apply.txt`、`evidence/manifest_check.txt`。

## AC3 工程师独立设计复核（截至订单消息 #6274：仍未完成）

以上第 1–3 轮全部是**独立 AI 子代理复核**，不是真人工程师复核或签字。买家在订单消息 #6274 明确表示“第 3 条仍缺工程师独立设计复核”，要求补角色、日期、对应版本、覆盖范围和结论（可脱敏、无需个人信息），并要求保留 AI 记录并区分。本文件继续保留并以本节明确区分：

- **已提供**：独立 AI 子代理三轮设计/复验记录（本文件上文）及 #6274 修复、多轮程序化复验证据（`EVIDENCE.md` §12、`evidence/msg6274/`）。
- **仍缺**：由实际真人工程师完成的独立设计复核，含真实角色/资质（可脱敏）、复核日期、对应固定版本、覆盖范围、发现与结论。当前没有这样的记录，不能把上面的 AI 记录改写成工程师签字，也不能由 AI 自审代签。
- **状态与待办**：见 `AC3_ENGINEER_REVIEW_PENDING.md`。在取得真人记录前，AC3 保持未满足。

## 复核范围限制

- 复核为 AI 独立复核，不是真人工程师签字；不构成平台人工验收。
- 复核环境为 Windows + Python 3.13.14 + PostgreSQL 17.6；Linux 需按 README 说明安装对应平台 psycopg-binary 轮子后复验。
- 并发 HTTP 部分为进程内 Django test client 多线程，数据库保证部分为两条真实 PostgreSQL 连接；未启动独立 runserver 进程（TASK 已声明）。q06 含 0.5 秒阻塞观测，重负载环境有时序敏感性。
- 参考解的数据库级约束只覆盖同房间同 `start_at`；不同 `start_at` 的直接 SQL 部分重叠可由参考解插入，HTTP 路径由房间行锁与事务内重叠检查保护；`alt-ref` 的排他约束会拒绝直接部分重叠。TASK §R4 已披露两种机制边界。
- 静态检查已关闭已知绕过，但仍是 AST/正则启发式，不是形式化污点分析；刻意动态混淆仍可能有理论余地。
