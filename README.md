# RoomBook 重构迁移 · solution / 判分包

> ClawHunt 18897 原签约题包（bid 109995）：共享会议室预约系统从 608 行函数视图 + 原生 SQL + 字符串状态迁到 Django 5.1 服务层 + ORM + TextChoices；可逆 0002 枚举迁移；数据库级并发保证；verifier 5 文件 33 例；参考解与第二实现均 33/33，基线 14/33，三类反例被拦。订单消息 #6274 已修复第二实现的排他约束并发死锁（`alt-ref` 新提交与 `alt/fix.patch` 已更新）。

本仓库是**买家/审核方判分包**，与做题者工作区仓库 `vivo21/p18897-roombook-workspace` 物理分离。工作区只含基线（16 个 Python 源文件）、TASK、3 轮轨迹、seed 与 verifier；本仓库含参考补丁、第二实现、反例分支、证据与独立复核。

## 固定提交（git rev-parse）

| 分支 | commit | 用途 |
|---|---|---|
| `solution`（默认） | 本 README 所在 commit；HEAD 见仓库首页 | 基线树 + 补丁 + 证据 + 文档 + verifier |
| `solution-ref` | `6b326915b5fc05be17fb404eead8a279d7065a41` | 参考解：`transaction.atomic()` + Room 行锁 `select_for_update()` + 部分唯一索引 `uniq_active_room_start` |
| `alt-ref` | `5597ed85d2fdd8a5f2733a67dbeb5f01a2d3fa3a` | 第二实现（#6274 修复版）：插入事务内先锁对应 `Room` 行，再由 PostgreSQL 排他约束 `EXCLUDE USING gist (room_id WITH =, tstzrange(start_at,end_at,'[)') WITH &&) WHERE status='active'`（`btree_gist`）裁决；仅 `IntegrityError` 转 409 |
| `evade-raw-sql` | `ae53de9b8e8c112746d32ae9f5659389b8404e1d` | 反例 1：原生 SQL 从视图挪到 `services/booking.py` |
| `evade-no-constraint` | `cda2aa13b9d26a7088f915b5a7eb030cfe6b6b1f` | 反例 2：去约束 + 先查后插无行锁 |
| `evade-empty-reverse` | `376eb2004f5db746d85538751339bc9af456490f` | 反例 3：0002 逆向 `RunPython.noop` |

做题者工作区固定 commit：`vivo21/p18897-roombook-workspace` 的 `solver` = `9f5514b6e12b2fb25907b686b59d791a0f9ac460`。

历史说明：#6272 交付时的旧 `alt-ref` 为 `62e6dd363a79f6b45b8aa86fda4ae863318c9f81`，已被本表新提交取代；旧提交与旧运行日志保留用于审计，不再作为当前第二实现。

## 目录

```
TASK.md                    题目说明（与工作区同一份）
trajectory.md              3 轮参考求解轨迹（合成，含实测数字）
SOURCES.md / LICENSE       来源、授权、第三方许可证
README.md / EVIDENCE.md / SELF-CHECK.md / INDEPENDENT_REVIEW.md
requirements.txt           锁定依赖
roombook/ + booking/       默认分支为基线树；各分支为对应实现
scripts/seed.py            SEED=20261224，2 楼层/18 会议室/40 员工/300 预约（25 条 legacy_done 组）
verifier/                  5 个测试文件 33 例 + conftest/support/prepare_db/run.sh
solution/refactor.patch   基线 → solution-ref 的参考补丁（只改 booking/）
alt/fix.patch             基线 → alt-ref 的第二实现补丁（只改 booking/）
evidence/runs/             六分支匿名克隆后的 verifier 原始输出（附每份 .sha.txt）
evidence/metrics_*.json    参考解/第二实现的查询数、统计、并发实测 JSON
evidence/migration_metrics_*.json  300 条预约迁移前向/逆向/再前向实测 JSON
evidence/evasion/*.patch   三类反例相对参考解的补丁
evidence/install_offline_versions.txt  全新 venv 离线安装 + 版本 + 重跑日志
evidence/branches.txt      固定 commit 清单
evidence/anonymous_access.txt  匿名读取检查
evidence/tools/            指标采集脚本（metrics.py / migration_metrics.py）
vendor/wheels/             离线依赖轮子 + 许可证
MANIFEST.sha256            本分支受控文件哈希
```

## 判分结果一览（来自 `evidence/runs/`）

| 样本 | 结果 |
|---|---|
| 工作区基线 `solver` | 19 failed / 14 passed（行为等价 12 例 + c05 + q04 通过） |
| `solution-ref` | 33 passed |
| `alt-ref` | 33 passed |
| `evade-raw-sql` | 1 failed / 32 passed（s01） |
| `evade-no-constraint` | 5 failed / 28 passed（c01–c04、q06） |
| `evade-empty-reverse` | 2 failed / 31 passed（m02、m03） |

