# 吸血鬼：避世潜藏 — 夜路 · 简体中文汉化工程

适用于 Steam App 1290270。工程从本地 Steam 版读取原文，以独立的覆盖包交付。当前为 `0.4.9-preview`。基础译稿覆盖正文、对话、选项、规则说明及 DLC 文本，33,106 个不同文本片段经过三轮机辅校读。`manifest.json` 记录原版哈希、覆盖范围和复核数量。

这一版对照 Steam 原文复核了雷弗诺、诺斯费拉图、勒森布拉、教团和卡提夫的出身，以及角色创建后的氏族律能与弱点说明。修正了魔宴败亡、赛特信徒改名、卡提夫技能选单，以及布莱恩制作银杯的描述。逐场景进度见工程中的 `review-progress.md`。

## 译文与术语

- `glossary.tsv` 记录英文名、项目用词和出处。英文名仍可用来查桌游与攻略。Discord、Steam 成就等游戏外的名称使用各自平台的原版文本。
- `reviewed.json` 保存逐条对照原文的译文，优先于自动初译。
- `reviewed-by-line.json` 保存只在指定场景、行号生效的译文，例如对着电话说的「还在听吗？」。
- `review-*.tsv` 记录每轮复核的场景、原文行号和译文。译文前的 `^` 表示这条译文只用于该行。`review_batch.py` 导入前会检查原版行号对应的文本及占位符。
- `work/machine.json` 是本地模型生成的初译，可断点继续。剧情、选项和条件分支用同一套抽取规则。复核时将确认后的译文移入 `reviewed.json`。
- `work/sentence-revisions.json` 保存 `retranslate.py` 为疑似漏译段落生成的第二稿。`term_review.py` 只在英中两侧都匹配时修正常见术语错误。
- `work/units.json` 包含唯一原文和出现的场景、行号。`work/rejected.json` 记录需要回看的占位符问题。
- `voice-guide.md` 记录主要人物的说话方式和游戏内的对照场景。

「秘盟」「叛党」「魔宴」「初拥」「血族」「氏族」主要参考中文 VtM 社区资料。「饥渴」「律能」「血缚」「沉睡」参考 V5 汉化资料与中文术语专栏。不同汉化版本的音译并存时，工程内固定使用术语表的一种写法。人名、地点名和游戏独有的任务名按原文转写。

