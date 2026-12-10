/**
 * Aura — Calm & Aesthetic Pomodoro Productivity App
 * Client-side State Machine, Task Manager, Stats, and Web Audio Sound Engine
 */

// --- STATE MANAGEMENT ---
const AppState = {
  // Timer state
  timerState: 'idle', // 'idle' | 'running' | 'paused'
  currentMode: 'focus', // 'focus' | 'short' | 'long'
  timeLeft: 1500, // Seconds (default 25 min)
  totalDuration: 1500, // Original duration of current mode in seconds
  timerInterval: null,
  
  // Custom configurations (Minutes, loaded from localStorage or defaults)
  durations: {
    focus: 25,
    short: 5,
    long: 15
  },
  
  // Audio configurations
  audio: {
    isAmbientPlaying: false,
    ambientType: 'binaural', // 'binaural' | 'ocean' | 'whitenoise'
    isTickEnabled: false,
    chimeVolume: 0.5, // 0.0 to 1.0
  },
  
  // Visual customizations
  theme: 'dark', // 'dark' | 'light'
  baseHue: 15, // Terracotta accent base hue
  
  // Task manager list
  tasks: [],
  activeTaskId: null,
  
  // Statistics records
  stats: {
    focusMins: 0,
    sessionsCompleted: 0,
    tasksCompletedCount: 0
  }
};

// State hues mapping for timer states
const MODE_HUES = {
  focus: 15,    // Grounding Warm Terracotta
  short: 145,   // Restful Soft Sage Forest
  long: 240     // Deep Lavender/Sky Starry
};

// --- DOM ELEMENT CACHE ---
const DOM = {
  body: document.body,
  
  // Tab pills
  tabFocus: document.getElementById('tab-focus'),
  tabShort: document.getElementById('tab-short'),
  tabLong: document.getElementById('tab-long'),
  
  // Clock visuals
  clockDigits: document.getElementById('timer-clock-digits'),
  phaseTitle: document.getElementById('timer-phase-title'),
  svgProgress: document.getElementById('timer-svg-progress'),
  
  // Timer Controls
  btnPlay: document.getElementById('timer-play-btn'),
  btnReset: document.getElementById('timer-reset-btn'),
  btnSkip: document.getElementById('timer-skip-btn'),
  playIcon: document.getElementById('ctrl-play-icon'),
  pauseIcon: document.getElementById('ctrl-pause-icon'),
  
  // Breathe Banner
  mindfulBreathe: document.getElementById('mindful-breathe'),
  breatheText: document.getElementById('breathe-prompt-text'),
  
  // Active Task Banner
  activeTaskBanner: document.getElementById('active-task-banner'),
  activeTaskText: document.getElementById('active-task-text'),
  
  // Ambient panel
  ambientBtn: document.getElementById('ambient-toggle-btn'),
  ambientPlayIcon: document.getElementById('ambient-play-svg'),
  ambientPauseIcon: document.getElementById('ambient-pause-svg'),
  ambientBtnText: document.getElementById('ambient-btn-text'),
  soundscapeStatusDesc: document.getElementById('soundscape-status-desc'),
  
  // Header Controls
  btnThemeToggle: document.getElementById('theme-toggle-btn'),
  themeIconSun: document.getElementById('theme-icon-sun'),
  themeIconMoon: document.getElementById('theme-icon-moon'),
  btnSettingsOpen: document.getElementById('settings-open-btn'),
  
  // Tasks elements
  taskForm: document.getElementById('task-form'),
  taskInput: document.getElementById('task-input'),
  taskList: document.getElementById('task-list'),
  btnClearCompleted: document.getElementById('clear-completed-tasks-btn'),
  
  // Stats counters
  statFocusTime: document.getElementById('stat-focus-time'),
  statSessions: document.getElementById('stat-sessions'),
  statCompletedTasks: document.getElementById('stat-completed-tasks'),
  
  // Settings dialog
  settingsDialog: document.getElementById('settings-dialog'),
  settingsForm: document.getElementById('settings-form'),
  settingsCloseBtn: document.getElementById('settings-close-btn'),
  
  // Settings fields
  inputFocusDur: document.getElementById('input-focus-duration'),
  inputShortDur: document.getElementById('input-short-duration'),
  inputLongDur: document.getElementById('input-long-duration'),
  selectAmbientSound: document.getElementById('ambient-sound-select'),
  toggleTick: document.getElementById('settings-toggle-tick'),
  sliderVolume: document.getElementById('settings-volume-slider'),
  sliderHue: document.getElementById('settings-hue-slider')
};

