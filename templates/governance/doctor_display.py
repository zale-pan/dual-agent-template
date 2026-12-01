"""Human presentation only; machine fields and setup decisions stay unchanged."""


def format_doctor(report, language="zh"):
    english = language == "en"
    if "installation" not in report:
        if english:
            return ("Doctor could not run: " + report.get("message", "unknown error") +
                    '\nNext: from the template use templates/tools.py doctor --root "<project path>"; '
                    "from an installed project use .dual-agent/tools.py doctor. Prefix with python -B.")
        return ("自检未能运行：" + report.get("message", "未知错误") +
                '\n下一步：模板入口使用 python -B templates/tools.py doctor --root "<项目路径>"；'
                "已安装项目使用 python -B .dual-agent/tools.py doctor。")
    mode = report["mode"]
    startup = report["startup_status"]
    if english:
        lines = [f"Installation: {report['installation']} ({mode})", f"Project: {report['root']}",
                 f"P0: {startup}", "Implementation authorization: NOT evaluated or granted by doctor."]
        if report["checks"]:
            lines.append("Next: resolve the listed file/configuration errors against project rules; preserve custom files, then run doctor again.")
        elif startup != "ready":
            lines.append("Next: ask the Steward to review P0 in the worksheet, prepare the task scope and obtain approval before dispatch.")
        else:
            lines.append("Next: ask the Steward to verify this task's approval, scope and actual dispatch; P0 ready alone is not authorization.")
    else:
        modes = {"lightweight": "轻量模式", "structured": "结构化模式", "unknown": "模式未知"}
        states = {"unknown": "尚未核对，需要 Steward 查看工作单", "pending": "待完成启动核对",
                  "blocked": "存在启动阻断", "ready": "已记录就绪，仅代表启动条件"}
        lines = [f"安装：{'完整' if report['installation'] == 'complete' else '检查未通过'}（{modes.get(mode, mode)}）",
                 f"项目：{report['root']}", f"P0：{states.get(startup, startup)}",
                 "实施授权：本命令未验证，也未授予；安装完整不等于可以实施。"]
        if report["checks"]:
            lines.append("下一步：按项目规则核对以下缺失文件或配置错误，保留自定义内容，处理后重新运行 doctor。")
        elif startup != "ready":
            lines.append("下一步：请 Steward 核对工作单中的 P0，准备任务范围并取得批准后再下发。")
        else:
            lines.append("下一步：请 Steward 核对本轮批准、修改范围与实际下发；P0 就绪不代替任务授权。")
    views = report.get("views", "not_applicable")
    lines.append(("Views: " if english else "派生视图：") + views)
    if views == "stale":
        lines.append("Next: review differences before python -B .dual-agent/tools.py review_views --write; doctor does not write views."
                     if english else "下一步：先核对差异，再运行 python -B .dual-agent/tools.py review_views --write；doctor 不自动更新。")
        lines.extend("- " + item["path"] + ": " + item["reason"] for item in report["view_differences"])
    for item in report["checks"]:
        lines.append(f"- {item.get('path', '')}: {item['message']}")
    if report.get("warnings"):
        lines.append("Version: compatibility requires upgrade review, not proof of damage." if english else
                     "版本提示：兼容性需评审升级，版本差异本身不代表安装损坏。")
    for item in report.get("observations", []):
        lines.append(("Present; owner/activity unknown, do not delete: " if english else
                      "发现路径；持有者和活动状态未知，请先核对，不要直接删除：") + item["path"])
    lines.append("Machine-readable output: add --json." if english else "需要机器可读结果：加 --json。")
    return "\n".join(lines)
