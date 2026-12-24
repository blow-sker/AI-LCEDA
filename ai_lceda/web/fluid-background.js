(() => {
  const canvas = document.getElementById("fluid-background");
  if (!canvas) return;
  const context = canvas.getContext("2d", { alpha: false });
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const heroVideo = document.getElementById("hero-background");

  const blobs = [
    { x: 0.18, y: 0.42, radius: 0.44, color: [25, 126, 214], speed: 0.00011, phase: 0.2 },
    { x: 0.72, y: 0.28, radius: 0.48, color: [78, 75, 193], speed: 0.00009, phase: 2.1 },
    { x: 0.56, y: 0.76, radius: 0.38, color: [20, 164, 162], speed: 0.00013, phase: 4.3 },
    { x: 0.9, y: 0.62, radius: 0.3, color: [131, 62, 150], speed: 0.00007, phase: 1.4 },
  ];

  const traces = [
    [[0.01, 0.72], [0.18, 0.72], [0.24, 0.65], [0.42, 0.65], [0.47, 0.58], [0.65, 0.58]],
    [[0.08, 0.24], [0.22, 0.24], [0.28, 0.31], [0.43, 0.31], [0.5, 0.37], [0.72, 0.37], [0.77, 0.3], [0.96, 0.3]],
    [[0.31, 0.92], [0.31, 0.79], [0.39, 0.71], [0.39, 0.53], [0.47, 0.45], [0.47, 0.18]],
    [[0.63, 0.9], [0.63, 0.75], [0.7, 0.68], [0.7, 0.5], [0.78, 0.42], [0.78, 0.1]],
  ];

  let width = 0;
  let height = 0;
  let dpr = 1;
  let running = false;
  let animationFrame = 0;

  function resize() {
    dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    width = window.innerWidth;
    height = window.innerHeight;
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    context.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function drawBlob(blob, time) {
    const driftX = Math.sin(time * blob.speed + blob.phase) * 0.09;
    const driftY = Math.cos(time * blob.speed * 0.83 + blob.phase) * 0.08;
    const x = (blob.x + driftX) * width;
    const y = (blob.y + driftY) * height;
    const radius = Math.max(width, height) * blob.radius;
    const gradient = context.createRadialGradient(x, y, 0, x, y, radius);
    const [r, g, b] = blob.color;
    gradient.addColorStop(0, `rgba(${r}, ${g}, ${b}, 0.54)`);
    gradient.addColorStop(0.36, `rgba(${r}, ${g}, ${b}, 0.23)`);
    gradient.addColorStop(1, `rgba(${r}, ${g}, ${b}, 0)`);
    context.fillStyle = gradient;
    context.fillRect(x - radius, y - radius, radius * 2, radius * 2);
  }

  function drawRibbons(time) {
    const ribbons = [
      { y: 0.43, amp: 0.11, phase: 0.2, a: [66, 185, 255], b: [85, 226, 210] },
      { y: 0.58, amp: 0.08, phase: 1.9, a: [151, 116, 255], b: [66, 153, 255] },
      { y: 0.31, amp: 0.06, phase: 3.4, a: [46, 126, 208], b: [116, 83, 220] },
    ];

    context.globalCompositeOperation = "screen";
    ribbons.forEach((ribbon, index) => {
      const shift = Math.sin(time * 0.00012 + ribbon.phase) * height * 0.035;
      const base = ribbon.y * height + shift;
      const amplitude = ribbon.amp * height;
      const gradient = context.createLinearGradient(0, 0, width, 0);
      gradient.addColorStop(0, `rgba(${ribbon.a.join(",")}, 0)`);
      gradient.addColorStop(0.22, `rgba(${ribbon.a.join(",")}, 0.2)`);
      gradient.addColorStop(0.58, `rgba(${ribbon.b.join(",")}, 0.32)`);
      gradient.addColorStop(0.84, `rgba(${ribbon.b.join(",")}, 0.12)`);
      gradient.addColorStop(1, `rgba(${ribbon.b.join(",")}, 0)`);

      context.lineCap = "round";
      context.strokeStyle = gradient;
      context.globalAlpha = index === 0 ? 0.95 : 0.72;
      context.lineWidth = 28;
      context.beginPath();
      context.moveTo(-width * 0.08, base + Math.sin(time * 0.0003 + ribbon.phase) * amplitude);
      context.bezierCurveTo(
        width * 0.2,
        base - amplitude,
        width * 0.34,
        base + amplitude * 0.8,
        width * 0.52,
        base + Math.cos(time * 0.00024 + ribbon.phase) * amplitude * 0.55
      );
      context.bezierCurveTo(
        width * 0.7,
        base - amplitude * 0.72,
        width * 0.82,
        base + amplitude * 0.5,
        width * 1.08,
        base - amplitude * 0.34
      );
      context.stroke();

      context.globalAlpha = 0.72;
      context.lineWidth = 1.2;
      context.strokeStyle = gradient;
      context.stroke();
    });
    context.globalAlpha = 1;
  }

  function drawTraces(time) {
    context.lineWidth = 1;
    context.strokeStyle = "rgba(101, 184, 255, 0.075)";
    traces.forEach((trace) => {
      context.beginPath();
      trace.forEach(([x, y], index) => {
        const px = x * width;
        const py = y * height;
        if (index === 0) context.moveTo(px, py);
        else context.lineTo(px, py);
      });
      context.stroke();
    });

    if (reducedMotion) return;
    traces.forEach((trace, traceIndex) => {
      const progress = ((time * 0.000055 + traceIndex * 0.19) % 1);
      const segmentFloat = progress * (trace.length - 1);
      const segment = Math.min(Math.floor(segmentFloat), trace.length - 2);
      const local = segmentFloat - segment;
      const [x1, y1] = trace[segment];
      const [x2, y2] = trace[segment + 1];
      const x = (x1 + (x2 - x1) * local) * width;
      const y = (y1 + (y2 - y1) * local) * height;
      const glow = context.createRadialGradient(x, y, 0, x, y, 16);
      glow.addColorStop(0, "rgba(112, 222, 255, 0.9)");
      glow.addColorStop(1, "rgba(70, 173, 255, 0)");
      context.fillStyle = glow;
      context.fillRect(x - 16, y - 16, 32, 32);
    });
  }

  function draw(time = 0) {
    context.setTransform(dpr, 0, 0, dpr, 0, 0);
    context.fillStyle = "#03070d";
    context.fillRect(0, 0, width, height);
    context.globalCompositeOperation = "screen";
    blobs.forEach((blob) => drawBlob(blob, time));
    drawRibbons(time);
    context.globalCompositeOperation = "source-over";
    drawTraces(time);
  }

  function frame(time) {
    if (!running) return;
    draw(time);
    animationFrame = window.requestAnimationFrame(frame);
  }

  function stopCanvas() {
    running = false;
    window.cancelAnimationFrame(animationFrame);
    canvas.hidden = true;
  }

  function startCanvas() {
    if (running || reducedMotion) return;
    canvas.hidden = false;
    running = true;
    animationFrame = window.requestAnimationFrame(frame);
  }

  resize();
  draw(0);
  window.addEventListener("resize", () => {
    resize();
    draw(0);
  });

  if (heroVideo) {
    if (reducedMotion) {
      stopCanvas();
      heroVideo.pause();
    } else {
      heroVideo.addEventListener("playing", stopCanvas, { once: true });
      heroVideo.addEventListener(
        "error",
        () => {
          heroVideo.hidden = true;
          startCanvas();
        },
        { once: true },
      );
      const playAttempt = heroVideo.play();
      if (playAttempt) {
        playAttempt.catch(() => {
          heroVideo.hidden = true;
          startCanvas();
        });
      }
      if (!heroVideo.paused && heroVideo.readyState >= 2) stopCanvas();
    }
  } else {
    startCanvas();
  }
})();
