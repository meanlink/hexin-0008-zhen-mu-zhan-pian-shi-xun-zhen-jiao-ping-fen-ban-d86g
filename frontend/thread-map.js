const markers = Object.freeze({normal: '#43735b', unchecked: '#21382d', transition: '#ab6836'});

export function drawTrace(canvas, readings, pattern) {
  const ctx = canvas.getContext('2d');
  const {width, height} = canvas;
  ctx.fillStyle = '#e5dbc0';
  ctx.fillRect(0, 0, width, height);
  ctx.fillStyle = '#a89979';
  for (let y = 5; y < height; y += 8) {
    for (let x = 0; x < width; x += 7) ctx.fillRect(x + (y % 3), y, 2, 1);
  }
  const baseline = x => pattern === 'curve' ? height / 2 - 28 * Math.sin(x / width * Math.PI) : height / 2;
  ctx.strokeStyle = '#856e51';
  ctx.lineWidth = 2;
  ctx.setLineDash([6, 7]);
  ctx.beginPath();
  ctx.moveTo(0, baseline(0));
  for (let x = 2; x <= width; x += 2) ctx.lineTo(x, baseline(x));
  ctx.stroke();
  ctx.setLineDash([]);
  if (readings.length === 0) return;
  const span = readings.reduce((sum, row) => sum + row.pitch_mm, 0) + 10;
  const maximumOffset = Math.max(3, ...readings.map(row => Math.abs(row.offset_mm)));
  let distance = 5;
  let previous;
  for (const row of readings) {
    distance += row.pitch_mm;
    const x = distance / span * (width - 50);
    const y = baseline(x) - row.offset_mm / maximumOffset * height * .28;
    ctx.strokeStyle = markers[row.label];
    ctx.fillStyle = markers[row.label];
    ctx.lineWidth = 3;
    if (previous) {
      ctx.beginPath();
      ctx.moveTo(previous.x, previous.y);
      ctx.lineTo(x, y);
      ctx.stroke();
    }
    ctx.beginPath();
    ctx.arc(x, y, 5, 0, Math.PI * 2);
    ctx.fill();
    ctx.font = 'bold 20px monospace';
    ctx.fillText(String(row.ordinal), x - 6, y - 12);
    previous = {x,y};
  }
}
