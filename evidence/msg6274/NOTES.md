# 订单消息 #6274 · 排他约束死锁修复与复验说明

> 采集时间：2026-12-30（Asia/Shanghai）
> 对象：RoomBook 第二实现 `alt-ref`；判分包 `vivo21/p18897-roombook-solution`。
> 本目录全部为实际运行产生的原始日志或由其直接汇总的 JSON/说明，不含凭证。

## 1. 环境

- Windows 11 x64
- Python 3.13.14
- Django 5.1.15、psycopg 3.3.11、pytest 9.2.0（工作区 wheel/venv）
- PostgreSQL 17.6，`127.0.0.1:5433`
- 买家报告环境为 Linux ARM64，同版本 Python/PostgreSQL；本机复现与多轮矩阵在 Windows x64 完成，未声称在 Linux 上重跑。

## 2. 旧提交 `62e6dd363a79` 的失败复现

对旧 `alt-ref` 的 `booking/services/booking.py` 原样运行判分器的 q06，每轮先重建一个独立数据库并 `migrate`、`seed`：

```text
python verifier/prepare_db.py roombook_msg6274_old_06
python manage.py migrate --noinput
python scripts/seed.py
python -m pytest -p no:django -p no:cacheprovider -v -s \
  verifier/test_05_queries_stats.py::test_q06_concurrent_same_slot_creates_exactly_one_booking
```

20 轮中 19 轮通过、1 轮失败（第 6 轮，数据库 `roombook_msg6274_old_06`）。失败轮 8 个并发请求全部抛 `OperationalError: deadlock detected`，数据库上下文为 `while checking exclusion constraint ... relation "booking_booking"`。日志：`old_repro/round_06_failure.txt`；20 轮汇总：`old_repro/summary.txt`。

## 3. 修复与提交

- 仅改 `alt-ref` 的 `booking/services/booking.py::create_booking`：
  - 在 `transaction.atomic()` 内、INSERT 前增加 `Room.objects.select_for_update().get(pk=payload.room.pk)`；
  - 排他约束 `EXCLUDE USING gist (...) WHERE status='active'` 与 `0002_status_enum.py` 保持不变；
  - 外层仍只捕获 `IntegrityError` 并返回 409；不捕获或改写其他数据库异常为 409，不做无条件重试。
- 新固定提交：`5597ed85d2fdd8a5f2733a67dbeb5f01a2d3fa3a`（父 `62e6dd363a79f6b45b8aa86fda4ae863318c9f81`）。
- 更新后的 `alt/fix.patch`：对基线 `booking/` 与 `alt-ref 5597ed8` 重新生成；在工作区全新克隆上 `git apply --check` 与 `git apply` 均 rc=0，应用后 `booking/` 树与 `alt-ref 5597ed8` 一致。
- 清单：工作区 `solver` 69 项、`alt-ref` 73 项、solution 默认分支 159 项，均由各自根 `MANIFEST.sha256` 对全部受控文件（除清单自身）逐项 SHA-256 生成并校验。

## 4. 最终提交上的多轮实测

公开 GitHub `alt-ref` 固定提交先做一份干净克隆，校验 `git rev-parse HEAD = 5597ed85d2fdd8a5f2733a67dbeb5f01a2d3fa3a`。每轮从该干净提交再取得独立检出，并由 `verifier/run.sh` 重建独立数据库；使用未改动的 5 文件 33 例 verifier。

### 4.1 全套 × 10 轮

数据库：`roombook_msg6274_full_01` … `roombook_msg6274_full_10`。

- 10/10 `33 passed`，exit 0。
- 10/10 q06 输出 `concurrency app results: [302, 409, 409, 409, 409, 409, 409, 409] errors: []`。
- 10/10 全套日志中 `OperationalError` / `DeadlockDetected` / `Internal Server Error` 标记数均为 0。
- 每轮再运行独立探针 `tools/concurrency_probe.py`：8 个请求，`statuses=[302, 409×7]`、`errors=[]`、`success_302=1`、`conflict_409=7`、`persisted_rows=1`、`threads_alive_after_join=0`。
- 原始日志：`full_suite/round_01.txt` … `round_10.txt`；探针输出：`full_suite/probe_round_01.txt` … `probe_round_10.txt`；汇总：`full_suite/summary.json`。

### 4.2 q06 单测 × 30 轮

数据库：`roombook_msg6274_q06_01` … `roombook_msg6274_q06_30`，每轮独立新建、迁移、seed 后只跑 q06 节点。

- 30/30 `1 passed`，exit 0。
- 30/30 输出同一 `[302, 409×7]`、`errors: []`，`OperationalError` / `DeadlockDetected` / `Internal Server Error` 标记数均为 0。
- q06 内部同时断言 8 个线程无异常、状态集合精确等于 `[302] + [409]*7`、落库行数为 1；原始日志：`q06/round_01.txt` … `round_30.txt`；汇总：`q06/summary.json`。

合计最终提交上 40 轮并发创建（10 轮随全套 + 30 轮 q06 单测；另 10 次独立探针与全套同库同轮）均满足：1 个 302、7 个 409、落库 1 条、无未处理异常。

## 5. 复验命令

```bash
git clone --branch alt-ref --single-branch https://github.com/vivo21/p18897-roombook-solution.git
cd p18897-roombook-solution
PYTHON=/path/to/python313venv bash verifier/run.sh
```

指定独立数据库：`ROOMBOOK_VERIFY_DB=roombook_recheck_01 PYTHON=... bash verifier/run.sh`。单独重复 q06 时对每个新库依次执行 `python verifier/prepare_db.py <db>`、`python manage.py migrate --noinput`、`python scripts/seed.py`，再以 `ROOMBOOK_DB_NAME=<db> ROOMBOOK_VERIFY_DB=<db>` 运行上述 pytest 节点（`-p no:django -p no:cacheprovider -v -s`）。

## 6. 复核状态

本目录只证明实现修复与程序化复验。订单消息 #6274 同时指出 AC3 缺工程师独立设计复核；该事项仍未完成，独立 AI 记录在根目录 `INDEPENDENT_REVIEW.md`，待真人工程师状态在 `AC3_ENGINEER_REVIEW_PENDING.md`，二者不混同。
