const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs/promises');
const path = require('node:path');
const { chromium } = require(process.argv[2]);

const root = path.resolve(__dirname, 'work/renderer');
const mime = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8', '.txt': 'text/plain; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.png': 'image/png', '.jpg': 'image/jpeg', '.woff2': 'font/woff2',
};
const server = http.createServer(async (request, response) => {
  const url = new URL(request.url, 'http://127.0.0.1');
  const file = path.resolve(root, `.${decodeURIComponent(url.pathname)}`);
  if (!file.startsWith(root + path.sep)) {
    response.writeHead(403).end();
    return;
  }
  try {
    const data = await fs.readFile(file);
    response.writeHead(200, {'Content-Type': mime[path.extname(file)] || 'application/octet-stream'}).end(data);
  } catch {
    response.writeHead(404).end();
  }
});

(async () => {
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const base = `http://127.0.0.1:${server.address().port}`;
  const browser = await chromium.launch({headless: true, executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe'});
  try {
    const page = await browser.newPage({ viewport: {width: 1050, height: 850} });
    page.setDefaultTimeout(5000);
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('dialog', dialog => { errors.push(dialog.message()); return dialog.dismiss(); });
    await page.route('**/*', route => route.request().url().startsWith(base) ? route.continue() : route.abort());
    await page.goto(`${base}/index.html`);
    try {
      const container = page.locator('#container1');
      const text = container.locator('#text');
      const advance = container.locator('button.next:visible');
      const choice = text => container.getByText(text, {exact: false});
      await text.getByText(/亚利桑那州/).first().waitFor({timeout: 12000});
      assert.match(await page.locator('#title').innerText(), /夜路/);
      assert.match(await text.innerText(), /挡杆突然松了/);
      assert.match(await text.locator('h3.translatedHeading').first().innerText(), /第一章/);
      await advance.click();
      await text.getByText(/十六分钟/).first().waitFor();
      await choice('先打开检定提示').click();
      await advance.click();
      assert.match(await text.innerText(), /说书人模式会告诉你/);
      // Exercise the post-creation journal using this throwaway browser profile.
      await page.evaluate(() => { window.stats.creation_done = true; });
      const stats = container.locator('#statsButton');
      await stats.click();
      await stats.getByText(/返回游戏/).waitFor();
      assert.match(await text.innerText(), /力量：●/);
      assert.match(await text.innerText(), /唤兽术：/);
      assert.doesNotMatch(await text.innerText(), /[。！？]\./);
      await text.locator('h3.translatedHeading').filter({hasText: '属性'}).waitFor();
      await choice('日志。').click();
      await advance.click();
      await choice('失控大成功。').click();
      await advance.click();
      await text.getByText(/以感叹号/).waitFor();
      await stats.click();
      await stats.getByText(/角色面板/).waitFor();
      await choice('我受过不错的教育').click();
      await advance.click();
      await choice('我学过计算机').waitFor();
      await page.screenshot({path: path.resolve(__dirname, 'work/smoke.png')});

      const achievements = await page.evaluate(() => {
        const list = document.createElement('div');
        window.printAchievements(list);
        return list.textContent;
      });
      assert.match(achievements, /素食者.*全程不吸食凡人的血/);
      assert.match(achievements, /死灵法师的学徒.*死灵的羁绊之物/);

      // Jump to reviewed scenes with disposable character states and use the normal choice UI.
      const openScene = (name, entry, values, temps = {}) => page.evaluate(async ({name, entry, values, temps}) => {
        const loaded = await fetch(`scenes/${name}.txt.json`).then(response => response.json());
        const stats = window.stats;
        const nav = stats.scene.nav;
        Object.assign(stats, values);
        const scene = new window.Scene(name, stats, nav, {saveSlot: 'temp'});
        scene.loadLinesFast(loaded.crc, loaded.lines, loaded.labels);
        Object.assign(scene.temps, temps);
        const line = loaded.lines.findIndex(line => line.trim().startsWith(entry));
        if (line < 0) throw new Error(`Could not find scene entry ${name}: ${entry}`);
        scene.lineNum = line;
        scene.indent = scene.getIndent(loaded.lines[line]);
        window.clearScreen(() => scene.execute());
      }, {name, entry, values, temps});

      await openScene('4_hospital', '跟往常一样', {
        clan: 'Lasombra', missions: 1, julian_rel: 'neutral', name: '测试角色', bag: '挎包',
        camp_data_fate: 'Camarilla', humanity: 4, willpower: 4,
      });
      await choice('好让手机收进我的声音').click();
      await advance.click();
      await choice('谢夫勒营我不肯交给你').waitFor();
      assert.match(await text.innerText(), /线路里嘶嘶作响/);
      assert.match(await text.innerText(), /好极了，又得花一百块。/);
      assert.match(await choice('第二审判庭那边呢').innerText(), /把他们解决掉。/);
      await choice('接管一整家医院').click();
      await advance.click();
      await text.getByText(/还在听吗/).waitFor();
      assert.doesNotMatch(await text.innerText(), /I didn't want to give you|are you there/);

      await openScene('auction', '*temp kill_bat', {
        clan: 'Gangrel', protean: 0, has_gun: true, has_sword: false,
      });
      await choice('转身朝巴特开两枪').waitFor();
      assert.doesNotMatch(await container.innerText(), /turn and put two rounds/);

      const campState = {
        clan: 'Ventrue', julian_rel: 'friendly', humanity: 4, focused: true,
        presence: 0, auspex: 0, fought_nilay: true, em: true, name: '测试角色',
        goal: 'undetermined', lie_mode: false, intimidation_stat: 'Intimidation',
        streetwise_stat: 'Streetwise', investigation_stat: 'Investigation', awareness_stat: 'Awareness',
      };
      await openScene('5_migrant_camp', '*label calm_choice', campState);
      await choice('我是来帮秘盟的').click();
      await advance.click();
      assert.match(await choice('您的随从已经不听使唤了').innerText(), /魅力\/决心\+威吓/);

      await openScene('5_migrant_camp', '*label calm_choice', campState);
      await choice('我真正想做的是放走囚犯').click();
      await advance.click();
      assert.match(await choice('我装作想帮她查人和账').innerText(), /智力\+调查与欺瞒取较低值/);
      assert.match(await choice('主动揽下这份差事').innerText(), /智力\+街头门道与欺瞒取较低值/);

      await openScene('10_deep_desert', '*label reremouse_goal_choice', {
        julian_rel: 'neutral', blood_sorcery: 0, money_offer: true,
        ask_about_julian_disciplines: false, ask_about_lettow_disciplines: false,
        want_julian_blood: true, want_lettow_blood: true,
      });
      await choice('朱利安，你能教我哪些血族的本事').click();
      await advance.click();
      await text.getByText(/朱利安·西姆可传授的律能/).waitFor();
      await choice('莱托，你能开出和朱利安一样的条件吗').click();
      await advance.click();
      await text.getByText(/莱托亲王可传授的律能/).waitFor();
      await choice('我接莱托亲王的活').waitFor();
      await choice('朱利安，你出的价我接了').waitFor();

      await openScene('1_just_getting_by', '*label intro_tremere', {em: true});
      await choice('给她主持科学与秘术的研究').click();
      await advance.click();
      assert.match(await text.innerText(), /你把自己知道的现代医学研究和实验室技术都教给她，她就教你魔法/);

      await openScene('1_just_getting_by', '*label intro_caitiff', {em: true}, {caitiff_stat_boost: 'undetermined'});
      await choice('我的力气比他想的要大').click();
      await advance.click();
      await choice('出众的头脑').waitFor();
      assert.equal(await choice('出色的力气和体魄').count(), 0);
      await choice('出众的头脑').click();
      await advance.click();
      assert.match(await text.innerText(), /技能点：6/);
      await choice('运动。').click();
      await advance.click();
      assert.match(await text.innerText(), /技能点：5/);

      // Expand both sides of the edited conditions with the game's own interpreter.
      const dialogue = await page.evaluate(async () => {
        const scenes = new Map();
        const expand = async (name, line, values, mode = 'raw') => {
          if (!scenes.has(name)) {
            const response = await fetch(`scenes/${name}.txt.json`);
            scenes.set(name, await response.json());
          }
          const loaded = scenes.get(name);
          const stats = {...window.stats, ...values};
          const scene = new window.Scene(name, stats, window.stats.scene.nav, {saveSlot: 'temp'});
          scene.loadLinesFast(loaded.crc, loaded.lines, loaded.labels);
          scene.lineNum = line - 1;
          const source = loaded.lines[line - 1].trim();
          if (mode === 'prose') {
            scene.printLine(source);
            return scene.accumulatedParagraph.join('').trim();
          }
          return scene.replaceVariables(source, mode === 'choice');
        };
        return {
          suitMirror: await expand('examine', 112, {suit: 'dress'}, 'prose'),
          suitPrice: await expand('examine', 114, {clan: 'Nosferatu', suit_cost: 340}, 'prose'),
          miguelPrompt: await expand('learn_about_race', 16, {miguel_death: "St. Basil's"}, 'choice'),
          miguelValue: await expand('learn_about_race', 16, {miguel_death: "St. Basil's"}),
          hotelSkill: await expand('ravnos', 111, {em: true}, 'choice'),
          withAnna: await expand('ravnos', 159, {at_madrigal: true, ravnos_cost: 400}, 'choice'),
          withoutAnna: await expand('ravnos', 159, {at_madrigal: false, ravnos_cost: 400}, 'choice'),
          hiredRadu: await expand('1_just_getting_by', 470, {skill_pack: 'military', met_radu: true}, 'prose'),
          friendRadu: await expand('1_just_getting_by', 470, {skill_pack: 'academic', met_radu: false}, 'prose'),
          wolfSurvival: await expand('1_just_getting_by', 883, {wolf: '影子'}, 'prose'),
          sheathedSword: await expand('1_just_getting_by', 1138, {sword_sheathed: 'sword sheathed'}, 'prose'),
          holsteredGun: await expand('1_just_getting_by', 1138, {sword_sheathed: 'gun holstered'}, 'prose'),
          rawWeapon: await expand('1_just_getting_by', 1138, {sword_sheathed: 'gun holstered'}),
          hecataStory: await expand('1_just_getting_by', 1326, {}, 'prose'),
          namedRanchVisit: await expand('1_just_getting_by', 1376, {met_aliette: true}, 'prose'),
          namedRanchFirst: await expand('1_just_getting_by', 1376, {met_aliette: false}, 'prose'),
          caitiffWolf: await expand('1_just_getting_by', 2143, {
            wolf: '影子', he_she: 'they', wolf_he_she: 'she',
          }, 'prose'),
          lasombraFall: await expand('1_just_getting_by', 3166, {}, 'prose'),
          hecataBane: await expand('1_just_getting_by', 2217, {}, 'prose'),
          withWolf: await expand('5_migrant_camp', 5248, {hunt_dog_with_wolf: true, wolf: '乌影'}),
          withoutWolf: await expand('5_migrant_camp', 5248, {hunt_dog_with_wolf: false, wolf: '乌影'}),
          hecata: await expand('8_biosphere', 3155, {clan: 'Hecata'}),
          otherClan: await expand('8_biosphere', 3155, {clan: 'Nosferatu'}),
          necromancer: await expand('auction', 4929, {oblivion: 1}),
          nonNecromancer: await expand('auction', 4929, {oblivion: 0}),
          ministryBluff: await expand('race', 962, {clan: 'Ministry', em: true}, 'choice'),
          ordinaryBluff: await expand('race', 962, {clan: 'Gangrel', em: true}, 'choice'),
          ticket: await expand('race', 954, {si_notice: true}, 'prose'),
          ordinaryTicket: await expand('race', 954, {si_notice: false}, 'prose'),
          maleCop: await expand('race', 1025, {cop_his_her: 'his', sir_maam: 'sir'}, 'prose'),
          femaleCop: await expand('race', 1025, {cop_his_her: 'her', sir_maam: "ma'am"}, 'prose'),
          rulesValue: await expand('race', 1025, {cop_his_her: 'her', sir_maam: "ma'am"}),
          withElena: await expand('5_migrant_camp', 1549, {ghoul: 'Elena'}, 'prose'),
          withoutElena: await expand('5_migrant_camp', 1549, {ghoul: 'undetermined'}, 'prose'),
          band: await expand('7_halfway_to_dawn', 1179, {humanity: 2}, 'prose'),
          industrial: await expand('7_halfway_to_dawn', 1179, {humanity: 1}, 'prose'),
          lampago: await expand('8_biosphere', 3909, {julian_rel: 'hostile'}, 'prose'),
          wolfEscape: await expand('1_just_getting_by', 1436, {animalism: 1, wolf: '瓦尔格'}, 'prose'),
          loneEscape: await expand('1_just_getting_by', 1436, {animalism: 0, wolf: '瓦尔格'}, 'prose'),
          injured: await expand('choicescript_stats', 63, {agg: false}, 'prose'),
          aggravated: await expand('choicescript_stats', 61, {agg: true}, 'prose'),
          auctionGoal: await expand('auction', 4552, {}, 'prose'),
          auctionTwoGoals: await expand('auction', 4624, {brian: '洛梅奥', minister: '爱德华'}, 'prose'),
          labArgument: await expand('8_biosphere', 3839, {ophelia_alive: false}, 'prose'),
          labArgumentSingular: await expand('8_biosphere', 3839, {ophelia_alive: true}, 'prose'),
          tremereHost: await expand('6_ranch', 1042, {clan: 'Tremere'}, 'prose'),
          hecataHost: await expand('6_ranch', 1042, {clan: 'Hecata'}, 'prose'),
          lampagoIntel: await expand('8_biosphere', 6438, {clan: 'Gangrel'}, 'prose'),
          lampagoCourier: await expand('8_biosphere', 6634, {useful_sire: true, sire: 'Invidia Caul'}, 'prose'),
          getOutWithRaul: await expand('8_biosphere', 4069, {has_wolf: true, wolf: '乌影', ghoul: 'Raúl'}, 'prose'),
          intimidate: await expand('8_biosphere', 3957, {
            clan: 'Gangrel', weapon_threaten: "I make sure she can see my sword and Raúl's hatchet", em: true,
          }, 'choice'),
          intimidationValue: await expand('8_biosphere', 3957, {
            clan: 'Gangrel', weapon_threaten: "I make sure she can see my sword and Raúl's hatchet", em: true,
          }),
          mendAll: await expand('blood_mend', 95, {max_health: 7, health: 2}, 'choice'),
          mendFive: await expand('blood_mend', 95, {max_health: 7, health: 3}, 'choice'),
          frenzy: await expand('wassail', 18, {}, 'prose'),
          woundedMiguel: await expand('5_migrant_camp', 2292, {}, 'choice'),
          lockerCard: await expand('5_migrant_camp', 2319, {nilay_fate: 'scarred'}, 'prose'),
          lockerPassword: await expand('5_migrant_camp', 2337, {clan: 'Ventrue'}, 'prose'),
          campVani: await expand('5_migrant_camp', 2792, {ghoul: 'Vani'}, 'prose'),
          campAlone: await expand('5_migrant_camp', 2792, {ghoul: 'undetermined'}, 'prose'),
          rescueDozens: await expand('5_migrant_camp', 4449, {rescue_mod: 1}, 'prose'),
          rescueHundreds: await expand('5_migrant_camp', 4449, {rescue_mod: 3}, 'prose'),
          julianCounteroffer: await expand('10_deep_desert', 1572, {julian_payment: 3500}, 'prose'),
          fledglingInsult: await expand('10_deep_desert', 523, {clan: 'Banu Haqim'}, 'prose'),
          geoTracker: await expand('10_deep_desert', 523, {clan: 'Gangrel'}, 'prose'),
          julianRitual: await expand('10_deep_desert', 1606, {blood_sorcery: 0}, 'choice'),
          sharedRitual: await expand('10_deep_desert', 1606, {blood_sorcery: 2}, 'choice'),
          teachingJulian: await expand('10_deep_desert', 3458, {julian_romance: 'reciprocated'}, 'prose'),
          riftDawn: await expand('10_deep_desert', 3394, {}, 'prose'),
          shadow: await expand('9_club', 1738, {obob: '[Oblivion]'}, 'choice'),
          invisible: await expand('9_club', 1738, {obob: '[Obfuscate]'}, 'choice'),
        };
      });
      assert.match(dialogue.suitMirror, /镜子里看不见你.*这身长裙/);
      assert.match(dialogue.suitPrice, /看清你的脸.*\$340/);
      assert.match(dialogue.miguelPrompt, /米格尔在圣巴西尔医院出了事/);
      assert.match(dialogue.miguelValue, /St\. Basil's/);
      assert.match(dialogue.hotelSkill, /旅馆.*【欺瞒】/);
      assert.match(dialogue.withAnna, /安娜.*\$400.*安全屋/);
      assert.match(dialogue.withoutAnna, /牧歌地产.*\$400.*安全屋/);
      assert.match(dialogue.hiredRadu, /服役.*你雇的一个打手.*拉杜/);
      assert.match(dialogue.friendRadu, /头一回.*你的朋友拉杜/);
      assert.match(dialogue.wolfSurvival, /你和影子.*诺斯费拉图/);
      assert.match(dialogue.sheathedSword, /没有拔剑/);
      assert.match(dialogue.holsteredGun, /没有拔枪/);
      assert.match(dialogue.rawWeapon, /gun holstered/);
      assert.match(dialogue.hecataStory, /从幽土穿到生者所在的皮囊之地/);
      assert.match(dialogue.namedRanchVisit, /有自己名字的大宅.*阿里埃特.*亲手打的银杯/);
      assert.match(dialogue.namedRanchFirst, /大宅.*从前还没进过.*伊普特里尔/);
      assert.doesNotMatch(dialogue.namedRanchFirst, /阿里埃特/);
      assert.match(dialogue.caitiffWolf, /向影子招手.*它\s*从此\s*一直陪在你身边/);
      assert.match(dialogue.lasombraFall, /大规模初拥.*放火烧死他们/);
      assert.match(dialogue.hecataBane, /痛苦之吻.*你这一口却只带来剧痛/);
      assert.match(dialogue.withWolf, /和乌影/);
      assert.doesNotMatch(dialogue.withWolf, /美元/);
      assert.doesNotMatch(dialogue.withoutWolf, /乌影|美元/);
      assert.match(dialogue.hecata, /滋味.*只有几秒钟/);
      assert.doesNotMatch(dialogue.hecata, /狂喜与恐惧/);
      assert.match(dialogue.otherClan, /狂喜与恐惧.*只有几秒钟/);
      assert.match(dialogue.necromancer, /除了我，没人/);
      assert.match(dialogue.nonNecromancer, /你们认识的人里，没人/);
      assert.doesNotMatch(dialogue.nonNecromancer, /除了我/);
      assert.match(dialogue.ministryBluff, /手电筒.*没那么容易.*骗过警察/);
      assert.match(dialogue.ordinaryBluff, /这事不容易.*骗过警察/);
      assert.doesNotMatch(dialogue.ordinaryBluff, /手电筒/);
      assert.match(dialogue.ticket, /500美元.*名单.*放你走/);
      assert.match(dialogue.ordinaryTicket, /500美元.*放你走/);
      assert.doesNotMatch(dialogue.ordinaryTicket, /名单/);
      assert.match(dialogue.maleCop, /他的眼睛.*先生/);
      assert.match(dialogue.femaleCop, /她的眼睛.*女士/);
      assert.doesNotMatch(dialogue.maleCop + dialogue.femaleCop, /的的/);
      assert.match(dialogue.rulesValue, /Her.*ma'am/);
      assert.match(dialogue.withElena, /埃琳娜刚拉开.*你\s*和埃琳娜\s*拔腿就跑/);
      assert.match(dialogue.withoutElena, /你刚拉开.*你\s*拔腿就跑/);
      assert.doesNotMatch(dialogue.withoutElena, /埃琳娜/);
      assert.match(dialogue.band, /Type O Negative/);
      assert.doesNotMatch(dialogue.band, /O 型负血|重工业/);
      assert.match(dialogue.industrial, /工业音乐/);
      assert.match(dialogue.lampago, /新任图森亲王.*追捕我。」$/);
      assert.match(dialogue.shadow, /暗影.*【湮灭术】/);
      assert.match(dialogue.invisible, /眼前消失.*【匿踪术】/);
      assert.match(dialogue.wolfEscape, /带着瓦尔格逃了。$/);
      assert.match(dialogue.loneEscape, /厢式车，\s*逃了。$/);
      assert.doesNotMatch(dialogue.loneEscape, /瓦尔格/);
      assert.match(dialogue.injured, /你\s*受了伤。$/);
      assert.match(dialogue.aggravated, /难以愈合的恶化伤害。$/);
      assert.match(dialogue.auctionGoal, /竞价抬过 50,000 美元/);
      assert.match(dialogue.auctionTwoGoals, /洛梅奥和爱德华.*拍卖师/);
      assert.match(dialogue.labArgument, /杀了我\s*好几个朋友！?」$/);
      assert.match(dialogue.labArgumentSingular, /杀了我\s*一个朋友！?」$/);
      assert.match(dialogue.tremereHost, /因维迪娅.*雷内和索南/);
      assert.doesNotMatch(dialogue.tremereHost, /嫉妒|医学包/);
      assert.match(dialogue.hecataHost, /考尔医生.*医疗包.*雷内和索南/);
      assert.match(dialogue.lampagoIntel, /朱利安的事说一些.*莱托亲王的事也说一些.*尊长/);
      assert.match(dialogue.lampagoCourier, /因维迪娅·考尔的子嗣/);
      assert.match(dialogue.getOutWithRaul, /乌影冲下.*劳尔各抬一头.*资料箱/);
      assert.match(dialogue.intimidate, /我让她看清我的剑和劳尔的手斧.*我尊长.*威吓/);
      assert.match(dialogue.intimidationValue, /I make sure she can see my sword and Raúl's hatchet/);
      assert.match(dialogue.mendAll, /恢复全部生命值/);
      assert.match(dialogue.mendFive, /恢复五格生命值/);
      assert.match(dialogue.frenzy, /心兽苏醒/);
      assert.match(dialogue.woundedMiguel, /这人没救了/);
      assert.match(dialogue.lockerCard, /ask julie for ticketing.*票务找朱莉/);
      assert.match(dialogue.lockerPassword, /ask julie for ticketing.*PDF/);
      assert.match(dialogue.campVani, /瓦妮.*汽水.*叫狗退下/);
      assert.doesNotMatch(dialogue.campAlone, /瓦妮|汽水/);
      assert.match(dialogue.rescueDozens, /^几十名\s*囚犯/);
      assert.match(dialogue.rescueHundreds, /^几百名\s*囚犯/);
      assert.doesNotMatch(dialogue.rescueHundreds, /几十名/);
      assert.match(dialogue.julianCounteroffer, /3500.*加价吗/);
      assert.match(dialogue.fledglingInsult, /没什么用的哈基姆之裔/);
      assert.match(dialogue.geoTracker, /Geo Tracker/);
      assert.match(dialogue.julianRitual, /朱利安要是真能放逐雷尔莫斯/);
      assert.match(dialogue.sharedRitual, /咱们要是真能放逐雷尔莫斯/);
      assert.match(dialogue.teachingJulian, /比朋友再亲一点.*把血引入舌头/);
      assert.match(dialogue.riftDawn, /太阳升起/);
      assert.deepEqual(errors, []);
      console.log('Renderer smoke passed: opening, achievements, stats, shops, dialogue, companions, clans, negotiation, healing and frenzy.');
    } catch (error) {
      console.error((await page.locator('#container1').innerText()).slice(0, 1800));
      console.error('Renderer errors:', errors);
      throw error;
    }
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error); process.exitCode = 1;}).finally(() => server.close());
