// These overlays are baked into the transparent sheet at build time.
// No font or runtime drawing dependency is needed.
const { createCanvas } = require('@napi-rs/canvas');
const canvas = createCanvas(512, 280);
const ctx = canvas.getContext('2d');
const tau = 2 * Math.PI;

function waiting(phase) {
  for (let i = 0; i < 3; i++) {
    const pulse = Math.max(0, Math.sin(tau * (phase - i / 7))) ** 3;
    ctx.fillStyle = '#ffe2a5';
    ctx.globalAlpha = .55 + .45 * pulse;
    ctx.shadowColor = '#563e30';
    ctx.shadowBlur = 4;
    ctx.beginPath();
    ctx.arc(127 + i * 19, 101 - 8 * pulse, 5.6 + pulse, 0, tau);
    ctx.fill();
  }
}

function warning(phase) {
  ctx.translate(155, 101 - 4 * Math.cos(tau * phase));
  ctx.rotate(-.21);
  ctx.shadowColor = '#a11d3c';
  ctx.shadowBlur = 5;
  ctx.fillStyle = '#ff8c81';
  ctx.beginPath();
  ctx.moveTo(-7, -25);
  ctx.lineTo(7, -25);
  ctx.lineTo(4, 4);
  ctx.lineTo(-4, 4);
  ctx.closePath();
  ctx.fill();
  ctx.beginPath();
  ctx.arc(0, 15, 6, 0, tau);
  ctx.fill();
}

function sleepy(phase) {
  for (const offset of [0, .5]) {
    const p = (phase + offset) % 1;
    ctx.save();
    ctx.globalAlpha = .88 * Math.sin(p * Math.PI);
    ctx.translate(314 + p * 38, 154 - p * 106);
    ctx.rotate(.12 - .4 * p);
    ctx.scale(.75 + .55 * p, .75 + .55 * p);
    ctx.strokeStyle = '#cec8ff';
    ctx.lineWidth = 5;
    ctx.lineCap = ctx.lineJoin = 'round';
    ctx.beginPath();
    ctx.moveTo(-9, -10);
    ctx.lineTo(9, -10);
    ctx.lineTo(-9, 10);
    ctx.lineTo(9, 10);
    ctx.stroke();
    ctx.restore();
  }
}

const effects = {waiting, error: warning, unknown: sleepy};
function overlay(state, tick, length) {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.save();
  effects[state](tick / length);
  ctx.restore();
  return ctx.getImageData(0, 0, canvas.width, canvas.height).data;
}
module.exports = { effects, overlay };
