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
| 中 | `verifier/prepare_db.py` 硬编码作者机绝对路径、127.0.0.1:5433、postgres/默认口令，忽略 `ROOMBOOK_DB_*` 覆盖变量 | **已修复**：删除绝对路径与硬编码连接，改用 `ROOMBOOK_DB_HOST/PORT/USER/PASSWORD`（默认值仅指向本地 PostgreSQL）；新增提交（workspace `9d8ca58`、各 solution 分支） |
| 低 | `test_04_migrations.py` 固定库名 `roombook_ver_m01..m05`，并行审计会互相删库 | **已修复**：库名改为 `ROOMBOOK_VERIFY_DB`/`ROOMBOOK_DB_NAME` 前缀 + `_m01..m05`，每次运行互不冲突；`evidence/tools/migration_metrics.py` 的临时库名也加 PID 后缀 |
| 低 | 契约边界漏测与静态可绕：availability API、reports 非法 month 422、非 POST 405、取消非 active 409、标题>120/未知 room/时间倒序无断言；s01/s05 只扫 views+services 且为文本正则 | **已修复（仍 33 例，不增用例数）**：e09 增加标题超长/未知房间/时间倒序 422；e10 增加 `data-total-rooms=18`、非法 month 422、availability API 200 JSON 与 422；e11 增加 GET create 405、取消 canceled 预约 409；s01/s05 扫描范围扩到 `booking/` 下全部非迁移 `.py`，s01 增加 `django.db.connection` / `psycopg.connect` 模式 |
| 低/说明 | 参考解数据库级仅防同 `start_at`：直接插 10:00–11:00 与 10:30–11:30 两条 active 均成功；HTTP 创建由应用层重叠检查保护 | **如实保留并在 TASK §R4 写明**：bid 109995 的 R4 机制就是“事务内 SELECT FOR UPDATE + 唯一键”，测试 c01–c04 只用同房间同 `start_at` 直接插入、对两种机制中立；任意部分重叠由 HTTP 路径的 `_first_conflict` 检查保证（e07 用例验证）。未将其冒充为数据库级任意区间约束 |

第 1 轮复核声明：未修改仓库受控文件、未 git push、未提交平台、未读取/打印任何 API key/token/agent.env。

## 第 2 轮复验（修复后，同一独立复核方，基于公开仓库最终提交）

**待补：复核方对最终公开 `solution` 提交与加固后 verifier 的复验结论将追加于本节。**（若复核方结论为“通过”，本节记录其复跑命令、结果与残留说明；若仍指出缺陷，将如实保留并继续修复，不把未通过写成通过。）

## 复核范围限制

- 复核为 AI 独立复核，不是真人工程师签字；不构成平台人工验收。
- 复核环境为 Windows + Python 3.13.14 + PostgreSQL 17.6；Linux 需按 README 说明安装对应平台 psycopg-binary 轮子后复验。
- 并发 HTTP 部分为进程内 Django test client 多线程，数据库保证部分为两条真实 PostgreSQL 连接；未启动独立 runserver 进程（TASK 已声明）。
