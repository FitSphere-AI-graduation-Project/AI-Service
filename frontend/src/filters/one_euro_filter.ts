/**
 * One-Euro filter for (x, y) keypoints — see docs/05 §4.
 * Casiez, Roussel, Vogel, CHI 2012. Adaptive smoothing: calm when still,
 * responsive when the body moves fast.
 */
export interface Vec2 {
  x: number;
  y: number;
}

export interface OneEuroConfig {
  fcMin: number;   // Hz — cut-off when still (strong smoothing)
  beta: number;    // response to speed
  dCutoff: number; // Hz — derivative cut-off
}

export const DEFAULT_ONE_EURO: OneEuroConfig = {
  fcMin: 1.0,
  beta: 0.007,
  dCutoff: 1.0,
};

class LowPass {
  private y: number | null = null;
  private s: number | null = null;

  constructor(private readonly alpha: (dt: number) => number) {}

  filter(x: number, dt: number): number {
    const a = this.alpha(dt);
    const y = this.y === null ? x : a * x + (1 - a) * this.y;
    this.y = y;
    return y;
  }

  get hasValue(): boolean {
    return this.y !== null;
  }
}

class OneEuroValue {
  private xFilter: LowPass;
  private dxFilter: LowPass;
  private lastRaw: number | null = null;
  private readonly beta: number;
  private readonly fcMin: number;

  constructor(private readonly cfg: OneEuroConfig) {
    const alpha = (cutoff: number) => (dt: number) => {
      const tau = 1 / (2 * Math.PI * cutoff);
      return 1 / (1 + tau / dt);
    };
    this.xFilter = new LowPass(alpha(cfg.fcMin));
    this.dxFilter = new LowPass(alpha(cfg.dCutoff));
    this.beta = cfg.beta;
    this.fcMin = cfg.fcMin;
  }

  filter(x: number, dt: number): number {
    const dx = this.lastRaw === null ? 0 : (x - this.lastRaw) / dt;
    this.lastRaw = x;
    const edx = this.dxFilter.filter(dx, dt);
    const cutoff = this.fcMin + this.beta * Math.abs(edx);
    const tau = 1 / (2 * Math.PI * cutoff);
    const alpha = 1 / (1 + tau / dt);
    return this.xFilter.filter(x, dt);
  }
}

export class OneEuroPointFilter {
  private fx: OneEuroValue;
  private fy: OneEuroValue;

  constructor(private readonly cfg: OneEuroConfig = DEFAULT_ONE_EURO) {
    this.fx = new OneEuroValue(cfg);
    this.fy = new OneEuroValue(cfg);
  }

  /** dt in seconds (e.g. 1/30) */
  filter(p: Vec2, dt: number): Vec2 {
    return { x: this.fx.filter(p.x, dt), y: this.fy.filter(p.y, dt) };
  }
}

/** Filter a whole landmark array with one filter instance per point. */
export class OneEuroLandmarkFilter {
  private filters = new Map<string, OneEuroPointFilter>();

  constructor(private readonly cfg: OneEuroConfig = DEFAULT_ONE_EURO) {}

  filter(name: string, p: Vec2, dt: number): Vec2 {
    let f = this.filters.get(name);
    if (!f) {
      f = new OneEuroPointFilter(this.cfg);
      this.filters.set(name, f);
    }
    return f.filter(p, dt);
  }

  reset(): void {
    this.filters.clear();
  }
}
