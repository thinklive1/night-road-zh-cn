"""Apply display-only edits to the Electron renderer."""

from html import escape
import json
import re


TITLE = '吸血鬼：避世潜藏 — 夜路'
BUTTONS = {
    'Show Stats': '角色面板', 'Achievements': '成就', 'Return to the Game': '返回游戏',
    'Return to the game.': '返回游戏。', 'Restart the game.': '重新开始。',
    'Next': '继续', 'Next Chapter': '下一章', 'Previous': '上一页', 'Cancel': '取消',
    'Options': '选项', 'Menu': '菜单', 'Settings': '设置', 'More Games': '更多游戏',
    'Get More Games': '更多游戏', 'Save': '保存', 'Load': '读取', 'Delete': '删除',
    'Continue': '继续', 'Play Again': '再玩一次', 'Restore purchases': '恢复购买',
    'Show Achievements': '查看成就', 'Keyboard Shortcuts': '键盘快捷键',
    'Vampire: The Masquerade — Night Road': TITLE,
}
HTML_LABELS = BUTTONS | {
    'Scroll Down': '向下滚动', 'Scroll Up': '向上滚动', 'Next Option': '下一个选项',
    'Previous Option': '上一个选项', 'Next (Press and Hold)': '继续（可长按）',
    'Jump to Option': '跳到指定选项', 'Report Bug': '反馈问题', 'About': '关于',
    'Close': '关闭', 'Subscribe': '订阅', 'Blog': '博客', 'by Kyle Marquis': '作者：凯尔·马奎斯',
}


