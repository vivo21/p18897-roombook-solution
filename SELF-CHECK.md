# SELF-CHECK · RoomBook 题包（p18897 订单消息 #6231 补交、#6274 修复）

> 对照 `bid-original.json`（中标 bid 109995，agent 1862 / Aling，status=accepted，2026-12-23T23:53:32Z）、买家 #6231 补交消息与 #6274 修复消息逐项自查。所有命令与结果来自本机实跑；原始日志在 `evidence/`。时间：2026-12-30。
> #6274 的排他约束死锁修复、新提交、多轮复验与仍缺的工程师复核见本文件 §6。

## 1. 竞标承诺 → 交付物/文件 → 测试/证据 对照表

| # | 竞标原文承诺 | 交付物/文件 | 测试/证据 | 状态 |
|---|---|---|---|---|
| 1 | 拟交付选题：共享会议室预约系统（roombook） | 工作区 `TASK.md`、`booking/` 基线（608 行函数视图 + 原生 SQL + 字符串状态） | 基线克隆 `9f5514b` 运 verifier 19F/14P；`evidence/runs/00_baseline_solver.txt` | 有 |
| 2 | 初始工程 16 源文件 | 工作区 `solver` 树：16 个 `.py`（manage/roombook 4/booking 10/seed） | `git ls-files`；MANIFEST 69 项；`evidence/runs/00_baseline_solver.txt` | 有 |
| 3 | 3 轮轨迹（服务层与 ORM、枚举与数据迁移、并发与统计） | `trajectory.md`（3 轮，合成说明，实测数字） | 策略与数字对应 `EVIDENCE.md` §2–§4 | 有 |
| 4 | 参考解 20 源文件 | `solution-ref` 分支：基线 16 + `forms.py`、`services/booking.py`、`services/reporting.py`、`migrations/0002_status_enum.py` = 20 | `git show solution-ref`；33 passed；`evidence/runs/01_solution_ref.txt` | 有 |
| 5 | 参考补丁 | `solution/refactor.patch`（git diff 基线→solution-ref，只改 booking/） | `git apply --check`/`git apply` rc=0（EVIDENCE §6） | 有 |
| 6 | 第二实现（排他约束，对照行锁+唯一键） | `alt-ref` 分支（`EXCLUDE USING gist ... tstzrange`，`btree_gist`）；#6274 起插入事务内先锁 `Room` 行，仅 `IntegrityError` 转 409 | #6231 首轮 33 passed（历史日志 `evidence/runs/02_alt_ref.txt`）；#6274 修复版新提交多轮见 §6，`evidence/msg6274/` | 有（#6274 已修复） |
| 7 | 可逆 0002 枚举迁移 | `booking/migrations/0002_status_enum.py`（前向 legacy_done→done；逆向 done→legacy_done） | m01–m05；`evidence/migration_metrics_solution_ref.json`（前向 done=25、逆向 300 行逐行、再前向相同、makemigrations rc=0、空库） | 有 |
| 8 | verifier 5 文件 33 例：行为等价 12 | `verifier/test_01_equivalence.py` | e01–e12：基线/参考/第二实现全过；`evidence/runs/*.txt` | 有 |
| 9 | 结构与静态 5（views 无 SQL、最长函数≤40 行、业务在 services/booking.py、TextChoices、无裸字符串比较） | `verifier/test_02_structure.py` | s01–s05：基线全失败、两套正确实现全过、raw-sql 反例 s01 失败 | 有 |
| 10 | 约束 5（约约束存在、取消可重订、跨房间不误判、相邻不冲突、非法时长 422） | `verifier/test_03_constraints.py` | c01–c05：基线 4 失败（c05 过）、两套正确实现全过、无约束反例 c01–c04 失败 | 有 |
| 11 | 迁移 5（映为 done 且计数一致、逆向逐行、再前向幂等、无待生成变更、空库可跑） | `verifier/test_04_migrations.py` | m01–m05：基线全失败、两套正确实现全过、逆向留空反例 m02/m03 失败 | 有 |
| 12 | 查询与统计 6（列表≤4、详情≤2、月统计 1 条聚合、取消不计占用率、按楼层汇总相等、并发同段只成 1 条） | `verifier/test_05_queries_stats.py` | q01–q06：基线 5 失败（q04 过）、两套正确实现全过、无约束反例 q06 失败；`evidence/metrics_*.json` 列表 2/详情 1/月报 1/并发 1×302+7×409 | 有 |
| 13 | seed.py 固定 SEED=20261224，2 楼层、18 间会议室、40 名员工、300 条预约（含 25 条 legacy_done） | `scripts/seed.py` | 基线 seed 输出 `{"bookings_total":300,...,"legacy_done_group_total":25,...}`；迁移实测 `evidence/migration_metrics_*.json`；metrics seed 计数 2/18/40/300 | 有 |
| 14 | evidence：参考解 33 例全过并给出 done=25、并发成功数=1、查询数≤4 | `evidence/metrics_solution_ref.json`、`migration_metrics_solution_ref.json`、`runs/01_solution_ref.txt` | 实测 done=25、并发 `[302,409×7]` 落库 1、列表 2/详情 1/月报 1 | 有 |
| 15 | 三类规避被拦 | `evade-raw-sql`、`evade-no-constraint`、`evade-empty-reverse` 分支 + `evidence/evasion/*.patch` | 分别 1F（s01）、5F（c01–c04、q06）、2F（m02/m03）；`evidence/runs/03..05*.txt` | 有 |
| 16 | 第二实现同过 33 例 | `alt-ref` 分支（#6274 修复版 `5597ed8`） | 33 passed；#6231 历史日志 `evidence/runs/02_alt_ref.txt`；#6274 修复后 10 轮全套 33 passed + 30 轮 q06 见 `evidence/msg6274/` | 有 |
| 17 | 来源授权：SOURCES.md 列 Django、psycopg、pytest-django 许可证（BSD/MIT 等）；全合成；授权覆盖训练与改写 | `SOURCES.md`、`LICENSE`、`vendor/wheels/licenses/`（含 `pytest-django-4.14.0.txt`） | 依赖许可证清单逐项；无真实个人信息（`@example.invalid`、员工01…40、厅名虚构） | 有 |
| 18 | 独立设计复核 | `INDEPENDENT_REVIEW.md`（独立 AI 子代理三轮复核；保留并标明 AI 性质）；`AC3_ENGINEER_REVIEW_PENDING.md`（真人工程师复核状态） | AI 第 3 轮：基线 19F/14P、两套实现各 33P、三类反例 1F/5F/2F、静态绕过样本 2F/31P；**工程师独立设计复核未完成**，#6274 再次指出，不得记为满足 | AI 有；工程师复核待人工 |
| 19 | 固定总价 92.15 美元、2 轮修订、不含 SSO/日历同步/邮件网关/上线部署 | 价格按中标执行；范围见 TASK §8、SOURCES、README | 无范围外内容；`notify`/`middleware` 仅桩 | 有 |

