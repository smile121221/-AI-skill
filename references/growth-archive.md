# 成长档案机制（核心创新 · Schema v1.2）

## 设计理念

档案是贯穿所有模块的数据主线：画像、匹配、诊断/基线、计划、面试、简历结果全部沉淀为结构化 JSON，支持跨会话延续、阶段对比、成长报告。**诚实原则**：本 Skill 无内置数据库；持久化依赖写入用户本地文件（本环境支持文件读写）。每次输出档案更新时同时给用户可复制的 JSON 文本。绝不假装数据已永久保存——读不到档案就明说读不到。**环境不支持写文件时**：明确告知用户，改为输出完整可复制档案 JSON 并给出手动保存指引，不得声称已保存。

## Schema v1.1 变更说明（向后兼容 v1.0）

v1.1 新增字段（全部可选，读取 v1.0 档案时自动补齐默认值并升版本号，历史数据不得丢失或改写）：
- `user` 新增：`school`（学校）、`city`（意向城市）、`certs`（获奖证书数组）、`self_eval`（自我评价）
- `assessments[]` 新增：`type`（`baseline`=初始基线 / `measured`=实测诊断；缺省按 `measured` 处理）
- 顶层新增：`question_banks[]`（岗位专项面试题库）

## Schema v1.2 变更说明（向后兼容 v1.0/v1.1）

v1.2 新增字段（全部可选，服务于真实岗位检索；读取旧档案时自动补齐默认值并升版本号，历史数据不得丢失或改写）：
- `job_matches[]` 新增：`source` 扩展为四类（`real_search`=联网真实检索 / `user_jd`=用户提供 JD / `general_reference`=AI 通用参考 / `simulation`=模拟测试数据）；`search_meta`（检索元数据：query/retrieved_at/source_name/source_url）；`enterprise`（企业）、`location`（地点）、`edu_req`（学历要求）、`exp_req`（经验要求）、`salary`（薪资，未知写"未知"）、`job_url`（招聘链接）、`jd_digest`（JD 摘要）、`advantages`（优势数组）、`gaps`（差距数组）、`advice`（提升建议）
- `job_matches[].scores` 键名随来源自适应：real_search/simulation 用六维中文键（专业/技能/学历/项目/实习/经验），user_jd/general_reference 用五维英文键（skill/practice/general/hard_req/readiness）——校验器只校验数值范围（0-100），键名自由
- source=simulation 的记录必须在 role 或 advice 前缀标注"【模拟测试数据】"；旧档案无新字段照常读取，PDF 第5章按 source 分组展示

## 档案 JSON Schema（v1.1）

```json
{
  "schema_version": "1.1",
  "user": {
    "name": "", "school": "", "major": "", "degree": "", "grade": "",
    "interests": [], "certs": [], "city": "", "self_eval": "", "updated_at": ""
  },
  "profile": {
    "updated_at": "",
    "basic": "", "professional_skills": [], "practice": [],
    "general_skills": [], "strengths": [], "weaknesses": [],
    "direction_recommendations": []
  },
  "target_roles": [],
  "job_matches": [
    { "id": "jm001", "date": "", "role": "",
      "source": "real_search|user_jd|general_reference|simulation",
      "search_meta": { "query": "", "retrieved_at": "", "source_name": "", "source_url": "" },
      "enterprise": "", "location": "", "edu_req": "", "exp_req": "",
      "salary": "未知", "job_url": "", "jd_digest": "",
      "scores": { "专业": 0, "技能": 0, "学历": 0, "项目": 0, "实习": 0, "经验": 0 },
      "total": 0, "level": "A|B|C|D",
      "advantages": [], "gaps": [], "advice": "" }
  ],
  "assessments": [
    { "id": "as001", "date": "", "role": "", "type": "baseline|measured",
      "scores": { "专业知识": 0, "岗位技能": 0, "项目实践": 0, "沟通表达": 0, "逻辑思维": 0, "学习适应": 0 },
      "pending": [], "weighted_total": 0,
      "readiness": 0, "radar": {}, "evidence_digest": [] }
  ],
  "growth_plans": [
    { "id": "gp001", "type": "7d|30d|90d", "created_at": "", "goal": "",
      "tasks": [ { "name": "", "status": "todo|doing|done|skipped", "due": "", "evidence": "" } ],
      "completion_rate": 0 }
  ],
  "question_banks": [
    { "id": "qb001", "date": "", "role": "", "questions": [
        { "category": "基础知识|专业技能|项目经历|综合素质", "question": "",
          "points": "考察点", "reference_answer": "参考答案要点" } ] }
  ],
  "interviews": [
    { "id": "iv001", "date": "", "role": "", "questions_count": 0,
      "avg_scores": { "逻辑": 0, "专业度": 0, "表达": 0, "完整性": 0 },
      "weaknesses": [] }
  ],
  "resume_reviews": [
    { "id": "rr001", "date": "", "target_role": "", "issues_found": 0,
      "changes_summary": "" }
  ],
  "stage_reports": [ { "date": "", "period": "", "summary": "" } ]
}
```

