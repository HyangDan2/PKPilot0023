// Add fine cells only over the configured joint. Neighbouring cells share the
// fine edge and fan to their centre, so the original outer grid stays watertight.
export function jointIndices(
  cols: number, rows: number, append: (column: number, row: number) => number,
  box?: [number, number, number, number],
): number[] {
  const indices: number[] = [];
  const subdivisions = 6;
  const grid = (x: number, y: number) => y * (cols + 1) + x;
  const active = (x: number, y: number) => box && x >= 0 && y >= 0 && x < cols && y < rows
    && x + 1 > box[0] && y + 1 > box[1] && x < box[2] && y < box[3];
  for (let y = 0; y < rows; y++) {
    for (let x = 0; x < cols; x++) {
      if (active(x, y)) {
        const start = append(x, y);
        for (let sy = 0; sy <= subdivisions; sy++) {
          for (let sx = 0; sx <= subdivisions; sx++) {
            if (sx || sy) append(x + sx / subdivisions, y + sy / subdivisions);
          }
        }
        for (let sy = 0; sy < subdivisions; sy++) {
          for (let sx = 0; sx < subdivisions; sx++) {
            const a = start + sy * (subdivisions + 1) + sx;
            const b = a + subdivisions + 1;
            indices.push(a, b, a + 1, a + 1, b, b + 1);
          }
        }
      } else {
        const corners = [grid(x, y), grid(x, y + 1), grid(x + 1, y + 1), grid(x + 1, y)];
        const edges = [active(x - 1, y), active(x, y + 1), active(x + 1, y), active(x, y - 1)];
        if (edges.some(Boolean)) {
          const rim: number[] = [];
          const offsets = [[0,0,0,1], [0,1,1,0], [1,1,0,-1], [1,0,-1,0]];
          for (let edge = 0; edge < 4; edge++) {
            rim.push(corners[edge]);
            if (!edges[edge]) continue;
            const [dx, dy, stepX, stepY] = offsets[edge];
            for (let j = 1; j < subdivisions; j++) {
              // Evaluate the shared coordinates in the same order as the fine cells.
              const alongX = stepX < 0 ? (subdivisions - j) / subdivisions : j / subdivisions;
              const alongY = stepY < 0 ? (subdivisions - j) / subdivisions : j / subdivisions;
              rim.push(append(x + (stepX ? alongX : dx), y + (stepY ? alongY : dy)));
            }
          }
          const centre = append(x + 0.5, y + 0.5);
          rim.forEach((vertex, i) => indices.push(centre, vertex, rim[(i + 1) % rim.length]));
        } else {
          const [a,b,c,d] = corners;
          indices.push(a,b,d,d,b,c);
        }
      }
    }
  }
  return indices;
}
