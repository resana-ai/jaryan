import type { Scene, Solid, Vec3 } from "@resana/ui/iso/engine";
import { block, bubble, papers, person, phone, scene, screen, shield } from "@resana/ui/iso/kit";

/** Jaryan's own pieces. Like the ready ones, each takes the corner nearest the origin. */

/** A magnifying glass standing on its handle. */
const lens = ([x, y, z]: Vec3, size: number): Solid[] => [
  { at: [x + size * 0.42, y, z], size: [size * 0.16, 8, size * 0.5], cut: "front", r: 3, tone: "accent" },
  {
    at: [x, y, z + size * 0.5], size: [size, 8, size], cut: "front", round: true, tone: "accent", key: true,
    marks: [
      { circle: [size / 2, size / 2, size * 0.38], fill: "paper" },
      { line: [[size * 0.26, size * 0.5], [size * 0.34, size * 0.68], [size * 0.52, size * 0.76]], bold: true },
    ],
  },
];

/** A bell on its base; the clapper is a ball. */
const bell = ([x, y, z]: Vec3, size: number, on = true): Solid[] => [
  { at: [x + size * 0.4, y - 1, z], size: [size * 0.2, size * 0.2, size * 0.2], ball: true, tone: "accent" },
  {
    at: [x, y, z + size * 0.2], size: [size, 12, size], cut: "front", key: true, on,
    poly: [[0, 0], [1, 0], [1, 0.1], [0.86, 0.24], [0.82, 0.62], [0.68, 0.84], [0.57, 0.9], [0.57, 1], [0.43, 1], [0.43, 0.9], [0.32, 0.84], [0.18, 0.62], [0.14, 0.24], [0, 0.1]],
    marks: [{ line: [[size * 0.14, size * 0.24], [size * 0.86, size * 0.24]] }, { line: [[size * 0.3, size * 0.4], [size * 0.34, size * 0.64]], bold: true }],
  },
];

/** A closed envelope standing up. */
const envelope = ([x, y, z]: Vec3, w: number, h: number, on = false): Solid => ({
  at: [x, y, z], size: [w, 6, h], cut: "front", r: 3, key: true, on,
  marks: [{ line: [[3, h - 4], [w / 2, h * 0.42], [w - 3, h - 4]], bold: true }, { line: [[3, 4], [w * 0.36, h * 0.52]] }, { line: [[w - 3, 4], [w * 0.64, h * 0.52]] }],
});

/** A clock face standing up. */
const clock = ([x, y, z]: Vec3, size: number): Solid => ({
  at: [x, y, z], size: [size, 9, size], cut: "front", round: true, key: true,
  marks: [
    { circle: [size / 2, size / 2, size * 0.4], fill: "tint" },
    { line: [[size / 2, size * 0.78], [size / 2, size / 2], [size * 0.7, size * 0.4]], bold: true },
  ],
});

/** A briefcase with its handle and clasp. */
const briefcase = ([x, y, z]: Vec3, w: number, h: number): Solid[] => [
  {
    at: [x, y, z], size: [w, 20, h], cut: "front", r: 5, tone: "tint", key: true,
    marks: [{ line: [[1, h * 0.52], [w - 1, h * 0.52]] }, { rect: [w / 2 - 5, h * 0.42, 10, h * 0.2, 2], fill: "accent" }],
  },
  {
    at: [x + w * 0.3, y + 6, z + h], size: [w * 0.4, 7, h * 0.24], cut: "front", tone: "accent",
    poly: [[0, 0], [0.18, 0], [0.18, 0.62], [0.82, 0.62], [0.82, 0], [1, 0], [1, 1], [0, 1]],
  },
];

/** A posting: a card standing up with a badge, a title and two lines. */
const posting = ([x, y, z]: Vec3, w: number, h: number, group: string, on = false): Solid => ({
  at: [x, y, z], size: [w, 5, h], cut: "front", r: 4, key: true, group, on,
  marks: [
    { rect: [6, h - 17, 11, 11, 3], fill: "accent" },
    { line: [[22, h - 9], [w - 10, h - 9]], bold: true },
    { line: [[22, h - 15], [w * 0.62, h - 15]] },
    ...(h > 30 ? [{ line: [[6, h - 25], [w - 8, h - 25]] as const }] : []),
  ],
});

/** A slider lying on a desk: a groove and a knob that can be pressed. */
const slider = ([x, y, z]: Vec3, length: number, knob: number, on = false): Solid[] => [
  { at: [x, y + 5, z], size: [length, 4, 2], r: 2, tone: "accent" },
  { at: [x + knob * (length - 14), y, z + 2], size: [14, 14, 9], round: true, key: true, on },
];