## append-only 规则（禁止覆盖历史）

1. `assessments`、`job_matches`、`interviews`、`resume_reviews`、`question_banks`、`stage_reports`、`growth_plans` 为**只增列表**：新记录用新 id（jm002、as002…），永不改写或删除旧记录。
2. 唯一允许原地更新的字段：`growth_plans[].tasks[].status`、`growth_plans[].completion_rate`（打卡场景）、`profile` 与 `user` 的当前值（信息更新场景，保留 updated_at）。
3. 老用户重跑全自动流水线时：全部历史保留，六阶段产出作为**新记录 append**；阶段6报告中体现新旧对比。
4. 写回文件前必须读取旧文件合并，禁止整文件覆盖导致历史丢失。

## 保存流程

1. 模块输出完成后，将结果按 schema 合并进档案对象（**运行 `scripts/archive_tool.py` validate 校验后再写入**）。
2. 写入用户工作目录：`求职进化论AI-成长档案.json`；已存在则读取旧文件 → 合并（append-only）→ 校验 → 写回。该 JSON 始终作为后台数据文件保留。
3. **PDF 成长档案自动生成**：档案落盘后运行 `python scripts/generate_pdf.py <档案路径>`；环境缺少 reportlab 时提示 `pip install reportlab` 并改为告知 JSON 已保存，绝不声称 PDF 已生成。
   - 输出目录自动创建：档案同目录/`PDF成长档案/`；文件名 `求职进化论AI_个人职业成长档案_日期时间.pdf`，同分钟重复生成自动加序号；**每次生成保留旧版本，不覆盖历史报告**。
   - PDF 含 10 章节：基本信息/画像/优劣/方向推荐/岗位匹配/能力诊断（雷达图）/成长计划/面试记录/阶段评估/综合报告；图表仅用档案真实分数，缺失项显示“待测评/暂无记录”。
   - 生成后向用户报告文件完整路径（用户可直接打开/下载）。
4. 对话中输出“档案已更新”摘要（更新了哪些字段），并附完整 JSON 代码块供用户复制备份。
5. 告知用户：数据保存在 JSON 文件中，PDF 为可视化报告快照；跨设备/长期保存建议一并备份。环境不支持写文件时改为输出 JSON + 保存指引，不声称已保存。

## 导入流程

用户提供档案的三种方式，按序尝试：
1. **文件路径** → 读取 → `archive_tool.py validate` 校验 → 通过则加载（v1.0/v1.1 自动迁移至 v1.2）；失败则展示错误字段，请用户确认是否修复或仅导入可读部分（明示丢弃了什么）。
2. **粘贴 JSON 文本** → 同上。
3. 都没有 → 说明无历史档案，按新用户流程走。

校验工具用法：

```powershell
python <技能目录>\scripts\archive_tool.py validate "档案.json"   # 校验格式（兼容1.0/1.1/1.2）
python <技能目录>\scripts\archive_tool.py summary "档案.json"   # 档案概览
python <技能目录>\scripts\archive_tool.py diff "档案.json" [id1 id2]  # 两阶段能力对比
```

## 阶段对比与成长报告规则

1. 对比仅限**同一维度、同一五级标准**的两次记录；实测(measured)与基线(baseline)可对比，但输出必须标注类型（如"基线→实测"），不得把基线变化直接称为能力提升。
2. 只报告有前后证据的维度；前次"待测评"本次有分 → 报告"新增测评"，不算提升。
3. **任务完成率 ≠ 能力提升率**：完成率只作为参考信息单列。
4. 能力分变化 ±1 级以上且有对应任务证据 → 可报告"有提升迹象"；无变化 → 如实报告"暂未观察到变化，建议检查任务执行质量"。
5. 脚本 diff 输出的变化表直接引用，不手工重算覆盖。

## 阶段性成长报告模板

```
# 阶段性成长报告（YYYY-MM-DD ~ YYYY-MM-DD）
## 1. 本期概览（完成任务数/面试轮数/简历版本数）
## 2. 能力对比表（工具 diff 输出：维度 | 上次(类型) | 本次(类型) | 变化）
## 3. 新发现的短板
## 4. 未完成事项与原因
## 5. 下一阶段目标（2-3 条可检验目标）
```

## 各模块写入时机速查

| 触发 | 写入字段 |
|---|---|
| 全自动流水线阶段1-6 | 每阶段完成后即时写入对应字段（见 auto-pipeline.md 表格） |
| M1 画像 / 档案更新 | user、profile、target_roles |
| M2 匹配 | job_matches、target_roles |
| M3 诊断 / 基线 | assessments（type=measured / baseline） |
| 打卡时同步更新 tasks.status 与 completion_rate，并重新生成 PDF） |
| M5 题库 / 面试 | question_banks（题库）、interviews（实际面试）；面试完成 → 重新生成 PDF |
| M6 简历 | resume_reviews |
| 阶段报告 / 评估进步 | stage_reports（+ diff 输出引用）→ 重新生成 PDF |
| 档案任一变更落盘 | **自动重新生成 PDF**（generate_pdf.py），旧版本保留 |
