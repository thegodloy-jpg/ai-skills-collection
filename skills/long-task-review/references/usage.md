# 独立审查 CLI 和 Windows 调度

需要 Python 3。外部审查需要 Claude Code 和使用 DeepSeek 官方 Anthropic 兼容端点的 Claude 用户设置，支持原生 CLI 或 Windows VS Code 扩展内置 CLI。默认查找用户设置与本机二进制。可用 --claude-binary 和 --settings 指定实际入口。默认超时 90 秒。审查进程使用独立临时目录、无工具和无会话持久化模式。

~~~powershell
$ReviewRoot = "$env:USERPROFILE/.codex/skills/long-task-review/scripts"
$TaskDir = "F:/path/to/allocated-task-record"
python -X utf8 "$ReviewRoot/reviewctl.py" run --task-dir $TaskDir --trigger manual
python -X utf8 "$ReviewRoot/reviewctl.py" list --task-dir $TaskDir
python -X utf8 "$ReviewRoot/reviewctl.py" run --task-dir $TaskDir --trigger phase-change
python -X utf8 "$ReviewRoot/reviewctl.py" run --task-dir $TaskDir --trigger acceptance
~~~

每份已发布的结果位于 reviews/<review_id>.json。list 标出当前检查点结果和已处置状态。completed 表示已保存结论，skipped 或 busy 表示本轮放弃调用或发布，error 有可执行的诊断。阶段已有结果时默认返回该结果 ID。需要基于同一检查点显式重审可传 --force。任务版本或检查点在调用期间变化时，迟到结果仍可查阅，其状态为 stale_at_write，无法应用。

本地审查模式用 --local-result PATH 提交独立审查者已完成的 JSON。外层字段 task_id、task_revision、checkpoint_id、stage 均复制自 taskctl status。同一对象的 result 包含 decision、reason、evidence、next_action。decision 取 continue、replan、need_evidence，evidence 只使用检查点已登记的证据 ID。replan 提供一个下一步。--fixture 和 --now 支持可重复的合成验证。通过任务 Skill 的 apply-review 记录如何处理结果。

## Windows 计划任务

~~~powershell
& "$ReviewRoot/schedule-review.ps1" -Action Plan -TaskDir $TaskDir
& "$ReviewRoot/schedule-review.ps1" -Action Register -TaskDir $TaskDir
& "$ReviewRoot/schedule-review.ps1" -Action Status -TaskDir $TaskDir
& "$ReviewRoot/schedule-review.ps1" -Action Disable -TaskDir $TaskDir
& "$ReviewRoot/schedule-review.ps1" -Action Remove -TaskDir $TaskDir
~~~

每个目录一个任务，使用当前 Windows 用户的交互式登录令牌。Plan 和 Register 从任务卡读取 review_interval_minutes。省略时默认 180 分钟。机器在线、用户已登录及任务目录可访问时才能按时执行。窗口退出后计划任务仍由 Windows 调度。注册和移除支持 -WhatIf。验收和换阶段继续由执行者即时发起。暂停或完成时脚本跳过当次审查。长期停用后可移除对应计划任务。

例如将任务卡间隔改为 90 分钟后，先用 Status 查看现有计划，再用 Plan 核对新间隔。对于原本已启用的计划，重新执行 Register，Windows 便会按新间隔触发。停用或尚未注册的计划在需要启用时再执行 Register。任务卡的更新方法见 [巡检间隔配置](../../long-task-control/references/usage.md#调整巡检间隔)。

按检查点读取状态，不传输历史聊天、密钥或 reference 指向的文件。任务卡文字和摘要会发送给已配置的 DeepSeek 提供商，填写可供外部审查的数据。

## 可重复验证

在 Windows PowerShell 运行以下命令。用例使用临时任务目录和合成审查结果，覆盖任务版本、阶段门槛、建议回执和可配置的巡检计时。

~~~powershell
python -B -X utf8 "$ReviewRoot/test_workflow.py"
~~~