/** A mast with two rings: a source that broadcasts. */
const mast = ([x, y, z]: Vec3, h: number, on = false): Solid[] => [
  { at: [x, y, z], size: [26, 26, 6], round: true, tone: "tint" },
  { at: [x + 10, y + 10, z + 6], size: [6, 6, h], tone: "accent" },
  { at: [x + 5, y + 5, z + 6 + h], size: [16, 16, 16], ball: true, key: true, on, tone: "paper" },
];

/** A rubber stamp. */
const stamp = ([x, y, z]: Vec3, size: number): Solid[] => [
  { at: [x, y, z], size: [size, size, 9], r: 5, tone: "accent", key: true },
  { at: [x + size * 0.32, y + size * 0.32, z + 9], size: [size * 0.36, size * 0.36, size * 0.5], round: true, tone: "tint" },
  { at: [x + size * 0.18, y + size * 0.18, z + 9 + size * 0.5], size: [size * 0.64, size * 0.64, size * 0.64], ball: true },
];

/** A flag on a pole. */
const flag = ([x, y, z]: Vec3, h: number, on = false): Solid[] => [
  { at: [x, y, z], size: [18, 18, 4], round: true, tone: "accent" },
  { at: [x + 7, y + 7, z + 4], size: [4, 4, h], tone: "accent" },
  { at: [x + 11, y + 7, z + 4 + h * 0.5], size: [h * 0.62, 4, h * 0.46], cut: "front", key: true, on, poly: [[0, 0], [1, 0], [0.8, 0.5], [1, 1], [0, 1]] },
];

/** A half-open door in its frame: the way out of the list. */
const door = ([x, y, z]: Vec3, w: number, h: number): Solid[] => [
  { at: [x, y, z], size: [w, 7, h], cut: "front", tone: "accent", poly: [[0, 0], [0.14, 0], [0.14, 0.9], [0.86, 0.9], [0.86, 0], [1, 0], [1, 1], [0, 1]] },
  { at: [x + w * 0.14, y + 8, z], size: [6, w * 0.62, h * 0.88], cut: "side", r: 2, key: true, marks: [{ on: "side", circle: [w * 0.5, h * 0.42, 2.4], fill: "accent" }] },
];