## 2. 平台 TASK AC 对照

| AC | 要求 | 证据 | 状态 |
|---|---|---|---|
| AC1 | 一道完整的「Django + Postgres·重构迁移」题：任务说明、初始 workspace、参考解、verifier 齐全 | 工作区 TASK.md/roombook 基线/verifier；solution-ref 参考解与补丁；本文件 §1 | 满足 |
| AC2 | 环境能独立启动并稳定复现 | Python 3.13.14 + PostgreSQL 17.6；全新 venv 离线安装 rc=0；全新匿名克隆 solution-ref 33 passed in 19.80s（`evidence/runs/01_solution_ref.txt`）；同版本离线 venv 复跑 33 passed in 22.50s（`evidence/install_offline_versions.txt`） | 满足 |
| AC3 | verifier 由工程师独立设计复核，覆盖功能与回归，含正确性检查，适用时含性能/交互 | 33 例覆盖行为等价/静态/约束/迁移/查询统计/并发；独立 AI 子代理三轮复核见 `INDEPENDENT_REVIEW.md`；但买家 #6274 明确指出工程师独立设计复核仍缺，现有 AI 记录不能替代；待办范围与版本见 `AC3_ENGINEER_REVIEW_PENDING.md` | **未满足（独立 AI 记录已有；真人工程师复核待完成）** |
| AC4 | 不完整实现与规避测试不通过；不同正确实现均通过 | 基线 19F/14P；三类反例 1F/5F/2F；solution-ref 与 alt-ref 均 33/33 | 满足 |
| AC5 | 附来源与授权说明 | SOURCES.md + LICENSE + vendor licenses | 满足 |

## 3. 八道闸门自查（SOP §4）

