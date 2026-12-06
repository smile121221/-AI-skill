#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""求职进化论AI - 成长档案工具

用法:
  python archive_tool.py validate <archive.json>            校验档案格式(兼容Schema v1.0/v1.1/v1.2)
  python archive_tool.py summary <archive.json>             档案概览
  python archive_tool.py diff <archive.json> [id1 id2]      两阶段能力对比(缺省取最近两次测评)

退出码: 0 成功 / 1 校验失败或文件错误
仅使用 Python 标准库。
"""
import json
import sys

SCHEMA_VERSIONS = ("1.0", "1.1", "1.2")
ASSESSMENT_TYPES = ("baseline", "measured")
SCORE_MIN, SCORE_MAX = 1, 5
REQUIRED_TOP = ["schema_version", "user", "assessments"]
DIMENSIONS = ["专业知识", "岗位技能", "项目实践", "沟通表达", "逻辑思维", "学习适应"]
MODULE_LISTS = ["job_matches", "assessments", "growth_plans", "question_banks", "interviews", "resume_reviews", "stage_reports"]


def load_json(path):
    # utf-8-sig 同时兼容带 BOM 与不带 BOM 的 UTF-8（用户手动用记事本保存的档案常带 BOM）
    with open(path, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def validate(path):
    errors, warnings = [], []
    try:
        data = load_json(path)
    except FileNotFoundError:
        print("[FAIL] 文件不存在: %s" % path)
        return 1
    except json.JSONDecodeError as e:
        print("[FAIL] JSON 解析失败: %s" % e)
        return 1
    except Exception as e:  # noqa: BLE001
        print("[FAIL] 读取失败: %s" % e)
        return 1

    if not isinstance(data, dict):
        print("[FAIL] 顶层必须是 JSON 对象")
        return 1

    if data.get("schema_version") not in SCHEMA_VERSIONS:
        errors.append("schema_version 必须是 %s，当前: %r" % ("/".join(SCHEMA_VERSIONS), data.get("schema_version")))
    for key in REQUIRED_TOP:
        if key not in data:
            errors.append("缺少顶层必需字段: %s" % key)

    user = data.get("user")
    if isinstance(user, dict):
        for key in ("major", "degree", "grade"):
            if not user.get(key):
                warnings.append("user.%s 为空" % key)
    elif user is not None:
        errors.append("user 必须是对象")

    assessments = data.get("assessments")
    if isinstance(assessments, list):
        if not assessments:
            warnings.append("assessments 为空（尚无测评记录）")
        seen_ids = set()
        for i, a in enumerate(assessments):
            tag = "assessments[%d]" % i
            if not isinstance(a, dict):
                errors.append("%s 必须是对象" % tag)
                continue
            for key in ("id", "date", "scores"):
                if key not in a:
                    errors.append("%s 缺少字段: %s" % (tag, key))
            aid = a.get("id")
            if aid:
                if aid in seen_ids:
                    errors.append("%s id 重复: %s" % (tag, aid))
                seen_ids.add(aid)
            scores = a.get("scores")
            if isinstance(scores, dict):
                for dim, val in scores.items():
                    if not isinstance(val, (int, float)) or isinstance(val, bool):
                        errors.append("%s.scores.%s 必须是数字，当前: %r" % (tag, dim, val))
                    elif not (SCORE_MIN <= val <= SCORE_MAX):
                        errors.append("%s.scores.%s 超出 %d-%d 范围: %s" % (tag, dim, SCORE_MIN, SCORE_MAX, val))
            else:
                errors.append("%s.scores 必须是对象" % tag)
            atype = a.get("type")
            if atype is not None and atype not in ASSESSMENT_TYPES:
                errors.append("%s.type 必须是 %s，当前: %r" % (tag, "/".join(ASSESSMENT_TYPES), atype))
            pending = a.get("pending", [])
            if pending and not isinstance(pending, list):
                errors.append("%s.pending 必须是数组" % tag)
    elif assessments is not None:
        errors.append("assessments 必须是数组")

    for key in MODULE_LISTS:
        val = data.get(key)
        if val is not None and not isinstance(val, list):
            errors.append("%s 必须是数组" % key)

    if errors:
        print("[FAIL] 校验未通过，共 %d 处错误:" % len(errors))
        for e in errors:
            print("  - %s" % e)
    else:
        print("[PASS] 校验通过")
    for w in warnings:
        print("[WARN] %s" % w)
    return 1 if errors else 0


def summary(path):
    try:
        data = load_json(path)
    except Exception as e:  # noqa: BLE001
        print("[FAIL] 读取失败: %s" % e)
        return 1
    user = data.get("user", {}) or {}
    print("=== 档案概览 ===")
    print("schema: %s" % data.get("schema_version", "?"))
    print("用户: %s | %s %s %s" % (user.get("name", "-"), user.get("degree", "-"), user.get("major", "-"), user.get("grade", "-")))
    print("目标岗位: %s" % "、".join(data.get("target_roles", []) or ["未设定"]))
    for key in MODULE_LISTS:
        val = data.get(key) or []
        print("%s: %d 条记录" % (key, len(val)))
    plans = data.get("growth_plans") or []
    if plans:
        latest = plans[-1]
        tasks = latest.get("tasks") or []
        done = sum(1 for t in tasks if t.get("status") == "done")
        if tasks:
            print("最新计划: %s (%s) 完成 %d/%d (%.0f%%)" % (
                latest.get("id", "?"), latest.get("type", "?"), done, len(tasks), 100.0 * done / len(tasks)))
    return 0


def pick_assessments(data, ids):
    items = [a for a in (data.get("assessments") or []) if isinstance(a, dict)]
    if ids:
        found = [a for a in items if a.get("id") in ids]
        missing = set(ids) - {a.get("id") for a in found}
        if missing:
            print("[FAIL] 未找到测评 id: %s" % "、".join(sorted(str(m) for m in missing)))
            return None
        found.sort(key=lambda a: (a.get("date") or "", a.get("id") or ""))
        return found[0], found[1]
    if len(items) < 2:
        print("[FAIL] 档案中测评记录不足 2 次，无法对比（当前 %d 次）" % len(items))
        return None
    return items[-2], items[-1]


def assess_label(a):
    atype = a.get("type")
    if atype == "baseline":
        return "基线"
    if atype == "measured":
        return "实测"
    return "实测(默认)"


def diff(path, ids=None):
    try:
        data = load_json(path)
    except Exception as e:  # noqa: BLE001
        print("[FAIL] 读取失败: %s" % e)
        return 1
    pair = pick_assessments(data, ids)
    if not pair:
        return 1
    old, new = pair
    print("=== 能力阶段对比 ===")
    print("基线: %s (%s | %s | %s)" % (old.get("id"), old.get("date", "?"), old.get("role", "?"), assess_label(old)))
    print("本次: %s (%s | %s | %s)" % (new.get("id"), new.get("date", "?"), new.get("role", "?"), assess_label(new)))
    if assess_label(old) != assess_label(new):
        print("⚠ 对比类型不同(%s→%s)：变化仅供追踪，基线分变化不能直接称为能力提升。" % (assess_label(old), assess_label(new)))
    print()
    # 维度并集：兼容专业自适应维度体系（不同专业维度键名不同）
    order = {d: i for i, d in enumerate(DIMENSIONS)}
    all_dims = sorted(set(list((old.get("scores") or {}).keys()) + list((new.get("scores") or {}).keys())
                          + list(old.get("pending") or []) + list(new.get("pending") or [])),
                      key=lambda d: (order.get(d, 99), d))
    print("%-10s %-6s %-6s %-8s %s" % ("维度", "上次", "本次", "变化", "说明"))
    old_pending = set(old.get("pending") or [])
    new_pending = set(new.get("pending") or [])
    for dim in all_dims:
        o, n = old.get("scores", {}).get(dim), new.get("scores", {}).get(dim)
        o_miss = dim not in (old.get("scores") or {}) and dim not in old_pending
        n_miss = dim not in (new.get("scores") or {}) and dim not in new_pending
        if dim in old_pending and dim in new_pending:
            print("%-10s %-6s %-6s %-8s %s" % (dim, "-", "-", "-", "两次均待测评"))
            continue
        if dim in old_pending or o is None or o_miss:
            print("%-10s %-6s %-6s %-8s %s" % (dim, "未测/待测", n if n is not None else "待测", "-", "本次新增测评（不计提升）"))
            continue
        if dim in new_pending or n is None or n_miss:
            print("%-10s %-6s %-6s %-8s %s" % (dim, o, "未测/待测", "-", "本次缺失，请补测"))
            continue
        delta = n - o
        if delta > 0:
            arrow, note = "↑%d" % delta, "有提升迹象" if delta >= 1 else "轻微提升"
        elif delta < 0:
            arrow, note = "↓%d" % (-delta), "出现退步，建议检查任务执行"
        else:
            arrow, note = "→", "暂未观察到变化"
        print("%-10s %-6s %-6s %-8s %s" % (dim, o, n, arrow, note))
    print()
    ot, nt = old.get("weighted_total"), new.get("weighted_total")
    if isinstance(ot, (int, float)) and isinstance(nt, (int, float)):
        print("加权总分: %s -> %s (%+0.1f)" % (ot, nt, nt - ot))
    orr, nrr = old.get("readiness"), new.get("readiness")
    if isinstance(orr, (int, float)) and isinstance(nrr, (int, float)):
        print("求职准备度: %s -> %s (%+d)" % (orr, nrr, nrr - orr))
    print()
    print("提示: 任务完成率不等于能力提升率；仅同一维度同一五级标准的前后测评可计入提升。")
    return 0


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 1
    cmd, path = argv[1], argv[2]
    if cmd == "validate":
        return validate(path)
    if cmd == "summary":
        return summary(path)
    if cmd == "diff":
        return diff(path, argv[3:5] if len(argv) >= 5 else None)
    print("未知命令: %s（可用: validate / summary / diff）" % cmd)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