export const scenes = {
  /** Many places publish, one search reads them, and what fits goes on to the person's own board. */
  home: scene(
    [
      { id: "sources", pin: [34, 40, 96], solids: [...mast([12, 18, 0], 62, true), ...mast([48, 12, 0], 40), ...phone([16, 62, 0], 34, 66)] },
      { id: "search", pin: [128, 26, 116], float: 2, solids: lens([98, 34, 0], 66) },
      {
        id: "jobs", pin: [176, 92, 84],
        solids: [
          block([128, 84, 0], [78, 26, 8], { tone: "tint" }),
          posting([134, 88, 8], 66, 24, "job"), posting([134, 88, 34], 66, 24, "job", true), posting([134, 88, 60], 66, 24, "job"),
        ],
      },
      { id: "follow", pin: [64, 146, 44], solids: [block([18, 122, 0], [84, 52, 6], { r: 6 }), ...briefcase([34, 134, 6], 50, 32)] },
    ],
    [
      [[38, 44, 0], [80, 44, 0], [80, 66, 0], [130, 66, 0], [130, 84, 0]],
      [[52, 74, 0], [80, 74, 0], [80, 66, 0], [130, 66, 0]],
      [[166, 110, 0], [166, 148, 0], [102, 148, 0]],
    ],
  ),
  /** A desk of filters turns a wall of postings into a few. */
  jobs: scene(
    [
      {
        id: "filters", pin: [60, 134, 26],
        solids: [block([16, 100, 0], [96, 74, 8], { r: 8, tone: "tint" }), ...slider([26, 110, 8], 76, 0.7, true), ...slider([26, 130, 8], 76, 0.25), ...slider([26, 150, 8], 76, 0.5)],
      },
      {
        id: "results", pin: [80, 30, 118],
        solids: [
          ...screen([18, 24, 0], 132, 116),
          posting([26, 33, 10], 54, 38, "wall"), posting([86, 33, 10], 54, 38, "wall"),
          posting([26, 33, 54], 54, 38, "wall", true), posting([86, 33, 54], 54, 38, "wall"),
        ],
      },
      { id: "origin", pin: [184, 120, 80], solids: [...mast([170, 34, 0], 52, true), ...mast([176, 78, 0], 34), ...papers([150, 122, 0], 50, 48, 2, 2)] },
    ],
    [[[112, 136, 0], [132, 136, 0], [132, 60, 0], [170, 60, 0]]],
  ),
  /** Chosen postings in a rack, the closed one lying apart. */
  saved: scene([
    {
      id: "kept", pin: [78, 60, 74],
      solids: [
        block([18, 30, 0], [130, 62, 8], { r: 6, tone: "tint" }),
        posting([28, 38, 8], 104, 58, "rack"), posting([32, 54, 8], 104, 46, "rack", true), posting([36, 70, 8], 104, 34, "rack"),
      ],
    },
    { id: "next", pin: [184, 66, 60], solids: briefcase([160, 48, 0], 50, 40) },
    { id: "closed", pin: [70, 142, 12], solids: papers([36, 118, 0], 76, 52, 1, 2) },
  ]),
  /** A bell that rings at the hour the person chose and sends word. */
  alerts: scene(
    [
      { id: "rule", pin: [52, 44, 88], solids: [...lens([20, 36, 0], 56)] },
      { id: "bell", pin: [122, 62, 108], float: 2.5, solids: bell([88, 60, 6], 68) },
      { id: "hour", pin: [186, 36, 60], solids: [clock([160, 28, 0], 50)] },
      { id: "word", pin: [130, 150, 42], solids: [envelope([84, 140, 0], 58, 38, true), envelope([96, 156, 0], 58, 38), ...phone([172, 124, 0], 32, 62)] },
    ],
    [[[48, 44, 0], [48, 100, 0], [122, 100, 0], [122, 140, 0]], [[122, 100, 0], [186, 100, 0], [186, 124, 0]]],
  ),
  /** Lanes from saved to offer; cards are pushed along them. */
  tracker: scene(
    [
      {
        id: "lanes", pin: [76, 58, 18],
        solids: [
          ...[0, 1, 2].map((lane) => block([16 + lane * 48, 22, 0], [42, 118, 5], { r: 6, tone: "tint" })),
          ...[[0, 0], [0, 1], [0, 2], [1, 0], [1, 1], [2, 0]].map(([lane = 0, row = 0], i) => block([21 + lane * 48, 29 + row * 34, 5], [32, 26, 7], { key: true, on: i === 4, tone: "paper", marks: [{ line: [[6, 9], [25, 9]], bold: true }, { line: [[6, 16], [18, 16]] }] })),
        ],
      },
      { id: "meeting", pin: [184, 44, 54], solids: [...person([164, 26, 0]), ...person([186, 54, 0], 1, true)] },
      { id: "offer", pin: [190, 112, 84], solids: flag([168, 104, 0], 66, true) },
      { id: "reminder", pin: [60, 162, 40], solids: [clock([36, 158, 0], 36), envelope([88, 160, 0], 44, 28)] },
    ],
    [[[37, 144, 0], [85, 144, 0], [133, 144, 0], [160, 144, 0], [177, 122, 0]]],
  ),
  /** Who publishes, who proves that it is theirs, and the way out. */
  sources: scene(
    [
      { id: "list", pin: [44, 46, 92], solids: [...mast([14, 20, 0], 64), ...mast([48, 34, 0], 46, true), ...mast([18, 64, 0], 30)] },
      { id: "owner", pin: [128, 52, 88], solids: [...shield([100, 50, 0], 60, 76), ...person([108, 78, 0], 0.95)] },
      { id: "leave", pin: [186, 116, 78], solids: door([152, 104, 0], 52, 80) },
      { id: "proof", pin: [60, 146, 16], solids: papers([28, 120, 0], 72, 50, 3, 2) },
    ],
    [[[64, 116, 0], [64, 104, 0], [130, 104, 0]]],
  ),
  /** Reported postings pile up; a person looks and stamps. */
  review: scene(
    [
      { id: "queue", pin: [52, 58, 40], solids: [...papers([18, 28, 0], 74, 60, 5, 3)] },
      { id: "look", pin: [134, 30, 104], float: 2, solids: lens([108, 28, 0], 60) },
      { id: "decide", pin: [154, 116, 58], solids: [block([116, 92, 0], [80, 60, 6], { r: 6 }), ...stamp([136, 104, 6], 34)] },
      { id: "report", pin: [56, 140, 62], float: 2, solids: bubble([22, 138, 4], 72, 52, 2, "tint") },
    ],
    [[[92, 58, 0], [104, 58, 0], [104, 122, 0], [116, 122, 0]]],
  ),
  /** What Jaryan knows about the person, and the switches over it. */
  account: scene([
    { id: "choices", pin: [66, 52, 24], solids: [block([18, 24, 0], [104, 82, 8], { r: 8, tone: "tint" }), ...slider([30, 34, 8], 80, 0.8, true), ...slider([30, 57, 8], 80, 0.2), ...slider([30, 80, 8], 80, 0.6, true)] },
    { id: "privacy", pin: [172, 44, 84], solids: shield([144, 38, 0], 58, 74) },
    { id: "copy", pin: [82, 146, 18], solids: papers([44, 122, 0], 74, 50, 3, 2) },
  ]),
} satisfies Record<string, Scene>;

export type SceneName = keyof typeof scenes;
