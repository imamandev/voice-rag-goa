/**
 * Ultra-Sleek Interactive Tech Cyber-Fluid Canvas Engine
 * Hacker House Goa 2026
 * Features:
 * - Fluid Chromatic Aurora Wave Ribbons & Ambient Vector Flow Field
 * - Interactive Magnetic Cursor Swirl & Particle Acceleration
 * - Glowing Multi-Color Neural Constellation Grid
 * - Click & Tap Radiant Shockwave Waves
 * - Kinetic Trail Particles on Cursor Velocity
 * - Smooth Lerp Holographic Spotlight
 */

(function () {
  'use strict';

  const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const canvas = document.getElementById('techBackgroundCanvas');
  const spotlight = document.getElementById('cursorSpotlight');
  if (!canvas) return;

  const ctx = canvas.getContext('2d');
  let width = 0;
  let height = 0;
  let dpr = 1;
  let animationFrameId = null;
  let isTabActive = true;

  // Vivid Tech Palette (Emerald, Cyan, Goa Gold, Hot Pink, Violet)
  const PALETTE = [
    { r: 16, g: 185, b: 129 },   // Neon Emerald
    { r: 6, g: 182, b: 212 },    // Cyber Cyan
    { r: 245, g: 184, b: 0 },    // Sunset Gold
    { r: 255, g: 42, b: 133 },   // Hot Pink
    { r: 168, g: 85, b: 247 },   // Electric Purple
    { r: 56, g: 189, b: 248 },   // Sky Blue
  ];

  // Mouse State with Physics Tracking
  const mouse = {
    x: -1000,
    y: -1000,
    lerpX: -1000,
    lerpY: -1000,
    vx: 0,
    vy: 0,
    speed: 0,
    radius: 190,
    active: false,
  };

  let particles = [];
  const sparks = [];
  const ripples = [];
  const PARTICLE_DENSITY = 0.000085;

  class Particle {
    constructor(x, y) {
      this.x = x || Math.random() * width;
      this.y = y || Math.random() * height;
      this.baseX = this.x;
      this.baseY = this.y;

      const speed = prefersReducedMotion ? 0.2 : (0.4 + Math.random() * 0.55);
      const angle = Math.random() * Math.PI * 2;
      this.vx = Math.cos(angle) * speed;
      this.vy = Math.sin(angle) * speed;

      this.radius = 1.3 + Math.random() * 2.4;
      this.color = PALETTE[Math.floor(Math.random() * PALETTE.length)];
      this.alpha = 0.3 + Math.random() * 0.5;
      this.baseAlpha = this.alpha;
      this.pulseSpeed = 0.015 + Math.random() * 0.03;
      this.pulsePhase = Math.random() * Math.PI * 2;
      this.flowOffset = Math.random() * 100;
    }

    update(time) {
      // 1. Ambient Vector Flow Curves
      const flowAngle = (Math.cos(this.y * 0.0015 + time * 0.0005) + Math.sin(this.x * 0.0015 + time * 0.0005)) * Math.PI;
      const flowStrength = prefersReducedMotion ? 0.15 : 0.35;
      this.x += this.vx + Math.cos(flowAngle) * flowStrength;
      this.y += this.vy + Math.sin(flowAngle) * flowStrength;

      // Screen wrapping
      if (this.x < -40) this.x = width + 40;
      if (this.x > width + 40) this.x = -40;
      if (this.y < -40) this.y = height + 40;
      if (this.y > height + 40) this.y = -40;

      // Breathing glow pulse
      this.pulsePhase += this.pulseSpeed;
      this.alpha = this.baseAlpha + Math.sin(this.pulsePhase) * 0.2;

      // 2. Cursor Magnetic Vortex Physics
      if (mouse.active) {
        const dx = mouse.lerpX - this.x;
        const dy = mouse.lerpY - this.y;
        const dist = Math.hypot(dx, dy);

        if (dist < mouse.radius && dist > 0) {
          const force = (1 - dist / mouse.radius);
          const angle = Math.atan2(dy, dx);

          // Fluid push + orbital swirl
          const push = force * 6.5;
          const swirl = force * 4.0;
          this.x -= Math.cos(angle) * push - Math.sin(angle) * swirl;
          this.y -= Math.sin(angle) * push + Math.cos(angle) * swirl;
          this.alpha = Math.min(1, this.alpha + force * 0.6);
        }
      }

      // 3. Shockwave Ripple Displacements
      for (let i = 0; i < ripples.length; i++) {
        const rip = ripples[i];
        const rdx = this.x - rip.x;
        const rdy = this.y - rip.y;
        const rDist = Math.hypot(rdx, rdy);
        const waveDist = Math.abs(rDist - rip.radius);

        if (waveDist < 35) {
          const waveForce = (1 - waveDist / 35) * rip.strength;
          const rAngle = Math.atan2(rdy, rdx);
          this.x += Math.cos(rAngle) * waveForce * 5.0;
          this.y += Math.sin(rAngle) * waveForce * 5.0;
          this.alpha = Math.min(1, this.alpha + waveForce * 0.7);
        }
      }
    }

    draw(ctx) {
      ctx.beginPath();
      ctx.arc(this.x, this.y, this.radius, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(${this.color.r}, ${this.color.g}, ${this.color.b}, ${Math.max(0.12, this.alpha)})`;
      ctx.shadowColor = `rgba(${this.color.r}, ${this.color.g}, ${this.color.b}, 0.85)`;
      ctx.shadowBlur = this.radius * 4;
      ctx.fill();
      ctx.shadowBlur = 0;
    }
  }

  class Spark {
    constructor(x, y, vx, vy, color) {
      this.x = x;
      this.y = y;
      this.vx = vx * 0.4 + (Math.random() - 0.5) * 3;
      this.vy = vy * 0.4 + (Math.random() - 0.5) * 3;
      this.radius = 1.2 + Math.random() * 1.8;
      this.color = color || PALETTE[Math.floor(Math.random() * PALETTE.length)];
      this.life = 1.0;
      this.decay = 0.025 + Math.random() * 0.035;
    }

    update() {
      this.x += this.vx;
      this.y += this.vy;
      this.vx *= 0.94;
      this.vy *= 0.94;
      this.life -= this.decay;
    }

    draw(ctx) {
      if (this.life <= 0) return;
      ctx.beginPath();
      ctx.arc(this.x, this.y, this.radius * this.life, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(${this.color.r}, ${this.color.g}, ${this.color.b}, ${this.life})`;
      ctx.shadowColor = `rgba(${this.color.r}, ${this.color.g}, ${this.color.b}, 0.9)`;
      ctx.shadowBlur = 8;
      ctx.fill();
      ctx.shadowBlur = 0;
    }
  }

  class Ripple {
    constructor(x, y) {
      this.x = x;
      this.y = y;
      this.radius = 4;
      this.maxRadius = Math.min(width, height) * 0.5;
      this.speed = 5.0;
      this.strength = 1.0;
      this.color = PALETTE[Math.floor(Math.random() * PALETTE.length)];
    }

    update() {
      this.radius += this.speed;
      this.strength = Math.max(0, 1 - (this.radius / this.maxRadius));
    }

    draw(ctx) {
      if (this.strength <= 0) return;
      ctx.beginPath();
      ctx.arc(this.x, this.y, this.radius, 0, Math.PI * 2);
      ctx.strokeStyle = `rgba(${this.color.r}, ${this.color.g}, ${this.color.b}, ${this.strength * 0.4})`;
      ctx.lineWidth = 2.5 * this.strength;
      ctx.shadowColor = `rgba(${this.color.r}, ${this.color.g}, ${this.color.b}, 0.7)`;
      ctx.shadowBlur = 14;
      ctx.stroke();
      ctx.shadowBlur = 0;
    }
  }

  function resizeCanvas() {
    dpr = window.devicePixelRatio || 1;
    width = window.innerWidth;
    height = window.innerHeight;

    canvas.width = width * dpr;
    canvas.height = height * dpr;
    canvas.style.width = width + 'px';
    canvas.style.height = height + 'px';
    ctx.scale(dpr, dpr);

    initParticles();
  }

  function initParticles() {
    const count = Math.max(50, Math.min(140, Math.floor(width * height * PARTICLE_DENSITY)));
    particles = [];
    for (let i = 0; i < count; i++) {
      particles.push(new Particle());
    }
  }

  // Draw Flowing Aurora Waves in Background
  function drawAuroraFlowWaves(time) {
    const waveCount = 3;
    for (let w = 0; w < waveCount; w++) {
      ctx.beginPath();
      const col = PALETTE[w % PALETTE.length];
      const yBase = height * (0.3 + w * 0.25);

      ctx.moveTo(0, yBase);
      for (let x = 0; x <= width; x += 40) {
        const yOffset = Math.sin(x * 0.002 + time * 0.0008 + w * 1.5) * 45 + Math.cos(x * 0.001 + time * 0.0005) * 30;
        ctx.lineTo(x, yBase + yOffset);
      }

      ctx.strokeStyle = `rgba(${col.r}, ${col.g}, ${col.b}, 0.04)`;
      ctx.lineWidth = 2.5;
      ctx.stroke();
    }
  }

  function drawConnections() {
    const maxDist = 120;
    const len = particles.length;

    for (let i = 0; i < len; i++) {
      const p1 = particles[i];
      for (let j = i + 1; j < len; j++) {
        const p2 = particles[j];
        const dx = p1.x - p2.x;
        const dy = p1.y - p2.y;
        const dist = Math.hypot(dx, dy);

        if (dist < maxDist) {
          const alpha = (1 - dist / maxDist) * 0.25 * Math.min(p1.alpha, p2.alpha);
          ctx.beginPath();
          ctx.moveTo(p1.x, p1.y);
          ctx.lineTo(p2.x, p2.y);

          const grad = ctx.createLinearGradient(p1.x, p1.y, p2.x, p2.y);
          grad.addColorStop(0, `rgba(${p1.color.r}, ${p1.color.g}, ${p1.color.b}, ${alpha})`);
          grad.addColorStop(1, `rgba(${p2.color.r}, ${p2.color.g}, ${p2.color.b}, ${alpha})`);

          ctx.strokeStyle = grad;
          ctx.lineWidth = 0.95;
          ctx.stroke();
        }
      }

      // Neural Beam to Cursor
      if (mouse.active) {
        const cdx = p1.x - mouse.lerpX;
        const cdy = p1.y - mouse.lerpY;
        const cDist = Math.hypot(cdx, cdy);
        if (cDist < mouse.radius * 0.95) {
          const cAlpha = (1 - cDist / (mouse.radius * 0.95)) * 0.5;
          ctx.beginPath();
          ctx.moveTo(p1.x, p1.y);
          ctx.lineTo(mouse.lerpX, mouse.lerpY);
          ctx.strokeStyle = `rgba(${p1.color.r}, ${p1.color.g}, ${p1.color.b}, ${cAlpha})`;
          ctx.lineWidth = 1.3;
          ctx.stroke();
        }
      }
    }
  }

  function animate(timestamp) {
    if (!isTabActive) return;

    // Smooth Cursor Lerp
    if (mouse.active) {
      mouse.lerpX += (mouse.x - mouse.lerpX) * 0.14;
      mouse.lerpY += (mouse.y - mouse.lerpY) * 0.14;

      // Cursor kinetic speed
      const curSpeed = Math.hypot(mouse.x - mouse.lerpX, mouse.y - mouse.lerpY);
      mouse.speed = curSpeed;

      // Spawn subtle kinetic sparks on active cursor movement
      if (curSpeed > 8 && Math.random() < 0.35) {
        sparks.push(new Spark(mouse.lerpX, mouse.lerpY, mouse.vx, mouse.vy));
      }

      if (spotlight) {
        spotlight.style.transform = `translate3d(${mouse.lerpX}px, ${mouse.lerpY}px, 0)`;
        spotlight.style.opacity = '1';
      }
    }

    ctx.clearRect(0, 0, width, height);

    // 1. Draw Aurora Flow Ribbons
    drawAuroraFlowWaves(timestamp);

    // 2. Update & Draw Particles
    for (let i = 0; i < particles.length; i++) {
      particles[i].update(timestamp);
      particles[i].draw(ctx);
    }

    // 3. Connect Constellation Lines
    drawConnections();

    // 4. Update & Draw Sparks
    for (let i = sparks.length - 1; i >= 0; i--) {
      sparks[i].update();
      sparks[i].draw(ctx);
      if (sparks[i].life <= 0) sparks.splice(i, 1);
    }

    // 5. Update & Draw Ripples
    for (let i = ripples.length - 1; i >= 0; i--) {
      ripples[i].update();
      ripples[i].draw(ctx);
      if (ripples[i].strength <= 0) ripples.splice(i, 1);
    }

    animationFrameId = requestAnimationFrame(animate);
  }

  // Event Listeners
  window.addEventListener('resize', () => {
    resizeCanvas();
  });

  window.addEventListener('mousemove', (e) => {
    mouse.active = true;
    const prevX = mouse.x;
    const prevY = mouse.y;
    mouse.x = e.clientX;
    mouse.y = e.clientY;
    mouse.vx = mouse.x - prevX;
    mouse.vy = mouse.y - prevY;

    if (mouse.lerpX === -1000) {
      mouse.lerpX = mouse.x;
      mouse.lerpY = mouse.y;
    }
  });

  window.addEventListener('mouseleave', () => {
    mouse.active = false;
    if (spotlight) spotlight.style.opacity = '0';
  });

  window.addEventListener('click', (e) => {
    ripples.push(new Ripple(e.clientX, e.clientY));
    for (let s = 0; s < 6; s++) {
      sparks.push(new Spark(e.clientX, e.clientY, (Math.random() - 0.5) * 8, (Math.random() - 0.5) * 8));
    }
  });

  window.addEventListener('touchmove', (e) => {
    if (e.touches.length > 0) {
      mouse.active = true;
      mouse.x = e.touches[0].clientX;
      mouse.y = e.touches[0].clientY;
      if (mouse.lerpX === -1000) {
        mouse.lerpX = mouse.x;
        mouse.lerpY = mouse.y;
      }
    }
  }, { passive: true });

  window.addEventListener('touchend', () => {
    mouse.active = false;
  });

  document.addEventListener('visibilitychange', () => {
    isTabActive = !document.hidden;
    if (isTabActive) {
      animationFrameId = requestAnimationFrame(animate);
    } else if (animationFrameId) {
      cancelAnimationFrame(animationFrameId);
    }
  });

  // =========================================================
  // Interactive 3D Perspective Card Tilt & Specular Shine
  // =========================================================
  function initCardInteractiveEffects() {
    const tiltTargets = document.querySelectorAll('.topic-card, .sugg-pill, .hero-avatar, .voice-modal-card');

    tiltTargets.forEach((card) => {
      card.addEventListener('mousemove', (e) => {
        const rect = card.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const y = e.clientY - rect.top;

        card.style.setProperty('--mouse-x', `${x}px`);
        card.style.setProperty('--mouse-y', `${y}px`);

        if (card.classList.contains('topic-card') || card.classList.contains('voice-modal-card')) {
          const centerX = rect.width / 2;
          const centerY = rect.height / 2;
          const rotateX = ((y - centerY) / centerY) * -6.5;
          const rotateY = ((x - centerX) / centerX) * 6.5;

          card.style.transform = `perspective(800px) rotateX(${rotateX.toFixed(2)}deg) rotateY(${rotateY.toFixed(2)}deg) translateZ(6px)`;
        }
      });

      card.addEventListener('mouseleave', () => {
        card.style.transform = '';
      });
    });
  }

  // Initialize
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
      resizeCanvas();
      animationFrameId = requestAnimationFrame(animate);
      initCardInteractiveEffects();
    });
  } else {
    resizeCanvas();
    animationFrameId = requestAnimationFrame(animate);
    initCardInteractiveEffects();
  }
})();
