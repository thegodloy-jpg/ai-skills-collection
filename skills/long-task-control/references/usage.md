# 任务卡 CLI

以下命令在 PowerShell 运行。将任务目录、模板参数和实际环境换成当前任务的值。输入文件支持 UTF-8。任务模板里的字段需要按用户和项目要求填写。

~~~powershell
$TaskCli = "$env:USERPROFILE/.codex/skills/long-task-control/scripts/taskctl.py"
$TaskDir = "F:/path/to/allocated-task-record"
python -X utf8 $TaskCli init --task-dir $TaskDir --input task-input.json
python -X utf8 $TaskCli status --task-dir $TaskDir
python -X utf8 $TaskCli checkpoint --task-dir $TaskDir --input checkpoint-input.json --expected-revision 1
python -X utf8 $TaskCli check --task-dir $TaskDir --action experiment --target approved-test-environment --expected-revision 1
~~~

退出码 0 表示成功。check 返回 allowed 可继续。退出码 2 返回 denied 或 error，issues 或 reason 给出原因。目标环境为空的通用任务省略 --target。始终传入处理该动作时已核对的 --expected-revision。

通过 update 提交部分字段 JSON，例如仅包含 target 的对象。传入当前已读版本。任务 ID 固定。目标、范围等任务约束发生变更时生成新版本，并从第一阶段重新校验。可引用仍匹配新约定的旧证据。pause 会暂停审查，resume 保留当前阶段的证据并生成新的检查点身份。

~~~powershell
python -X utf8 $TaskCli update --task-dir $TaskDir --input patch.json --expected-revision 1
python -X utf8 $TaskCli apply-review --task-dir $TaskDir --review-id REVIEW_ID --disposition accept --reason "已核对建议依据"
python -X utf8 $TaskCli advance --task-dir $TaskDir --target approved-test-environment --expected-revision 2
python -X utf8 $TaskCli complete --task-dir $TaskDir --target approved-test-environment --expected-revision 2
~~~

advance 对应中间阶段，complete 对应最终阶段。两者都需要当前的必测证据通过，并应用对应审查的 continue 结论。部分采纳带上 --next-action，拒绝用 --disposition decline 并给出理由。下一步发生实际变化时，CLI 产生新检查点，旧审查自动失效。

检查点中的 evidence 是当前阶段的证据快照。每项记录 ID、实际结论和简短摘要。已完成的必测项应附可复核的 reference。等待外部实验时可设置带时区的 expected_until。使用 status 查权威状态；如果只需修复 Markdown 视图，可运行 render。

## 调整巡检间隔

初始化或更新任务时可指定 review_interval_minutes。单位为分钟，取 1 到 44640 的整数。旧任务和新任务省略该字段时默认 180 分钟。任务卡和审查脚本共用该设置。示例模板填写了 90 分钟。

~~~json
{"review_interval_minutes": 90}
~~~

将上面的 JSON 保存为 review-interval.json，再用当前任务版本提交。

~~~powershell
$current = python -X utf8 $TaskCli status --task-dir $TaskDir | ConvertFrom-Json
python -X utf8 $TaskCli update --task-dir $TaskDir --input review-interval.json --expected-revision $current.task_revision
~~~

仅修改该值会从变更时重新计时，并保留现有任务版本、阶段、检查点和验收证据。重复提交相同间隔会沿用当前计时。若 Windows 计划已启用，按 [调度说明](../../long-task-review/references/usage.md#windows-计划任务) 重新注册以同步新间隔。

启用或关闭外部审查时，可通过 update 提交 external_review 布尔字段。该开关属于审查配置，现有阶段和检查点可继续使用。目标环境仍由任务 CLI 本地核验。
