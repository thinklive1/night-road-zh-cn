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
    if (variable === "ghoul") {
        const companions = {Elena: "埃琳娜", "Raúl": "劳尔", Vani: "瓦妮"};
        if (hasOwn.call(companions, value)) return companions[value];
    }
    if (variable === "sire" && value === "Invidia Caul") return "因维迪娅·考尔";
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
      if (display) value = nightRoadDisplayValue(body.trim(), value, line.substring(closingCurly + 1));''', 1)
        changes[name] = content.encode('utf8')
    css = 'deploy/style.css'
    changes[css] = asar.read(css) + b'\n.translatedHeading { text-align: center; font-size: 1.35em; font-weight: bold; margin: 1.05em 0 1.2em; }\n'
    return changes