// --- WEB AUDIO API SYNTH ENGINE ---
const SoundEngine = {
  ctx: null,
  masterGain: null,
  ambientGain: null,
  
  // Active ambient synthesis nodes
  ambientNodes: [],
  
  init() {
    if (this.ctx) return;
    
    // Instantiate AudioContext following user interaction rules
    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextClass) {
      console.warn('Web Audio API not supported in this browser.');
      return;
    }
    
    this.ctx = new AudioContextClass();
    
    // Master volume node
    this.masterGain = this.ctx.createGain();
    this.masterGain.gain.setValueAtTime(0.8, this.ctx.currentTime);
    this.masterGain.connect(this.ctx.destination);
    
    // Ambient sound volume node
    this.ambientGain = this.ctx.createGain();
    this.ambientGain.gain.setValueAtTime(0.0, this.ctx.currentTime); // Start muted, fade in
    this.ambientGain.connect(this.masterGain);
  },
  
  // Synthesize white noise buffer
  createNoiseBuffer() {
    const bufferSize = this.ctx.sampleRate * 2; // 2 seconds loop
    const buffer = this.ctx.createBuffer(1, bufferSize, this.ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < bufferSize; i++) {
      data[i] = Math.random() * 2 - 1;
    }
    return buffer;
  },

  startAmbient() {
    this.init();
    if (this.ctx.state === 'suspended') {
      this.ctx.resume();
    }
    
    this.stopAmbient(true); // Clean up any existing ambient nodes first
    
    const type = AppState.audio.ambientType;
    const now = this.ctx.currentTime;
    
    if (type === 'binaural') {
      // --- Binaural Focus Beats (Sine waves slightly detuned left/right) ---
      // Left ear: 130Hz
      const oscL = this.ctx.createOscillator();
      oscL.type = 'sine';
      oscL.frequency.setValueAtTime(120, now);
      
      const gainL = this.ctx.createGain();
      gainL.gain.setValueAtTime(0.08, now);
      
      const panL = this.ctx.createStereoPanner ? this.ctx.createStereoPanner() : null;
      if (panL) panL.pan.setValueAtTime(-1, now);
      
      // Right ear: 124Hz (Generates a 4Hz focus alpha beat)
      const oscR = this.ctx.createOscillator();
      oscR.type = 'sine';
      oscR.frequency.setValueAtTime(124, now);
      
      const gainR = this.ctx.createGain();
      gainR.gain.setValueAtTime(0.08, now);
      
      const panR = this.ctx.createStereoPanner ? this.ctx.createStereoPanner() : null;
      if (panR) panR.pan.setValueAtTime(1, now);
      
      // Synthesis chains
      if (panL && panR) {
        oscL.connect(gainL).connect(panL).connect(this.ambientGain);
        oscR.connect(gainR).connect(panR).connect(this.ambientGain);
      } else {
        oscL.connect(gainL).connect(this.ambientGain);
        oscR.connect(gainR).connect(this.ambientGain);
      }
      
      // Add soft Low-Pass Rain background hum
      const rainSource = this.ctx.createBufferSource();
      rainSource.buffer = this.createNoiseBuffer();
      rainSource.loop = true;
      
      const rainFilter = this.ctx.createBiquadFilter();
      rainFilter.type = 'lowpass';
      rainFilter.frequency.setValueAtTime(320, now);
      rainFilter.Q.setValueAtTime(1.5, now);
      
      const rainGain = this.ctx.createGain();
      rainGain.gain.setValueAtTime(0.3, now);
      
      rainSource.connect(rainFilter).connect(rainGain).connect(this.ambientGain);
      
      oscL.start(now);
      oscR.start(now);
      rainSource.start(now);
      
      this.ambientNodes.push(oscL, oscR, rainSource);
      
    } else if (type === 'ocean') {
      // --- Tidal Deep Space Drone (Triangles + LFO filter sweeping) ---
      const oscL = this.ctx.createOscillator();
      oscL.type = 'triangle';
      oscL.frequency.setValueAtTime(90, now);
      
      const oscR = this.ctx.createOscillator();
      oscR.type = 'triangle';
      oscR.frequency.setValueAtTime(92.5, now);
      
      const gainL = this.ctx.createGain();
      gainL.gain.setValueAtTime(0.06, now);
      
      const gainR = this.ctx.createGain();
      gainR.gain.setValueAtTime(0.06, now);
      
      const panL = this.ctx.createStereoPanner ? this.ctx.createStereoPanner() : null;
      const panR = this.ctx.createStereoPanner ? this.ctx.createStereoPanner() : null;
      if (panL) panL.pan.setValueAtTime(-0.8, now);
      if (panR) panR.pan.setValueAtTime(0.8, now);
      
      // Sweep LFO
      const lfo = this.ctx.createOscillator();
      lfo.frequency.setValueAtTime(0.08, now); // Super slow 12-sec ocean tide cycle
      
      const lfoGain = this.ctx.createGain();
      lfoGain.gain.setValueAtTime(120, now); // Sweep filter frequency range by 120Hz
      
      const bandpass = this.ctx.createBiquadFilter();
      bandpass.type = 'bandpass';
      bandpass.frequency.setValueAtTime(200, now); // Center frequency
      bandpass.Q.setValueAtTime(2.0, now);
      
      // Connect slow sweep
      lfo.connect(lfoGain).connect(bandpass.frequency);
      
      if (panL && panR) {
        oscL.connect(gainL).connect(panL).connect(bandpass);
        oscR.connect(gainR).connect(panR).connect(bandpass);
      } else {
        oscL.connect(gainL).connect(bandpass);
        oscR.connect(gainR).connect(bandpass);
      }
      
      bandpass.connect(this.ambientGain);
      
      oscL.start(now);
      oscR.start(now);
      lfo.start(now);
      
      this.ambientNodes.push(oscL, oscR, lfo);
      
    } else if (type === 'whitenoise') {
      // --- Filtered White Static Noise ---
      const noiseSource = this.ctx.createBufferSource();
      noiseSource.buffer = this.createNoiseBuffer();
      noiseSource.loop = true;
      
      const filter = this.ctx.createBiquadFilter();
      filter.type = 'bandpass';
      filter.frequency.setValueAtTime(680, now);
      filter.Q.setValueAtTime(1.0, now);
      
      const gain = this.ctx.createGain();
      gain.gain.setValueAtTime(0.25, now);
      
      noiseSource.connect(filter).connect(gain).connect(this.ambientGain);
      noiseSource.start(now);
      
      this.ambientNodes.push(noiseSource);
    }
    
    // Smoothly fade in ambient gain over 2 seconds
    this.ambientGain.gain.cancelScheduledValues(now);
    this.ambientGain.gain.setValueAtTime(0.0, now);
    this.ambientGain.gain.linearRampToValueAtTime(0.5 * AppState.audio.chimeVolume, now + 2.0);
  },
  
  stopAmbient(instant = false) {
    if (!this.ctx || this.ambientNodes.length === 0) return;
    
    const now = this.ctx.currentTime;
    
    if (instant) {
      this.ambientNodes.forEach(node => {
        try { node.stop(); } catch(e) {}
        node.disconnect();
      });
      this.ambientNodes = [];
      this.ambientGain.gain.setValueAtTime(0.0, now);
    } else {
      // Fade out slowly to prevent click pops
      this.ambientGain.gain.cancelScheduledValues(now);
      this.ambientGain.gain.setValueAtTime(this.ambientGain.gain.value, now);
      this.ambientGain.gain.linearRampToValueAtTime(0.0, now + 1.2);
      
      const activeNodes = [...this.ambientNodes];
      this.ambientNodes = [];
      
      setTimeout(() => {
        activeNodes.forEach(node => {
          try { node.stop(); } catch(e) {}
          node.disconnect();
        });
      }, 1500);
    }
  },
  
  setAmbientVolume(vol) {
    if (!this.ctx) return;
    const now = this.ctx.currentTime;
    // Map slider volume into ambient gain
    this.ambientGain.gain.setValueAtTime(vol * 0.5, now);
  },
  
  // Synthesize a beautiful physical bell chord upon completion (Additive Synthesis)
  playChime() {
    this.init();
    if (this.ctx.state === 'suspended') {
      this.ctx.resume();
    }
    
    const now = this.ctx.currentTime;
    // Pentatonic calm frequencies: C4 (261.63), E4 (329.63), G4 (392.00), C5 (523.25)
    const baseFrequencies = [261.63, 329.63, 392.00, 523.25];
    const masterVol = AppState.audio.chimeVolume;
    
    // Play a sequence of ringing metal chimes with subtle offsets
    baseFrequencies.forEach((freq, idx) => {
      const chimeTime = now + (idx * 0.18); // Arpeggiated sequence
      
      // A physical bell chime consists of a fundamental and high-decay overtones
      const partials = [1.0, 2.0, 3.0, 4.2];
      const partialGains = [0.4, 0.25, 0.15, 0.08];
      
      partials.forEach((partMultiplier, partIdx) => {
        const osc = this.ctx.createOscillator();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(freq * partMultiplier, chimeTime);
        
        const gainNode = this.ctx.createGain();
        const startGain = partialGains[partIdx] * masterVol;
        
        gainNode.gain.setValueAtTime(0.0001, chimeTime);
        // Fast attack
        gainNode.gain.exponentialRampToValueAtTime(startGain, chimeTime + 0.02);
        // Long exponential decay (physical bell resonance)
        const decayConstant = 2.4 / (partMultiplier * 0.6); // Higher harmonics decay faster
        gainNode.gain.exponentialRampToValueAtTime(0.0001, chimeTime + decayConstant);
        
        osc.connect(gainNode).connect(this.masterGain);
        osc.start(chimeTime);
        osc.stop(chimeTime + decayConstant + 0.1);
      });
    });
  },
  
  // Synthesize soft metronome clock click
  playTick() {
    if (!this.ctx || !AppState.audio.isTickEnabled) return;
    
    const now = this.ctx.currentTime;
    const osc = this.ctx.createOscillator();
    osc.type = 'triangle';
    osc.frequency.setValueAtTime(80, now); // Ultra low thud
    
    const gainNode = this.ctx.createGain();
    gainNode.gain.setValueAtTime(0.0001, now);
    gainNode.gain.exponentialRampToValueAtTime(0.12 * AppState.audio.chimeVolume, now + 0.002);
    gainNode.gain.exponentialRampToValueAtTime(0.0001, now + 0.015); // Exceedingly short thud
    
    osc.connect(gainNode).connect(this.masterGain);
    osc.start(now);
    osc.stop(now + 0.03);
  }
};

