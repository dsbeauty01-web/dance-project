/* beta/freeze2/hold.js — judges ONE freeze hold. Pure (no DOM/audio) → tested in Node.
   Uses the calibrated motion energy from judges.js (per-second, fps-independent, teleports rejected).
   Result: 'held' | 'almost' | 'missed' | 'noshow'. Written by the architect. */

export class Hold {
  /* J = createJudges(tune) instance · t0 = the music-stop time (s) · dur = hold length (s) · T = tune */
  constructor(J, t0, dur, T){
    this.J = J; this.t0 = t0; this.dur = dur; this.T = T;
    this.graceEnd = t0 + T.stopGraceS;              // a real child needs ~0.6s to STOP after the music cuts
    this.moveSince = null; this.brokeAt = null; this.seen = 0; this.frames = 0; this.result = null; this.maxE = 0;
    this.tightSince = null; this.tightAt = null; this.edgeHit = null; this.e0 = J.st.edges || 0;
  }
  feed(k, t){
    if (this.result) return this.result;
    this.frames++;
    if (this.J.sw(k)) this.seen++;
    if (t >= this.graceEnd && this.J.sw(k)){
      this.maxE = Math.max(this.maxE, this.J.st.energy);
      if (!this.trace) { this.trace = []; this.traceAt = -1; }                 // 2026-11-30: the energy at ~10 Hz, logged per hold (a replay without the video)
      if (t - this.traceAt >= 0.1){ this.traceAt = t; this.trace.push(+this.J.st.energy.toFixed(2)); }
      const moving = this.J.st.energy > this.J.st.thr.move;       // a clear movement, not a fidget
      if (moving){ this.moveSince ??= t; if (!this.brokeAt && t - this.moveSince >= this.T.breakHoldS) this.brokeAt = this.moveSince; }
      else this.moveSince = null;
      /* 2026-11-30 GRADED: over the tight (gold) line for the same breakHoldS, or an elbow/wrist that came or went after the
         grace (judges.js EDGE) = not gold. Under the old line it is SILVER, never a miss (never-negative, a wobbling child) */
      /* the energy filter still carries the dance for a few frames after the grace (3.8 -> 0.45 takes ~0.5 s at 15 fps): the
         gold line counts only once the energy has been under it after the grace, or T.tightSettleS after the grace at most */
      const tight = this.J.st.thr.tight ?? this.J.st.thr.move;
      if (!this.tightArmed && (this.J.st.energy <= tight || t >= this.graceEnd + (this.T.tightSettleS ?? 0))) this.tightArmed = true;
      if (this.tightArmed && this.J.st.energy > tight){ this.tightSince ??= t; if (this.tightAt == null && t - this.tightSince >= this.T.breakHoldS) this.tightAt = this.tightSince; }
      else this.tightSince = null;
      if (this.edgeHit == null && (this.J.st.edges || 0) > this.e0 && this.J.st.edgeAt >= this.graceEnd) this.edgeHit = this.J.st.edgeAt;
    }
    if (t < this.graceEnd) this.e0 = this.J.st.edges || 0;            // a hand that leaves the frame while the child strikes the pose is settling, not moving
    if (t >= this.t0 + this.dur) return this.finish();
    return null;
  }
  finish(){
    if (this.result) return this.result;
    if (this.frames === 0 || this.seen / this.frames < this.T.seenMin) return (this.result = 'noshow');   // out of frame: never judged
    if (!this.brokeAt){ if (this.tightAt != null || this.edgeHit != null){ this.silverWhy = this.tightAt != null ? 'over the gold line' : 'a hand came or went'; return (this.result = 'almost'); }
      return (this.result = 'held'); }
    const into = (this.brokeAt - this.t0) / this.dur;
    return (this.result = into >= this.T.almostFrom ? 'almost' : 'missed');
  }
  /* how sure the judge is (0..1) — drives praise specificity (Stage.praise): high = fully seen and clearly still */
  confidence(){
    const seen = this.frames ? this.seen / this.frames : 0;
    if (this.result === 'noshow' || seen < this.T.seenMin) return 0.3;
    // "clearly still" = under the calibrated still line, or well under the move bar. [2026-10-18] with the move bar at
    // 0.9-0.95 (was 1.1-1.4) the old 0.7×move alone sat below a jittery camera's still noise and made every still child
    // "unsure"; praise specificity, never the star, depends on this.
    const clearly = Math.max(0.7 * this.J.st.thr.move, this.J.st.thr.still);
    if (this.result === 'held') return (seen >= 0.9 && this.maxE < clearly) ? 0.9 : 0.65;
    return seen >= 0.9 ? 0.85 : 0.6;
  }
}