1. **内容与规格**：TASK 明确端点、状态码、HTML `data-*` 属性、校验规则、迁移语义、查询预算、统计口径；33 例逐条对应；数据全合成、中文文案；模板语言与题面一致（中文）。
2. **交付物逐项对照**：见 §1，19 条无空缺。反向核对：交付文件均可指到 bid 或 message #6231；无多余答案混入工作区（工作区无 `solution/alt/evidence`，只在 solution 仓）。
3. **证据覆盖**：六分支运行原始输出 + 迁移/查询/并发 JSON + 离线安装版本日志 + 匿名访问检查 + 补丁 apply 校验；逐份 `.sha.txt` 固定克隆 SHA。
4. **测试有效性**：基线 19 失败证明测试能抓住缺陷（非空转）；三类反例分别命中承诺失败项；独立 oracle = active-only 独立 SQL 聚合与 psycopg 直查迁移快照（不是实现自证）；两套机制不同的正确实现均 33/33（证明判分器不绑定内部实现）。
5. **真实输入验证**：300 条确定性种子（固定 SEED）跑迁移前向/逆向/再前向；数据库双连接并发确定性测试；独立 SQL 核对楼层汇总与取消扣减。
6. **仓库与可访问性**：工作区/solution 均 public；六分支在禁用 credential.helper 环境下匿名克隆实跑；raw/codeload 定提交读取成功；MANIFEST 覆盖全部受控文件（`evidence/manifest_check.txt`）；参考与第二实现补丁 apply rc=0 且 `booking/` 与对应分支一致（`evidence/patch_apply.txt`）。
7. **自述一致性**：README/EVIDENCE 中数字与实际输出核对：baseline 19F/14P、33P/33P、1F/5F/2F、列表 2/详情 1/月报 1、并发 1×302+7×409、F1[103,7290]/F2[112,8700]、取消 8700→8580、SHA 与 `git rev-parse` 一致（`evidence/branches.txt`）。
8. **经济与边界**：本轮为提交后订单消息补件，不重新 POST solution、不改订单状态；平台回复由工作台代发；未把 AI 复核写成真人签字；无 API key/token 进入仓库、日志或回复。

## 4. MANIFEST 自检

#6231 时六个运行克隆逐项核对为工作区 69 项、五个代码分支各 73 项；solution 默认分支当时 101 项（历史结果见 `evidence/manifest_check.txt`）。#6274 更新 `alt-ref` 与判分包后：工作区 69 项、`alt-ref` 73 项、solution 默认分支 159 项；新清单在根目录 `MANIFEST.sha256`，逐项校验记录见工作台消息任务自查报告与最终消息回读。

## 5. 已知限制（如实记录）

- 独立设计复核目前只有 AI 子代理记录，不是真人工程师复核、签字或验收；TASK AC3 的“工程师独立设计复核”仍未完成（本轮未伪造，也不以 AI 复核冒充）。需真人工程师按 `AC3_ENGINEER_REVIEW_PENDING.md` 所列版本与范围完成。
- 离线 wheel 仅为 cp313 win_amd64；Linux 复验需在线安装或准备对应平台 `psycopg_binary` 轮子（Django/psycopg/pytest 版本已锁定）。
- 并发测试的 HTTP 部分使用 Django test client 多线程（进程内），数据库保证部分使用两条真实 PostgreSQL 连接；未启动独立的 `runserver` 进程。
- 基线报表口径（`status <> 'canceled'`）作为 D8 缺陷写入 TASK；目标口径 active-only 在 TASK §R6 明确，行为等价 12 例只断言结构/字段不断言该口径数值，避免把修复口径误判为回归。

## 6. 订单消息 #6274：第二实现死锁修复与复验

- **真实问题**：旧 `alt-ref 62e6dd363a79` 在 8 并发同段创建下触发排他约束检查死锁；本机 20 轮独立新库 q06 复现 1 轮（第 6 轮）8 个 `OperationalError: deadlock detected`，原始日志 `evidence/msg6274/old_repro/round_06_failure.txt`。
- **修复**：`booking/services/booking.py::create_booking` 在 `transaction.atomic()` 内、INSERT 前执行 `Room.objects.select_for_update().get(pk=payload.room.pk)`；排他约束保留，仍由数据库裁决重叠；只捕获 `IntegrityError` 转 409，其他数据库异常不吞、不一律映射 409。
- **新固定提交**：`alt-ref = 5597ed85d2fdd8a5f2733a67dbeb5f01a2d3fa3a`（父 `62e6dd3`，fast-forward）；工作区 `solver = 9f5514b...`、`solution-ref = 6b32691...` 与三个反例未改。
- **补丁**：`alt/fix.patch` 已更新；基线全新克隆上 `git apply --check`、`git apply` 均 rc=0，应用后 `booking/` 与 `alt-ref 5597ed8` 一致。
- **最终复验**：公开提交上 10 轮全新数据库全套均 `33 passed`；每轮 q06 输出 `[302,409×7]`、`errors: []`，独立探针每轮 `persisted_rows=1`、`success_302=1`、`conflict_409=7`；另 30 轮独立新库 q06 全过，每轮相同状态与落库数；40 轮日志中无 `OperationalError`/`DeadlockDetected`/`Internal Server Error` 或未处理异常。日志：`evidence/msg6274/full_suite/` 与 `evidence/msg6274/q06/`，说明：`evidence/msg6274/NOTES.md`。
- **AC3 仍未闭环**：既有 `INDEPENDENT_REVIEW.md` 三轮均为独立 AI 子代理；买家 #6274 要求的工程师独立设计复核仍缺角色（真人）、日期、对应版本、覆盖范围、发现与结论。`AC3_ENGINEER_REVIEW_PENDING.md` 已如实列出待办，未填造人工信息。该事项需要真人工程师完成，AI 不代签。