// --- STATE MACHINE & TIMER CONTROLLER ---
const TimerController = {
  init() {
    this.loadState();
    this.updateClockDisplay();
    this.syncPillSelectorUI();
    this.updateThemeColors();
    this.initBreathingCoach();
    
    // Assign events
    DOM.btnPlay.addEventListener('click', () => this.toggleTimer());
    DOM.btnReset.addEventListener('click', () => this.resetTimer());
    DOM.btnSkip.addEventListener('click', () => this.skipSession());
    
    DOM.tabFocus.addEventListener('click', () => this.switchModeManual('focus'));
    DOM.tabShort.addEventListener('click', () => this.switchModeManual('short'));
    DOM.tabLong.addEventListener('click', () => this.switchModeManual('long'));
  },
  
  loadState() {
    // Hydrate durations
    const savedDurations = localStorage.getItem('aura_durations');
    if (savedDurations) {
      AppState.durations = JSON.parse(savedDurations);
    }
    // Base visual settings
    const savedHue = localStorage.getItem('aura_base_hue');
    if (savedHue) {
      AppState.baseHue = parseInt(savedHue, 10);
      MODE_HUES.focus = AppState.baseHue;
    }
    const savedTheme = localStorage.getItem('aura_theme');
    if (savedTheme) {
      AppState.theme = savedTheme;
      DOM.body.setAttribute('data-theme', savedTheme);
      this.syncThemeIcon();
    }
    
    // Set first duration
    AppState.totalDuration = AppState.durations[AppState.currentMode] * 60;
    AppState.timeLeft = AppState.totalDuration;
  },
  
  saveDurations() {
    localStorage.setItem('aura_durations', JSON.stringify(AppState.durations));
  },
  
  updateClockDisplay() {
    const mins = Math.floor(AppState.timeLeft / 60);
    const secs = AppState.timeLeft % 60;
    const formattedMins = String(mins).padStart(2, '0');
    const formattedSecs = String(secs).padStart(2, '0');
    
    // Update central digital clock
    DOM.clockDigits.textContent = `${formattedMins}:${formattedSecs}`;
    
    // Sync browser tab title
    const modeLabel = AppState.currentMode === 'focus' ? 'Focus' : 'Break';
    document.title = `${formattedMins}:${formattedSecs} | ${modeLabel} — Aura`;
    
    // Sync circular SVG stroke
    const total = AppState.totalDuration;
    const current = AppState.timeLeft;
    // Radial perimeter is 282.74. Dashoffset runs from 0 (completely full) to 282.74 (completely empty)
    const offset = total > 0 ? ((total - current) / total) * 282.74 : 0;
    DOM.svgProgress.style.strokeDashoffset = offset;
  },
  
  syncPillSelectorUI() {
    // Sync state tabs active states
    DOM.tabFocus.classList.toggle('active', AppState.currentMode === 'focus');
    DOM.tabFocus.setAttribute('aria-selected', AppState.currentMode === 'focus');
    
    DOM.tabShort.classList.toggle('active', AppState.currentMode === 'short');
    DOM.tabShort.setAttribute('aria-selected', AppState.currentMode === 'short');
    
    DOM.tabLong.classList.toggle('active', AppState.currentMode === 'long');
    DOM.tabLong.setAttribute('aria-selected', AppState.currentMode === 'long');
    
    // Setup localized labels
    let phaseText = 'Focusing...';
    if (AppState.currentMode === 'short') phaseText = 'Short Break';
    if (AppState.currentMode === 'long') phaseText = 'Long Break';
    DOM.phaseTitle.textContent = phaseText;
    
    // Toggle breathing bubble visibility
    if (AppState.currentMode === 'focus') {
      DOM.mindfulBreathe.classList.remove('visible');
    } else {
      DOM.mindfulBreathe.classList.add('visible');
    }
  },
  
  updateThemeColors() {
    const targetHue = MODE_HUES[AppState.currentMode];
    // Dynamic transition on root elements
    document.documentElement.style.setProperty('--current-hue', targetHue);
  },
  
  toggleTimer() {
    // Lazily initialize Sound Engine inside user action callback
    SoundEngine.init();
    
    if (AppState.timerState === 'running') {
      this.pauseTimer();
    } else {
      this.startTimer();
    }
  },
  
  startTimer() {
    AppState.timerState = 'running';
    DOM.playIcon.style.display = 'none';
    DOM.pauseIcon.style.display = 'block';
    DOM.btnPlay.setAttribute('aria-label', 'Pause session');
    DOM.btnPlay.title = 'Pause';
    
    // Handle Ambient Audio start if selected
    if (AppState.audio.isAmbientPlaying) {
      SoundEngine.startAmbient();
    }
    
    AppState.timerInterval = setInterval(() => {
      if (AppState.timeLeft > 0) {
        AppState.timeLeft--;
        this.updateClockDisplay();
        SoundEngine.playTick(); // Tick thud synthesizer
      } else {
        this.sessionCompleted();
      }
    }, 1000);
  },
  
  pauseTimer() {
    AppState.timerState = 'paused';
    DOM.playIcon.style.display = 'block';
    DOM.pauseIcon.style.display = 'none';
    DOM.btnPlay.setAttribute('aria-label', 'Start session');
    DOM.btnPlay.title = 'Play';
    
    clearInterval(AppState.timerInterval);
    AppState.timerInterval = null;
    
    SoundEngine.stopAmbient();
  },
  
  resetTimer() {
    this.pauseTimer();
    AppState.timerState = 'idle';
    AppState.timeLeft = AppState.durations[AppState.currentMode] * 60;
    AppState.totalDuration = AppState.timeLeft;
    this.updateClockDisplay();
  },
  
  switchModeManual(mode) {
    if (AppState.currentMode === mode && AppState.timerState !== 'idle') return;
    
    this.pauseTimer();
    AppState.timerState = 'idle';
    AppState.currentMode = mode;
    AppState.timeLeft = AppState.durations[mode] * 60;
    AppState.totalDuration = AppState.timeLeft;
    
    this.syncPillSelectorUI();
    this.updateClockDisplay();
    this.updateThemeColors();
  },
  
  skipSession() {
    this.pauseTimer();
    this.triggerStateCycleNext();
  },
  
  sessionCompleted() {
    this.pauseTimer();
    SoundEngine.playChime(); // Trigger additive synth chord completion!
    
    // Log statistics
    if (AppState.currentMode === 'focus') {
      const minsFocused = AppState.durations.focus;
      AppState.stats.focusMins += minsFocused;
      AppState.stats.sessionsCompleted++;
      
      // Auto-mark selected task as done or focus count increased if relevant
      if (AppState.activeTaskId) {
        // Find task and complete it
        const t = AppState.tasks.find(x => x.id === AppState.activeTaskId);
        if (t) {
          t.focusCount = (t.focusCount || 0) + 1;
          TaskManager.saveTasks();
          TaskManager.renderList();
        }
      }
      
      StatsManager.saveStats();
      StatsManager.updateStatsUI();
    }
    
    this.triggerStateCycleNext();
  },
  
  triggerStateCycleNext() {
    AppState.timerState = 'idle';
    
    // Simple Pomodoro standard cycle sequence
    if (AppState.currentMode === 'focus') {
      // Check if we finished 4 focus blocks for a long break
      const count = AppState.stats.sessionsCompleted;
      if (count > 0 && count % 4 === 0) {
        AppState.currentMode = 'long';
      } else {
        AppState.currentMode = 'short';
      }
    } else {
      // From break we always return to focus
      AppState.currentMode = 'focus';
    }
    
    AppState.timeLeft = AppState.durations[AppState.currentMode] * 60;
    AppState.totalDuration = AppState.timeLeft;
    
    this.syncPillSelectorUI();
    this.updateClockDisplay();
    this.updateThemeColors();
    
    // Optional - auto resume next cycle (calm flow does not force, we let user press play, but we can animate readiness)
  },
  
  // Rhythmic breathing coach loops (Inhale 4s -> Hold 2s -> Exhale 4s)
  initBreathingCoach() {
    const sequence = [
      { text: 'Inhale gently...', duration: 4000, class: 'breathe-pulse-inhale' },
      { text: 'Hold the breath...', duration: 2000, class: '' },
      { text: 'Exhale slowly...', duration: 4000, class: 'breathe-pulse-exhale' },
      { text: 'Rest...', duration: 2000, class: '' }
    ];
    let seqIdx = 0;
    
    const runSequenceStep = () => {
      if (AppState.currentMode === 'focus') {
        // Reset classes
        DOM.mindfulBreathe.className = 'mindful-breathe-indicator';
        return;
      }
      
      const step = sequence[seqIdx];
      DOM.breatheText.textContent = step.text;
      DOM.mindfulBreathe.className = `mindful-breathe-indicator visible ${step.class}`;
      
      seqIdx = (seqIdx + 1) % sequence.length;
      setTimeout(runSequenceStep, step.duration);
    };
    
    // Start loop
    runSequenceStep();
  },
  
  // Theme Toggle (Light / Dark Presets)
  toggleTheme() {
    const targetTheme = AppState.theme === 'dark' ? 'light' : 'dark';
    AppState.theme = targetTheme;
    DOM.body.setAttribute('data-theme', targetTheme);
    localStorage.setItem('aura_theme', targetTheme);
    this.syncThemeIcon();
  },
  
  syncThemeIcon() {
    if (AppState.theme === 'light') {
      DOM.themeIconSun.style.display = 'block';
      DOM.themeIconMoon.style.display = 'none';
    } else {
      DOM.themeIconSun.style.display = 'none';
      DOM.themeIconMoon.style.display = 'block';
    }
  }
};

