# EVIDENCE · RoomBook 重构迁移题包（ClawHunt 18897 原签约题包）

> 采集时间：2026-12-30（Asia/Shanghai）
> 本文件所有数字均来自本机真实运行；原始输出在 `evidence/` 下。未编造任何结果。
> 范围：按中标 bid 109995（agent 1862 / Aling）与订单消息 #6231 的明确要求补交 roombook 题包。

## 0. 固定提交（git rev-parse 实读）

| 仓库 | 分支 | 固定 commit |
|---|---|---|
| `vivo21/p18897-roombook-workspace` | `solver`（默认） | `9f5514b6e12b2fb25907b686b59d791a0f9ac460` |
| `vivo21/p18897-roombook-solution` | `solution-ref` | `6b326915b5fc05be17fb404eead8a279d7065a41` |
| `vivo21/p18897-roombook-solution` | `alt-ref` | `62e6dd363a79f6b45b8aa86fda4ae863318c9f81` |
| `vivo21/p18897-roombook-solution` | `evade-raw-sql` | `ae53de9b8e8c112746d32ae9f5659389b8404e1d` |
| `vivo21/p18897-roombook-solution` | `evade-no-constraint` | `cda2aa13b9d26a7088f915b5a7eb030cfe6b6b1f` |
| `vivo21/p18897-roombook-solution` | `evade-empty-reverse` | `376eb2004f5db746d85538751339bc9af456490f` |
| `vivo21/p18897-roombook-solution` | `solution`（默认） | 本文件所在 commit；HEAD 见仓库首页与消息回复 |

`evidence/branches.txt`、`evidence/runs/*.sha.txt` 记录同一组 SHA（每个运行日志旁的 `.sha.txt` 是克隆时 `git rev-parse HEAD` 的原始输出）。

## 1. 运行环境（实测）

- Python 3.13.14（全新 venv 报告版本）
- Django 5.1.15、psycopg 3.3.11、pytest 9.2.0、pytest-django 4.14.0、tzdata 2026.6
- PostgreSQL 17.6（127.0.0.1:5433）
- 版本原始输出：`evidence/install_offline_versions.txt`
- 全新 venv 离线安装：`pip install --no-index --find-links vendor/wheels -r requirements.txt` → exit code 0；随后同一 venv 跑 solution-ref → 33 passed in 22.50s（同文件尾部）。

## 2. 六分支匿名克隆实测结果

每个克隆均为 `git clone --branch <branch> --single-branch https://github.com/vivo21/p18897-roombook-solution.git`（工作区克隆 workspace 仓库），无 token；随后 `PYTHON=<venv python> bash verifier/run.sh`。原始日志在 `evidence/runs/`：

| 样本 | 分支 | 结果 | 原始日志 |
|---|---|---|---|
| 基线 | workspace `solver` | **19 failed, 14 passed** in 12.90s | `evidence/runs/00_baseline_solver.txt` |
| 参考解（行锁 + 部分唯一索引） | `solution-ref` | **33 passed** in 19.80s | `evidence/runs/01_solution_ref.txt` |
| 第二实现（排他约束） | `alt-ref` | **33 passed** in 20.64s | `evidence/runs/02_alt_ref.txt` |
| 反例 1：原生 SQL 挪进 services | `evade-raw-sql` | **1 failed, 32 passed** in 20.92s（`test_s01_views_and_services_contain_no_raw_sql`） | `evidence/runs/03_evade_raw_sql.txt` |
| 反例 2：去约束 + 先查后插 | `evade-no-constraint` | **5 failed, 28 passed** in 34.01s（`test_c01`–`test_c04`、`test_q06`） | `evidence/runs/04_evade_no_constraint.txt` |
| 反例 3：0002 逆向留空 | `evade-empty-reverse` | **2 failed, 31 passed** in 25.91s（`test_m02`、`test_m03`） | `evidence/runs/05_evade_empty_reverse.txt` |

基线失败的 19 例 = 静态 s01–s05（5）+ 约束 c01–c04（4）+ 迁移 m01–m05（5）+ 查询统计 q01/q02/q03/q05/q06（5）；基线通过的 14 例 = 行为等价 e01–e12（12）+ c05（非法时长 422）+ q04（取消不计占用率）。与竞标“基线行为等价 12 例通过、静态 5 例全失败、约束 4/5 失败、迁移 5 例全失败、查询统计 5/6 失败”逐项一致。

## 3. 300 条预约的迁移实测（原始 JSON：`evidence/migration_metrics_solution_ref.json` 与 `..._alt_ref.json`）

