export const CAUSTIC_VERT = `
attribute vec2 a_pos;
void main() { gl_Position = vec4(a_pos, 0.0, 1.0); }
`;

export const CAUSTIC_PRISM = `
precision mediump float;
uniform float u_time;
uniform vec2 u_res;
void main() {
  vec2 uv = gl_FragCoord.xy / u_res;
  float wave = sin((uv.x + uv.y) * 18.0 + u_time) * 0.5 + 0.5;
  float prism = sin(uv.x * 40.0 + u_time * 1.4) * cos(uv.y * 28.0 - u_time);
  vec3 color = vec3(0.15 + wave * 0.2, 0.45 + prism * 0.2, 0.7);
  gl_FragColor = vec4(color, 0.55);
}
`;

export const TIDE = `
precision mediump float;
uniform float u_time;
uniform vec2 u_res;
void main() {
  vec2 uv = gl_FragCoord.xy / u_res;
  float tide = sin(uv.x * 12.0 + u_time * 0.8) * 0.04;
  float band = smoothstep(0.42 + tide, 0.5 + tide, uv.y);
  vec3 color = mix(vec3(0.05, 0.09, 0.16), vec3(0.18, 0.55, 0.62), band);
  gl_FragColor = vec4(color, 0.7);
}
`;
