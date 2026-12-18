// Optional maintainer tool. See assets/library/SOURCES.md for inputs.
const fs = require('node:fs');
const path = require('node:path');
const { effects, overlay } = require('./hornet-effects.cjs');
const { PNG } = require('pngjs');

const info = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const assets = path.resolve(__dirname, '../assets/hornet');
const library = require('../assets/library/pets.json');
const sheets = library.find(pet => pet.id === 'hornet').spriteSheets;
const atlases = new Map();
const width = 512, height = 280;
const clips = new Map();
for (const [i, name] of info.spath.entries()) {
  const [, folder, frame] = name.split('/');
  const id = parseInt(folder, 10);
  if (!clips.has(id)) clips.set(id, []);
  clips.get(id)[Number(frame.split('-')[1])] = i;
}

// Each frame is a stack of atlas pieces. Anchor whole clips, so the cloak,
// feet and needle can move naturally within the animation.
function clip(id, anchor, baseline = 261) {
  return clips.get(id).map(i => [{
    i, x: width / 2 - anchor + info.sxr[i], y: baseline - info.syr[i] - info.sheight[i]
  }]);
}
const repeat = (frames, n) => Array.from({ length: n }, () => frames).flat();
const wind = clip(336, 90);
const behind = [...clip(119, 93), ...repeat(clip(357, 92), 3), ...clip(352, 93)];
// Sitting poses have extra space below the feet in the atlas.
const seatedY = 276;
const rest = clip(44, 112, seatedY), wake = clip(77, 112, seatedY + 2);
const kneel = clip(431, 108), turn = clip(432, 107);
const heart = clip(68, 132, 266), flourish = clip(500, 198);
const hang = clip(474, 182, 247).slice(1);
const drift = clip(61, 97, 243);
const map = clip(186, 111, seatedY).slice(1, 5);
const taunt = clip(91, 184);
const slow = frames => frames.flatMap(frame => [frame, frame]);
const sway = frames => [...frames, ...frames.slice(1, -1).reverse()];

// Sustained states use the inner motion cycles, without entry or exit poses.
// Each musical phrase, breath or pulse ends on the next cycle's downbeat.
const rates = {idle: 8, walking: 14, dragging: 10, working: 9, waiting: 8,
               done: 16, error: 8, unknown: 6};
const animations = {
  idle: {
    'Seated lookout': clip(254, 117, seatedY),
    'Cloak flick': [...repeat(wind, 7), ...clip(120, 96), ...repeat(wind, 6)],
    'Soft breeze': [...repeat(clip(1, 90), 6), ...repeat(wind, 4), ...repeat(clip(1, 90), 4)],
    'Check behind': [...repeat(clip(1, 90), 6), ...behind, ...repeat(clip(1, 90), 4)]
  },
  walking: {
    'Sprint': clip(132, 89),
    'Quick run': clip(330, 83),
    'Measured stride': clip(56, 86)
  },
  dragging: {
    'Needle hang': [...repeat(hang, 2), ...clip(164, 180, 247), ...clip(473, 182, 247),
                    ...repeat(hang, 2), ...clip(165, 182, 247), ...clip(474, 182, 247)],
    'Air drift': sway(drift),
    'Open the cloak': clip(212, 102, 262)
  },
  working: {
    'Needolin melody': clip(30, 37),
    'Seated Needolin': clip(41, 37),
    'Needolin high notes': clip(439, 41),
    'Needolin low notes': clip(440, 37)
  },
  waiting: {
    'Consult the map': repeat(clip(59, 113), 4),
    'Study the route': repeat(slow(map), 3),
    'Await a reply': [...repeat(clip(161, 47), 3), ...clip(160, 47)]
  },
  // One 1.5 second flourish, including anticipation, strike and recovery.
  done: {
    'Victory flourish': [...flourish, ...flourish.slice(-5), ...clip(501, 99), ...wind],
    'Needle salute': [...taunt.slice(0, 8).filter((_, n) => n % 2 === 0), ...taunt.slice(8, 21),
                      ...clip(430, 102).slice(0, 7)],
    'Silk heart': [...heart, ...heart.slice(-4), ...clip(69, 101), ...clip(11, 101).slice(0, 9)]
  },
  error: {
    'Stunned': repeat(slow(clip(111, 122).slice(-4)), 3),
    'Wounded': repeat(clip(509, 112), 4),
    'Head bowed': repeat(clip(516, 111), 4)
  },
  unknown: {
    'Nod off': [...repeat(rest, 16), ...wake, ...clip(251, 111, seatedY).slice(9, 19),
                ...wake.slice().reverse()],
    'Kneel and turn': [...repeat(kneel, 3), ...turn, ...repeat(clip(433, 107), 3), ...turn],
    'Quiet sleep': repeat(rest, 32)
  }
};