// --- TASK MANAGEMENT (SECURE DOM MANIPULATION) ---
const TaskManager = {
  init() {
    this.loadTasks();
    this.renderList();
    this.syncActiveTaskBanner();
    
    // Assign events
    DOM.taskForm.addEventListener('submit', (e) => {
      e.preventDefault();
      this.addNewTask();
    });
    
    DOM.btnClearCompleted.addEventListener('click', () => this.clearCompleted());
  },
  
  loadTasks() {
    const saved = localStorage.getItem('aura_tasks');
    if (saved) {
      try {
        AppState.tasks = JSON.parse(saved);
        // Find if there was an active task
        const active = AppState.tasks.find(t => t.isActive === true);
        if (active) {
          AppState.activeTaskId = active.id;
        }
      } catch(e) {
        AppState.tasks = [];
      }
    }
  },
  
  saveTasks() {
    localStorage.setItem('aura_tasks', JSON.stringify(AppState.tasks));
  },
  
  renderList() {
    // Complete DOM element replacement inside the container securely (No innerHTML!)
    DOM.taskList.replaceChildren();
    
    if (AppState.tasks.length === 0) {
      const placeholder = document.createElement('li');
      placeholder.style.textAlign = 'center';
      placeholder.style.padding = '24px';
      placeholder.style.color = 'var(--text-muted)';
      placeholder.style.fontSize = '0.85rem';
      placeholder.textContent = 'Peaceful. No pending tasks.';
      DOM.taskList.appendChild(placeholder);
      return;
    }
    
    AppState.tasks.forEach(task => {
      const li = document.createElement('li');
      li.className = 'task-item';
      if (task.completed) li.classList.add('completed');
      if (task.id === AppState.activeTaskId) li.classList.add('active');
      
      // Let user click row to select as current Focus Task
      li.addEventListener('click', (e) => {
        // Prevent click events when checking checkbox or hitting delete btn
        if (e.target.closest('.checkbox-container') || e.target.closest('.btn-task-action')) {
          return;
        }
        this.setActiveFocusTask(task.id);
      });
      
      const leftDiv = document.createElement('div');
      leftDiv.className = 'task-item-left';
      
      // Checkbox container
      const labelCheck = document.createElement('label');
      labelCheck.className = 'checkbox-container';
      
      const checkbox = document.createElement('input');
      checkbox.type = 'checkbox';
      checkbox.checked = task.completed;
      checkbox.addEventListener('change', () => this.toggleTaskComplete(task.id));
      
      const spanCheck = document.createElement('span');
      spanCheck.className = 'checkmark';
      
      labelCheck.appendChild(checkbox);
      labelCheck.appendChild(spanCheck);
      
      // Task Title text securely bound
      const titleSpan = document.createElement('span');
      titleSpan.className = 'task-text';
      titleSpan.textContent = task.text;
      
      // Show Pomodoro counts if task completed any sessions
      if (task.focusCount && task.focusCount > 0) {
        const badge = document.createElement('span');
        badge.style.fontSize = '0.7rem';
        badge.style.padding = '2px 6px';
        badge.style.marginLeft = '8px';
        badge.style.background = 'var(--accent-alpha)';
        badge.style.color = 'var(--accent)';
        badge.style.borderRadius = '6px';
        badge.style.fontWeight = '500';
        badge.textContent = `Focus: ${task.focusCount}`;
        titleSpan.appendChild(badge);
      }
      
      leftDiv.appendChild(labelCheck);
      leftDiv.appendChild(titleSpan);
      
      // Right actions
      const actionsDiv = document.createElement('div');
      actionsDiv.className = 'task-actions';
      
      // Delete button
      const btnDelete = document.createElement('button');
      btnDelete.className = 'btn-task-action delete';
      btnDelete.setAttribute('aria-label', 'Delete task');
      btnDelete.title = 'Delete Task';
      btnDelete.addEventListener('click', () => this.deleteTask(task.id));
      
      // SVG trash icon
      const trashSvg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      trashSvg.setAttribute('width', '14');
      trashSvg.setAttribute('height', '14');
      trashSvg.setAttribute('viewBox', '0 0 24 24');
      trashSvg.setAttribute('fill', 'none');
      trashSvg.setAttribute('stroke', 'currentColor');
      trashSvg.setAttribute('stroke-width', '2');
      trashSvg.setAttribute('stroke-linecap', 'round');
      trashSvg.setAttribute('stroke-linejoin', 'round');
      
      const poly1 = document.createElementNS('http://www.w3.org/2000/svg', 'polyline');
      poly1.setAttribute('points', '3 6 5 6 21 6');
      const path1 = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      path1.setAttribute('d', 'M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2');
      
      trashSvg.appendChild(poly1);
      trashSvg.appendChild(path1);
      btnDelete.appendChild(trashSvg);
      actionsDiv.appendChild(btnDelete);
      
      li.appendChild(leftDiv);
      li.appendChild(actionsDiv);
      
      DOM.taskList.appendChild(li);
    });
  },
  
  addNewTask() {
    const rawVal = DOM.taskInput.value.trim();
    if (!rawVal) return;
    
    const newTask = {
      id: 'task_' + Date.now() + '_' + Math.random().toString(36).substr(2, 5),
      text: rawVal,
      completed: false,
      isActive: false,
      focusCount: 0
    };
    
    AppState.tasks.push(newTask);
    DOM.taskInput.value = '';
    
    // Auto focus first task if none is currently selected
    if (AppState.activeTaskId === null) {
      AppState.activeTaskId = newTask.id;
      newTask.isActive = true;
    }
    
    this.saveTasks();
    this.renderList();
    this.syncActiveTaskBanner();
  },
  
  toggleTaskComplete(id) {
    const task = AppState.tasks.find(t => t.id === id);
    if (!task) return;
    
    task.completed = !task.completed;
    
    // Sync statistics
    if (task.completed) {
      AppState.stats.tasksCompletedCount++;
    } else {
      AppState.stats.tasksCompletedCount = Math.max(0, AppState.stats.tasksCompletedCount - 1);
    }
    
    // If the active focus task was marked completed, we clear focus state or let it stay
    this.saveTasks();
    this.renderList();
    StatsManager.saveStats();
    StatsManager.updateStatsUI();
  },
  
  setActiveFocusTask(id) {
    AppState.tasks.forEach(t => {
      t.isActive = t.id === id;
    });
    
    AppState.activeTaskId = id;
    this.saveTasks();
    this.renderList();
    this.syncActiveTaskBanner();
  },
  
  deleteTask(id) {
    AppState.tasks = AppState.tasks.filter(t => t.id !== id);
    
    if (AppState.activeTaskId === id) {
      AppState.activeTaskId = null;
      // Re-assign next available task as active if any
      if (AppState.tasks.length > 0) {
        AppState.activeTaskId = AppState.tasks[0].id;
        AppState.tasks[0].isActive = true;
      }
    }
    
    this.saveTasks();
    this.renderList();
    this.syncActiveTaskBanner();
  },
  
  clearCompleted() {
    AppState.tasks = AppState.tasks.filter(t => !t.completed);
    
    // Verify if our active task was deleted
    const exists = AppState.tasks.some(t => t.id === AppState.activeTaskId);
    if (!exists) {
      AppState.activeTaskId = null;
      if (AppState.tasks.length > 0) {
        AppState.activeTaskId = AppState.tasks[0].id;
        AppState.tasks[0].isActive = true;
      }
    }
    
    this.saveTasks();
    this.renderList();
    this.syncActiveTaskBanner();
  },
  
  syncActiveTaskBanner() {
    const task = AppState.tasks.find(t => t.id === AppState.activeTaskId);
    if (task) {
      DOM.activeTaskText.textContent = `Focusing on: ${task.text}`;
      DOM.activeTaskBanner.style.display = 'flex';
    } else {
      DOM.activeTaskText.textContent = '';
      DOM.activeTaskBanner.style.display = 'none';
    }
  }
};

