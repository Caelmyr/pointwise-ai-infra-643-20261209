# Paired Lookout design

- 领域：AI Infra 与底层算法
- 规模：小型
- 使用者与场景：配对标注值班进程、影子模型流量控制器和边缘预测路由。

## 业务流程与数据流

预登记模型、切片、观察规模和错误风险。标签片段在计划的队列内组装。阶段读数送入流量控制，实际推理按当前切片运行。终端可保存回执并与窗口统计交叉核对。

## 功能模块

| 模块 | 使用者动作 | 入口 | 核心文件 | 测试 |
|---|---|---|---|---|
| M1 线协议与类型 | 登记、输入有符号模型和标签 | `open / fragment / route` | `lookout/protocol/models.py` `lookout/protocol/records.py` | `tests/test_records.py` `tests/test_models.py` |
| M2 配对证据 | 组装和核算计划批次 | `fragment / look` | `lookout/evidence/paired.py` `lookout/evidence/scoring.py` | `tests/test_pairs.py` `tests/test_scoring.py` |
| M3 保护与实际预测 | 看护流量并执行当前模型 | `open / route / status` | `lookout/control/policy.py` `lookout/control/certificates.py` `lookout/control/traffic.py` | `tests/test_control.py` `tests/test_traffic.py` |
| M4 窗口与回执对账 | 运行开放管道、读回审计 | `session / audit` | `lookout/session/service.py` `lookout/session/io.py` `lookout/session/audit.py` | `tests/test_session.py` `tests/test_audit.py` `tests/test_replay.py` |

## 边界条件与验证

| TRAP | 现象 | 朴素实现会怎样 | 本项目处理 | 处理位置 | 测试 |
|---|---|---|---|---|---|
| TRAP-36 | 有符号特征端点 | 将布尔值当整数或遗失负端点 | 检查位宽和数值种类 | `lookout/protocol/models.py:19` | `tests/test_models.py::TestModels::test_signed_endpoints` |
| TRAP-37 | 标签传输重叠 | 直接追加会重复统计样本 | 确认位置一致后只采用未填位置 | `lookout/evidence/paired.py:36` | `tests/test_pairs.py::TestPairs::test_conflicting_overlap_is_atomic` |
| TRAP-41 | 同一预测重发 | 用当前模型覆盖已经返回的旧预测 | 同令牌重读旧回执 | `lookout/control/traffic.py:42` | `tests/test_traffic.py::TestTraffic::test_replay_keeps_actual_receipt` |
| TRAP-54 | 分析器碰到超长行 | 废行残片误进当前窗口 | 在物理行边界恢复 | `lookout/session/io.py:10` | `tests/test_session.py::TestSession::test_long_line_resynchronizes` |
| TRAP-55 | 阶段只收到部分配对 | 未完整标签形成可采用读数 | 检查阶段的所有计划位置 | `lookout/session/service.py:36` | `tests/test_session.py::TestSession::test_wait_for_all_positions` |
