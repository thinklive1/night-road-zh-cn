"""Source-conditioned corrections for recurring terminology mistakes."""

import collections
import re


RULES = tuple((label, re.compile(source), re.compile(draft), target) for label, source, draft, target in (
    ('亲王', r'\bPrinces?\b', '王子', '亲王'),
    ('初拥', r'\bEmbrac(?:e|es|ed|ing)\b', '拥抱', '初拥'),
    ('血仆', r'\b[Gg]houls?\b', '食尸鬼', '血仆'),
    ('随从', r'\b[Rr]etainers?\b', '预聘员|保留员|保留者', '随从'),
    ('最终死亡', r'\bfinal death\b', '最后的死亡|最后死亡|终极死亡', '最终死亡'),
    ('尸妖', r'\b[Ww]ights?\b', '怀特怪|怀特|ワイト', '尸妖'),
    ('羁绊', r'\b(?:the|that|this|wraith.s) [Ff]etter\b', '缚魂物|缚灵物|灵魂锚|桎梏', '羁绊'),
    ('薄血者', r'\b[Tt]hin[- ][Bb]loods?\b', '瘦血(?:者|族)?|稀血(?:者|族)?|薄血族', '薄血者'),
    ('避世戒律', r'\bMasquerade\b', '化妆舞会|化装舞会|面具舞会|假面舞会', '避世戒律'),
    ('第二审判庭', r'\b(?:SI|Second Inquisition)\b', r'(?<![A-Za-z]) ?SI ?(?![A-Za-z])|第二宗教裁判所|第二审判所', '第二审判庭'),
    ('魔宴', r'\bSabbat\b', '萨巴特|萨巴塔', '魔宴'),
    ('阿萨迈', r'\bAssamites?\b', '阿萨姆人|阿萨米特(?:人)?|阿萨迈特(?:人)?', '阿萨迈'),
    ('因维迪娅·考尔', r'\bInvidia Caul\b', '嫉妒的?考尔|(?:因维迪亚|英维迪娅|因维达)[·・ ]考尔|(?:德尔卡尔 )?Invidia Caul', '因维迪娅·考尔'),
    ('因维迪娅', r"\bInvidia\b", r"\bInvidia(?:'s)?\b|因维迪亚|英维迪[娅亚]|伊维迪[娅亚]|依文迪亚|嫉妒(?!心)", '因维迪娅'),
    ('雷内', r'\bRene\b', r'\bRene\b|雷恩|蕾娜', '雷内'),
    ('索南', r'\bSonam\b', r'\bSonam\b|索纳姆|索尼姆', '索南'),
    ('泄漏区', r'\bSpill Zone\b', r'\bSpill Zone\b|泄漏区域', '泄漏区'),
    ('瓦妮', r'\bVani\b', r'\bVani\b|瓦尼', '瓦妮'),
    ('基奥瓦异种遗传研究所', r'\bKiowa Xenogenetics\b', r'(?:基奥瓦基因技术[（(])?Kiowa Xenogenetics[）)]?|基奥瓦基因学研究所|基奥瓦基因技术|基奥瓦异种基因公司', '基奥瓦异种遗传研究所'),
    ('信念', r'\bConvictions?\b', '定罪|定案|定论', '信念'),
    ('叛党', r'\bAnarchs?\b', '无政府主义者|无政府派', '叛党'),
    ('心兽', r'\b(?:the|your|my|his|her|their) Beast\b', '内心的野兽', '心兽'),
    ('极乐宫', r'\bElysiums?\b', '伊利西姆|极乐世界', '极乐宫'),
    ('大召唤', r'\bBeckoning\b', '贝克宁号?', '大召唤'),
    ('阿萨迈', '\\bAssamites?\\b', '\\bAssamites?\\b|阿萨米人', '阿萨迈'),
    ('该隐子嗣', '\\bCainites?\\b', '凯尼特人?|凯恩信徒|凯恩派(?:成员)?|凯因派', '该隐子嗣'),
    ('大召唤', '\\b[Bb]eckoning\\b', '那个召唤者|那个「召唤者」|[“‘「]召唤者[”’」]|召唤者', '大召唤'),
    ('该隐之剑', '\\bSword of Caine\\b', '凯恩之剑|该恩之剑', '该隐之剑'),
    ('蝰蛇', '\\bViper\\b', '毒蛇（Viper）|(?<![A-Za-z]) ?Viper(?![A-Za-z])|毒蛇号|毒蛇俱乐部|毒蛇夜店|毒蛇酒吧|毒蛇|维珀|维佩尔', '蝰蛇'),
    ('灰砖夜店', '\\bCinderblock\\b', '(?<![A-Za-z]) ?Cinderblock(?![A-Za-z])|煤渣砖夜店|煤渣砖俱乐部', '灰砖夜店'),
    ('德斯潘', "\\bD['’]Espine\\b", "(?<![A-Za-z]) ?D['’]Espine(?![A-Za-z])|德埃斯皮纳|德斯皮恩|德斯皮内|德埃斯平", '德斯潘'),
    ('契约当铺', '\\bCovenant Pawn Shop\\b', '(?<![A-Za-z]) ?Covenant Pawn Shop(?![A-Za-z])|契约典当行|契约典当铺', '契约当铺'),
    ('《1528 年之约》', '\\bPromise of 1528\\b', '[“‘「《]?1528\\s*年(?:的承诺|原始誓约|的誓约|条约)[”’」》]?', '《1528 年之约》'),
    ('家族重聚', '\\bFamily Reunion\\b', '家庭团聚|家族团聚', '家族重聚'),
    ('三号牢区', '\\b[Cc][Ee][Ll][Ll] [Bb][Ll][Oo][Cc][Kk] 3\\b', '(?:第三|三号)(?:牢房区|牢房|牢监区|囚区|监区)', '三号牢区'),
    ('2100 配方', '\\b2100 Formula\\b', '2100\\s*(?:公式|方程式)', '2100 配方'),
    ('狼', '\\b[Ll]obo\\b', '狼人伙伴|洛博犬|宠物洛博|洛博|狼人', '狼'),
    ('教团', '\\bMinistry\\b', '该部门|这个部门|部委|部門', '教团'),
    ('初拥', '\\bEmbraced you\\b', '接纳你|接受你', '初拥你'),
    ('洛梅奥', '\\bLomeyo\\b', '洛梅约|洛米约|洛梅欧|(?<![A-Za-z]) ?Lomeyo(?![A-Za-z])', '洛梅奥'),
    ('伊普特里尔', '\\bYpotryll\\b', '伊波特里尔|伊波特利尔|(?<![A-Za-z]) ?Ypotryll(?![A-Za-z])', '伊普特里尔'),
    ('巧手车坊', '\\bFine Motor Skills\\b', '(?<![A-Za-z]) ?Fine Motor Skills(?![A-Za-z])|精细动作技能班|精细动作技能|精细运动技能|精细操作技能|精细车工店', '巧手车坊'),
    ('牧歌地产', '\\bMadrigal Real Estate\\b', '(?<![A-Za-z]) ?Madrigal ?(?:Real Estate|房地产(?:公司)?|地产公司)|马德里加尔地产(?:公司)?|马德丽加尔地产(?:公司)?|马德利加尔地产(?:公司)?|马德里加房地产公司|麦德瑞地产', '牧歌地产'),
    ('纳迪亚', '\\bNadia\\b', '(?<![A-Za-z]) ?Nadia(?![A-Za-z])|娜迪娅|娜迪亚|纳迪娅', '纳迪亚'),
))


def apply_term_review(draft, already_reviewed):
    counts = collections.Counter()
    fixed = {}
    for source, target in draft.items():
        if source not in already_reviewed:
            for label, condition, error, preferred in RULES:
                if condition.search(source):
                    target, replaced = error.subn(preferred, target)
                    if replaced:
                        counts[label] += 1
        fixed[source] = target
    return fixed, dict(counts)