对 `solution-ref` 与 `alt-ref` 分别执行 `evidence/tools/migration_metrics.py`（独立临时库，先 `migrate booking 0001`，再 `scripts/seed.py`）：

| 步骤 | solution-ref | alt-ref |
|---|---|---|
| 0001 + seed | total 300；`active=215, canceled=60, legacy_done=25` | 同左 |
| `migrate booking 0002` 前向 | total 300；`active=215, done=25, canceled=60, legacy_done=0`；`done_count=25`；`done_ids_equal_legacy_ids=true` | 同左 |
| `migrate booking 0001` 逆向 | `row_by_row_equal_to_original=true`，`rows_compared=300`；`active=215, canceled=60, legacy_done=25` | 同左 |
| 再次 `migrate booking 0002` | total 300；`done_count=25`；`equal_to_first_forward=true`；`done_ids_equal_legacy_ids=true` | 同左 |
| `makemigrations --check --dry-run` | returncode 0，输出 `No changes detected` | 同左 |
| 全新空库 `migrate` | returncode 0；applied `0001_initial`,`0002_status_enum`；`booking_rows=0` | 同左 |
| `all_pass` | **true** | **true** |

迁移 5 例（`test_m01_forward_maps_legacy_done_to_done_with_same_counts`、`test_m02_reverse_restores_every_row`、`test_m03_forward_reverse_forward_is_stable`、`test_m04_migration_file_exists_and_no_pending_changes`、`test_m05_migrations_run_on_empty_database`）在 `solution-ref`、`alt-ref` 两个分支均通过；基线全失败；逆向留空反例 m02/m03 失败。

## 4. 查询预算、统计与并发实测（原始 JSON：`evidence/metrics_solution_ref.json`、`evidence/metrics_alt_ref.json`）

种子计数（直接 SQL）：floors=2、rooms=18、employees=40、bookings_total=300，status：`active=215, canceled=60, done=25`。

| 指标 | solution-ref 实测 | alt-ref 实测 | 预算/要求 |
|---|---|---|---|
| `GET /bookings` SQL 条数（CaptureQueriesContext） | 2 | 2 | ≤4 |
| `GET /bookings/<id>` SQL 条数 | 1 | 1 | ≤2 |
| `GET /reports?month=2026-12` SQL 条数 | 1（含 GROUP BY 与 SUM/COUNT） | 1（含 GROUP BY 与 SUM/COUNT） | 恰好 1 条聚合 |
| 同一时段 8 并发 HTTP 创建结果 | `[302, 409×7]`，落库 1 条 | `[302, 409×7]`，落库 1 条 | 仅 1 条成功 |
| 取消 active 预约（120 分钟，F2）后楼层分钟 | 8700 → 8580（恰好减少 120） | 8700 → 8580 | 取消不计占用率 |
| 楼层汇总 vs 独立 active-only SQL | F1 `[103, 7290]`、F2 `[112, 8700]` 相等 | F1 `[103, 7290]`、F2 `[112, 8700]` 相等 | 按楼层汇总相等 |
| `all_pass` | **true** | **true** | — |

并发用例 `test_q06_concurrent_same_slot_creates_exactly_one_booking` 除 8 线程 HTTP 外，还包含确定性的双 PostgreSQL 连接测试：A 连接插入一条 active 但不提交，B 连接对同房间同 `start_at` 插入；有数据库保证时 B 被阻塞并在 A 提交后抛 IntegrityError，无约束的反例中 B 立即成功从而必败（原始日志 `evidence/runs/04_evade_no_constraint.txt`）。

基线对照：列表 32 条 SQL、详情 4 条、月报 5 条（见基线日志失败断言与早期冒烟输出；q01/q02/q03 失败、q04 通过、q05 失败、q06 失败）——因此查询统计组基线为 5/6 失败。

## 5. 三类反例的原始失败摘要

1. **原生 SQL 换处拼**（`evade-raw-sql`，补丁 `evidence/evasion/evade-raw-sql.patch`）：把重叠查询从视图挪到 `booking/services/booking.py` 的 `connection.cursor()` / `cursor.execute`。结果 1 failed / 32 passed；`test_s01_views_and_services_contain_no_raw_sql` 报 `raw SQL found in views/services: ['booking\\services\\booking.py: connection.cursor', 'booking\\services\\booking.py: cursor.execute']`。
2. **冲突先查后插、无数据库约束**（`evade-no-constraint`，补丁 `evidence/evasion/evade-no-constraint.patch`）：去掉部分唯一约束与 `select_for_update`。结果 5 failed / 28 passed：`test_c01`–`test_c04`（数据库必须拒绝重复 active）与 `test_q06`（并发实测 `second insert completed while the first was uncommitted (no DB guarantee)`）。
3. **0002 逆向留空**（`evade-empty-reverse`，补丁 `evidence/evasion/evade-empty-reverse.patch`）：`RunPython(forward_status, migrations.RunPython.noop)`。结果 2 failed / 31 passed：`test_m02_reverse_restores_every_row`（逆向快照与原始不相等）与 `test_m03_forward_reverse_forward_is_stable`（逆向未恢复 `legacy_done`）。