// --- STATISTICS CONTROLLER ---
const StatsManager = {
  init() {
    this.loadStats();
    this.updateStatsUI();
  },
  
  loadStats() {
    const saved = localStorage.getItem('aura_stats');
    if (saved) {
      try {
        AppState.stats = JSON.parse(saved);
      } catch(e) {
        // Fallback to default
      }
    }
  },
  
  saveStats() {
    localStorage.setItem('aura_stats', JSON.stringify(AppState.stats));
  },
  
  updateStatsUI() {
    DOM.statFocusTime.textContent = AppState.stats.focusMins;
    DOM.statSessions.textContent = AppState.stats.sessionsCompleted;
    DOM.statCompletedTasks.textContent = AppState.stats.tasksCompletedCount;
  }
};

// --- SETTINGS DIALOG HANDLERS ---
const SettingsController = {
  init() {
    // Open panel modal
    DOM.btnSettingsOpen.addEventListener('click', () => {
      this.populateFields();
      DOM.settingsDialog.showModal();
    });
    
    // Close modal on close button
    DOM.settingsCloseBtn.addEventListener('click', () => {
      DOM.settingsDialog.close();
    });
    
    // Close modal on backdrop click natively
    DOM.settingsDialog.addEventListener('click', (e) => {
      if (e.target === DOM.settingsDialog) {
        DOM.settingsDialog.close();
      }
    });
    
    // Handle form submit (Apply settings)
    DOM.settingsForm.addEventListener('submit', (e) => {
      e.preventDefault();
      this.applySettings();
      DOM.settingsDialog.close();
    });
    
    // Setup color preview on dragging hue slider
    DOM.sliderHue.addEventListener('input', (e) => {
      const previewHue = e.target.value;
      document.documentElement.style.setProperty('--current-hue', previewHue);
    });
    
    // Setup Volume controls
    DOM.sliderVolume.addEventListener('input', (e) => {
      const vol = e.target.value / 100;
      AppState.audio.chimeVolume = vol;
      SoundEngine.setAmbientVolume(vol);
    });
    
    // Simple Ambient Audio triggers
    DOM.ambientBtn.addEventListener('click', () => this.toggleAmbientAudio());
    DOM.selectAmbientSound.addEventListener('change', (e) => {
      AppState.audio.ambientType = e.target.value;
      if (AppState.audio.isAmbientPlaying && AppState.timerState === 'running') {
        SoundEngine.startAmbient(); // Restart with new preset instantly
      }
    });
  },
  
  populateFields() {
    DOM.inputFocusDur.value = AppState.durations.focus;
    DOM.inputShortDur.value = AppState.durations.short;
    DOM.inputLongDur.value = AppState.durations.long;
    
    DOM.selectAmbientSound.value = AppState.audio.ambientType;
    DOM.toggleTick.checked = AppState.audio.isTickEnabled;
    DOM.sliderVolume.value = Math.round(AppState.audio.chimeVolume * 100);
    DOM.sliderHue.value = AppState.baseHue;
  },
  
  applySettings() {
    // Validate bounds and assign
    const focusMins = Math.max(1, parseInt(DOM.inputFocusDur.value, 10) || 25);
    const shortMins = Math.max(1, parseInt(DOM.inputShortDur.value, 10) || 5);
    const longMins = Math.max(1, parseInt(DOM.inputLongDur.value, 10) || 15);
    
    AppState.durations.focus = focusMins;
    AppState.durations.short = shortMins;
    AppState.durations.long = longMins;
    TimerController.saveDurations();
    
    AppState.audio.ambientType = DOM.selectAmbientSound.value;
    AppState.audio.isTickEnabled = DOM.toggleTick.checked;
    AppState.audio.chimeVolume = DOM.sliderVolume.value / 100;
    
    AppState.baseHue = parseInt(DOM.sliderHue.value, 10) || 15;
    MODE_HUES.focus = AppState.baseHue;
    localStorage.setItem('aura_base_hue', AppState.baseHue);
    
    // Soft reset current timer interval to adapt new duration safely if not running
    if (AppState.timerState === 'idle') {
      AppState.timeLeft = AppState.durations[AppState.currentMode] * 60;
      AppState.totalDuration = AppState.timeLeft;
      TimerController.updateClockDisplay();
    }
    
    TimerController.updateThemeColors();
    
    // Play a brief visual confirmation cue or sound confirmation
    SoundEngine.playChime();
  },
  
  toggleAmbientAudio() {
    SoundEngine.init();
    
    if (AppState.audio.isAmbientPlaying) {
      AppState.audio.isAmbientPlaying = false;
      DOM.ambientPlayIcon.style.display = 'block';
      DOM.ambientPauseIcon.style.display = 'none';
      DOM.ambientBtnText.textContent = 'Listen';
      DOM.soundscapeStatusDesc.textContent = 'Ambient binaural waves and simulated rain';
      
      SoundEngine.stopAmbient();
    } else {
      AppState.audio.isAmbientPlaying = true;
      DOM.ambientPlayIcon.style.display = 'none';
      DOM.ambientPauseIcon.style.display = 'block';
      DOM.ambientBtnText.textContent = 'Mute';
      
      let soundLabel = 'Binaural Waves & Rain';
      if (AppState.audio.ambientType === 'ocean') soundLabel = 'Tidal Space Drone';
      if (AppState.audio.ambientType === 'whitenoise') soundLabel = 'Filtered Static';
      DOM.soundscapeStatusDesc.textContent = `Streaming Synthesized: ${soundLabel}`;
      
      SoundEngine.startAmbient();
    }
  }
};

// --- INITIALIZE APPLICATION ON WINDOW LOAD ---
document.addEventListener('DOMContentLoaded', () => {
  // Setup theme trigger
  DOM.btnThemeToggle.addEventListener('click', () => TimerController.toggleTheme());
  
  // Initialize Sub-controllers
  TimerController.init();
  TaskManager.init();
  StatsManager.init();
  SettingsController.init();
  
  console.log('Aura — Calm & Aesthetic Pomodoro loaded successfully.');
});