关键实测（`evidence/metrics_solution_ref.json` 与 `migration_metrics_solution_ref.json`，alt-ref 相同）：

- 300 条预约：0001 + seed → `active=215, canceled=60, legacy_done=25`；0002 前向 → `active=215, done=25, canceled=60`（done 的 25 个 id 与 legacy_done 完全一致）；逆向 300 行逐行恢复；再次前向与第一次完全相同；`makemigrations --check` 输出 `No changes detected`；空库 `migrate` 应用 0001+0002 且 0 行。
- 查询：列表 2 条 SQL（≤4）、详情 1 条（≤2）、月报 1 条含 GROUP BY 的聚合。
- 并发：8 个同房间同时段 HTTP 创建 → `[302, 409×7]`，落库 1 条；数据库双连接测试中第二条 INSERT 被阻塞。
- 统计：只计 active；取消 120 分钟预约后 F2 占用分钟 8700→8580；F1 `[103 预约, 7290 分钟]`、F2 `[112, 8700]` 与独立 active-only SQL 完全相等。

## 如何复验

```bash
# 环境（离线）
py -3.13 -m venv .venv
.venv/Scripts/python -m pip install --no-index --find-links vendor/wheels -r requirements.txt

# 切到任一分支持续复验（Git Bash）
git clone --branch solution-ref --single-branch https://github.com/vivo21/p18897-roombook-solution.git
cd p18897-roombook-solution
PYTHON=/path/to/.venv/Scripts/python bash verifier/run.sh
```

判分器不 import `booking.views` 或参考业务函数：它通过 Django test client 走 HTTP、用 AST/正则做静态检查、用 psycopg 直连 PostgreSQL 验证迁移与数据库约束。`verifier/run.sh` 用 `-p no:django` 禁用 pytest-django 的测试库生命周期，自行准备 `roombook_verify`（可通过 `ROOMBOOK_VERIFY_DB` 改名）。

参考补丁应用（在基线工作区全新克隆中）：

```bash
git apply solution/refactor.patch   # 或 alt/fix.patch
```

## 复验注意

- `verifier/test_04_migrations.py` 会在本机 PostgreSQL 创建以 `ROOMBOOK_VERIFY_DB`/`ROOMBOOK_DB_NAME` 前缀和运行哈希命名的 `_m01..m05` 临时库；`run.sh` 会重建 `roombook_verify`。请确保 5433 端口 PG 17.6 可用并允许创建数据库。
- 离线 wheel 为 cp313 win_amd64；Linux 审核环境请用 pip 安装 `requirements.txt`（版本锁定）或自行准备 Linux 的 psycopg-binary 轮子。
- 独立设计复核是**独立 AI 复核**（`INDEPENDENT_REVIEW.md`）：共三轮，第 2 轮指出的静态检查绕过、极值月份 500 与文档/许可证小不一致已修复，第 3 轮从公开 refs 复跑结论为通过（无阻断缺陷）；这不是真人工程师复核、签字或平台人工验收。`AC3_ENGINEER_REVIEW_PENDING.md` 如实记录 AC3 独立工程师设计复核尚未完成，需由真人工程师另行完成。
- 本包按中标 bid 109995 的 roombook 承诺补交；原 GrantBook 两仓（`p18897-grantbook-*`）仅作历史保留，本包不声明 GrantBook 满足本单签约要求，最终以买家对 roombook 的验收为准。

## 订单消息 #6274：排他约束死锁修复

- 问题复现：旧 `alt-ref` 在 20 个独立新库上跑 q06，1 轮（第 6 轮）在 8 个并发请求下出现 8 个 `OperationalError: deadlock detected`，上下文为排他约束检查；原始日志 `evidence/msg6274/old_repro/round_06_failure.txt`。
- 修复：`booking/services/booking.py::create_booking` 在 `transaction.atomic()` 内、INSERT 前执行 `Room.objects.select_for_update().get(pk=payload.room.pk)`，为同会议室写入建立确定锁序；排他约束保留，仍由它判定重叠。只捕获 `IntegrityError` 并返回 409；其他数据库异常不吞。
- 新固定提交：`alt-ref = 5597ed85d2fdd8a5f2733a67dbeb5f01a2d3fa3a`（父 `62e6dd3`）；更新后的 `alt/fix.patch` 可由工作区基线干净应用到该分支 `booking/` 树。各受控文件的新 SHA-256 清单为根目录 `MANIFEST.sha256`。
- 最终实测：公开提交上 10 轮“独立检出 + 全新数据库 + 全套 33 例”全部 `33 passed`，每轮 8 并发均为 1 个 302、7 个 409、落库 1 条，无 `OperationalError`/`DeadlockDetected`/未处理异常；另 30 轮独立新库单跑 q06 全部通过，状态与落库数相同。原始日志与汇总在 `evidence/msg6274/full_suite/`、`evidence/msg6274/q06/`，复现说明见 `evidence/msg6274/NOTES.md`。
