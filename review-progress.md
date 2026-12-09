# 《夜路》逐场景复核清单

统计基于 v0.4.9-preview 的本地翻译工程。按场景和原文行号计数。同一句在多个条件分支里出现时，每个出现位置各算一处。复核记录来自 `reviewed.json` 和 `reviewed-by-line.json`。已经对照原文确认可用、无需改动的译文也计入。

- 已逐处复核 **7,769 / 39,200 处**，剩余 **31,431 处**。
- 按去重后的原文计，33,106 个片段中，5,292 个在所有出现位置都有复核记录，206 个只复核了部分位置，27,608 个尚无逐处复核记录。
- 清单按组推进。复核时对照英文和上下文，检查人物口吻、分支、变量与术语。每批构建后用游戏的文本引擎验证涉及的关键分支。
- 本轮新增 274 处。雷弗诺、诺斯费拉图、勒森布拉、教团和卡提夫出身已复核，角色创建的氏族分支、技能选单、律能和弱点说明全部核完。
- 下一项是第一章离开身世回忆、回到沙漠公路，从 `1_just_getting_by.txt` 第 2262 行起继续复核。

## 开局与常用短场景

| 场景 | 文件 | 已复核 | 待复核 |
| --- | --- | ---: | ---: |
| 开场与成就 | `startup.txt` | 90 | 0 |
| 发动车辆 | `car_warmup.txt` | 5 | 0 |
| 日期和时间 | `date_calculator.txt` | 14 | 0 |
| 典当铺验货 | `examine.txt` | 55 | 0 |
| 狼伙伴 | `wolf.txt` | 13 | 0 |
| 购买确认 | `buy.txt` | 10 | 0 |
| 赛车邀约 | `learn_about_race.txt` | 35 | 0 |
| 试玩结束 | `trial_end.txt` | 3 | 0 |
| 雷弗诺氏族 | `ravnos.txt` | 35 | 0 |
| 结局与尾声 | `ending.txt` | 80 | 0 |

## 主线

| 场景 | 文件 | 已复核 | 待复核 |
| --- | --- | ---: | ---: |
| 开篇与角色来历 | `1_just_getting_by.txt` | 707 | 290 |
| 驶向落日 | `2_into_the_sunset.txt` | 163 | 629 |
| 鹰亲王 | `3_eagle_prince.txt` | 370 | 1,278 |
| 医院 | `4_hospital.txt` | 524 | 2,938 |
| 谢夫勒营 | `5_migrant_camp.txt` | 868 | 2,359 |
| 牧场 | `6_ranch.txt` | 790 | 3,142 |
| 黎明将至 | `7_halfway_to_dawn.txt` | 142 | 1,109 |
| 零号生物圈 | `8_biosphere.txt` | 588 | 2,624 |
| 灰砖夜店 | `9_club.txt` | 374 | 1,533 |
| 雷尔莫斯 | `10_deep_desert.txt` | 746 | 1,292 |
| 终章 | `11_the_road.txt` | 474 | 3,696 |
| 图森休整与支线 | `tucson.txt` | 398 | 3,908 |
| 后期任务开场 | `last_three_intros.txt` | 4 | 111 |
| 后期任务交付 | `last_three_outros.txt` | 36 | 413 |

## 支线与特殊事件

| 场景 | 文件 | 已复核 | 待复核 |
| --- | --- | ---: | ---: |
| 埃琳娜的委托与对白 | `talk_to_elena.txt` | 66 | 635 |
| 多纳蒂 | `meet_donati.txt` | 40 | 84 |
| 赛车 | `race.txt` | 64 | 478 |
| 拍卖会 DLC | `auction.txt` | 533 | 2,921 |
| 途中安排 | `plan_drive.txt` | 43 | 448 |
| 第二审判庭突袭 | `si_attack.txt` | 45 | 555 |

## 规则、界面与展示场景

| 场景 | 文件 | 已复核 | 待复核 |
| --- | --- | ---: | ---: |
| 角色面板 | `choicescript_stats.txt` | 288 | 114 |
| 规则和世界观说明 | `explain.txt` | 16 | 209 |
| 违反避世戒律 | `masquerade_breach.txt` | 4 | 167 |
| 遗体处理 | `corpse_disposal.txt` | 9 | 189 |
| 意志力 | `willpower.txt` | 9 | 174 |
| 截图用场景 | `screenshots.txt` | 2 | 135 |
| 绯血愈伤 | `blood_mend.txt` | 80 | 0 |
| 标题与简介 | `choicescript_description.txt` | 16 | 0 |
| 完整版提示 | `choicescript_upgrade.txt` | 18 | 0 |
| 心兽失控 | `wassail.txt` | 12 | 0 |
