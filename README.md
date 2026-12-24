# 三省 · Sanxing

面向研究型 Agent 的 research-dreaming Skill。它回看原始证据，并以项目的 L2 文献层或调用者提供的论文为依据做文献发散。结果可能改变判断时执行最小检查。

[English README](README.en.md)

本版借鉴 [grandamenium/dream-skill](https://github.com/grandamenium/dream-skill) 的信号收集思路、[Hindsight](https://github.com/hindsightai/hindsight) 的证据整合，以及 OpenAI [Dots 的项目工作方式](https://help.openai.com/en/articles/20001530-getting-started-with-your-dot)。每轮先从调用者和交接记录形成简短审查简报，写清当前判断、验收标准、获准来源和哪些变化值得追查，再在授权范围内做只读增量发现。发现阶段的临时观察只留在独立运行目录，不能当作证据、检查点或写入权限。从新增的授权交接或会话记录中定向寻找纠错线索，再回到原始证据核验。每个判断按项目范围、时间区间和主张建立唯一条目。同一结果在不同语言、摘要或交接中的重复转述只作为来源链，不重复计证，必须用实际的来源、事件、结果、版本和定位标识它所源自的原始记录。`JUDGMENT_LEDGER.json` 是唯一的判断处置表，`CORRECTION_REVIEW.json` 只记录候选、判断 ID 和覆盖状态。缺少转述来源链接时先标记链接待核，不把已有原始证据支持的判断自动改成 `DEFER`；如果记录确实声称发生了需要新原始证据的中间变化，才将该判断 `DEFER`。正式项目记忆仍须经过审阅并得到明确授权。

## 名称

「三省」取自《论语·学而》中曾子的「吾日三省吾身」，读作 *sān xǐng*，意为反省和检查。Sanxing 借这个名字提醒研究 Agent 每轮回答三个问题。

1. **旧判断有哪一条该改？**

   从新增的原始记录开始，核对旧记忆、摘要和状态判断，并保存来源、版本和页码或段落位置。

2. **文献证据能提出什么新假设？**

   项目有 L2 文献层（platform-core-ops 研究记忆同步维护的 `### LIT-...` 规范文献笔记）时自动启用；调用者另外提供论文、论文链接或明确范围的论文目录时也启用。先给每条文献主张分级：`full_text_verified` 可以支持或反驳假设，`bibliographic_only` 只能提出问题，`pending_review` 回执和冲突条目只作为未决线索。再把文献和内部（L3）判断对照，寻找矛盾、被内部主张越过的适用边界、有文献支持却没有实验的 GAP，以及内部设计缺少的方法或对照，最后收敛成假设、竞争预测和明确的验证输入。两者都没有时跳过文献发散。

3. **什么结果会让我改主意？**

   只有可信的冻结数据已经可读，而且不同结果会改变一个明确判断或行动时，才执行最小检查。条件不足时，交付包含输入、分割方式、指标、阈值和反证条件的可执行方案。

## 适用范围

Sanxing 适合需要核对旧总结、基于已有项目记录形成下一步研究判断的任务。已有冻结数据时，它可以运行小型、可复现的检查。

每轮调用者需要明确项目标识、研究范围、获准读取的项目记录、独立输出目录和执行预算。Sanxing 不要求特定模型、记忆产品或编程语言。它不会自动训练生产模型、改写正式项目记忆、访问密封测试集，也不会把历史摘要重新包装成新实验。

## 给 Agent 的调用模板

把仓库放到 Agent 能读取的位置，将下方提示中的 `SKILL.md` 换成文件的实际路径。预算可以填「做梦 30 分钟，检查只用本地 CPU」。写「30 分钟」表示要做满，写「最多 30 分钟」则允许提前结束。首轮把检查点填为 `none`。

```text
先读取 <path_to_repo>/SKILL.md，按 research-dreaming 0.8.5 执行。
项目是 <project>，本轮范围是 <scope>。
只读项目证据是 <approved_project_records>。
结果写入独立目录 <output_dir>，预算是 <budget>。
上一次成功检查点是 <previous_checkpoint_or_none>。

先写出本轮简短审查简报：要核对的旧判断、验收标准、获准来源，以及什么变化值得追查。发现只做授权范围内的只读检查，临时观察不算证据或检查点。

先用 scripts/run_clock.py 按预算时长开始计时，每轮做完再问一次：显示 CONTINUE 就继续下一轮，显示 WRAP_UP 才写报告。
建立范围内完整的 catalog.json，再运行增量证据扫描。
运行 scripts/resurface.py，每轮回看几条未变化的旧来源，并处理几条积压的未审来源。
先做梦：结合新证据、旧材料和文献写出 5–10 个候选，全部标为 proposed。
再醒来：回到原始证据逐个判为 keep、park 或 drop，通过的都保留并排序，供我复审。
带上上一轮的全部候选和我的复审答复；写报告前用 scripts/check_candidates.py 检查候选文件，非首轮加 --previous。
为每个保留的候选记录证据出处、竞争预测、输入、数据划分或独立重复单位、指标、不确定性、反证条件和阈值。
按排序在预算内执行：只有可信冻结输入存在且结果会改变明确判断时才跑最小检查。
否则输出 PLAN_ONLY，并写明缺失输入和下一步需要什么。
所有报告、命令、哈希和交接材料都写入独立目录。
不要训练生产模型，不访问密封测试集，不更新正式记忆。
```

每轮都会自动检查项目记忆里有没有 L2 文献层，有条目就加入做梦，无需额外提示；没有就跳过，并在 `RESULT.json` 记录检查结果。要另外加入论文，可以在提示词末尾加一句「本轮请用 <论文文件、论文链接或指定论文目录> 发散假设，并记录引用页码或段落」。额外检索需要单独授权。本轮不改 L2，新发现的文献写进 `LITERATURE_PROPOSALS.json`，交给研究记忆同步流程审阅。

## 工作流程

1. 建立 `catalog.json`，用稳定 ID 完整列出范围内来源。项目的产物目录也在范围内时，一并枚举，并与笔记使用不同的 ID 前缀（如 `mem:`、`proj:`）。
2. 运行增量扫描，检查新增、修改、删除和未变化来源。再用 `scripts/unindexed_results.py` 找出本轮新增、却没有任何笔记提及的结果目录，这些是项目树领先于记忆的部分。
3. 若有新增或修订的交接或会话记录，先定向找纠错、决策变更、重复提醒和隐含的改名、替换、默认值或范围变化，读取上下文并回到原始证据核对时间与范围。先写当前判断、验收标准、获准来源和需要追查的变化，沿着“旧判断 → 原始回执 → 当前支持的判断”记录证据。明确的 pending→resolved 或 open→closed 变化，在原始回执支持时处置为 `REVISE`。按范围、时间区间和主张建立唯一判断条目。`JUDGMENT_LEDGER.json` 是唯一的处置来源，在判断内部区分 `primary` 和 `paraphrase`，后者用实际 `origin_refs` 指向原始来源、事件、结果、版本和定位。`CORRECTION_REVIEW.json` 只记录候选的 `judgment_id` 和覆盖状态。同一判断的重复转述不重复计证。若转述来源链接待核但没有声称新变化，保留已有判断；若记录声称发生了需要新原始证据的中间变化，才处置为 `DEFER`。如果一个来源有任何判断为 `DEFER`，就不要把该来源 ID 放进 `reviewed.json`，同时列出缺失证据。其他独立且完整的来源仍可推进。
4. 阅读新增或修改的原始证据。文献模式启用时，从本轮新增或修改的 `lit:` 条目出发，与内部判断逐一对照，记录文献分级和页码或段落。
5. 用 `scripts/resurface.py` 轮换抽取几条最久没看的未变化来源并重读（笔记和文献各抽一份），增量为空时也照做；同时从前几轮留下的新增或修改未审来源里抽几条积压，先抽最早的、修改的优先，读完照常处置。changed 一律按内容变化处理，不能当成路径问题跳过。然后分两段：**做梦**时把新证据、旧材料和文献放在一起，写出 5–10 个候选，只需一句主张和触发来源，全部标为 `proposed`；**醒来**时回到原始证据逐个判断，通过的都 `keep` 并排序供复审，尚不可检验的 `park` 并写明唤醒条件（只靠 `bibliographic_only` 文献支持的也先 `park`，等全文核验），被否定或重复的 `drop`。下一轮按原 ID 带上上一轮的全部候选：`park` 的看唤醒条件是否满足；`keep` 的在问题有答案前一直保留，有答案后写明结果并转为 `drop`；`drop` 的留作记录，有新证据才能重提。你的复审答复按原话记在 `caller_decision`，逐轮保留；只有你能定的事写成 `question` 并附 `recommendation`，每轮最多 3 个。区分观察、推断、方案和未决事项。若问题是“某个拟议实验值不值得跑”，先在已有的冻结逐靶点数据上检查该对比能否达到决策阈值：看各臂的逐靶点配对差值，由差值的离散程度和独立单位数估算最小可检出效应。若它大于阈值，或各臂输出几乎相同，就需要更多单位或换一个臂。臂间得分高度相关不是放弃对比的理由，它通常只反映靶点难度相同，反而让配对比较更灵敏；只有终点仅取决于排序时才用秩相关判断。任何调过的量都要记录其选择方式：跨折选择，还是在评分数据上选择（oracle）；引用 oracle 数值时须标明。
6. 为每个保留的候选定义竞争预测、输入、数据划分或独立重复单位、指标、不确定性、反证条件和阈值。阈值和判读规则先写后算，并与运行目录放在一起。
7. 按排序在预算内决定是否执行最小检查，并报告跑过的全部检查，包括无效结果。冻结证据不足时，输出 `PLAN_ONLY`。
8. 保存报告、机器可读结果、精确命令、哈希、日志和交接信息。重试时复用已保存的交接负载，不要求模型分析逐字相同。
9. 扫描和证据审阅都成功后，才推进检查点。增量超出预算时，先审笔记再审产物，在报告中列出推迟的 ID 及原因，并在 `RESULT.json` 写明覆盖率。
10. 项目在远端主机上时，检查点之后把本轮目录复制到项目的主机侧目录（不含大体积快照），逐文件比对 SHA-256 后再报告“已保存”。

## 增量扫描和检查点

可将这一步交给 Agent，也可以手动运行仓库自带的 Python 脚本。下面假定 `catalog.json` 在仓库根目录。把 `sources` 换成约定范围内的完整清单。清单里的相对路径以清单所在目录为基准，命令行路径以当前工作目录为基准。

```json
{
  "project": "example-project",
  "scope": "notes-and-priority-evidence",
  "complete_inventory": true,
  "sources": [
    {"id": "project-index", "path": "inputs/MEMORY.md"}
  ]
}
```

用 `python scripts/literature_sources.py --notes <项目笔记目录> --prefix lit: > lit_sources.json` 查找 L2 文献层并按 LIT 条目生成来源。它按内容识别，不依赖文件名；没有文献层时输出 `[]`。请给单个项目的目录，不要给多个项目共用的笔记根目录。已知文件时可改用 `--l2 <literature.md>`。把输出数组追加到 `sources`。每条的 revision 是该段落的 SHA-256，与研究记忆同步记录的 `protected_record_sha256` 一致。若调用者提供了论文目录，在 `sources` 里逐个列出范围内的论文文件。每个 `path` 指向一个文件。

从仓库根目录运行首次扫描。以下代码使用 Bash。在 Windows PowerShell 5.1 里，用 `| Set-Content -Encoding utf8 <输出路径>` 写入 JSON。

```bash
mkdir -p runs/first
python scripts/evidence_delta.py scan --catalog catalog.json > runs/first/DELTA.json
```

首轮会把当前清单里的所有来源标为新增。审阅后再写 `RESULT.json`，包含 `project`、`scope`、`status` 和 `delta_sha256`，后者是实际保存的 `DELTA.json` 文件的 SHA-256。可用下面第一条命令计算哈希。在 `reviewed.json` 只写入本轮 `added`、`changed` 或 `removed` 且已完成证据处置的稳定 ID。未变化来源只能作为引用，不能写入该列表。有任何候选为 `DEFER` 的来源不得写入该列表。交接前核对报告或决策索引使用的每个变化都有纠错处置和原始证据链接。确认审阅有效后再运行第二条命令。

```bash
python -c "import hashlib; from pathlib import Path; print(hashlib.sha256(Path('runs/first/DELTA.json').read_bytes()).hexdigest())"
python scripts/evidence_delta.py checkpoint --scan runs/first/DELTA.json --result runs/first/RESULT.json --reviewed runs/first/reviewed.json > runs/first/CHECKPOINT.json
```

本轮写了 `JUDGMENT_LEDGER.json` 时，在 `RESULT.json` 记录它的哈希 `judgment_ledger_sha256`，并给 `checkpoint` 加上 `--ledger runs/first/JUDGMENT_LEDGER.json`。哈希不符、已审来源含 `DEFER` 判断、已审的 changed 来源没写 `change`，或 `verification_status` 为 `UNRESOLVED`、`NOT_VERIFIED` 时，命令会拒绝生成检查点。复审 changed 来源要和上一版对比，在账本该来源的 `change` 里写明改了什么；拿不到上一版就写明，并按新证据通读。每轮把已审来源的副本存进运行目录的 `sources/`，供下一轮对比。

下一轮使用同一项目和范围的上一个成功检查点，输出到新的目录。范围变化时重新建立基线。

```bash
mkdir -p runs/second
python scripts/evidence_delta.py scan --catalog catalog.json --previous runs/first/CHECKPOINT.json > runs/second/DELTA.json
```

方案完成但未执行检查时，使用 `status: COMPLETED` 和 `verification_status: PLAN_ONLY`。实际运行的检查要记录冻结输入和结果。证据或清单无法核实时记录 `UNRESOLVED` 或 `NOT_VERIFIED`，并保留旧检查点。

## 输出目录

成功的一轮通常包括以下文件。

- `DREAM_REPORT.md` 记录问题、证据地图、竞争预测和决策规则，并集中列出没有证据支持、由 Agent 自行选定的阈值和设定。使用论文时补充页码或段落
- `RESULT.json` 记录机器可读状态、范围、哈希和下一步
- `RUN.md` 记录执行过或计划执行的命令
- `CLOCK.json`（给了时长时生成）记录目标时长、每轮用时和做了什么
- `DELTA.json` 记录增量扫描结果
- `RESURFACED.json` 记录本轮回看的旧来源和轮换状态，下一轮要用
- `DREAM_CANDIDATES.json` 记录全部候选、状态、理由、唤醒条件和你的复审答复，下一轮要用
- `LITERATURE_PROPOSALS.json`（文献模式发现新文献或需更正时生成）记录标识符、主张、页码或段落、分级和相关的内部主张，交给研究记忆同步审阅
- `CORRECTION_REVIEW.json`（运行纠错回看时生成）记录纠错候选、原始证据核验和处置结果
- `JUDGMENT_LEDGER.json`（运行纠错回看时生成）按判断记录范围、时间、主张、来源角色、来源链和唯一处置
- `CHECKPOINT.json` 记录已审阅来源的检查点
- `reviewed.json` 列出已完成证据处置的稳定 ID

所有结果都放在独立目录。正式项目记忆应在人工审阅后另行更新。

## 示例

假设研究问题是某模型组件是否在两个细胞背景中带来至少 0.5% 的相对误差下降。即使没有论文，Agent 也可以先从项目证据定义这个问题，并在相同目标和冻结留出分割上比较两个容量匹配的模型。若调用者另外提供了论文，Agent 可以把文献中的评价方法作为可追溯的假设来源。若逐目标预测和响应数据不存在，Agent 不能把历史摘要称为新结果，而应输出 `PLAN_ONLY`，列出所需预测、标签、分割和权重文件。

## 内容

- [SKILL.md](SKILL.md) 研究流程，版本 0.8.5
- [scripts/evidence_delta.py](scripts/evidence_delta.py) 增量证据扫描、检查点和缩小范围基线（`narrow`）工具
- [scripts/unindexed_results.py](scripts/unindexed_results.py) 找出已入清单但没有笔记提及的结果目录
- [scripts/resurface.py](scripts/resurface.py) 轮换抽取未变化的旧来源和积压的未审来源供重读
- [scripts/check_candidates.py](scripts/check_candidates.py) 写报告前检查候选文件的字段、来源、多样性和跨轮延续
- [scripts/run_clock.py](scripts/run_clock.py) 给本轮计时，没到目标时长就提示继续
- [scripts/dir_sha.py](scripts/dir_sha.py) 列出目录内每个文件的 SHA-256，两份副本输出一致才算复制完整
- [scripts/trace_numbers.py](scripts/trace_numbers.py) 把决策文档中的百分数和两位以上小数追溯到语料
- [scripts/literature_sources.py](scripts/literature_sources.py) 自动查找 L2 文献层并按 LIT 条目拆成清单来源
- [scripts/test_scripts.py](scripts/test_scripts.py) 脚本自检
- [README.en.md](README.en.md) English documentation