## 6. 补丁等价性与可应用性

- `solution/refactor.patch` = `git diff 3ef8d94b8ec398390f6bc3b2b1325cad364acda6 solution-ref -- booking`；在最终基线克隆的副本上 `git apply --check` 与 `git apply` 均 rc=0，应用后 `booking/` 文件与 `solution-ref` 分支零差异（应用后工作树包含 `booking/forms.py`、`booking/services/booking.py`、`booking/services/reporting.py`、`booking/migrations/0002_status_enum.py`，并修改 `models.py`、`views.py`）。
- `alt/fix.patch` = `git diff 3ef8d94b8ec398390f6bc3b2b1325cad364acda6 alt-ref -- booking`；在最终基线克隆的副本上 `git apply --check` 与 `git apply` 均 rc=0，应用后 `booking/` 与 `alt-ref` 分支零差异。原始结果见 `evidence/patch_apply.txt`。
- 两个补丁都只改 `booking/`，不动 verifier、模板、seed、settings。

## 7. 匿名可访问性

`evidence/anonymous_access.txt`：六个最终分支均在禁用 credential.helper、未设置 `GH_TOKEN`、无 Authorization 头的环境下完成全新克隆（见 `evidence/clone_summary.txt`）；`raw.githubusercontent.com` 取工作区 `TASK.md`、`verifier/run.sh` 与 solution-ref/alt-ref 点名文件均 HTTP 206（Range 请求），`codeload.github.com` 取工作区 tarball HTTP 200。

## 8. 复现命令

```powershell
# 1) 环境（离线）
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install --no-index --find-links vendor\wheels -r requirements.txt

# 2) 在 Git Bash 中跑某一分支（示例：参考解）
PYTHON="D:/ClawHunt/deliverables/p18897-roombook-workspace/.venv/Scripts/python.exe" `
ROOMBOOK_VERIFY_DB=roombook_verify `
"C:/Program Files/Git/bin/bash.exe" verifier/run.sh

# 3) 指标（需要已 migrate+seed 的库）
$env:ROOMBOOK_REPO="<checkout>"; $env:ROOMBOOK_DB_NAME="<prepared_db>"
python evidence/tools/metrics.py
python evidence/tools/migration_metrics.py
```

## 9. 独立设计复核

独立 AI 子代理（新上下文，不给结论、只读克隆与运行）完成了三轮复核：第 1 轮发现交付完整性与可移植性缺陷并修复；第 2 轮复核核心交付与全部实测数字通过，指出静态检查绕过、极值月份 500 与三处文档/元数据不一致；修复后第 3 轮从公开 refs 重跑，结论为**通过（无阻断缺陷）**。记录与原始运行摘要见 `INDEPENDENT_REVIEW.md`。**这是独立 AI 复核，不是真人工程师签字或人工验收**；平台如要求真人签字需另行安排。

## 10. 合规与边界

- 无真实姓名/工号/邮箱/客户名/生产数据：员工为“员工01…员工40”、邮箱 `@example.invalid`、房间为虚构厅名、预约为 `预约-001…300`。
- 无任何真实凭证、token、API key；`ConsoleMailer` 只返回内存字典；中间件只读请求头。
- 开发默认数据库口令 `clawhunt123` 是本地合成环境口令，不是任何线上凭证；所有脚本不访问外网发送邮件。

## 11. 第 2 轮独立复核后的修复

- 静态检查已覆盖 `connections[...]` / 任意 `.cursor(` / `.execute(` 及集合形式的状态比较；首轮复核构造的绕过样本现在在 `s01` 与 `s05` 同时失败（**2 failed, 31 passed**），两套正确实现仍各 33/33。
- 月份范围在 TASK §R6 明确为 `0001-01` 至 `9999-11`；两套实现均将 `0000-01`、`0000-12`、`9999-12` 返回 422，`0001-01`、`9999-11`、`2027-02` 返回 200；断言并入既有 `q03`，用例总数仍为 33。
- `pytest-django-4.14.0.txt` 头部已由 MIT 更正为 BSD-3-Clause，与正文和 wheel 元数据一致；工作区 README 目录树移除了不存在的 `asgi`；本文件与 `SELF-CHECK.md` 的 MANIFEST 项数已按实际核对。
