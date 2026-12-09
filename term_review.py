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
    ('因维迪娅·考尔', r'\bInvidia Caul\b', '因维迪亚[·・ ]考尔|英维迪娅[·・ ]考尔|(?:德尔卡尔 )?Invidia Caul', '因维迪娅·考尔'),
    ('因维迪娅', r"\bInvidia\b", r"\bInvidia(?:'s)?\b|因维迪亚|英维迪娅", '因维迪娅'),
    ('瓦妮', r'\bVani\b', r'\bVani\b|瓦尼', '瓦妮'),
    ('基奥瓦异种遗传研究所', r'\bKiowa Xenogenetics\b', r'(?:基奥瓦基因技术[（(])?Kiowa Xenogenetics[）)]?|基奥瓦基因学研究所|基奥瓦基因技术|基奥瓦异种基因公司', '基奥瓦异种遗传研究所'),
    ('信念', r'\bConvictions?\b', '定罪|定案|定论', '信念'),
    ('叛党', r'\bAnarchs?\b', '无政府主义者|无政府派', '叛党'),
    ('心兽', r'\b(?:the|your|my|his|her|their) Beast\b', '内心的野兽', '心兽'),
    ('极乐宫', r'\bElysiums?\b', '伊利西姆|极乐世界', '极乐宫'),
    ('大召唤', r'\bBeckoning\b', '贝克宁号?', '大召唤'),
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
