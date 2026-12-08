// ════════════════════════════════════════════════════════════════════
//  Native speech bridge for the iOS / Android app build.
//
//  The trainer is written against the browser's Web Speech API
//  (SpeechRecognition + speechSynthesis). Inside an app's web view those are
//  missing or unreliable, so this file stands in for both, backed by the
//  device's own recognizer and voices:
//    • iOS:     SFSpeechRecognizer + AVSpeechSynthesizer (Siri voices)
//    • Android: SpeechRecognizer + the system TTS engine
//  index.html is unchanged except for one branch in requestMic() that calls
//  NATIVE_SPEECH.requestPermission() instead of opening a web audio stream,
//  and micWarm() not holding a session open between transmissions.
//
//  This file is bundled to www/native-shim.js and loaded before the game's
//  scripts, only in the app build (see scripts/build-www.mjs).
// ════════════════════════════════════════════════════════════════════
import { Capacitor } from '@capacitor/core';
import { SpeechRecognition as SR } from '@capacitor-community/speech-recognition';
import { TextToSpeech as TTS } from '@capacitor-community/text-to-speech';

if (Capacitor.isNativePlatform()) {
  const platform = Capacitor.getPlatform();
  const later = (fn, ms = 0) => setTimeout(fn, ms);
  const ev = (o) => Object.assign({ preventDefault() {} }, o);

  // ── Speech recognition ────────────────────────────────────────────
  // One native session at a time. Events from a session that has been
  // stopped or replaced are ignored.
  let current = null;           // the NativeRecognition instance that owns the mic
  let listenersReady = null;

  function ensureListeners() {
    if (listenersReady) return listenersReady;
    listenersReady = Promise.all([
      SR.addListener('partialResults', (d) => { if (current) current._partial(d); }),
      SR.addListener('listeningState', (d) => { if (current) current._state(d); })
    ]).catch(() => {});
    return listenersReady;
  }

  class NativeRecognition {
    constructor() {
      this.continuous = true; this.interimResults = true; this.lang = 'en-US'; this.maxAlternatives = 1;
      this.onstart = null; this.onaudiostart = null; this.onresult = null; this.onerror = null; this.onend = null;
      this._sess = 0; this._live = false; this._text = ''; this._finals = [];
    }
    _emit(name, e) { const h = this['on' + name]; if (typeof h === 'function') { try { h.call(this, e); } catch (err) { console.error(err); } } }

    start() {
      if (this._live) { const e = new Error('already started'); e.name = 'InvalidStateError'; throw e; }
      const id = ++this._sess;
      this._live = true; this._stopping = false; this._text = ''; this._finals = [];
      this._t0 = performance.now(); this._lastEvt = this._t0;
      current = this;
      ensureListeners().then(() => SR.start({ language: this.lang || 'en-US', maxResults: 1, partialResults: true, popup: false }))
        .then(() => {
          if (id !== this._sess || !this._live) return;
          this._emit('start', ev({}));
          this._emit('audiostart', ev({}));
          this._watch(id);
        })
        .catch((err) => {
          if (id !== this._sess || !this._live) return;
          const msg = String(err && err.message || err || '');
          const code = /permission|not authori|denied/i.test(msg) ? 'not-allowed'
            : /in use|audio/i.test(msg) ? 'audio-capture'
            : /network/i.test(msg) ? 'network' : 'no-speech';
          this._emit('error', ev({ error: code, message: msg }));
          this._end(id, false);
        });
    }

    // Key up: let the recognizer finish, deliver what it heard, then end.
    stop() {
      if (!this._live) return;
      const id = this._sess;
      this._stopping = true;
      SR.stop().catch(() => {});
      this._settle(id, 1800);
    }

    // Discard: end now, no more results.
    abort() {
      if (!this._live) return;
      const id = this._sess;
      SR.stop().catch(() => {});
      this._end(id, false);
    }

    _partial(d) {
      if (!this._live) return;
      const t = (d && d.matches && d.matches[0] || '').trim();
      this._lastEvt = performance.now();
      if (t) { this._text = t; this._sendResults(false); }
      if (this._stopping || this._ending) this._settle(this._sess, 0);
    }

    _state(d) {
      if (!this._live || !d) return;
      this._lastEvt = performance.now();
      if (d.status !== 'stopped' || this._stopping) { if (this._stopping) this._settle(this._sess, 0); return; }
      // The recognizer stopped on its own (end of speech on Android, a final
      // result or an error on iOS). Make sure it really has stopped, collect
      // any last words, then end so the game can reopen a session.
      const id = this._sess;
      if (performance.now() - this._t0 < 300) return;        // stale event from the previous session
      later(() => {
        if (id !== this._sess || !this._live) return;
        SR.isListening().then(r => { if (!(r && r.listening)) { this._ending = true; this._settle(id, 2000); } }).catch(() => {});
      }, 200);
    }

    // Finish after the recognizer has been quiet for a moment (or at maxWait).
    _settle(id, maxWait) {
      if (id !== this._sess || !this._live) return;
      if (!this._settleStart) this._settleStart = performance.now();
      const cap = Math.max(maxWait || 0, this._settleCap || 0);
      this._settleCap = cap;
      clearTimeout(this._settleT);
      const quiet = 450, waited = performance.now() - this._settleStart;
      const wait = Math.max(0, Math.min(quiet, cap - waited));
      this._settleT = later(() => this._end(id, true), wait);
    }

    // Poll while a session is open: if the native side has quietly died
    // (an Android error after start), end the session so it can reopen.
    _watch(id) {
      clearInterval(this._poll);
      this._poll = setInterval(() => {
        if (id !== this._sess || !this._live) { clearInterval(this._poll); return; }
        if (this._stopping || this._ending) return;
        if (performance.now() - this._lastEvt < 1500) return;
        SR.isListening().then(r => {
          if (id === this._sess && this._live && !(r && r.listening) && !this._stopping && !this._ending) {
            this._ending = true; this._settle(id, 600);
          }
        }).catch(() => {});
      }, 1000);
    }

    _sendResults(finalize) {
      const results = this._finals.map(t => { const r = [{ transcript: t, confidence: 0.9 }]; r.isFinal = true; return r; });
      if (this._text) { const r = [{ transcript: this._text, confidence: 0.9 }]; r.isFinal = !!finalize; results.push(r); }
      this._emit('result', ev({ resultIndex: 0, results }));
    }

    _end(id, deliver) {
      if (id !== this._sess || !this._live) return;
      clearTimeout(this._settleT); clearInterval(this._poll);
      this._settleStart = 0; this._settleCap = 0;
      if (deliver && this._text) this._sendResults(true);
      this._live = false; this._stopping = false; this._ending = false;
      if (current === this) current = null;
      later(() => this._emit('end', ev({})), 0);
    }
  }

  window.SpeechRecognition = NativeRecognition;
  window.webkitSpeechRecognition = NativeRecognition;

  // Called by requestMic() in index.html in place of getUserMedia
  window.NATIVE_SPEECH = {
    platform,
    async requestPermission() {
      try { const a = await SR.available(); if (a && a.available === false) return false; } catch (e) {}
      let p = await SR.checkPermissions().catch(() => null);
      if (!p || p.speechRecognition !== 'granted') p = await SR.requestPermissions().catch(() => null);
      return !!(p && p.speechRecognition === 'granted');
    }
  };

  // ── Speech synthesis ──────────────────────────────────────────────
  // Same surface as window.speechSynthesis: speak() queues utterances and
  // fires onstart / onend / onerror; cancel() stops everything.
  class NativeUtterance {
    constructor(text) {
      this.text = text || ''; this.lang = 'en-US'; this.rate = 1; this.pitch = 1; this.volume = 1; this.voice = null;
      this.onstart = null; this.onend = null; this.onerror = null; this.onboundary = null;
    }
  }

  const synth = {
    _q: [], _cur: null, _voices: [], _gen: 0,
    onvoiceschanged: null,
    get speaking() { return !!this._cur; },
    get pending() { return this._q.length > 0; },
    get paused() { return false; },
    getVoices() { return this._voices; },
    speak(u) { this._q.push(u); if (!this._cur) this._next(); },
    cancel() {
      this._gen++;
      const drop = (this._cur ? [this._cur] : []).concat(this._q);
      this._q = []; this._cur = null;
      TTS.stop().catch(() => {});
      drop.forEach(u => later(() => { if (typeof u.onerror === 'function') u.onerror(ev({ error: 'interrupted', utterance: u })); }, 0));
    },
    pause() {}, resume() {},
    addEventListener(t, fn) { if (t === 'voiceschanged') this.onvoiceschanged = fn; },
    removeEventListener() {},
    _next() {
      const u = this._q.shift(); if (!u) { this._cur = null; return; }
      this._cur = u; const gen = this._gen;
      const opts = {
        text: u.text, lang: (u.voice && u.voice.lang) || u.lang || 'en-US',
        rate: u.rate || 1, pitch: u.pitch || 1, volume: u.volume == null ? 1 : u.volume,
        category: 'playback', queueStrategy: 1
      };
      if (u.voice && typeof u.voice._index === 'number') opts.voice = u.voice._index;
      later(() => { if (gen === this._gen && typeof u.onstart === 'function') u.onstart(ev({ utterance: u })); }, 0);
      TTS.speak(opts).then(() => {
        if (gen !== this._gen) return;
        this._cur = null;
        if (typeof u.onend === 'function') u.onend(ev({ utterance: u }));
        this._next();
      }).catch((err) => {
        if (gen !== this._gen) return;
        this._cur = null;
        if (typeof u.onerror === 'function') u.onerror(ev({ error: 'synthesis-failed', message: String(err), utterance: u }));
        this._next();
      });
    }
  };

  TTS.getSupportedVoices().then(({ voices }) => {
    synth._voices = (voices || []).map((v, i) => ({
      name: v.name, lang: (v.lang || '').replace('_', '-'), localService: v.localService !== false,
      default: !!v.default, voiceURI: v.voiceURI || v.name, _index: i
    }));
    if (typeof synth.onvoiceschanged === 'function') synth.onvoiceschanged(ev({}));
  }).catch(() => {});

  try { Object.defineProperty(window, 'speechSynthesis', { value: synth, configurable: true }); } catch (e) { window.speechSynthesis = synth; }
  window.SpeechSynthesisUtterance = NativeUtterance;
}
