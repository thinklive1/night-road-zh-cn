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

      // Jump to reviewed scenes with disposable character states and use the normal choice UI.
      const openScene = (name, entry, values) => page.evaluate(async ({name, entry, values}) => {
        const loaded = await fetch(`scenes/${name}.txt.json`).then(response => response.json());
        const stats = window.stats;
        const nav = stats.scene.nav;
        Object.assign(stats, values);
        const scene = new window.Scene(name, stats, nav, {saveSlot: 'temp'});
        scene.loadLinesFast(loaded.crc, loaded.lines, loaded.labels);
        const line = loaded.lines.findIndex(line => line.trim().startsWith(entry));
        if (line < 0) throw new Error(`Could not find scene entry ${name}: ${entry}`);
        scene.lineNum = line;
        scene.indent = scene.getIndent(loaded.lines[line]);
        window.clearScreen(() => scene.execute());
      }, {name, entry, values});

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
          shadow: await expand('9_club', 1738, {obob: '[Oblivion]'}, 'choice'),
          invisible: await expand('9_club', 1738, {obob: '[Obfuscate]'}, 'choice'),
        };
      });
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
      assert.deepEqual(errors, []);
      console.log('Renderer smoke passed: opening, stats, reviewed scene choices, companion, clan and Oblivion branches.');
    } catch (error) {
      console.error((await page.locator('#container1').innerText()).slice(0, 1800));
      console.error('Renderer errors:', errors);
      throw error;
    }
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error); process.exitCode = 1;}).finally(() => server.close());
