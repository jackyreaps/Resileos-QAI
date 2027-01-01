export type PadAction = "left" | "right" | "up" | "down" | "confirm" | "back" | "menu" | "search";

export type PadFrame = {
  x: number;
  y: number;
  actions: PadAction[];
};

const PREV = { buttons: [] as boolean[] };

export function readGamepad(pad = typeof navigator === "undefined" ? null : navigator.getGamepads?.()[0]): PadFrame {
  if (!pad) return { x: 0, y: 0, actions: [] };
  const x = Math.abs(pad.axes[0] || 0) > 0.25 ? pad.axes[0] : 0;
  const y = Math.abs(pad.axes[1] || 0) > 0.25 ? pad.axes[1] : 0;
  const pressed = pad.buttons.map((button) => button.pressed);
  const edge = (index: number) => pressed[index] && !PREV.buttons[index];
  const actions: PadAction[] = [];
  if (edge(14) || x < -0.6) actions.push("left");
  if (edge(15) || x > 0.6) actions.push("right");
  if (edge(12) || y < -0.6) actions.push("up");
  if (edge(13) || y > 0.6) actions.push("down");
  if (edge(0)) actions.push("confirm");
  if (edge(1)) actions.push("back");
  if (edge(9)) actions.push("menu");
  if (edge(8)) actions.push("search");
  PREV.buttons = pressed;
  return { x, y, actions };
}
