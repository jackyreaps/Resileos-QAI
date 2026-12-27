/* Shared upload reading for chat and Studio. Everything happens in the
 * browser: pictures and clips are shrunk to small pixel grids, text files
 * are read as text. The server perceives these grids and text; it never
 * receives the original file unless you save it to Files. */
(function () {
  "use strict";
  var MAX_SIDE = 48;
  var MAX_FRAMES = 12;
  var MAX_TEXT = 20000;
  var MAX_BYTES = 10 * 1024 * 1024;
  var TEXT_EXT = /\.(txt|md|markdown|csv|json|py|lean|tex|log|yaml|yml|toml|js|mjs|cjs|ts|tsx|jsx|css|html|htm|xml|rs|go|java|c|cc|cpp|h|hpp|rb|php|sh|bash|zsh|sql|r|kt|swift|scala|lua|cs|ini|cfg)$/i;

  function kindOf(file) {
    var name = String(file.name || "");
    if (/\.rslz$/i.test(name)) return "rslz";
    if (/\.lean$/i.test(name)) return "lean";
    if (/\.pdf$/i.test(name) || file.type === "application/pdf") return "pdf";
    if (/^image\//.test(file.type)) return "image";
    if (/^video\//.test(file.type)) return "clip";
    if (/^text\//.test(file.type) || TEXT_EXT.test(name) || file.type === "application/json" || file.type === "application/javascript") return "text";
    return "file";
  }

  function latin1(buf) {
    var u8 = buf instanceof Uint8Array ? buf : new Uint8Array(buf);
    var out = "";
    for (var i = 0; i < u8.length; i++) out += String.fromCharCode(u8[i]);
    return out;
  }

  function unescapePdf(str) {
    return String(str || "").replace(/\\([nrtbf()\\]|[0-7]{1,3})/g, function (_, g) {
      if (g === "n") return "\n";
      if (g === "r") return "\r";
      if (g === "t") return "\t";
      if (g === "b") return "\b";
      if (g === "f") return "\f";
      if (/^[0-7]{1,3}$/.test(g)) return String.fromCharCode(parseInt(g, 8));
      return g;
    });
  }

  function textFromPdfContent(src) {
    var bits = [];
    var tj = /\((?:\\.|[^\\)])*\)\s*Tj/g;
    var match;
    while ((match = tj.exec(src))) {
      bits.push(unescapePdf(match[0].replace(/\)\s*Tj$/, "").slice(1)));
    }
    var arr = /\[(.*?)\]\s*TJ/g;
    while ((match = arr.exec(src))) {
      var inner = match[1];
      var part = /\((?:\\.|[^\\)])*\)/g;
      var piece;
      while ((piece = part.exec(inner))) bits.push(unescapePdf(piece[0].slice(1, -1)));
    }
    return bits.join(" ").replace(/[ \t]+\n/g, "\n").replace(/\s+/g, " ").trim();
  }

  async function inflatePdf(bytes) {
    if (typeof DecompressionStream !== "function") return bytes;
    var kinds = ["deflate", "deflate-raw"];
    for (var i = 0; i < kinds.length; i++) {
      try {
        var stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream(kinds[i]));
        return new Uint8Array(await new Response(stream).arrayBuffer());
      } catch (err) { /* try the next wrapper */ }
    }
    return bytes;
  }

  async function extractPdfText(file) {
    var buf = await file.arrayBuffer();
    var raw = latin1(buf);
    if (raw.slice(0, 5) !== "%PDF-") throw new Error("That file doesn't look like a PDF.");
    var chunks = [raw];
    var streamRe = /stream\r?\n([\s\S]*?)endstream/g;
    var found;
    while ((found = streamRe.exec(raw))) {
      var body = found[1].replace(/^\r?\n/, "").replace(/\r?\n$/, "");
      var bytes = new Uint8Array(body.length);
      for (var i = 0; i < body.length; i++) bytes[i] = body.charCodeAt(i) & 255;
      chunks.push(latin1(await inflatePdf(bytes)));
    }
    var fromStreams = chunks.slice(1).map(textFromPdfContent).filter(Boolean);
    if (fromStreams.length) return fromStreams.join("\n").trim();
    return textFromPdfContent(raw);
  }

  function size(w, h, side) {
    var scale = (side || MAX_SIDE) / Math.max(w, h, 1);
    if (scale > 1) scale = 1;
    return { w: Math.max(4, Math.round(w * scale)), h: Math.max(4, Math.round(h * scale)) };
  }

  function grid(source, sw, sh, dims) {
    var canvas = document.createElement("canvas");
    canvas.width = dims.w;
    canvas.height = dims.h;
    var ctx = canvas.getContext("2d", { willReadFrequently: true });
    var target = dims.w / dims.h;
    var cw = sw, ch = sh;
    if (sw / sh > target) cw = sh * target; else ch = sw / target;
    ctx.drawImage(source, (sw - cw) / 2, (sh - ch) / 2, cw, ch, 0, 0, dims.w, dims.h);
    var data = ctx.getImageData(0, 0, dims.w, dims.h).data;
    var rgb = [], gray = [];
    for (var y = 0; y < dims.h; y++) {
      var row = [], grow = [];
      for (var x = 0; x < dims.w; x++) {
        var i = (y * dims.w + x) * 4;
        var r = data[i] / 255, g = data[i + 1] / 255, b = data[i + 2] / 255;
        row.push([Math.round(r * 1000) / 1000, Math.round(g * 1000) / 1000, Math.round(b * 1000) / 1000]);
        grow.push(Math.round((0.299 * r + 0.587 * g + 0.114 * b) * 1000) / 1000);
      }
      rgb.push(row);
      gray.push(grow);
    }
    return { rgb: rgb, gray: gray };
  }

  function thumb(source, sw, sh) {
    var dims = size(sw, sh, 160);
    var canvas = document.createElement("canvas");
    canvas.width = dims.w;
    canvas.height = dims.h;
    canvas.getContext("2d").drawImage(source, 0, 0, dims.w, dims.h);
    try { return canvas.toDataURL("image/jpeg", 0.8); } catch (err) { return ""; }
  }

  function loadImage(blob) {
    return new Promise(function (resolve, reject) {
      var url = URL.createObjectURL(blob);
      var img = new Image();
      img.onload = function () { resolve({ img: img, url: url }); };
      img.onerror = function () { URL.revokeObjectURL(url); reject(new Error("That picture couldn't be opened.")); };
      img.src = url;
    });
  }

  async function readImage(file, side, dims) {
    var loaded = await loadImage(file);
    var w = loaded.img.naturalWidth, h = loaded.img.naturalHeight;
    var g = grid(loaded.img, w, h, dims || size(w, h, side));
    var out = { rgb: g.rgb, gray: g.gray, thumb: thumb(loaded.img, w, h), width: w, height: h };
    URL.revokeObjectURL(loaded.url);
    out.dims = dims || size(w, h, side);
    return out;
  }

  function readVideo(file, side) {
    return new Promise(function (resolve, reject) {
      var url = URL.createObjectURL(file);
      var video = document.createElement("video");
      video.muted = true;
      video.playsInline = true;
      video.preload = "auto";
      var rgb = [], gray = [], times = [], dims = null, poster = "";
      function fail() { URL.revokeObjectURL(url); reject(new Error("That video couldn't be read in this browser.")); }
      function next() {
        if (!times.length) {
          URL.revokeObjectURL(url);
          resolve({ rgb: rgb, gray: gray, thumb: poster, duration: video.duration });
          return;
        }
        video.currentTime = times.shift();
      }
      video.addEventListener("error", fail);
      video.addEventListener("loadedmetadata", function () {
        var duration = isFinite(video.duration) ? video.duration : 0;
        if (!duration || !video.videoWidth) { fail(); return; }
        dims = size(video.videoWidth, video.videoHeight, side || 40);
        var count = Math.min(MAX_FRAMES, Math.max(2, Math.round(duration * 3)));
        for (var i = 0; i < count; i++) times.push((duration * (i + 0.5)) / count);
        next();
      });
      video.addEventListener("seeked", function () {
        var g = grid(video, video.videoWidth, video.videoHeight, dims);
        rgb.push(g.rgb);
        gray.push(g.gray);
        if (!poster) poster = thumb(video, video.videoWidth, video.videoHeight);
        next();
      });
      video.src = url;
    });
  }

  /* One attachment ready for /api/session/v1/assist. */
  async function prepare(file) {
    var kind = kindOf(file);
    var base = { name: String(file.name || "file").slice(0, 200), type: file.type || "", size: file.size || 0, kind: kind };
    if ((file.size || 0) > MAX_BYTES) {
      throw new Error("That file is larger than 10 MB. Try a smaller file.");
    }
    if (kind === "rslz") {
      throw new Error("Drop a .rslz file to load memory after you sign in.");
    }
    if (kind === "image") {
      var img = await readImage(file);
      return Object.assign(base, { matrix: img.rgb, gray: img.gray, thumb: img.thumb });
    }
    if (kind === "clip") {
      var clip = await readVideo(file);
      return Object.assign(base, { frames: clip.rgb, grayFrames: clip.gray, thumb: clip.thumb });
    }
    if (kind === "pdf") {
      var pdfText = await extractPdfText(file);
      if (!pdfText) throw new Error("This PDF has no extractable text. Paste the text, or try a text file.");
      return Object.assign(base, {
        kind: "text",
        text: pdfText.slice(0, MAX_TEXT),
        truncated: pdfText.length > MAX_TEXT,
        extracted_from: "pdf",
      });
    }
    if (kind === "text" || kind === "lean") {
      var text = await file.text();
      if (text.length > MAX_TEXT) {
        return Object.assign(base, { text: text.slice(0, MAX_TEXT), truncated: true });
      }
      return Object.assign(base, { text: text, truncated: false });
    }
    throw new Error("I can't read this file type. Drop a text, Markdown, CSV, JSON, code, or PDF file, or a picture or short clip.");
  }

  /* What the server needs, without browser-only fields. */
  function wire(att) {
    var out = { name: att.name, type: att.type, size: att.size, kind: att.kind };
    if (att.file_id) out.file_id = att.file_id;
    if (att.matrix) out.matrix = att.matrix;
    if (att.frames) out.frames = att.frames;
    if (typeof att.text === "string") out.text = att.text;
    return out;
  }

  /* Draw one frame (HxW gray or HxWx3 color, values 0..1) onto a canvas. */
  function drawFrame(canvas, frame, lo, hi) {
    var h = frame.length, w = frame[0].length;
    var color = Array.isArray(frame[0][0]);
    var small = document.createElement("canvas");
    small.width = w;
    small.height = h;
    var sctx = small.getContext("2d");
    var img = sctx.createImageData(w, h);
    var a = color ? 0 : (lo === undefined ? 0 : lo);
    var span = color ? 1 : ((hi === undefined ? 1 : hi) - a) || 1;
    for (var y = 0; y < h; y++) {
      for (var x = 0; x < w; x++) {
        var k = (y * w + x) * 4;
        var px = frame[y][x];
        for (var c = 0; c < 3; c++) {
          var v = color ? Number(px[c]) : Number(px);
          img.data[k + c] = Math.max(0, Math.min(255, Math.round(((v - a) / span) * 255)));
        }
        img.data[k + 3] = 255;
      }
    }
    sctx.putImageData(img, 0, 0);
    var ctx = canvas.getContext("2d");
    ctx.imageSmoothingEnabled = true;
    ctx.drawImage(small, 0, 0, canvas.width, canvas.height);
  }

  /* All frames side by side as one PNG blob. */
  function filmstrip(frames, scale) {
    var s = scale || 4;
    var w = frames[0][0].length * s, h = frames[0].length * s;
    var canvas = document.createElement("canvas");
    canvas.width = w * frames.length;
    canvas.height = h;
    var ctx = canvas.getContext("2d");
    frames.forEach(function (frame, i) {
      var c = document.createElement("canvas");
      c.width = w; c.height = h;
      drawFrame(c, frame);
      ctx.drawImage(c, i * w, 0);
    });
    return new Promise(function (resolve) { canvas.toBlob(resolve, "image/png"); });
  }

  /* Hand an attachment to Studio ("make a clip / variation from this"). */
  function handoff(att, type) {
    var payload = { type: type || (att.kind === "clip" ? "clip" : "image"), name: att.name, thumb: att.thumb || "" };
    if (att.grayFrames) payload.frames = att.grayFrames;
    else if (att.gray) payload.frames = [att.gray];
    // Color copies, so Studio can expand the picture's chroma code.
    if (att.matrix) payload.rgb = [att.matrix];
    else if (Array.isArray(att.frames)) payload.rgb = att.frames;
    if (att.prompt) payload.prompt = att.prompt;
    try { sessionStorage.setItem("resileos_studio_handoff", JSON.stringify(payload)); } catch (err) { return false; }
    return true;
  }

  function takeHandoff() {
    try {
      var raw = sessionStorage.getItem("resileos_studio_handoff");
      sessionStorage.removeItem("resileos_studio_handoff");
      return raw ? JSON.parse(raw) : null;
    } catch (err) { return null; }
  }

  /* Fetch one of your saved files and turn it into a File object. */
  async function fromSavedFile(id, name, csrf) {
    var res = await fetch("/api/session/v1/files/" + encodeURIComponent(id), { credentials: "same-origin" });
    if (!res.ok) throw new Error("That file couldn't be opened.");
    var blob = await res.blob();
    var file = new File([blob], name || "file", { type: (blob.type || "").split(";")[0] });
    return file;
  }

  async function saveToFiles(file, csrf) {
    var form = new FormData();
    form.append("file", file, file.name);
    var headers = {};
    if (csrf) headers["x-csrf-token"] = csrf;
    var res = await fetch("/api/session/v1/files", { method: "POST", credentials: "same-origin", headers: headers, body: form });
    var data = await res.json().catch(function () { return {}; });
    if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Couldn't save that file.");
    return data;
  }

  window.ResileosMedia = {
    kindOf: kindOf,
    prepare: prepare,
    extractPdfText: extractPdfText,
    MAX_BYTES: MAX_BYTES,
    MAX_TEXT: MAX_TEXT,
    wire: wire,
    readImage: readImage,
    readVideo: readVideo,
    handoff: handoff,
    drawFrame: drawFrame,
    filmstrip: filmstrip,
    takeHandoff: takeHandoff,
    fromSavedFile: fromSavedFile,
    saveToFiles: saveToFiles,
    MAX_FRAMES: MAX_FRAMES,
  };
})();
