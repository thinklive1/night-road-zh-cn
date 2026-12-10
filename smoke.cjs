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

      for (const [eagle, name] of [['eagle', '鹰'], ['famulus', '血兽']]) {
        await openScene('1_just_getting_by', '*label use_presence', {
          clan: 'Brujah', presence: 0, eagle, wolf: 'undetermined',
        });
        await text.getByText(/你发现一扇开着的窗/).waitFor();
        const dawnText = await text.innerText();
        assert.ok(dawnText.includes(name + '不再碍事。'));
        assert.match(dawnText, /冒烟了.*挤进窗户.*爬离窗洞/);
      }

      for (const useOpenWindow of [true, false]) {
        await openScene('2_into_the_sunset', '你的手已经能动了', {
          clan: 'Lasombra', use_open_window: useOpenWindow,
          has_wolf: useOpenWindow, wolf: '乌影',
        });
        await choice('非二元性别者。').waitFor();
        const stationText = await text.innerText();
        assert.match(stationText, /碎玻璃照出了\s*扭曲的\s*倒影/);
        if (useOpenWindow) {
          assert.match(stationText, /掀开冰柜盖/);
          assert.match(stationText, /乌影四处巡视/);
        } else {
          assert.match(stationText, /桌子和墙之间的窄缝/);
          assert.doesNotMatch(stationText, /乌影四处巡视/);
        }
      }

      for (const [leadership, witnesses] of [[3, '一个女人'], [1, '两个女人']]) {
        await openScene('2_into_the_sunset', '光靠撬棍可挡不住这种怪物', {
          clan: 'Brujah', em: true, charisma: 2, leadership, penitent: 50,
          materialist: 50, has_wolf: false, restriction: 'undetermined',
        }, {
          abuela_alive: true, wight_alive: true, use_flare: false, outside: false,
          woman_carried_away: false, claws_out: false, fangs_out: false,
        });
        const flare = choice('我冲那年轻男人喊道');
        assert.match(await flare.innerText(), /信号棒.*【魅力\+领导】/);
        await flare.click();
        await advance.click();
        await text.getByText(/信号棒.*红/).waitFor();
        await advance.click();
        await text.getByText(new RegExp('怪物杀了\\s*' + witnesses)).waitFor();
      }

      await openScene('3_eagle_prince', '*label approach_prince', {
        clan: 'Caitiff', false_clan: 'Tremere', false_clan_slur: 'Usurper',
        cleaned_up: true, has_wolf: false, name: '测试角色',
      });
      await choice('先付钱，下水道老鼠。').waitFor();
      assert.match(await text.innerText(), /资料拿来，\s*篡位者。\s*」?\s*那位诺斯费拉图/);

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
          hospitalDominate: await expand('4_hospital', 323, {}, 'choice'),
          hospitalBribeNosferatu: await expand('4_hospital', 576, {clan: 'Nosferatu', em: true}, 'choice'),
          hospitalZooCombat: await expand('4_hospital', 1250, {
            em: true, hecata_hunt_desc: 'Combat', hecata_hunt_skill: 4, combat: 4,
          }, 'choice'),
          hospitalZooSurvival: await expand('4_hospital', 1250, {
            em: true, hecata_hunt_desc: 'Survival', hecata_hunt_skill: 3, combat: 4,
          }, 'choice'),
          hospitalOfferBrujah: await expand('4_hospital', 1594, {clan: 'Brujah', name: '测试角色'}, 'prose'),
          hospitalOfferLasombra: await expand('4_hospital', 1594, {clan: 'Lasombra', name: '测试角色'}, 'prose'),
          hospitalHungerBargain: await expand('4_hospital', 1650, {em: true, hunger_penalty: -1}, 'choice'),
          hospitalPayment: await expand('4_hospital', 1662, {extra_wealth: 1500}, 'prose'),
          hospitalCharm: await expand('4_hospital', 1673, {em: true, clean_up_indicator: 'CHA'}, 'choice'),
          hospitalManipulate: await expand('4_hospital', 1673, {em: true, clean_up_indicator: 'MAN'}, 'choice'),
          hospitalRavnosGarage: await expand('4_hospital', 1645, {
            ravnos_solution_desc: 'looking for abandoned garages outside of town where I can park my ${car_type}',
          }, 'choice'),
          hospitalElenaAndWolf: await expand('4_hospital', 1882, {has_wolf: true, wolf: '影子'}, 'prose'),
          hospitalElenaAlone: await expand('4_hospital', 1882, {has_wolf: false}, 'prose'),
          hospitalShadowGuard: await expand('4_hospital', 2240, {obob: '[Oblivion]'}, 'choice'),
          hospitalVanisResearch: await expand('4_hospital', 2263, {
            clan: 'Lasombra', ghoul: 'Vani', has_laptop: true, em: true,
          }, 'choice'),
          hospitalSoloResearch: await expand('4_hospital', 2263, {
            clan: 'Brujah', ghoul: 'undetermined', has_laptop: false, em: true,
          }, 'choice'),
          hospitalWithGhoul: await expand('4_hospital', 2294, {ghoul: 'Vani', em: true}, 'choice'),
          hospitalParkingPhotos: await expand('4_hospital', 2568, {
            ghoul: 'Elena', car_short: 'Honda', ghoul_car_short: 'Datsun',
          }, 'prose'),
          hospitalTailPickup: await expand('4_hospital', 2448, {car_type: 'truck'}, 'prose'),
          morgueImmediate: await expand('4_hospital', 2713, {earlier: 'a minute'}, 'prose'),
          morgueAfterFeeding: await expand('4_hospital', 2721, {earlier: 'an hour'}, 'prose'),
          morgueAutopsyWithVani: await expand('4_hospital', 2768, {ghoul: 'Vani', em: true}, 'choice'),
          morgueInvestigateWithRaul: await expand('4_hospital', 2976, {
            ghoul: 'Raúl', em: true, investigate_indicator: 'RES',
          }, 'choice'),
          morgueInvestigateWithoutRaul: await expand('4_hospital', 2976, {
            ghoul: 'undetermined', em: true, investigate_indicator: 'INT',
          }, 'choice'),
          hospitalDates: await Promise.all([3191, 3196, 3200].map(
            line => expand('4_hospital', line, {}, 'prose'),
          )),
          hospitalDoctorWithElena: await expand('4_hospital', 3335, {
            em: true,
            dress_up: "Elena and I will just act like doctors to gain access. It'll take composure and persuasion, and I'll need to know a few medical terms, but I'm sure Elena can steal the outfits",
          }, 'choice'),
          hospitalDoctorSolo: await expand('4_hospital', 3335, {
            em: false,
            dress_up: "I can just act like a doctor to gain access. It'll take total composure and persuasion, and ideally some basic medical training, but Pattermuster has an outfit for me",
          }, 'choice'),
          hospitalWolfWithSingularThey: await expand('4_hospital', 3558, {
            wolf_he_she: 'they', wolf_him_her: 'them',
          }, 'prose'),
          hospitalPattermusterPraise: await expand('4_hospital', 3753, {
            name: '测试角色', clan: 'Tremere', boy_girl: 'kid',
          }, 'prose'),
          hospitalPattermusterChilde: await expand('4_hospital', 3753, {
            name: '测试角色', clan: 'Brujah', boy_girl: 'girl',
          }, 'prose'),
          hospitalLeaveWithVani: await expand('4_hospital', 6969, {
            ghoul_in_office: true, ghoul: 'Vani', ghoul_him_her: 'her',
          }, 'prose'),
          duelSword: await expand('4_hospital', 4076, {em: true}, 'choice'),
          duelShadow: await expand('4_hospital', 4081, {clan: 'Brujah', tentacles_active: true}, 'prose'),
          duelWolfEscape: await expand('4_hospital', 4366, {animalism: 1, wolf: '灰牙'}, 'prose'),
          duelFangs: await expand('4_hospital', 4421, {beast_form: true}, 'choice'),
          duelSerpentEscape: await expand('4_hospital', 4799, {
            beast_form: false, serpentis: true, protean_animal: 'snake',
          }, 'choice'),
          duelCoyoteEscape: await expand('4_hospital', 4799, {
            beast_form: false, serpentis: false, protean_animal: 'wolf',
          }, 'choice'),
          duelReturnToHuman: await expand('4_hospital', 4799, {
            beast_form: true, serpentis: true, protean_animal: 'snake',
          }, 'choice'),
          duelLaterDistraction: await expand('4_hospital', 5127, {first_next: 'Next'}, 'choice'),
          hospitalBackToHuman: await expand('4_hospital', 6129, {
            first_next: 'First', normal_form: 'so I can use my gun', masquerade_already_blown: true,
          }, 'choice'),
          hospitalDrivingResolve: await expand('4_hospital', 6448, {
            em: true, drive_stat_desc: 'RES', car_type: 'truck',
          }, 'choice'),
          hospitalHaven: await expand('4_hospital', 5324, {haven: 'penthouse'}, 'prose'),
          hospitalBag: await expand('4_hospital', 6619, {bag: 'duffel bag'}, 'prose'),
          pawnGunQuote: await expand('3_eagle_prince', 2169, {gun_cost: 300}, 'prose'),
          pawnBmwWolf: await expand('3_eagle_prince', 2362, {
            has_wolf: true, wolf: '影子', wolf_his_her: 'her',
          }, 'prose'),
          pawnHondaSolo: await expand('3_eagle_prince', 2326, {has_wolf: false}, 'prose'),
          julianMentor: await expand('3_eagle_prince', 2534, {
            mentor: 'my mentor because my sire was gone',
          }, 'choice'),
          julianThreat: await expand('3_eagle_prince', 2486, {
            kill_julian: 'rip your head off',
          }, 'choice'),
          julianRawThreat: await expand('3_eagle_prince', 2486, {
            kill_julian: 'rip your head off',
          }),
          elysiumFee: await expand('3_eagle_prince', 1314, {extra_wealth: 300}, 'prose'),
          elysiumPayHim: await expand('3_eagle_prince', 1328, {he_she: 'he'}, 'prose'),
          hunterWithSire: await expand('3_eagle_prince', 1409, {
            clan: 'Ventrue', useful_sire: true, sire: 'Elin Olivecrona',
          }, 'prose'),
          pawnHat: await expand('3_eagle_prince', 2030, {hat: 'old snapback'}, 'prose'),
          pawnOutfit: await expand('3_eagle_prince', 2067, {
            clan: 'Lasombra', outfit: "courier's outfit",
          }, 'prose'),
          pawnRawOutfit: await expand('3_eagle_prince', 2067, {
            clan: 'Lasombra', outfit: "courier's outfit",
          }),
          pawnGearDiscount: await expand('3_eagle_prince', 2099, {}, 'prose'),
          pawnCarDiscount: await expand('3_eagle_prince', 2101, {}, 'prose'),
          princeNoFace: await expand('3_eagle_prince', 372, {insult: 'Skull Face'}, 'choice'),
          princeClan: await expand('3_eagle_prince', 1087, {false_clan: 'Toreador'}, 'prose'),
          princeRawClan: await expand('3_eagle_prince', 1087, {false_clan: 'Toreador'}),
          princeHuntingPreference: await expand('3_eagle_prince', 895, {restriction: 'older women'}, 'prose'),
          princeFlirt: await expand('3_eagle_prince', 867, {
            clan: 'Nosferatu', lettow_partner: "there's a Mrs. Prince of Tucson",
          }, 'choice'),
          wightEscapeWithWolf: await expand('2_into_the_sunset', 1173, {has_wolf: true}, 'prose'),
          wightEscapeAlone: await expand('2_into_the_sunset', 1173, {has_wolf: false}, 'prose'),
          wightBloodVentrue: await expand('2_into_the_sunset', 1275, {clan: 'Ventrue'}, 'choice'),
          wightBloodOther: await expand('2_into_the_sunset', 1275, {clan: 'Brujah'}, 'choice'),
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
          caughtSpy: await expand('7_halfway_to_dawn', 1735, {spy_caught: 'caught', em: true}, 'choice'),
          merelySearched: await expand('7_halfway_to_dawn', 1735, {spy_caught: 'looked for', em: true}, 'choice'),
          julianFarewell: await expand('7_halfway_to_dawn', 340, {
            julian_romance: 'reciprocated', name: '测试角色',
          }, 'prose'),
          ranchOffRoad: await expand('6_ranch', 278, {
            regular_animal: false, car_type: '轿车', em: true,
          }, 'choice'),
          lampago: await expand('8_biosphere', 3909, {julian_rel: 'hostile'}, 'prose'),
          biosphereNadia: await expand('8_biosphere', 305, {
            underling: 'Nadia', underling_he_she: 'she', underling_his_her: 'her', other_car: 'Nissan',
          }, 'prose'),
          biosphereKase: await expand('8_biosphere', 305, {
            underling: 'Kase', underling_he_she: 'he', underling_his_her: 'his', other_car: 'Honda',
          }, 'prose'),
          biosphereResearcher: await expand('8_biosphere', 712, {
            clan: 'Nosferatu', researcher: 'Vani and I are ecologists', lie_desc: 'Technology', em: true,
          }, 'choice'),
          biosphereComputer: await expand('8_biosphere', 1615, {ghoul: 'Vani', em: true}, 'choice'),
          biosphereRope: await expand('8_biosphere', 6025, {ophelia_alive: false}, 'prose'),
          biospherePrey: await expand('8_biosphere', 2917, {
            which_target: 'Is there any way I can target @{paul_alive Paul or|} Antonio', paul_alive: true,
          }, 'choice'),
          biosphereSurvivingPrey: await expand('8_biosphere', 2917, {
            which_target: 'Is there any way I can target @{paul_alive Paul or|} Antonio', paul_alive: false,
          }, 'choice'),
          clubStreetwise: await expand('9_club', 336, {
            ghoul: 'Elena', clan: 'Nosferatu', em: true,
          }, 'choice'),
          clubMillicentKnown: await expand('9_club', 1031, {met_millicent_here: true}, 'prose'),
          clubMillicentUnknown: await expand('9_club', 1031, {met_millicent_here: false}, 'prose'),
          clubVaniIntroduction: await expand('9_club', 1138, {
            ghoul: 'Vani', ghoul_himself_herself: 'herself',
          }, 'prose'),
          clubLibraryEscape: await expand('9_club', 577, {library_car: 'Impala'}, 'prose'),
          clubToreadorBlood: await expand('9_club', 1454, {
            clan: 'Ventrue', himself_herself: 'themselves',
          }, 'prose'),
          clubHecataHunt: await expand('9_club', 3540, {
            clan: 'Hecata', hecata_clobber_desc: 'Combat', em: true,
          }, 'choice'),
          clubStealthHunt: await expand('9_club', 3540, {
            clan: 'Gangrel', hecata_clobber_desc: 'Clandestine', em: true,
          }, 'choice'),
          clubAnimalHunt: await expand('9_club', 3166, {beast_form: true}, 'prose'),
          clubNadiaSolo: await expand('9_club', 1610, {
            hack_ghoul: 'I use my @{has_laptop laptop|phone}', has_laptop: false, em: true,
          }, 'choice'),
          clubNadiaWithVani: await expand('9_club', 1610, {
            hack_ghoul: '$!{ghoul} and I use @{has_laptop my laptop and her phone|our phones}',
            ghoul: 'Vani', has_laptop: true, em: false,
          }, 'choice'),
          clubNadiaThreat: await expand('9_club', 1752, {
            battle_ghoul_i_we: 'we', battle_ghoul: '${ghoul} and I', ghoul: 'Elena', em: false,
          }, 'choice'),
          clubNadiaSword: await expand('9_club', 1859, {
            nadia_drain: "Raúl and I break in and kill her with sword and machete. @{can_drain_nadia I'll drain her if I can, and|Then} we'll",
            can_drain_nadia: true, em: false,
          }, 'choice'),
          clubNadiaBareHands: await expand('9_club', 1959, {
            nadia_drain_no_sword: 'I break in, kill her with my bare hands, @{can_drain_nadia drain her if I can,|} and',
            can_drain_nadia: false, em: false,
          }, 'choice'),
          clubNadiaShadow: await expand('9_club', 1934, {
            third_slash: 'wrench the weapon out of her hands with a shadow-tendril',
          }, 'prose'),
          biosphereDamagedCache: await expand('8_biosphere', 4721, {
            cache_damaged: true, cache_damage_desc: 'gunfire appears to have blown apart',
          }, 'prose'),
          biosphereIntactCache: await expand('8_biosphere', 4721, {cache_damaged: false}, 'prose'),
          biospherePersuade: await expand('8_biosphere', 5315, {
            explorers_his_her: 'her', remainder: 'her', em: true,
            persuade_intimidate: 'persuade ${remainder} to remain silent, or at least to omit',
          }, 'choice'),
          biosphereIntimidate: await expand('8_biosphere', 5315, {
            explorers_his_her: 'their', remainder: 'them', em: false,
            persuade_intimidate: 'threaten ${remainder} into remaining silent, or at least into omitting',
          }, 'choice'),
          biosphereMailEvidence: await expand('8_biosphere', 5757, {
            explorers_left: 'Antonio and the others',
          }, 'choice'),
          biosphereDoorThreat: await expand('8_biosphere', 3670, {
            threat_weapon: 'pistol', janet_alive: false, em: true,
          }, 'choice'),
          wolfEscape: await expand('1_just_getting_by', 1436, {animalism: 1, wolf: '瓦尔格'}, 'prose'),
          loneEscape: await expand('1_just_getting_by', 1436, {animalism: 0, wolf: '瓦尔格'}, 'prose'),
          injured: await expand('choicescript_stats', 63, {agg: false}, 'prose'),
          aggravated: await expand('choicescript_stats', 61, {agg: true}, 'prose'),
          auctionGoal: await expand('auction', 4552, {}, 'prose'),
          auctionTwoGoals: await expand('auction', 4624, {brian: '洛梅奥', minister: '爱德华'}, 'prose'),
          labArgument: await expand('8_biosphere', 3839, {ophelia_alive: false}, 'prose'),
          labArgumentSingular: await expand('8_biosphere', 3839, {ophelia_alive: true}, 'prose'),
          ranchGuard: await expand('6_ranch', 388, {
            wolf: '影子', has_wolf: true, ghoul: 'Raúl',
          }, 'prose'),
          ranchSmuggle: await expand('6_ranch', 420, {
            em: true, smuggle_desc: 'Subterfuge',
          }, 'choice'),
          ranchClue: await expand('6_ranch', 2178, {
            em: true, current_clue: "more about the Snow Room and Dr. Caul's cloning work",
          }, 'choice'),
          ranchSnowRoom: await expand('6_ranch', 2658, {
            name: '测试角色', clan: 'Tremere',
          }, 'prose'),
          ranchWolfEscape: await expand('6_ranch', 3456, {
            has_wolf: true, wolf: '影子', beast_form: true, obfuscate_used: false,
          }, 'prose'),
          ranchRestoreForm: await expand('6_ranch', 4451, {
            first_next: '接下来', form: 'form so I have my sword and pistol again',
          }, 'choice'),
          ranchEvacuate: await expand('6_ranch', 6487, {rescued_scientists: true}, 'prose'),
          ranchLivestock: await expand('6_ranch', 7398, {
            em: true, livestock_desc: 'Survival',
          }, 'choice'),
          ranchSleepingTechnician: await expand('6_ranch', 8060, {
            clan: 'Hecata', prey_man_woman: 'woman', prey_he_she: 'she', prey_his_her: 'her',
          }, 'prose'),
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
          campPersuasion: await expand('5_migrant_camp', 1156, {millicent_stat_desc: 'MAN', em: true}, 'choice'),
          campSubterfuge: await expand('5_migrant_camp', 1218, {
            guard_stat: 2, composure: 2, guard_stat_desc: 'COM', em: true,
          }, 'choice'),
          campBribe: await expand('5_migrant_camp', 1907, {ghoul: 'Elena', clan: 'Nosferatu', em: true}, 'choice'),
          russianAlliance: await expand('5_migrant_camp', 3389, {brujah_stat_desc: 'CHA', em: true}, 'choice'),
          evacuationChoice: await expand('5_migrant_camp', 3742, {
            passenger: 'Nilay', ally_vehicle: "Julian's van", has_gun: true, em: true,
          }, 'choice'),
          campDogChoice: await expand('5_migrant_camp', 5240, {
            dog_skill: 3, combat: 3, dog_skill_desc: 'Combat', em: true,
          }, 'choice'),
          campCargo: await expand('5_migrant_camp', 4348, {data_dumped: true, visit_storage_facility: false, car_short: '野马'}, 'prose'),
          finalSunlight: await expand('si_attack', 1062, {}, 'prose'),
          woundedMiguel: await expand('5_migrant_camp', 2292, {}, 'choice'),
          lockerCard: await expand('5_migrant_camp', 2319, {nilay_fate: 'scarred'}, 'prose'),
          lockerPassword: await expand('5_migrant_camp', 2337, {clan: 'Ventrue'}, 'prose'),
          campVani: await expand('5_migrant_camp', 2792, {ghoul: 'Vani'}, 'prose'),
          campAlone: await expand('5_migrant_camp', 2792, {ghoul: 'undetermined'}, 'prose'),
          rescueDozens: await expand('5_migrant_camp', 4449, {rescue_mod: 1}, 'prose'),
          rescueHundreds: await expand('5_migrant_camp', 4449, {rescue_mod: 3}, 'prose'),
          desertDodgeClaws: await expand('10_deep_desert', 2103, {
            ghoul: 'Elena', agent_solution: 'undetermined', dexterity: 4, athletics: 3,
            manipulation: 1, subterfuge: 1, dodge_trait: 'DEX+Athletics', em: true,
          }, 'choice'),
          desertDodgeFeint: await expand('10_deep_desert', 2103, {
            ghoul: 'undetermined', agent_solution: 'undetermined', dexterity: 1, athletics: 1,
            manipulation: 4, subterfuge: 3, dodge_trait: 'MAN+Subterfuge', em: true,
          }, 'choice'),
          desertCoyoteLanding: await expand('10_deep_desert', 3943, {beast_form: true}, 'prose'),
          desertHumanLanding: await expand('10_deep_desert', 3943, {beast_form: false}, 'prose'),
          desertScanning: await expand('10_deep_desert', 811, {
            scanning: 'scanning the terrain', desert_training: 'desert survival training',
          }, 'prose'),
          desertGeology: await expand('10_deep_desert', 811, {
            scanning: 'studying the natural formations', desert_training: 'knowledge of geology',
          }, 'prose'),
          desertElenaScout: await expand('10_deep_desert', 1307, {
            ears_open: 'Elena and I will keep our', em: true,
          }, 'choice'),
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
      assert.match(dialogue.hospitalDominate, /刷卡让我进去.*【支配术】/);
      assert.match(dialogue.hospitalBribeNosferatu, /换上那张脸.*50 美元.*【操控\+街头门道】/);
      assert.match(dialogue.hospitalZooCombat, /擒抱.*【机敏\+近战】/);
      assert.match(dialogue.hospitalZooSurvival, /求生.*【机敏\+求生】/);
      assert.match(dialogue.hospitalOfferBrujah, /你不一样，测试角色.*一千美元/);
      assert.match(dialogue.hospitalOfferLasombra, /新的摄像头.*一眼找出勒森布拉/);
      assert.match(dialogue.hospitalHungerBargain, /先压住饥渴，再\s*想办法.*【操控\+说服】/);
      assert.match(dialogue.hospitalPayment, /\$1500/);
      assert.match(dialogue.hospitalCharm, /【魅力\+威吓】/);
      assert.match(dialogue.hospitalManipulate, /【操控\+威吓】/);
      assert.match(dialogue.hospitalRavnosGarage, /总比去城外找间废弃车库停车/);
      assert.match(dialogue.hospitalElenaAndWolf, /影子舔了舔她的手/);
      assert.doesNotMatch(dialogue.hospitalElenaAlone, /舔了舔/);
      assert.match(dialogue.hospitalShadowGuard, /影子在四周铺开.*【湮灭术】/);
      assert.match(dialogue.hospitalVanisResearch, /打开笔记本.*设备出毛病.*连瓦妮来帮忙也不容易.*【智力\+技术】/);
      assert.match(dialogue.hospitalSoloResearch, /拿出手机.*这事\s*恐怕\s*不容易/);
      assert.match(dialogue.hospitalWithGhoul, /该\s*和瓦妮一起\s*去医院走廊/);
      assert.match(dialogue.hospitalParkingPhotos, /本田\s*和埃琳娜开的达特桑/);
      assert.match(dialogue.hospitalTailPickup, /给自己的皮卡加油/);
      assert.match(dialogue.morgueImmediate, /不到一分钟/);
      assert.match(dialogue.morgueAfterFeeding, /不到一小时/);
      assert.match(dialogue.morgueAutopsyWithVani, /我和瓦妮会\s*当场检查并解剖尸体.*【智力\+技术】/);
      assert.match(dialogue.morgueInvestigateWithRaul, /我和劳尔\s*得动动脑子.*【决心\+调查】/);
      assert.match(dialogue.morgueInvestigateWithoutRaul, /我们\s*得动动脑子.*【智力\+调查】/);
      assert.deepEqual(dialogue.hospitalDates, ['25 日夜。', '18 日夜。', '11 日夜。']);
      assert.match(dialogue.hospitalDoctorWithElena, /我和埃琳娜可以装成医生进去.*行头她肯定偷得到.*【镇定\+说服 且 技术】/);
      assert.match(dialogue.hospitalDoctorSolo, /我可以装成医生进去.*帕特穆斯特那里有一套行头给我/);
      assert.match(dialogue.hospitalWolfWithSingularThey, /它\s*就在院长办公室外的管道里.*它便\s*撞开\s*通风口/);
      assert.match(dialogue.hospitalPattermusterPraise, /好样的，小家伙，.*我们安全了/);
      assert.match(dialogue.hospitalPattermusterChilde, /漂亮又聪明的子嗣.*我们安全了/);
      assert.match(dialogue.hospitalLeaveWithVani, /瓦妮打开门.*你紧跟着她，守卫没拦你们。/);
      assert.match(dialogue.duelSword, /拔剑迎上.*【敏捷\+近战】/);
      assert.match(dialogue.duelShadow, /把\s*你的尊长\s*逼到你的暗影触须跟前，趁这个空当拔剑出鞘/);
      assert.match(dialogue.duelWolfEscape, /追着灰牙跑了出去.*你悄无声息地出了门/);
      assert.match(dialogue.duelFangs, /我\s*用巨大的尖牙\s*一口咬住帕特穆斯特。【变形术】/);
      assert.match(dialogue.duelSerpentEscape, /变成一条巨蛇\s*，从帕特穆斯特手里挣脱。\s*变成巨蛇会严重违反避世戒律/);
      assert.match(dialogue.duelCoyoteEscape, /变成一只郊狼\s*，从帕特穆斯特手里挣脱/);
      assert.match(dialogue.duelReturnToHuman, /恢复人形\s*，从帕特穆斯特手里挣脱/);
      assert.doesNotMatch(dialogue.duelReturnToHuman, /违反避世戒律/);
      assert.match(dialogue.duelLaterDistraction, /接下来，我用雷弗诺的幻象/);
      assert.match(dialogue.hospitalBackToHuman, /首先，我恢复人形，这样就能用枪，\s*反正避世戒律已经破了/);
      assert.match(dialogue.hospitalDrivingResolve, /自己的皮卡.*【决心\+驾驶】/);
      assert.match(dialogue.hospitalHaven, /顶层公寓/);
      assert.match(dialogue.hospitalBag, /旅行包/);
      assert.match(dialogue.pawnGunQuote, /XD-M 手枪\s+\$300/);
      assert.match(dialogue.pawnBmwWolf, /埃琳娜坐\s*副驾，影子在后座用它的爪子/);
      assert.match(dialogue.pawnHondaSolo, /埃琳娜坐\s*副驾。/);
      assert.doesNotMatch(dialogue.pawnHondaSolo, /呜咽/);
      assert.match(dialogue.julianMentor, /而你在我尊长消失以后教过我/);
      assert.match(dialogue.julianThreat, /别拧下你的脑袋/);
      assert.match(dialogue.julianRawThreat, /rip your head off/);
      assert.match(dialogue.elysiumFee, /信封，里面又多了\$300/);
      assert.match(dialogue.elysiumPayHim, /免得他\s*老\s*来烦我/);
      assert.match(dialogue.hunterWithSire, /在\s*埃琳·奥利弗克罗娜\s*身边的那些日子/);
      assert.match(dialogue.pawnHat, /压低旧棒球帽的帽檐/);
      assert.match(dialogue.pawnOutfit, /那身信使行头.*柜台上你的倒影/);
      assert.match(dialogue.pawnRawOutfit, /courier's outfit/);
      assert.match(dialogue.pawnGearDiscount, /店里的东西打八折/);
      assert.match(dialogue.pawnCarDiscount, /四个轮子的都打八折.*店里的东西还是原价/);
      assert.match(dialogue.princeNoFace, /先付钱，骷髅脸/);
      assert.equal(dialogue.princeClan, '妥芮朵');
      assert.equal(dialogue.princeRawClan, 'Toreador');
      assert.match(dialogue.princeHuntingPreference, /年长的女人的血/);
      assert.match(dialogue.princeFlirt, /他没那么在意别人的长相.*图森有没有一位亲王夫人/);
      assert.match(dialogue.wightEscapeWithWolf, /吹哨叫自己的狼.*你\s*和狼都\s*已经到了外面/);
      assert.match(dialogue.wightEscapeAlone, /你\s*已经到了外面/);
      assert.doesNotMatch(dialogue.wightEscapeAlone, /狼/);
      assert.match(dialogue.wightBloodVentrue, /喝起同类的血倒没有限制/);
      assert.doesNotMatch(dialogue.wightBloodOther, /梵卓/);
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
      assert.match(dialogue.caughtSpy, /间谍也是我帮忙抓住的/);
      assert.match(dialogue.merelySearched, /间谍也是我帮忙调查过的/);
      assert.match(dialogue.julianFarewell, /^「你能回来.*测试角色。」/);
      assert.match(dialogue.ranchOffRoad, /另一只羊。\s*【决心\+驾驶】/);
      assert.match(dialogue.lampago, /新任图森亲王.*追捕我。」$/);
      assert.match(dialogue.biosphereNadia, /她是认真的。纳迪亚回到她的日产/);
      assert.match(dialogue.biosphereKase, /他是认真的。凯斯回到他的本田/);
      assert.match(dialogue.biosphereResearcher, /瓦妮和我都是生态学家。.*灰面.*【操控\+技术】/);
      assert.match(dialogue.biosphereComputer, /计算机大厅。\s*让瓦妮帮我\s*把那些旧电脑重新开起来。.*【智力\+技术】/);
      assert.match(dialogue.biosphereRope, /安东尼奥\s*带来的反光绳.*正门/);
      assert.match(dialogue.biospherePrey, /有没有办法对保罗或安东尼奥下手？/);
      assert.match(dialogue.biosphereSurvivingPrey, /有没有办法对安东尼奥下手？/);
      assert.match(dialogue.clubStreetwise, /埃琳娜和\s*我.*把脸遮好.*我们\s*就能.*街头门道/);
      assert.match(dialogue.clubMillicentKnown, /^你的尊长坐在吧台边上.*一本笔记。[\s\u200b]*$/);
      assert.match(dialogue.clubMillicentUnknown, /她那身打扮到现在都没换过。/);
      assert.match(dialogue.clubVaniIntroduction, /跟瓦妮交代.*表明自己的身份/);
      assert.match(dialogue.clubLibraryEscape, /回到因帕拉上/);
      assert.match(dialogue.clubToreadorBlood, /想提升自己.*随你的氏族怎么想/);
      assert.match(dialogue.desertDodgeClaws, /埃琳娜和\s*我.*闪开他的利爪.*敏捷[+＋]运动/);
      assert.match(dialogue.desertDodgeFeint, /骗他追过来.*操控[+＋]欺瞒/);
      assert.match(dialogue.desertCoyoteLanding, /用四爪撑住地面/);
      assert.match(dialogue.desertHumanLanding, /落地时只晃了晃/);
      assert.doesNotMatch(dialogue.desertHumanLanding, /四爪/);
      assert.match(dialogue.desertScanning, /观察地形.*野外生存训练所学/);
      assert.match(dialogue.desertGeology, /观察岩层.*地质知识/);
      assert.match(dialogue.desertElenaScout, /我和埃琳娜竖起耳朵.*警觉[/／]求生/);
      assert.match(dialogue.clubHecataHunt, /打趴一个人.*机敏[+＋]近战/);
      assert.match(dialogue.clubStealthHunt, /找个人喝血.*机敏[+＋]潜行/);
      assert.match(dialogue.clubAnimalHunt, /喝饱了。你恢复人形，\s*便打道回府/);
      assert.match(dialogue.clubNadiaSolo, /我用自己的手机入侵她的账号.*智力[+＋]技术/);
      assert.match(dialogue.clubNadiaWithVani, /瓦妮和我用我的笔记本电脑和她的手机入侵/);
      assert.match(dialogue.clubNadiaThreat, /我们被逼得动手，我们会怎么收拾她。埃琳娜和我/);
      assert.match(dialogue.clubNadiaSword, /劳尔和我.*有机会我就吸干她的血.*伪装成一起随机伤人案/);
      assert.match(dialogue.clubNadiaBareHands, /徒手杀了她。最后把现场伪装成一起入室抢劫/);
      assert.match(dialogue.clubNadiaShadow, /用影子伸出的触须夺下她手里的枪/);
      assert.match(dialogue.biosphereDamagedCache, /开枪，好像打碎了一盒老式录像带。.*这一箱，\s*可真有不少好东西！/);
      assert.match(dialogue.biosphereIntactCache, /^这一箱，\s*可真有不少好东西！$/);
      assert.match(dialogue.biospherePersuade, /她的职业利益.*劝她守口如瓶，至少别提.*威吓[/／]说服/);
      assert.match(dialogue.biosphereIntimidate, /他们的职业利益.*逼他们守口如瓶，至少别提/);
      assert.match(dialogue.biosphereMailEvidence, /寄给安东尼奥他们/);
      assert.match(dialogue.biosphereDoorThreat, /拔出手枪.*安东尼奥.*退下楼去/);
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
      assert.match(dialogue.ranchGuard, /影子.*金属探测门.*手枪.*笔记本/);
      assert.doesNotMatch(dialogue.ranchGuard, /杀戮小队|检修道/);
      assert.match(dialogue.ranchSmuggle, /安检.*【智力\+欺瞒】/);
      assert.match(dialogue.ranchClue, /瓦妮.*雪室和考尔医生的克隆研究.*【魅力\+领导】/);
      assert.match(dialogue.ranchSnowRoom, /测试角色.*尊长.*莱托亲王.*毁灭我/);
      assert.match(dialogue.ranchWolfEscape, /影子.*矮石墙.*尾巴/);
      assert.match(dialogue.ranchRestoreForm, /接下来.*恢复原来的人形.*剑和手枪/);
      assert.match(dialogue.ranchEvacuate, /科学家们.*闸门.*夜色/);
      assert.match(dialogue.ranchLivestock, /牧场.*【决心\+求生】/);
      assert.match(dialogue.ranchSleepingTechnician, /女人.*她的脖子.*她痛得叫了一声/);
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
      assert.match(dialogue.campPersuasion, /米莉森特.*【操控\+说服】/);
      assert.match(dialogue.campSubterfuge, /沉住气.*【镇定\+欺瞒】/);
      assert.match(dialogue.campBribe, /埃琳娜.*灰面.*五百美元.*【魅力\+街头门道】/);
      assert.match(dialogue.russianAlliance, /俄国布鲁赫.*【魅力\+说服】/);
      assert.match(dialogue.evacuationChoice, /尼莱.*朱利安的厢型车.*【魅力\+领导】/);
      assert.match(dialogue.campDogChoice, /擒抱.*警犬.*【机敏\+近战】/);
      assert.match(dialogue.campCargo, /仅剩的那点资料.*野马/);
      assert.match(dialogue.finalSunlight, /双眼烧尽.*一团飘散的灰/);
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