function blend(sheet, dst, data, src) {
  const alpha = data[src + 3];
  if (!alpha) return;
  const back = (1 - alpha / 255) * sheet.data[dst + 3];
  for (let c = 0; c < 3; c++) {
    sheet.data[dst + c] = Math.round((data[src + c] * alpha + sheet.data[dst + c] * back) / (alpha + back));
  }
  sheet.data[dst + 3] = Math.round(alpha + back);
}

function paint(sheet, col, row, { i, x, y, effect }) {
  if (effect) {
    const pixels = overlay(...effect);
    for (let y = 0; y < height; y++) {
      const dst = (row * height + y) * sheet.width + col * width;
      for (let x = 0; x < width; x++) blend(sheet, 4 * (dst + x), pixels, 4 * (y * width + x));
    }
    return;
  }
  const number = /^Knight_atlas([0-3])$/.exec(info.scollectionname[i])[1];
  if (!atlases.has(number)) {
    const file = path.join(assets, 'original/DefaultHornetAtlases/Knight', 'atlas' + number + '.png');
    atlases.set(number, PNG.sync.read(fs.readFileSync(file)));
  }
  const atlas = atlases.get(number);
  const w = info.swidth[i], h = info.sheight[i], flipped = info.sfilpped[i];
  // The atlas uses a bottom-left origin and stores some rectangles transposed.
  const sx = info.sx[i], sy = atlas.height - info.sy[i] - (flipped ? w : h);
  if (x < 0 || y < 0 || x + w > width || y + h > height) throw Error('Clipped ' + info.spath[i]);
  for (let dy = 0; dy < h; dy++) {
    for (let dx = 0; dx < w; dx++) {
      const ax = sx + (flipped ? h - 1 - dy : dx);
      const ay = sy + (flipped ? w - 1 - dx : dy);
      const src = 4 * (ay * atlas.width + ax);
      const dst = 4 * ((row * height + y + dy) * sheet.width + col * width + x + dx);
      blend(sheet, dst, atlas.data, src);
    }
  }
}
// Store held poses and repeated loops once. Each named sequence lists the
// physical cells to play in order at the state's configured frame rate.
for (const [state, variants] of Object.entries(animations)) {
  const cells = [], indices = new Map(), timelines = {};
  for (const [name, sequence] of Object.entries(variants)) {
    timelines[name] = sequence.map((layers, tick) => {
      const effect = effects[state] && [state, tick, sequence.length];
      const key = JSON.stringify([effect && name, effect, layers.map(({i, x, y}) => [info.sid[i], x, y])]);
      if (effect) layers = [...layers, {effect}];
      if (!indices.has(key)) {
        indices.set(key, cells.length);
        cells.push(layers);
      }
      return indices.get(key);
    });
  }
  const frames = cells.length, columns = Math.ceil(Math.sqrt(frames));
  if (frames > 256) throw Error('Too many cells for ' + state);
  const sheet = new PNG({ width: width * columns, height: height * Math.ceil(frames / columns), fill: true });
  for (const [n, layers] of cells.entries()) {
    for (const layer of layers) paint(sheet, n % columns, Math.floor(n / columns), layer);
  }
  const png = PNG.sync.write(sheet, { deflateLevel: 9, filterType: 0 });
  fs.writeFileSync(path.join(assets, state + '.png'), png);
  Object.assign(sheets[state], {name: 'Hornet · ' + Object.keys(variants).join(' / '), frames, columns, fps: rates[state], clips: timelines});
}
const json = JSON.stringify(library, null, 2).replace(/\[\s*\d+(?:,\s*\d+)*\s*\]/g, list => JSON.stringify(JSON.parse(list)));
fs.writeFileSync(path.join(assets, '../library/pets.json'), json + '\n');