- [TROW《吸血鬼：避世潜藏》第五版核心规则书汉化发布帖](https://trow.cc/board/showtopic=53501)
- [TROW 中文 VtM 与 WoD 资料索引](https://trow.cc/board/showtopic=10780)
- [《V5 Quickstart》社区译稿](https://www.scribd.com/document/862366566/V5-Quickstart-%E8%AF%91%E7%A8%BF)
- [小宅英《Vampire: The Masquerade》公开中文专栏](https://www.bilibili.com/read/mobile-readlist/rl217932)
- [中文维基《吸血鬼之避世潜藏》](https://zh.wikipedia.org/wiki/%E5%90%B8%E8%A1%80%E9%AC%BC%E4%B9%8B%E9%81%BF%E4%B8%96%E6%BD%9C%E8%97%8F)
- [TROW《破碎假面》血族能力用词对照](https://trow.cc/board/showtopic=53585)
- [TROW《吸血鬼：避世潜藏》二十周年版词释](https://trow.cc/board/showtopic=51449)
- [TROW 第五版氏族介绍与血兽用词](https://trow.cc/board/showtopic=52434&pid=218358&st=15)
- [TROW 第六版测试资料中的尸妖](https://trow.cc/board/showtopic=54185)
- [TROW《死灵：湮灭》词释](https://trow.cc/board/showtopic=16983)
- [TROW《吸血鬼：避世潜藏》奇术与氏族译稿](https://trow.cc/board/showtopic=5520) · [十三氏族](https://trow.cc/board/showtopic=28158)
- [TROW《死灵：灵恸湮灭》二十周年版词释](https://trow.cc/board/showtopic=51499)
- [TROW《火焚战争》译稿](https://trow.cc/board/showtopic=52982)
- [TROW《薄血之年代》角色创建译稿](https://trow.cc/board/showtopic=52005)
- [TROW《法师：飞升》二十周年版巫龙译稿](https://trow.cc/board/showtopic=51447)
- [美国人事管理局的 GS 职级说明](https://www.opm.gov/policy-data-oversight/pay-leave/pay-systems/general-schedule/)
- [通用汽车 Geo Tracker 档案](https://news.chevrolet.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/geo/1993-GEO-Tracker.pdf)
- [《伊朗百科全书》波斯波利斯条目](https://www.iranicaonline.org/articles/persepolis/)
- [上古西亚的楔形文字与胡里安语](https://culture.people.com.cn/n1/2019/1125/c1013-31472086.html)

## 全文重译与复核

`translate_context.py` 通过本机 llama.cpp 服务生成译稿，每条记录都有成功结果或失败原因，可以断点继续。`proofread_full.py` 按 `meaning`、`voice`、`consistency` 依次复核原文准确性、文风和人物口吻、全篇一致性。每轮用输入摘要记录校读结果，避免把针对旧译文的意见用到更新后的译文上。`audit_text.py` 逐处检查正文及条件分支，列出需要回读的可疑段落。

底稿使用混元翻译模型，机辅校读使用 Qwen3.5-9B。两套服务只监听本机。逐条对照确认的译文保存在 `reviewed.json` 和 `reviewed-by-line.json`，机辅校读的建议单独保存。 [混元模型](https://modelscope.cn/models/Tencent-Hunyuan/HY-MT1.5-1.8B-GGUF) · [Qwen3.5-9B 的 GGUF 版本](https://huggingface.co/unsloth/Qwen3.5-9B-GGUF)

每轮校读完毕后，分别查看 `work/proofread-meaning.jsonl`、`work/proofread-voice.jsonl` 和 `work/proofread-consistency.jsonl`。带 `check` 标记的条目需要再核对。三个校读快照齐全时，可通过 `python -X utf8 project.py build '<原版 app.asar>' --proofread` 构建至 `dist/0.4.9-preview/`。

## 从本地 Steam 版构建

在工程目录运行。已装汉化时，`<原版 app.asar>` 指向游戏目录的 `resources/app.asar.night-road-zh-cn-original`。

```powershell
python -X utf8 project.py export '<原版 app.asar>'
python -X utf8 project.py build '<原版 app.asar>'
```

`project.py` 同步生成 `.txt` 与 `.txt.json`，保留原版的 ChoiceScript 标签、存档校验值、条件表达式和行号。`interface.py` 处理显示标签与动态称谓。加上 `--proofread` 会构建当前版本，补丁位于 `dist/0.4.9-preview/NightRoad-zh-CN-overlay.zip`。同目录的 `app.asar` 用于本机验证。

需要复现自动初译时，可准备 [OPUS-MT 英中模型的 CTranslate2 版本](https://huggingface.co/Zoowr/opus-mt-en-zh-ct2-int8/tree/ab1bacf09e2b2666025328d0dbf109503df2cf95)，将模型文件放到 `.model/`，安装 `ctranslate2` 和 `sentencepiece`，再使用 `python draft.py --device cpu`。模型在本地运行。

## 安装和恢复

在 `dist/0.4.9-preview/` 里打开 PowerShell，确保 `installer.py`、`asar.py` 和覆盖包 ZIP 在同一目录。只下载 ZIP 时，可从 ZIP 中取出这两个脚本，放在 ZIP 旁边。先退出游戏，再执行其中一条命令。安装时会校验版本并备份原版 `app.asar`。

```powershell
python -X utf8 installer.py install '<Night Road 游戏根目录>'
python -X utf8 installer.py restore '<Night Road 游戏根目录>'
```