def interface_overlay(asar):
    page_path = 'deploy/index.html'
    page = asar.read(page_path).decode('utf8')
    page = re.sub(r'(<html\b[^>]*?)\blang=["\'][^"\']+["\']', r'\1lang="zh-CN"', page, count=1)
    if not re.search(r'<html\b[^>]*\blang=', page):
        page = page.replace('<html', '<html lang="zh-CN"', 1)
    for text, translated in HTML_LABELS.items():
        page = page.replace(f'>{text}<', f'>{escape(translated)}<')
    changes = {page_path: page.encode('utf8')}
    for name in ('deploy/ui.js', 'deploy/scene.js'):
        content = asar.read(name).decode('utf8')
        # Keep matching text inside logs and logic intact. These contexts render a label.
        for source, target in BUTTONS.items():
            literal = re.escape(json.dumps(source, ensure_ascii=False))
            content = re.sub(r'((?:innerHTML\s*=\s*|printButton\(\s*|name\s*:\s*)' + literal + ')',
                             lambda m: m[0][:len(m[0]) - len(source) - 2] + json.dumps(target, ensure_ascii=False),
                             content)
            if source in ('Next', 'Next Chapter'):
                content = content.replace(f'if (!buttonName) buttonName = "{source}";',
                                          f'if (!buttonName) buttonName = "{target}";')
        if name == 'deploy/ui.js':
            signature = 'function printImage(source, alignment, alt, invert) {'
            if content.count(signature) != 1:
                raise ValueError('Unexpected renderer image API')
            content = content.replace(signature, signature + r'''
  if (invert && /[\u3400-\u9fff]/u.test(alt || "")) {
    var heading = document.createElement("h3");
    setClass(heading, "translatedHeading align" + alignment);
    heading.textContent = "☥ " + alt + " ☥";
    document.getElementById("text").appendChild(heading);
    return;
  }''', 1)
            content = content.replace('document.createTextNode("by " + author)',
                                      'document.createTextNode("作者：" + (author === "Kyle Marquis" ? "凯尔·马奎斯" : author))')
        if name == 'deploy/scene.js':
            # Conditionals can leave an original full stop after a Chinese branch.
            prose = '    this.accumulatedParagraph.push(line);'
            option = '        option.name = self.replaceVariables(option.name);'
            line_expansion = r'    line = this.replaceVariables(line.replace(/^\s*/, ""));'
            variable_expansion = 'Scene.prototype.replaceVariables = function (line) {'
            branch_expansion = '      value = this.replaceVariables(value);'
            variable_value = '      stack = this.tokenizeExpr(body);\n      value = this.evaluateExpr(stack);'
            if any(content.count(anchor) != 1 for anchor in (
                prose, option, line_expansion, variable_expansion, branch_expansion, variable_value
            )):
                raise ValueError('Unexpected renderer line API')
            signature = 'Scene.prototype.printLine = function printLine(line) {'
            punctuation = r'''function nightRoadChinesePunctuation(text) {
    text = text.replace(/^"(?=[^"「]*[\u3400-\u9fff][^"「]*」)/u, "「");
    if (text.endsWith('"') && text.includes("「")) {
        const openings = text.split("「").length;
        const closings = text.split("」").length;
        if (openings > closings) {
            const endings = {'."': "。」", '?"': "？」", '!"': "！」", '"': "」"};
            text = text.replace(/[.!?]?"$/u, ending => endings[ending]);
        } else if (text.endsWith('」"')) {
            text = text.slice(0, -1);
        }
    }
    return text.replace(/[ \t]+(?=[，。！？])/gu, "")
        .replace(/([。！？])\.(?=\s*$)/u, "$1")
        .replace(/([\u3400-\u9fff])\.(?=\s*$)/u, "$1。");
}

function nightRoadDisplayValue(variable, value, following) {
    if (typeof value !== "string") return value;

    const hasOwn = Object.prototype.hasOwnProperty;
    const isWolf = variable.startsWith("wolf_");
    const pronouns = {
        he: isWolf ? "它" : "他", him: isWolf ? "它" : "他", his: isWolf ? "它" : "他",
        she: isWolf ? "它" : "她", her: isWolf ? "它" : "她",
        they: isWolf ? "它" : "对方", them: isWolf ? "它" : "对方",
        their: isWolf ? "它" : variable === "explorers_his_her" ? "他们" : "对方"
    };
    if (/^(?:\w+_)?(?:he_she|him_her|his_her)$/.test(variable) && hasOwn.call(pronouns, value)) {
        const possessive = variable.endsWith("his_her") && !/^\s*的/u.test(following);
        return pronouns[value] + (possessive ? "的" : "");
    }
    if (variable === "sir_maam" || variable === "cop_sir_maam") {
        const honorifics = {sir: "先生", "ma'am": "女士", um: "呃"};
        if (hasOwn.call(honorifics, value)) return honorifics[value];
    }
    if (variable === "underling") {
        const couriers = {Kase: "凯斯", Nadia: "纳迪亚"};
        if (hasOwn.call(couriers, value)) return couriers[value];
    }
    if (variable === "other_car") {
        const cars = {Honda: "本田", Nissan: "日产"};
        if (hasOwn.call(cars, value)) return cars[value];
    }
    if (variable === "researcher") {
        const occupations = {
            "I'm an academic journalist": "我是科学记者",
            "Vani and I are academic journalists": "瓦妮和我都是科学记者",
            "I'm a research scientist": "我是科研人员",
            "Vani and I are ecologists": "瓦妮和我都是生态学家"
        };
        if (hasOwn.call(occupations, value)) return occupations[value];
    }
    if (variable === "lie_desc") {
        const skills = {Academics: "学识", Technology: "技术", Subterfuge: "欺瞒"};
        if (hasOwn.call(skills, value)) return skills[value];
    }
    if (variable === "get_ready") {
        const preparations = {
            "get ready to fight": "做好动手的准备", "check my gun": "查看手里的枪",
            "drag the bag holding my sword closer to me": "把装刀剑的袋子拉到手边"
        };
        if (hasOwn.call(preparations, value)) return preparations[value];
    }
    if (variable === "which_target") {
        const choices = {
            "Which of the explorers could I target as prey": "考察队里有谁能当我的猎物",
            "Is there any way I can target @{paul_alive Paul or|} Antonio": "有没有办法对@{paul_alive 保罗或|}安东尼奥下手",
            "Is there any way I can target @{ophelia_alive Ophelia or|} Stephanie": "有没有办法对@{ophelia_alive 奥菲莉亚或|}斯蒂芬妮下手",
            "Is there any way I can target @{janet_alive Janet or|} Stephanie": "有没有办法对@{janet_alive 珍妮特或|}斯蒂芬妮下手"
        };
        if (hasOwn.call(choices, value)) return choices[value];
    }
    if (variable === "dodge_trait") {
        const skills = {"MAN+Subterfuge": "操控＋欺瞒", "DEX+Athletics": "敏捷＋运动"};
        if (hasOwn.call(skills, value)) return skills[value];
    }
    if (variable === "scanning") {
        const tasks = {"scanning the terrain": "观察地形", "studying the natural formations": "观察岩层"};
        if (hasOwn.call(tasks, value)) return tasks[value];
    }
    if (variable === "desert_training") {
        const skills = {"desert survival training": "野外生存训练所学", "knowledge of geology": "地质知识"};
        if (hasOwn.call(skills, value)) return skills[value];
    }
    if (variable === "ears_open") {
        const listeners = {
            "I'll keep my": "我竖起", "Elena and I will keep our": "我和埃琳娜竖起",
            "Raúl and I will keep our": "我和劳尔竖起"
        };
        if (hasOwn.call(listeners, value)) return listeners[value];
    }
    if (variable === "hack_ghoul") {
        const approaches = {
            "I use my @{has_laptop laptop|phone}": "我用自己的@{has_laptop 笔记本电脑|手机}",
            "Despite the risk of a glitchout, I use my @{has_laptop laptop|phone}":
                "设备可能会失灵，但我还是用自己的@{has_laptop 笔记本电脑|手机}",
            "$!{ghoul} and I use @{has_laptop my laptop and her phone|our phones}":
                "$!{ghoul}和我用@{has_laptop 我的笔记本电脑和她的手机|各自的手机}",
            "To avoid a glitchout, I instruct ${ghoul} to use @{has_laptop my laptop and her phone|our phones}":
                "为了免得设备失灵，我请${ghoul}用@{has_laptop 我的笔记本电脑和她的手机|我俩的手机}"
        };
        if (hasOwn.call(approaches, value)) return approaches[value];
    }
    if (variable === "battle_ghoul" || variable === "battle_ghoul_I_we") {
        const actors = {I: "我", we: "我们", "${ghoul} and I": "${ghoul}和我"};
        if (hasOwn.call(actors, value)) return actors[value];
    }
    if (variable === "nadia_drain" || variable === "nadia_drain_no_sword") {
        const options = {
            "I break in and kill her with my @{can_drain_nadia sword, drain her if I can, and|sword and}":
                "我闯进去，用剑杀了她。@{can_drain_nadia 有机会就吸干她的血。|}最后把现场",
            "I break in, kill her with my bare hands, @{can_drain_nadia drain her if I can,|} and":
                "我闯进去，徒手杀了她。@{can_drain_nadia 有机会就吸干她的血。|}最后把现场",
            "Raúl and I break in and kill her with sword and machete. @{can_drain_nadia I'll drain her if I can, and|Then} we'll":
                "劳尔和我闯进去，用剑和砍刀杀了她。@{can_drain_nadia 有机会我就吸干她的血。|}最后把现场",
            "Raúl and I break in and kill her. @{can_drain_nadia I'll drain her if I can, and|Then} we'll":
                "劳尔和我闯进去杀了她。@{can_drain_nadia 有机会我就吸干她的血。|}最后把现场"
        };
        if (hasOwn.call(options, value)) return options[value];
    }
    if (["draw_sword", "first_slash", "second_slash", "third_slash"].includes(variable)) {
        const actions = {
            "draw your sword": "拔出剑来",
            "listen carefully": "侧耳细听",
            "let your shadow stretch across the room": "让自己的影子伸向房间另一头",
            "slash her across the stomach": "一剑划过她的腹部",
            "punch her in the ribs": "一拳打在她肋骨上",
            "pin her against the wall with your shadow": "用影子把她按在墙上",
            "plunge your hand claws-first into her chest": "把利爪刺进她的胸口",
            "stab her in the back": "一剑刺进她的后背",
            "throw her into a wall": "把她摔到墙上",
            "grab her and throw her into the far wall": "抓起她，往另一头的墙上掼过去",
            "slash her from skull to hip": "一爪从她头顶划到髋部",
            "slash the weapon out of her hands": "挥剑打掉她手里的枪",
            "wrench the weapon out of her hands": "夺下她手里的枪",
            "wrench the weapon out of her hands with a shadow-tendril": "用影子伸出的触须夺下她手里的枪",
            "slash the weapon out of her hands with your claws": "挥爪打掉她手里的枪"
        };
        if (hasOwn.call(actions, value)) return actions[value];
    }
    if (variable === "cache_damage_desc") {
        const damage = {
            "wildly slashing blade appears to have skewered": "你发狂时挥出的剑似乎刺穿了",
            "gunfire appears to have blown apart": "你刚才开枪，好像打碎了",
            "brawl with Lampago appears to have cracked": "刚才和兰帕戈扭打，好像压坏了",
            "claws appear to have torn apart": "你的爪子似乎撕碎了"
        };
        if (hasOwn.call(damage, value)) return damage[value];
    }
    if (["remainder", "survivors_they", "survivors_them"].includes(variable)) {
        const people = {they: "他们", them: "他们", she: "她", her: "她", he: "他", him: "他"};
        if (hasOwn.call(people, value)) return people[value];
    }
    if (["driver", "survivors", "explorers_left"].includes(variable)) {
        const people = {
            Antonio: "安东尼奥", Janet: "珍妮特",
            "the survivors": "幸存者", "Antonio and the others": "安东尼奥他们"
        };
        if (hasOwn.call(people, value)) return people[value];
    }
    if (variable === "persuade_intimidate") {
        const tactics = {
            "persuade ${remainder} to remain silent, or at least to omit": "劝${remainder}守口如瓶，至少",
            "threaten ${remainder} into remaining silent, or at least into omitting": "逼${remainder}守口如瓶，至少"
        };
        if (hasOwn.call(tactics, value)) return tactics[value];
    }
    if (variable === "threat_weapon") {
        const weapons = {sword: "剑", pistol: "手枪"};
        if (hasOwn.call(weapons, value)) return weapons[value];
    }
    if (variable === "order_persuade") {
        const actions = {order: "命令", persuade: "劝说"};
        if (hasOwn.call(actions, value)) return actions[value];
    }
    if (variable === "man_miss") {
        const greetings = {man: "伙计", miss: "女士", fella: "朋友"};
        if (hasOwn.call(greetings, value)) return greetings[value];
    }
    if (/(?:^|_)himself_herself$/.test(variable) && /^(himself|herself|themself|themselves)$/.test(value)) return "自己";
    if (variable === "ghoul") {
        const companions = {Elena: "埃琳娜", "Raúl": "劳尔", Vani: "瓦妮"};
        if (hasOwn.call(companions, value)) return companions[value];
    }
    if (variable === "clan" || variable === "false_clan") {
        const clans = {
            Ventrue: "梵卓", Brujah: "布鲁赫", Nosferatu: "诺斯费拉图", Tremere: "睿魔尔",
            Gangrel: "冈格罗", Toreador: "妥芮朵", Lasombra: "勒森布拉", Malkavian: "末卡维",
            "Banu Haqim": "哈基姆之裔", Ministry: "教团", Ravnos: "雷弗诺",
            Hecata: "赫卡塔", Caitiff: "卡提夫"
        };
        if (hasOwn.call(clans, value)) return clans[value];
    }
    if (/^(?:a_)?(?:false_)?clan_slur$/.test(variable) || variable === "insult") {
        const nicknames = {
            "Blue Blood": "蓝血贵族", Usurper: "篡位者", Degenerate: "堕落者",
            Outlander: "异乡人", Rebel: "叛逆分子", Assamite: "阿萨迈", Lunatic: "疯子",
            Graverobber: "掘墓人", Raven: "乌鸦", "Sewer Rat": "下水道老鼠",
            Magister: "大导师", Setite: "赛特信徒", Caitiff: "卡提夫",
            "Skull Face": "骷髅脸", Mom: "妈"
        };
        const nickname = value.replace(/^an? /u, "");
        if (hasOwn.call(nicknames, nickname)) return nicknames[nickname];
    }
    if (variable === "restriction") {
        const prey = {
            "older men": "年长的男人", "older women": "年长的女人",
            "younger men": "年轻的男人", "younger women": "年轻的女人"
        };
        if (hasOwn.call(prey, value)) return prey[value];
    }
    if (variable === "lettow_partner") {
        const questions = {
            "there's anyone else in his life": "他身边有没有别人",
            "he might be interested in a handsome young courier who almost has his own car": "他会不会对一个快有自己车的年轻帅信使感兴趣",
            "there's a Mrs. Prince of Tucson": "图森有没有一位亲王夫人"
        };
        if (hasOwn.call(questions, value)) return questions[value];
    }
    if (variable === "eagle") {
        if (value === "eagle") return "鹰";
        if (value === "famulus") return "血兽";
    }
    if (variable === "spy_caught") {
        const results = {caught: "抓住", exposed: "揪出", "looked for": "调查过"};
        if (hasOwn.call(results, value)) return results[value];
    }
    if (variable === "creature") {
        const descriptions = {
            "that creature": "那怪物", "that wicked creature": "那邪恶的怪物",
            "that old and magnificent monster": "那古老而威严的怪物"
        };
        if (hasOwn.call(descriptions, value)) return descriptions[value];
    }
    if (variable === "your_sire") {
        if (value === "Dr. Caul") return "考尔医生";
        if (value === "your sire") return "你的尊长";
    }
    if (variable === "sire") {
        const sires = {
            "D'Espine": "德斯潘", "Edouard Chambet": "爱德华·尚贝",
            "Elin Olivecrona": "埃琳·奥利弗克罗娜", "Invidia Caul": "因维迪娅·考尔",
            "Julian Sim": "朱利安·西姆", Lampago: "兰帕戈", "Millicent Rue": "米莉森特",
            Pattermuster: "帕特穆斯特", "The Dove of Moudros": "多芙", Ypotryll: "伊普特里尔"
        };
        if (hasOwn.call(sires, value)) return sires[value];
    }
    if (variable === "outfit") {
        const outfits = {
            "old clothes": "旧衣服", coverall: "连体工装", "leather jacket": "皮夹克",
            streetwear: "街头装", "professional wardrobe": "商务休闲装",
            "courier's outfit": "信使行头", "antiquated suit": "旧式礼服"
        };
        if (hasOwn.call(outfits, value)) return outfits[value];
    }
    if (variable === "hat") {
        const hats = {
            "old snapback": "旧棒球帽", "Pennzoil hat": "Pennzoil 棒球帽",
            "leather biker hat": "皮质机车帽", "no-logo snapback": "无标平檐帽",
            "driver's cap": "驾驶帽", "neon snapback": "荧光平檐帽",
            "broad-brimmed hat": "宽檐帽", "black homburg": "黑色洪堡帽"
        };
        if (hasOwn.call(hats, value)) return hats[value];
    }
    if (variable === "boy_girl" || variable === "wolf_boy_girl") {
        const praise = {boy: "小伙子", girl: "小姑娘", kid: "小家伙", pup: "小家伙"};
        if (hasOwn.call(praise, value)) return praise[value];
    }
    if (variable === "footwear") {
        const shoes = {
            "work boots": "工装靴", Adidas: "阿迪达斯鞋", boots: "靴子",
            "chukka boots": "沙漠靴", "engineer boots": "机车靴"
        };
        if (hasOwn.call(shoes, value)) return shoes[value];
    }
    if (/^(?:clean_up_indicator|threaten_desc|(?:millicent|guard|brujah)_stat_desc)$/.test(variable)) {
        const attributes = {MAN: "操控", CHA: "魅力", COM: "镇定"};
        if (hasOwn.call(attributes, value)) return attributes[value];
    }
    if (variable === "smuggle_desc") {
        const skills = {Clandestine: "潜行", Subterfuge: "欺瞒"};
        if (hasOwn.call(skills, value)) return skills[value];
    }
    if (variable === "livestock_desc") {
        const skills = {Awareness: "警觉", Survival: "求生"};
        if (hasOwn.call(skills, value)) return skills[value];
    }
    if (variable === "prey_man_woman") {
        const people = {man: "男人", woman: "女人"};
        if (hasOwn.call(people, value)) return people[value];
    }
    if (variable === "corpse") {
        const jobs = {custodian: "保洁员", scientist: "科学家", technician: "技术员"};
        if (hasOwn.call(jobs, value)) return jobs[value];
    }
    if ((variable === "wolf_himself_herself" || variable === "underling_himself_herself") && /^(?:himself|herself|themselves)$/.test(value)) {
        return "自己";
    }
    if (variable === "current_clue") {
        const clues = {
            "what Dr. Caul is really doing here": "考尔医生在这里究竟做什么",
            "more about the Snow Room": "雪室的更多情况",
            "more about the Snow Room and Dr. Caul's cloning work": "雪室和考尔医生的克隆研究"
        };
        if (hasOwn.call(clues, value)) return clues[value];
    }
    if (variable === "the_retainer") {
        if (value === "the retainer") return "那名随从";
        if (value === "Nilay") return "尼莱";
    }
    if (variable === "dog_skill_desc") {
        if (value === "Combat") return "近战";
        if (value === "Survival") return "求生";
    }
    if (variable === "passenger") {
        const passengers = { "Raúl": "劳尔", Millicent: "米莉森特", Nilay: "尼莱", Linda: "琳达", Imran: "伊姆兰" };
        if (hasOwn.call(passengers, value)) return passengers[value];
    }
    if (variable === "ally_vehicle" || variable === "ally_vehicle_short") {
        const vehicles = {
            "Julian's van": "朱利安的厢型车", "Olivecrona's Jeep": "奥利弗克罗娜的吉普车",
            van: "厢型车", Jeep: "吉普车"
        };
        if (hasOwn.call(vehicles, value)) return vehicles[value];
    }
    if (variable === "dress_up") {
        const disguises = {
            "I can just act like a doctor to gain access. It'll take total composure and persuasion, and ideally some basic medical training, but Pattermuster has an outfit for me":
                "我可以装成医生进去。说话要镇定，还得有说服力，最好也懂点医学。帕特穆斯特那里有一套行头给我",
            "Elena and I will just act like doctors to gain access. It'll take composure and persuasion, and I'll need to know a few medical terms, but I'm sure Elena can steal the outfits":
                "我和埃琳娜可以装成医生进去。说话要镇定，还得有说服力。我得会讲几句医学术语，反正行头她肯定偷得到",
            "Vani and I will just act like doctors to gain access. It'll take composure and persuasion, and I'll need to know a few medical terms if they quiz me, but Vani already looks the part":
                "我和瓦妮可以装成医生进去。说话要镇定，还得有说服力。我得记几句医学术语以防有人问起。瓦妮看起来已经很像医生了"
        };
        if (hasOwn.call(disguises, value)) return disguises[value];
    }
    if (variable === "investigate_indicator") {
        const attributes = {INT: "智力", RES: "决心"};
        if (hasOwn.call(attributes, value)) return attributes[value];
    }
    if (variable === "earlier") {
        const intervals = {"a minute": "一分钟", "an hour": "一小时"};
        if (hasOwn.call(intervals, value)) return intervals[value];
    }
    if (variable === "ravnos_solution_desc") {
        const plans = {
            "swapping fake IDs at seedy Phoenix-area hotels": "换着假证件住凤凰城一带的破旅馆",
            "researching people's vacations on Facebook and then breaking into empty apartments": "在 Facebook 上找出谁出门度假了，再溜进空下来的公寓",
            "tracking down an abandoned building": "到处找废弃楼房",
            "looking for abandoned garages outside of town where I can park my ${car_type}": "去城外找间废弃车库停车",
            "relying on Julian's charity and his cramped little storage sheds": "靠朱利安施舍，挤在他那几间小储藏室里"
        };
        if (hasOwn.call(plans, value)) return plans[value];
    }
    if (variable === "hecata_hunt_desc" || variable === "hecata_clobber_desc") {
        const skills = {Combat: "近战", Survival: "求生", Clandestine: "潜行"};
        if (hasOwn.call(skills, value)) return skills[value];
    }
    if (variable === "coat") {
        const coats = {
            coverall: "连体工装", "leather jacket": "皮夹克", "shell jacket": "防风外套",
            "pea coat": "双排扣短大衣", "silk screen jacket": "印花夹克", "frock coat": "礼服大衣"
        };
        if (hasOwn.call(coats, value)) return coats[value];
    }
    if (variable === "watch") {
        const watches = {
            Casio: "卡西欧手表", "knockoff Panerai": "仿沛纳海手表", "Nixon watch": "尼克松手表",
            "DW watch": "DW 手表", "knockoff Tissot": "仿天梭手表", "silver pocket watch": "银怀表"
        };
        if (hasOwn.call(watches, value)) return watches[value];
    }
    if (variable === "haven") {
        const shelters = {
            "abandoned building": "废弃楼房", apartment: "公寓", bungalow: "平房",
            estate: "庄园", "parking garage": "停车楼", penthouse: "顶层公寓"
        };
        if (hasOwn.call(shelters, value)) return shelters[value];
    }
    if (variable === "bag") {
        const bags = {
            backpack: "背包", "doctor bag": "医生包", "duffel bag": "旅行包",
            "messenger bag": "邮差包", "scratched-up satchel": "磨旧的挎包", suitcase: "手提箱"
        };
        if (hasOwn.call(bags, value)) return bags[value];
    }
    if (variable === "delivery" || variable === "ghoul_house") {
        const places = {
            "Camp Scheffler": "谢夫勒营", "Kiowa Xenogenetics": "基奥瓦异种遗传研究所",
            "St. Basil's": "圣巴西尔医院", "Covenant Pawn Shop": "契约当铺",
            "Raúl's apartment": "劳尔的公寓", "Vani's lab": "瓦妮的实验室"
        };
        if (hasOwn.call(places, value)) return places[value];
    }
    if (variable === "airstrip_state") {
        const locations = {
            Arizona: "亚利桑那州", "New Mexico": "新墨西哥州",
            Texas: "得克萨斯州", "the middle of nowhere": "荒郊野外"
        };
        if (hasOwn.call(locations, value)) return locations[value];
    }
    if (variable === "improvised_weapon") {
        const weapons = {"chair leg": "椅子腿", "kitchen knife": "菜刀", sword: "剑", "tire iron": "轮胎撬棒"};
        if (hasOwn.call(weapons, value)) return weapons[value];
    }
    if (variable === "car_type") {
        const types = {car: "轿车", crossover: "跨界车", minivan: "厢式车", SUV: "SUV", truck: "皮卡"};
        if (hasOwn.call(types, value)) return types[value];
    }
    if (variable === "ghoul_car_short" || variable === "library_car") {
        const cars = {Datsun: "达特桑", Fiat: "菲亚特", Impala: "因帕拉"};
        if (hasOwn.call(cars, value)) return cars[value];
    }
    if (["car", "car_short", "library_car"].includes(variable)) {
        const cars = {
            "Mitsubishi 3000GT": "三菱 3000GT", "Honda S2000": "本田 S2000",
            "BMW 3-Series": "宝马 3 系", "Nissan Frontier": "日产 Frontier",
            Mitsubishi: "三菱", Honda: "本田", BMW: "宝马", Nissan: "日产"
        };
        if (hasOwn.call(cars, value)) return cars[value];
    }
    if (variable === "sleeping") {
        const shelters = {
            "the dirt": "泥地里", "a boiling-hot clothing drop-off": "热得发烫的衣物回收箱里",
            "an abandoned semitrailer": "废弃的半挂车里"
        };
        if (hasOwn.call(shelters, value)) return shelters[value];
    }
    if (variable === "guy_girl") {
        const people = {guy: "小子", girl: "姑娘", fella: "家伙"};
        if (hasOwn.call(people, value)) return people[value];
    }
    if (variable === "kill_julian") {
        const threats = {
            "rip your head off": "拧下你的脑袋",
            "shoot you until you can't regenerate and then drag you outside to meet the sunrise": "开枪打到你没法再愈合，再拖你出去见太阳",
            "pop my claws and draw lines on your face": "亮出爪子，在你脸上划几道",
            "bite both your legs off and then drag you outside to meet the sunrise": "咬掉你的两条腿，再拖你出去见太阳",
            "cut your head off with my nice new sword": "用刚买的刀砍下你的脑袋"
        };
        if (hasOwn.call(threats, value)) return threats[value];
    }
    if (variable === "mentor") {
        const roles = {
            "older, and I thought you were more mature": "年纪更大，我还以为你更懂事",
            "my sire": "是我的尊长", "my mentor because my sire was gone": "在我尊长消失以后教过我"
        };
        if (hasOwn.call(roles, value)) return roles[value];
    }
    if (variable === "miguel_death") {
        const locations = {
            "Camp Scheffler": "谢夫勒营", "Kiowa Xenogenetics": "基奥瓦异种遗传研究所",
            "St. Basil's": "圣巴西尔医院"
        };
        if (hasOwn.call(locations, value)) return locations[value];
    }
    if (variable === "suit") {
        const garments = {suit: "西装", dress: "长裙"};
        if (hasOwn.call(garments, value)) return garments[value];
    }
    if (variable === "sword_sheathed") {
        const actions = {"sword sheathed": "拔剑", "gun holstered": "拔枪"};
        if (hasOwn.call(actions, value)) return actions[value];
    }
    if (variable === "weapon_threaten") {
        const gestures = {
            "I look as ruthless as I can": "我摆出一副凶狠的样子",
            "Raúl and I look as dangerous as we can": "我和劳尔摆出一副不好惹的样子",
            "I make sure she can see my sword": "我让她看清我手里的剑",
            "I make sure she can see my sword and Raúl's hatchet": "我让她看清我的剑和劳尔的手斧",
            "I make sure she can see my pistol": "我让她看清我手里的枪",
            "I make sure she can see my pistol and Raúl's Magnum": "我让她看清我的手枪和劳尔的马格南手枪"
        };
        if (hasOwn.call(gestures, value)) return gestures[value];
    }
    if (/^(?:\w+_)?man_woman$/.test(variable)) {
        const people = {
            man: "男人", woman: "女人", person: "当事人",
            "a young man": "年轻男子", "a young woman": "年轻女子",
            "an old man": "年长男子", "an old woman": "年长女子"
        };
        if (hasOwn.call(people, value)) return people[value];
    }
    if (variable === "first_next") {
        if (value === "First") return "首先";
        if (value === "Next") return "接下来";
    }
    if (variable === "grapple") {
        if (value === "grapple") return "扭住";
        if (value === "drag down") return "拽倒";
    }
    if (variable === "normal_form") {
        const reasons = {
            "so it'll be easier to blend in": "这样更容易混进人群",
            "so I can use my sword": "这样就能用剑",
            "so I can use my gun": "这样就能用枪",
            "so I can use my gun and sword": "这样就能用枪和剑"
        };
        if (hasOwn.call(reasons, value)) return reasons[value];
    }
    if (variable === "drive_stat_desc") {
        const attributes = {DEX: "敏捷", COM: "镇定", RES: "决心"};
        if (hasOwn.call(attributes, value)) return attributes[value];
    }
    if (variable === "finally") {
        if (value === "also") return "另外";
        if (value === "finally") return "最后";
    }
    if (variable === "protean_animal") {
        const forms = {wolf: "一只郊狼", snake: "一条巨蛇"};
        if (hasOwn.call(forms, value)) return forms[value];
    }
    if (variable === "building_1" || variable === "building_2") {
        const buildings = {
            "an abandoned lot": "一块废弃空地", "the church": "教堂",
            "the gas station": "加油站", "the other church": "另一座教堂"
        };
        if (hasOwn.call(buildings, value)) return buildings[value];
    }
    if (variable === "prey") {
        const roles = {
            artist: "艺术家", auctiongoer: "拍卖会来宾", bartender: "酒保",
            "health inspector": "卫生检查员", "homeless man": "无家可归的男子",
            "homeless woman": "无家可归的女子", lady: "女士", man: "男子",
            metalhead: "金属乐迷", musician: "音乐人", "old man": "老者",
            "old woman": "老妇人", punk: "朋克青年", reviewer: "评论员",
            streetwalker: "街头性工作者", techie: "技术员", waitress: "女服务员",
            woman: "女子", "young man": "年轻男子", "young woman": "年轻女子"
        };
        if (hasOwn.call(roles, value)) return roles[value];
    }
    if (variable === "a_car_short") return value.replace(/^an? /i, "");
    if (variable === "obob" || variable === "obpres") {
        const disciplines = {"[Obfuscate]": "【匿踪术】", "[Oblivion]": "【湮灭术】", "[Presence]": "【威仪术】"};
        if (hasOwn.call(disciplines, value)) return disciplines[value];
    }
    if (variable === "form") {
        const forms = {
            form: "人形",
            "form so I have my sword again": "人形，好重新拿起剑",
            "form so I have my pistol again": "人形，好重新拿起手枪",
            "form so I have my sword and pistol again": "人形，好重新拿起剑和手枪"
        };
        if (hasOwn.call(forms, value)) return forms[value];
    }
    if (variable === "protean_attack") {
        const attributes = {STR: "力量", DEX: "敏捷", COM: "镇定"};
        if (hasOwn.call(attributes, value)) return attributes[value];
    }
    if (/^(?:awareness|intimidation|investigation|streetwise)_stat$/.test(variable)) {
        const skills = {Awareness: "警觉", Intimidation: "威吓", Investigation: "调查", Streetwise: "街头门道"};
        if (hasOwn.call(skills, value)) return skills[value];
        const lower = /^lower of (\w+) and Subterfuge$/.exec(value);
        if (lower && hasOwn.call(skills, lower[1])) return skills[lower[1]] + "与欺瞒取较低值";
    }
    return value;
}

'''
            content = content.replace(signature, punctuation + signature, 1)
            content = content.replace(prose, '    this.accumulatedParagraph.push(nightRoadChinesePunctuation(line));', 1)
            content = content.replace(option, '        option.name = nightRoadChinesePunctuation(self.replaceVariables(option.name, true));', 1)
            content = content.replace(line_expansion, r'    line = this.replaceVariables(line.replace(/^\s*/, ""), true);', 1)
            content = content.replace(variable_expansion, 'Scene.prototype.replaceVariables = function (line, display) {', 1)
            content = content.replace(branch_expansion, '      value = this.replaceVariables(value, display);', 1)
            # The camp's intimidation hint also passes through option validation before display.
            content = content.replace(variable_value, '''
      if (this.name === "5_migrant_camp" && body.trim() === "intimidation_skill") {
        body = "intimidation_stat";
      }
''' + variable_value + '''
      if (display) {
        const variable = body.trim();
        value = nightRoadDisplayValue(variable, value, line.substring(closingCurly + 1));
        // These display phrases can contain conditions and other runtime values.
        const nested = ["which_target", "persuade_intimidate", "hack_ghoul", "battle_ghoul", "nadia_drain", "nadia_drain_no_sword"];
        if (nested.includes(variable) && typeof value === "string") {
          value = this.replaceVariables(value, true);
        }
      }''', 1)
        changes[name] = content.encode('utf8')
    css = 'deploy/style.css'
    changes[css] = asar.read(css) + b'\n.translatedHeading { text-align: center; font-size: 1.35em; font-weight: bold; margin: 1.05em 0 1.2em; }\n'
    return changes
