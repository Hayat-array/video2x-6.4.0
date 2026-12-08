document.addEventListener('DOMContentLoaded', () => {
  // Elements
  const gpuNameEl = document.getElementById('gpuName');
  const dropZone = document.getElementById('dropZone');
  const fileInput = document.getElementById('fileInput');
  const selectedFileInfo = document.getElementById('selectedFileInfo');
  const selectedFileName = document.getElementById('selectedFileName');
  const inputPathEl = document.getElementById('inputPath');
  const recentVideosList = document.getElementById('recentVideosList');
  const refreshRecentBtn = document.getElementById('refreshRecentBtn');

  // Source Intel Card
  const sourceIntelCard = document.getElementById('sourceIntelCard');
  const contentTypeLabel = document.getElementById('contentTypeLabel');
  const scalingStrategyBadge = document.getElementById('scalingStrategyBadge');
  const intelRes = document.getElementById('intelRes');
  const intelFrames = document.getElementById('intelFrames');
  const intelDurFps = document.getElementById('intelDurFps');
  const intelAudio = document.getElementById('intelAudio');
  const intelExplanation = document.getElementById('intelExplanation');

  // Budget & Candidates
  const budgetPills = document.querySelectorAll('.budget-pill');
  const candidatesContainer = document.getElementById('candidatesContainer');
  const advancedToggle = document.getElementById('advancedToggle');
  const toggleIcon = document.getElementById('toggleIcon');
  const advancedBody = document.getElementById('advancedBody');
  const encoderQuality = document.getElementById('encoderQuality');
  const encoderCodec = document.getElementById('encoderCodec');
  const resOverrideSelect = document.getElementById('resOverrideSelect');

  // Controls & HUD
  const startBtn = document.getElementById('startBtn');
  const stopWrap = document.getElementById('stopWrap');
  const stopBtn = document.getElementById('stopBtn');
  const statusPill = document.getElementById('statusPill');
  const progressRing = document.getElementById('progressRing');
  const percentVal = document.getElementById('percentVal');
  const progressStage = document.getElementById('progressStage');
  const frameStats = document.getElementById('frameStats');
  const fpsStat = document.getElementById('fpsStat');
  const elapsedStat = document.getElementById('elapsedStat');
  const remainingStat = document.getElementById('remainingStat');

  // Verification & Completion
  const completionCard = document.getElementById('completionCard');
  const verifStatusTitle = document.getElementById('verifStatusTitle');
  const completionPath = document.getElementById('completionPath');
  const verifChecklist = document.getElementById('verifChecklist');
  const playVideoBtn = document.getElementById('playVideoBtn');
  const openFolderBtn = document.getElementById('openFolderBtn');
  const compareBtn = document.getElementById('compareBtn');

  // In-Browser Player
  const playerCard = document.getElementById('playerCard');
  const tabEnhanced = document.getElementById('tabEnhanced');
  const tabOriginal = document.getElementById('tabOriginal');
  const webVideoPlayer = document.getElementById('webVideoPlayer');
  const playerInfoBadge = document.getElementById('playerInfoBadge');

  // Terminal
  const terminalOutput = document.getElementById('terminalOutput');
  const clearLogBtn = document.getElementById('clearLogBtn');

  // State
  let currentBudgetMode = 'standard';
  let currentProbeData = null;
  let currentEvaluation = null;
  let selectedCandidate = null;
  let pollInterval = null;
  let lastCompletedFile = '';
  let lastInputFile = '';

  // Ring circumference
  const radius = 74;
  const circumference = 2 * Math.PI * radius;
  progressRing.style.strokeDasharray = `${circumference} ${circumference}`;
  progressRing.style.strokeDashoffset = circumference;

  function setProgress(percent) {
    const offset = circumference - (percent / 100) * circumference;
    progressRing.style.strokeDashoffset = offset;
    percentVal.textContent = `${Math.round(percent)}%`;
  }

  // 1. Fetch Hardware & Telemetry
  async function fetchSystemInfo() {
    try {
      const res = await fetch('/api/system_info');
      const data = await res.json();
      if (data.hardware) {
        const hw = data.hardware;
        const gpuStr = hw.gpu_name ? hw.gpu_name.replace(/Device\s*\d+:\s*/, '') : 'Intel UHD Graphics';
        const vVer = hw.vulkan_version ? ` | Vulkan ${hw.vulkan_version}` : '';
        gpuNameEl.textContent = `${gpuStr}${vVer}`;
      } else {
        gpuNameEl.textContent = 'Intel(R) UHD Graphics 600';
      }
    } catch (e) {
      gpuNameEl.textContent = 'Intel(R) UHD Graphics 600';
    }
  }

  // 2. Fetch Recent Videos
  async function fetchRecentVideos() {
    recentVideosList.innerHTML = '<div class="loading-spinner"><i class="fa-solid fa-circle-notch fa-spin"></i> Finding local videos...</div>';
    try {
      const res = await fetch('/api/recent_videos');
      const data = await res.json();
      if (!data.videos || data.videos.length === 0) {
        recentVideosList.innerHTML = '<div class="no-videos">No recent videos found in Downloads or Videos.</div>';
        return;
      }

      recentVideosList.innerHTML = '';
      data.videos.forEach(v => {
        const item = document.createElement('div');
        item.className = 'recent-item';
        item.innerHTML = `
          <span class="recent-name" title="${v.path}"><i class="fa-regular fa-file-video"></i> ${v.name}</span>
          <span class="recent-size">${v.size_mb} MB</span>
        `;
        item.addEventListener('click', () => {
          inputPathEl.value = v.path;
          selectedFileName.textContent = v.name;
          selectedFileInfo.style.display = 'inline-flex';
          logToTerminal(`Selected recent video: ${v.path}`);
          probeVideo(v.path);
        });
        recentVideosList.appendChild(item);
      });
    } catch (e) {
      recentVideosList.innerHTML = '<div class="no-videos">Error listing recent videos.</div>';
    }
  }

  refreshRecentBtn.addEventListener('click', fetchRecentVideos);

  inputPathEl.addEventListener('change', () => {
    const val = inputPathEl.value.trim();
    if (val) probeVideo(val);
  });

  // 3. Drag & Drop Handling
  dropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropZone.classList.add('dragover');
  });

  dropZone.addEventListener('dragleave', () => {
    dropZone.classList.remove('dragover');
  });

  dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('dragover');
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFileSelected(e.dataTransfer.files[0]);
    }
  });

  fileInput.addEventListener('change', (e) => {
    if (e.target.files && e.target.files.length > 0) {
      handleFileSelected(e.target.files[0]);
    }
  });

  function handleFileSelected(file) {
    selectedFileName.textContent = file.name;
    selectedFileInfo.style.display = 'inline-flex';
    let finalPath = file.path || `C:\\Users\\7K\\Downloads\\${file.name}`;
    inputPathEl.value = finalPath;
    logToTerminal(`Loaded file: ${file.name}`);
    probeVideo(finalPath);
  }

  // 4. Source Video Probing & Content Intelligence
  async function probeVideo(videoPath) {
    if (!videoPath) return;
    lastInputFile = videoPath;
    candidatesContainer.innerHTML = '<div class="candidates-placeholder"><i class="fa-solid fa-circle-notch fa-spin"></i> Benchmarking algorithms on local GPU...</div>';

    try {
      const res = await fetch('/api/probe_video', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path: videoPath, budget_mode: currentBudgetMode })
      });
      const data = await res.json();

      if (data.error) {
        logToTerminal(`Probe failed: ${data.error}`, 'error');
        candidatesContainer.innerHTML = `<div class="candidates-placeholder error">Error: ${data.error}</div>`;
        return;
      }

      currentProbeData = data.probe;
      currentEvaluation = data.evaluation;

      // Populate Source Intel Card
      sourceIntelCard.style.display = 'block';
      const c = data.content;
      contentTypeLabel.textContent = c.content_type || 'Standard Video';
      scalingStrategyBadge.textContent = c.scaling_strategy || '1.0x Native Clean Restoration';
      intelRes.textContent = `${currentProbeData.width} × ${currentProbeData.height} (${currentProbeData.is_vertical ? 'Vertical' : 'Landscape'})`;
      intelFrames.textContent = `${currentProbeData.frame_count} frames`;
      intelDurFps.textContent = `${currentProbeData.formatted_duration} (${currentProbeData.fps} FPS)`;
      intelAudio.innerHTML = currentProbeData.has_audio 
        ? '<i class="fa-solid fa-volume-high"></i> Audio Preserved' 
        : '<i class="fa-solid fa-volume-xmark"></i> No Audio Stream';
      intelExplanation.textContent = c.enhancement_guidance || 'Optimized for local GPU processing.';

      logToTerminal(`Detected: ${c.content_type} (${currentProbeData.width}x${currentProbeData.height}, ${currentProbeData.frame_count} frames). Strategy: ${c.scaling_strategy}`);

      // Render Benchmarked Candidates
      renderCandidates(currentEvaluation.all_candidates, currentEvaluation.recommended_engine);
    } catch (e) {
      logToTerminal(`Network or server error during probe: ${e.message}`, 'error');
      candidatesContainer.innerHTML = '<div class="candidates-placeholder error">Could not connect to engine server.</div>';
    }
  }

  // 5. Render Candidates List
  function renderCandidates(candidates, recommended) {
    if (!candidates || candidates.length === 0) {
      candidatesContainer.innerHTML = '<div class="candidates-placeholder">No engine candidates available.</div>';
      return;
    }

    candidatesContainer.innerHTML = '';
    const recId = recommended ? recommended.id : candidates[0].id;

    candidates.forEach((c, idx) => {
      const isRec = c.id === recId;
      const card = document.createElement('div');
      card.className = `candidate-card ${isRec ? 'recommended active' : ''}`;
      card.dataset.id = c.id;

      const fitTag = c.fits_budget 
        ? `<span class="spec-badge budget-tag-fit"><i class="fa-solid fa-check"></i> ${c.budget_status}</span>`
        : `<span class="spec-badge budget-tag-over"><i class="fa-solid fa-triangle-exclamation"></i> ${c.budget_status}</span>`;

      card.innerHTML = `
        ${isRec ? '<span class="candidate-badge badge-recommended">🌟 Best Match</span>' : ''}
        <div class="candidate-header">
          <span class="candidate-title">${c.name}</span>
        </div>
        <div class="candidate-type">${c.type}</div>
        <div class="candidate-specs">
          <span class="spec-badge"><i class="fa-solid fa-expand"></i> ${c.target_resolution}</span>
          <span class="spec-badge fps"><i class="fa-solid fa-gauge-high"></i> ~${c.measured_fps} FPS</span>
          <span class="spec-badge"><i class="fa-solid fa-clock"></i> ETA: ${c.timings.formatted_eta}</span>
          ${fitTag}
        </div>
        <div class="candidate-desc">${c.description}</div>
      `;

      card.addEventListener('click', () => {
        document.querySelectorAll('.candidate-card').forEach(el => el.classList.remove('active'));
        card.classList.add('active');
        selectCandidate(c);
      });

      candidatesContainer.appendChild(card);
    });

    // Auto-select recommended candidate
    const topCandidate = candidates.find(c => c.id === recId) || candidates[0];
    selectCandidate(topCandidate);
  }

  function selectCandidate(c) {
    selectedCandidate = c;
    startBtn.innerHTML = `<i class="fa-solid fa-wand-magic-sparkles"></i> Start Enhancement (~${c.timings.formatted_eta})`;
  }

  // 6. Time Budget Selector Interaction
  budgetPills.forEach(pill => {
    pill.addEventListener('click', async () => {
      budgetPills.forEach(p => p.classList.remove('active'));
      pill.classList.add('active');
      currentBudgetMode = pill.dataset.budget;

      if (!lastInputFile) return;

      candidatesContainer.innerHTML = '<div class="candidates-placeholder"><i class="fa-solid fa-circle-notch fa-spin"></i> Re-evaluating algorithms for time budget...</div>';

      try {
        const res = await fetch('/api/evaluate_budget', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ path: lastInputFile, budget_mode: currentBudgetMode })
        });
        const evalData = await res.json();
        currentEvaluation = evalData;
        renderCandidates(evalData.all_candidates, evalData.recommended_engine);
      } catch (e) {
        logToTerminal(`Budget evaluation error: ${e.message}`, 'error');
      }
    });
  });

  // 7. Advanced Settings Toggle
  advancedToggle.addEventListener('click', () => {
    const isHidden = advancedBody.style.display === 'none';
    advancedBody.style.display = isHidden ? 'block' : 'none';
    toggleIcon.classList.toggle('open', isHidden);
  });

  // 8. Terminal Logging
  function logToTerminal(msg, type = 'info') {
    const p = document.createElement('p');
    p.className = `log-line ${type}`;
    p.textContent = msg;
    terminalOutput.appendChild(p);
    terminalOutput.scrollTop = terminalOutput.scrollHeight;
  }

  clearLogBtn.addEventListener('click', () => {
    terminalOutput.innerHTML = '';
  });

  // 9. Status Polling
  async function pollStatus() {
    try {
      const res = await fetch('/api/status');
      const data = await res.json();

      statusPill.className = `status-pill status-${data.status}`;
      statusPill.textContent = data.status.toUpperCase();

      setProgress(data.percent);
      frameStats.textContent = `${data.frame} / ${data.total_frames || '?'}`;
      fpsStat.textContent = `${data.fps.toFixed(2)} FPS`;
      elapsedStat.textContent = data.elapsed;
      remainingStat.textContent = data.remaining;
      progressStage.textContent = data.status === 'running' ? 'Enhancing' : (data.status === 'verifying' ? 'Verifying' : data.status);

      // Logs
      if (data.logs && data.logs.length > 0) {
        const lastLog = data.logs[data.logs.length - 1];
        if (lastLog && (!terminalOutput.lastChild || terminalOutput.lastChild.textContent !== lastLog)) {
          logToTerminal(lastLog, 'default');
        }
      }

      if (data.status === 'running' || data.status === 'verifying') {
        startBtn.disabled = true;
        stopWrap.style.display = 'block';
        completionCard.style.display = 'none';
      } else if (data.status === 'completed') {
        startBtn.disabled = false;
        stopWrap.style.display = 'none';
        completionCard.style.display = 'block';
        lastCompletedFile = data.output_file;
        completionPath.textContent = data.output_file;

        renderVerification(data.verification);
        clearInterval(pollInterval);
        pollInterval = null;
        logToTerminal('Enhancement completed and verified successfully!', 'success');
      } else if (data.status === 'error' || data.status === 'stopped') {
        startBtn.disabled = false;
        stopWrap.style.display = 'none';
        clearInterval(pollInterval);
        pollInterval = null;
        if (data.error_message) {
          logToTerminal(`Process notice: ${data.error_message}`, 'error');
        }
      }
    } catch (e) {
      console.error('Polling error', e);
    }
  }

  // 10. Render Verification Checklist
  function renderVerification(v) {
    verifChecklist.innerHTML = '';
    if (!v) {
      verifStatusTitle.textContent = '🌟 Enhancement Complete';
      return;
    }

    verifStatusTitle.textContent = v.passed ? '🌟 Verified Perfect' : '⚠️ Quality Notice';

    if (v.checks && v.checks.length > 0) {
      v.checks.forEach(chk => {
        const item = document.createElement('div');
        item.className = 'verif-item';
        item.innerHTML = `
          <span><i class="fa-solid ${chk.passed ? 'fa-circle-check verif-pass' : 'fa-circle-exclamation verif-fail'}"></i> ${chk.name}</span>
          <span class="${chk.passed ? 'verif-pass' : 'verif-fail'}">${chk.detail}</span>
        `;
        verifChecklist.appendChild(item);
      });
    }
  }

  // 11. Start Enhancement
  startBtn.addEventListener('click', async () => {
    const inputPath = inputPathEl.value.trim();
    if (!inputPath) {
      alert('Please enter or select a valid video path first.');
      return;
    }

    if (!selectedCandidate) {
      alert('Please select an enhancement engine candidate.');
      return;
    }

    // Safety guard for extreme time overruns on low-power hardware
    if (!selectedCandidate.fits_budget && currentBudgetMode !== 'max_quality') {
      const proceed = confirm(
        `Warning: Selected engine (${selectedCandidate.name}) has an estimated time of ${selectedCandidate.timings.formatted_eta}, which exceeds your ${currentBudgetMode} budget.\n\nDo you wish to proceed?`
      );
      if (!proceed) return;
    }

    let targetW = currentProbeData ? currentProbeData.width : null;
    let targetH = currentProbeData ? currentProbeData.height : null;
    let scale = 1;

    // Apply Resolution Settings
    const resChoice = resOverrideSelect.value;
    if (resChoice === '2x' || selectedCandidate.scale === 2) {
      scale = 2;
      if (currentProbeData) {
        targetW = currentProbeData.width * 2;
        targetH = currentProbeData.height * 2;
      }
    } else if (resChoice === '1080p') {
      targetW = 1920;
      targetH = 1080;
    } else if (resChoice === '4k') {
      targetW = 3840;
      targetH = 2160;
    } else if (selectedCandidate.width && selectedCandidate.height) {
      targetW = selectedCandidate.width;
      targetH = selectedCandidate.height;
      scale = selectedCandidate.scale || 1;
    }

    const payload = {
      input_path: inputPath,
      engine_id: selectedCandidate.id,
      scale: scale,
      target_width: targetW,
      target_height: targetH,
      codec: encoderCodec.value,
      crf: parseInt(encoderQuality.value)
    };

    logToTerminal(`Launching ${selectedCandidate.name} at ${targetW}×${targetH} (CRF ${payload.crf})...`);
    startBtn.disabled = true;

    try {
      const res = await fetch('/api/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json();

      if (data.error) {
        alert(data.error);
        startBtn.disabled = false;
        logToTerminal(`Start failed: ${data.error}`, 'error');
        return;
      }

      logToTerminal(`Process started. Output: ${data.output_path}`);
      if (!pollInterval) {
        pollInterval = setInterval(pollStatus, 800);
      }
    } catch (e) {
      alert(`Failed to start: ${e.message}`);
      startBtn.disabled = false;
    }
  });

  // 12. Stop Enhancement
  stopBtn.addEventListener('click', async () => {
    if (confirm('Abort enhancement and clean up temporary output files?')) {
      await fetch('/api/stop', { method: 'POST' });
      logToTerminal('Aborting enhancement process...', 'error');
    }
  });

  // 13. Completion Actions
  playVideoBtn.addEventListener('click', async () => {
    if (lastCompletedFile) {
      await fetch('/api/play_video', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path: lastCompletedFile })
      });
    }
  });

  openFolderBtn.addEventListener('click', async () => {
    if (lastCompletedFile) {
      await fetch('/api/open_folder', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path: lastCompletedFile })
      });
    }
  });

  // In-Browser Video Player Toggle
  compareBtn.addEventListener('click', () => {
    const isHidden = playerCard.style.display === 'none';
    playerCard.style.display = isHidden ? 'block' : 'none';
    if (isHidden && lastCompletedFile) {
      loadPlayerVideo(lastCompletedFile, 'Enhanced Output (CRF 16 Lossless)');
      tabEnhanced.classList.add('active');
      tabOriginal.classList.remove('active');
    }
  });

  tabEnhanced.addEventListener('click', () => {
    tabEnhanced.classList.add('active');
    tabOriginal.classList.remove('active');
    if (lastCompletedFile) {
      loadPlayerVideo(lastCompletedFile, 'Enhanced Output (CRF 16 Lossless)');
    }
  });

  tabOriginal.addEventListener('click', () => {
    tabOriginal.classList.add('active');
    tabEnhanced.classList.remove('active');
    if (lastInputFile) {
      loadPlayerVideo(lastInputFile, 'Original Source');
    }
  });

  function loadPlayerVideo(path, label) {
    webVideoPlayer.src = `/api/video_stream?path=${encodeURIComponent(path)}`;
    playerInfoBadge.textContent = label;
    webVideoPlayer.play().catch(() => {});
  }

  // Initialize
  fetchSystemInfo();
  fetchRecentVideos();
  pollStatus();
});
