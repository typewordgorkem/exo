/** What the node reports as its model when it computes on an NVIDIA graphics card. */
export const NVIDIA_MODEL = "nvidia gpu";

/**
 * "NVIDIA GeForce RTX 5070 Ti" as "RTX 5070 Ti". Another device names the chip, and the
 * label goes into SVG markup, so only plain characters are kept.
 */
export function graphicsCardLabel(chip: string | undefined): string {
  return (chip ?? "")
    .replace(/^NVIDIA\s+/i, "")
    .replace(/^GeForce\s+/i, "")
    .replace(/[^\w .+-]/g, "")
    .slice(0, 20);
}

export interface GraphicsCardIcon {
  width: number;
  height: number;
  /** Memory in use, 0-100: fills the card from the bottom up */
  memoryPercent: number;
  /** Unique in the page */
  clipId: string;
  /** From graphicsCardLabel; empty for a card too small to label */
  label: string;
  stroke: string;
  strokeWidth: number;
  memoryColor: string;
}

/** SVG markup of a three-fan graphics card centred on (0, 0). */
export function graphicsCardSvg(icon: GraphicsCardIcon): string {
  const { width, height, label, stroke, strokeWidth } = icon;
  const left = -width / 2;
  const top = -height / 2;
  const bodyHeight = height * 0.88;
  const bodyX = left + width * 0.05;
  const bodyWidth = width * 0.95;
  const labelHeight = label ? bodyHeight * 0.3 : 0;
  const fanArea = bodyHeight - labelHeight;
  const radius = Math.min(fanArea * 0.42, bodyWidth * 0.15);
  const fanY = top + labelHeight + fanArea / 2;
  const memoryHeight =
    (bodyHeight * Math.min(100, Math.max(0, icon.memoryPercent))) / 100;
  const body = `x="${bodyX}" y="${top}" width="${bodyWidth}" height="${bodyHeight}" rx="${height * 0.07}"`;

  const fans = [1 / 6, 1 / 2, 5 / 6].map((share) => {
    const x = bodyX + bodyWidth * share;
    const blades = Array.from({ length: 7 }, (_, blade) => {
      const angle = (blade * 360) / 7;
      return `<path d="M 0 0 Q ${radius * 0.55} ${-radius * 0.35} ${radius * 0.3} ${-radius * 0.86}" transform="rotate(${angle})" />`;
    }).join("");
    return `<g transform="translate(${x}, ${fanY})">
      <circle r="${radius}" fill="rgba(0,0,0,0.6)" stroke="${stroke}" stroke-width="${strokeWidth * 0.6}" />
      <g fill="none" stroke="rgba(200,200,200,0.65)" stroke-width="${radius * 0.12}" stroke-linecap="round">${blades}</g>
      <circle r="${radius * 0.22}" fill="#1a1a1a" stroke="${stroke}" stroke-width="${strokeWidth * 0.5}" />
    </g>`;
  });

  const text = label
    ? `<text x="${bodyX + bodyWidth / 2}" y="${top + labelHeight * 0.58}" text-anchor="middle" dominant-baseline="middle" fill="#FFFFFF" font-size="${labelHeight * 0.68}" font-weight="700" font-family="SF Mono, Monaco, monospace">${label}</text>`
    : "";

  return `<clipPath id="${icon.clipId}"><rect ${body} /></clipPath>
    <rect x="${bodyX + bodyWidth * 0.14}" y="${top + bodyHeight}" width="${bodyWidth * 0.5}" height="${height * 0.12}" fill="#8a7a3a" />
    <rect ${body} fill="#1a1a1a" />
    <rect x="${bodyX}" y="${top + bodyHeight - memoryHeight}" width="${bodyWidth}" height="${memoryHeight}" fill="${icon.memoryColor}" clip-path="url(#${icon.clipId})" />
    ${label ? `<rect x="${bodyX}" y="${top}" width="${bodyWidth}" height="${labelHeight}" fill="rgba(20,20,20,0.85)" clip-path="url(#${icon.clipId})" />` : ""}
    <rect ${body} class="node-outline" fill="none" stroke="${stroke}" stroke-width="${strokeWidth}" />
    <rect x="${left}" y="${top - height * 0.04}" width="${width * 0.04}" height="${height * 1.04}" fill="#9a9a9a" />
    ${fans.join("")}${text}`;
}
