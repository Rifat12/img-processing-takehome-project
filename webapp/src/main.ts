/**
 * 🌑 Realistic Shadow Generator - Web Application
 * Main entry point
 */

import './styles.css';
import {
  LightSettings,
  ShadowSettings,
  defaultLightSettings,
  defaultShadowSettings,
  generateShadow,
  compositeImages,
  extractMask,
  resizeImageData
} from './shadow-engine';

// State
interface AppState {
  foregroundImage: ImageData | null;
  foregroundFileName: string;
  backgroundImage: ImageData | null;
  backgroundFileName: string;
  depthMap: ImageData | null;
  depthMapFileName: string;
  mask: ImageData | null;
  shadow: ImageData | null;
  composite: ImageData | null;
  light: LightSettings;
  shadowSettings: ShadowSettings;
  position: { x: number; y: number };
  activeTab: 'composite' | 'shadow' | 'mask' | 'foreground' | 'background';
  isProcessing: boolean;
  status: string;
}

const state: AppState = {
  foregroundImage: null,
  foregroundFileName: '',
  backgroundImage: null,
  backgroundFileName: '',
  depthMap: null,
  depthMapFileName: '',
  mask: null,
  shadow: null,
  composite: null,
  light: { ...defaultLightSettings },
  shadowSettings: { ...defaultShadowSettings },
  position: { x: 0, y: 0 },
  activeTab: 'composite',
  isProcessing: false,
  status: 'Ready - Load foreground and background images to begin'
};

// DOM Elements
let app: HTMLElement;

/**
 * Initialize the application
 */
function init() {
  app = document.getElementById('app')!;
  render();
}

/**
 * Main render function
 */
function render() {
  app.innerHTML = `
    ${renderHeader()}
    <div class="main-container">
      ${renderControlsPanel()}
      ${renderPreviewArea()}
    </div>
    ${renderStatusBar()}
    ${state.isProcessing ? renderLoadingOverlay() : ''}
  `;
  
  attachEventListeners();
}

/**
 * Render header
 */
function renderHeader(): string {
  return `
    <header class="header">
      <h1>
        <span class="icon">🌑</span>
        Realistic Shadow Generator
      </h1>
      <div class="header-actions">
        <button class="btn btn-secondary" id="btn-reset">
          🔄 Reset All
        </button>
      </div>
    </header>
  `;
}

/**
 * Render controls panel
 */
function renderControlsPanel(): string {
  return `
    <aside class="controls-panel">
      <!-- Image Loading Section -->
      <div class="control-section">
        <div class="section-header">
          <span class="icon">📁</span>
          <h3>Load Images</h3>
        </div>
        
        <div class="upload-zone ${state.foregroundImage ? 'has-image' : ''}" id="fg-upload-zone">
          <span class="icon">🧍</span>
          <p>Foreground Image</p>
          ${state.foregroundFileName ? `<div class="filename">${state.foregroundFileName}</div>` : '<p>Click to upload</p>'}
        </div>
        <input type="file" id="fg-input" accept="image/*">
        
        <div class="upload-zone ${state.backgroundImage ? 'has-image' : ''}" id="bg-upload-zone">
          <span class="icon">🏫</span>
          <p>Background Image</p>
          ${state.backgroundFileName ? `<div class="filename">${state.backgroundFileName}</div>` : '<p>Click to upload</p>'}
        </div>
        <input type="file" id="bg-input" accept="image/*">
        
        <div class="upload-zone ${state.depthMap ? 'has-image' : ''}" id="depth-upload-zone">
          <span class="icon">🌫️</span>
          <p>Depth Map (Optional)</p>
          ${state.depthMapFileName ? `<div class="filename">${state.depthMapFileName}</div>` : '<p>Click to upload</p>'}
        </div>
        <input type="file" id="depth-input" accept="image/*">
      </div>
      
      <!-- Light Settings Section -->
      <div class="control-section">
        <div class="section-header">
          <span class="icon">💡</span>
          <h3>Light Settings</h3>
        </div>
        
        <div class="slider-group">
          <div class="slider-label">
            <span>Angle (0-360°)</span>
            <span class="value">${state.light.angle}°</span>
          </div>
          <input type="range" id="light-angle" min="0" max="360" value="${state.light.angle}">
        </div>
        
        <div class="slider-group">
          <div class="slider-label">
            <span>Elevation (0-90°)</span>
            <span class="value">${state.light.elevation}°</span>
          </div>
          <input type="range" id="light-elevation" min="0" max="90" value="${state.light.elevation}">
        </div>
        
        <div class="slider-group">
          <div class="slider-label">
            <span>Intensity</span>
            <span class="value">${state.light.intensity.toFixed(2)}</span>
          </div>
          <input type="range" id="light-intensity" min="0" max="100" value="${state.light.intensity * 100}">
        </div>
        
        <div class="slider-group">
          <div class="slider-label">
            <span>Softness</span>
            <span class="value">${state.light.softness.toFixed(2)}</span>
          </div>
          <input type="range" id="light-softness" min="0" max="200" value="${state.light.softness * 100}">
        </div>
      </div>
      
      <!-- Shadow Settings Section -->
      <div class="control-section">
        <div class="section-header">
          <span class="icon">🖤</span>
          <h3>Shadow Settings</h3>
        </div>
        
        <div class="slider-group">
          <div class="slider-label">
            <span>Contact Darkness</span>
            <span class="value">${state.shadowSettings.contactDarkness.toFixed(2)}</span>
          </div>
          <input type="range" id="contact-darkness" min="0" max="100" value="${state.shadowSettings.contactDarkness * 100}">
        </div>
        
        <div class="slider-group">
          <div class="slider-label">
            <span>Contact Sharpness</span>
            <span class="value">${state.shadowSettings.contactSharpness.toFixed(2)}</span>
          </div>
          <input type="range" id="contact-sharpness" min="0" max="100" value="${state.shadowSettings.contactSharpness * 100}">
        </div>
        
        <div class="slider-group">
          <div class="slider-label">
            <span>Falloff Distance</span>
            <span class="value">${state.shadowSettings.falloffDistance.toFixed(2)}</span>
          </div>
          <input type="range" id="falloff-distance" min="10" max="300" value="${state.shadowSettings.falloffDistance * 100}">
        </div>
        
        <div class="slider-group">
          <div class="slider-label">
            <span>Blur Growth</span>
            <span class="value">${state.shadowSettings.blurGrowth.toFixed(2)}</span>
          </div>
          <input type="range" id="blur-growth" min="0" max="300" value="${state.shadowSettings.blurGrowth * 100}">
        </div>
      </div>
      
      <!-- Position Section -->
      <div class="control-section">
        <div class="section-header">
          <span class="icon">📍</span>
          <h3>Subject Position</h3>
        </div>
        
        <div class="slider-group">
          <div class="slider-label">
            <span>X Offset</span>
            <span class="value">${state.position.x}px</span>
          </div>
          <input type="range" id="pos-x" min="-500" max="500" value="${state.position.x}">
        </div>
        
        <div class="slider-group">
          <div class="slider-label">
            <span>Y Offset</span>
            <span class="value">${state.position.y}px</span>
          </div>
          <input type="range" id="pos-y" min="-500" max="500" value="${state.position.y}">
        </div>
      </div>
      
      <!-- Actions Section -->
      <div class="control-section">
        <div class="section-header">
          <span class="icon">⚡</span>
          <h3>Actions</h3>
        </div>
        
        <div class="btn-group">
          <button class="btn btn-secondary" id="btn-extract" ${!state.foregroundImage ? 'disabled' : ''}>
            ✂️ Extract Subject
          </button>
          <button class="btn btn-secondary" id="btn-generate" ${!state.mask ? 'disabled' : ''}>
            🌑 Generate Shadow
          </button>
          <button class="btn btn-primary" id="btn-composite" ${!canComposite() ? 'disabled' : ''}>
            🖼️ Create Composite
          </button>
        </div>
      </div>
      
      <!-- Export Section -->
      <div class="control-section">
        <div class="section-header">
          <span class="icon">💾</span>
          <h3>Export</h3>
        </div>
        
        <div class="btn-group">
          <button class="btn btn-accent" id="btn-export" ${!state.composite ? 'disabled' : ''}>
            📦 Download All
          </button>
        </div>
      </div>
    </aside>
  `;
}

/**
 * Render preview area
 */
function renderPreviewArea(): string {
  const tabs = [
    { id: 'composite', label: '🖼️ Composite' },
    { id: 'shadow', label: '🖤 Shadow' },
    { id: 'mask', label: '✂️ Mask' },
    { id: 'foreground', label: '🧍 Foreground' },
    { id: 'background', label: '🏫 Background' }
  ];
  
  return `
    <main class="preview-area">
      <div class="preview-tabs">
        ${tabs.map(tab => `
          <button class="preview-tab ${state.activeTab === tab.id ? 'active' : ''}" 
                  data-tab="${tab.id}">
            ${tab.label}
          </button>
        `).join('')}
      </div>
      <div class="preview-content">
        ${renderPreviewContent()}
      </div>
    </main>
  `;
}

/**
 * Render preview content based on active tab
 */
function renderPreviewContent(): string {
  let imageData: ImageData | null = null;
  let placeholder = '';
  
  switch (state.activeTab) {
    case 'composite':
      imageData = state.composite;
      placeholder = 'Create composite to see result';
      break;
    case 'shadow':
      imageData = state.shadow;
      placeholder = 'Generate shadow first';
      break;
    case 'mask':
      imageData = state.mask;
      placeholder = 'Extract subject first';
      break;
    case 'foreground':
      imageData = state.foregroundImage;
      placeholder = 'Load foreground image';
      break;
    case 'background':
      imageData = state.backgroundImage;
      placeholder = 'Load background image';
      break;
  }
  
  if (imageData) {
    return `
      <div class="preview-canvas-container">
        <canvas id="preview-canvas" class="preview-canvas"></canvas>
      </div>
    `;
  }
  
  return `
    <div class="preview-placeholder">
      <span class="icon">🖼️</span>
      <p>${placeholder}</p>
    </div>
  `;
}

/**
 * Render status bar
 */
function renderStatusBar(): string {
  return `
    <footer class="status-bar">
      <div class="status-icon ${state.composite ? 'success' : ''}">
        ${state.status}
      </div>
      <div>
        Shadow Generator v1.0.0
      </div>
    </footer>
  `;
}

/**
 * Render loading overlay
 */
function renderLoadingOverlay(): string {
  return `
    <div class="loading-overlay">
      <div class="loading-spinner"></div>
      <div class="loading-text">${state.status}</div>
    </div>
  `;
}

/**
 * Check if we can create composite
 */
function canComposite(): boolean {
  return !!(state.mask && state.shadow && state.backgroundImage);
}

/**
 * Attach event listeners
 */
function attachEventListeners() {
  // File uploads
  document.getElementById('fg-upload-zone')?.addEventListener('click', () => {
    document.getElementById('fg-input')?.click();
  });
  document.getElementById('bg-upload-zone')?.addEventListener('click', () => {
    document.getElementById('bg-input')?.click();
  });
  document.getElementById('depth-upload-zone')?.addEventListener('click', () => {
    document.getElementById('depth-input')?.click();
  });
  
  document.getElementById('fg-input')?.addEventListener('change', handleForegroundUpload);
  document.getElementById('bg-input')?.addEventListener('change', handleBackgroundUpload);
  document.getElementById('depth-input')?.addEventListener('change', handleDepthUpload);
  
  // Sliders - Light
  document.getElementById('light-angle')?.addEventListener('input', (e) => {
    state.light.angle = parseInt((e.target as HTMLInputElement).value);
    updateSliderLabels();
  });
  document.getElementById('light-elevation')?.addEventListener('input', (e) => {
    state.light.elevation = parseInt((e.target as HTMLInputElement).value);
    updateSliderLabels();
  });
  document.getElementById('light-intensity')?.addEventListener('input', (e) => {
    state.light.intensity = parseInt((e.target as HTMLInputElement).value) / 100;
    updateSliderLabels();
  });
  document.getElementById('light-softness')?.addEventListener('input', (e) => {
    state.light.softness = parseInt((e.target as HTMLInputElement).value) / 100;
    updateSliderLabels();
  });
  
  // Sliders - Shadow
  document.getElementById('contact-darkness')?.addEventListener('input', (e) => {
    state.shadowSettings.contactDarkness = parseInt((e.target as HTMLInputElement).value) / 100;
    updateSliderLabels();
  });
  document.getElementById('contact-sharpness')?.addEventListener('input', (e) => {
    state.shadowSettings.contactSharpness = parseInt((e.target as HTMLInputElement).value) / 100;
    updateSliderLabels();
  });
  document.getElementById('falloff-distance')?.addEventListener('input', (e) => {
    state.shadowSettings.falloffDistance = parseInt((e.target as HTMLInputElement).value) / 100;
    updateSliderLabels();
  });
  document.getElementById('blur-growth')?.addEventListener('input', (e) => {
    state.shadowSettings.blurGrowth = parseInt((e.target as HTMLInputElement).value) / 100;
    updateSliderLabels();
  });
  
  // Position sliders
  document.getElementById('pos-x')?.addEventListener('input', (e) => {
    state.position.x = parseInt((e.target as HTMLInputElement).value);
    updateSliderLabels();
  });
  document.getElementById('pos-y')?.addEventListener('input', (e) => {
    state.position.y = parseInt((e.target as HTMLInputElement).value);
    updateSliderLabels();
  });
  
  // Action buttons
  document.getElementById('btn-extract')?.addEventListener('click', extractSubject);
  document.getElementById('btn-generate')?.addEventListener('click', generateShadowAction);
  document.getElementById('btn-composite')?.addEventListener('click', createComposite);
  document.getElementById('btn-export')?.addEventListener('click', exportAll);
  document.getElementById('btn-reset')?.addEventListener('click', resetAll);
  
  // Preview tabs
  document.querySelectorAll('.preview-tab').forEach(tab => {
    tab.addEventListener('click', (e) => {
      state.activeTab = (e.target as HTMLElement).dataset.tab as typeof state.activeTab;
      render();
      renderPreviewCanvas();
    });
  });
  
  // Render preview canvas after DOM update
  requestAnimationFrame(renderPreviewCanvas);
}

/**
 * Update slider labels without full re-render
 */
function updateSliderLabels() {
  // This is called on slider input - minimal DOM updates
  const labels = document.querySelectorAll('.slider-label .value');
  // Just re-render for simplicity
  render();
  renderPreviewCanvas();
}

/**
 * Render image to preview canvas
 */
function renderPreviewCanvas() {
  const canvas = document.getElementById('preview-canvas') as HTMLCanvasElement;
  if (!canvas) return;
  
  let imageData: ImageData | null = null;
  switch (state.activeTab) {
    case 'composite': imageData = state.composite; break;
    case 'shadow': imageData = state.shadow; break;
    case 'mask': imageData = state.mask; break;
    case 'foreground': imageData = state.foregroundImage; break;
    case 'background': imageData = state.backgroundImage; break;
  }
  
  if (!imageData) return;
  
  canvas.width = imageData.width;
  canvas.height = imageData.height;
  
  const ctx = canvas.getContext('2d')!;
  ctx.putImageData(imageData, 0, 0);
  
  // Scale canvas display
  const maxSize = 700;
  const scale = Math.min(maxSize / imageData.width, maxSize / imageData.height, 1);
  canvas.style.width = `${imageData.width * scale}px`;
  canvas.style.height = `${imageData.height * scale}px`;
}

/**
 * Load image from file input
 */
async function loadImageFromFile(file: File): Promise<ImageData> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => {
      const canvas = document.createElement('canvas');
      canvas.width = img.width;
      canvas.height = img.height;
      const ctx = canvas.getContext('2d')!;
      ctx.drawImage(img, 0, 0);
      resolve(ctx.getImageData(0, 0, img.width, img.height));
    };
    img.onerror = reject;
    img.src = URL.createObjectURL(file);
  });
}

/**
 * Handle foreground image upload
 */
async function handleForegroundUpload(e: Event) {
  const input = e.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  
  state.status = 'Loading foreground image...';
  render();
  
  try {
    state.foregroundImage = await loadImageFromFile(file);
    state.foregroundFileName = file.name;
    state.mask = null;
    state.shadow = null;
    state.composite = null;
    state.status = `Loaded foreground: ${file.name}`;
    state.activeTab = 'foreground';
    render();
    renderPreviewCanvas();
  } catch (err) {
    state.status = `Error loading image: ${err}`;
    render();
  }
}

/**
 * Handle background image upload
 */
async function handleBackgroundUpload(e: Event) {
  const input = e.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  
  state.status = 'Loading background image...';
  render();
  
  try {
    state.backgroundImage = await loadImageFromFile(file);
    state.backgroundFileName = file.name;
    state.composite = null;
    state.status = `Loaded background: ${file.name}`;
    state.activeTab = 'background';
    render();
    renderPreviewCanvas();
  } catch (err) {
    state.status = `Error loading image: ${err}`;
    render();
  }
}

/**
 * Handle depth map upload
 */
async function handleDepthUpload(e: Event) {
  const input = e.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  
  state.status = 'Loading depth map...';
  render();
  
  try {
    state.depthMap = await loadImageFromFile(file);
    state.depthMapFileName = file.name;
    state.status = `Loaded depth map: ${file.name}`;
    render();
  } catch (err) {
    state.status = `Error loading depth map: ${err}`;
    render();
  }
}

/**
 * Extract subject from foreground
 */
async function extractSubject() {
  if (!state.foregroundImage) return;
  
  state.isProcessing = true;
  state.status = 'Extracting subject... (this may take a moment)';
  render();
  
  try {
    // Try to use @imgly/background-removal if available
    const { removeBackground } = await import('@imgly/background-removal');
    
    // Convert ImageData to blob
    const canvas = document.createElement('canvas');
    canvas.width = state.foregroundImage.width;
    canvas.height = state.foregroundImage.height;
    const ctx = canvas.getContext('2d')!;
    ctx.putImageData(state.foregroundImage, 0, 0);
    
    const blob = await new Promise<Blob>((resolve) => {
      canvas.toBlob((b) => resolve(b!), 'image/png');
    });
    
    // Remove background
    const resultBlob = await removeBackground(blob);
    const resultUrl = URL.createObjectURL(resultBlob);
    
    // Load result
    const img = new Image();
    await new Promise((resolve, reject) => {
      img.onload = resolve;
      img.onerror = reject;
      img.src = resultUrl;
    });
    
    // Get image data with alpha
    const resultCanvas = document.createElement('canvas');
    resultCanvas.width = img.width;
    resultCanvas.height = img.height;
    const resultCtx = resultCanvas.getContext('2d')!;
    resultCtx.drawImage(img, 0, 0);
    const resultImageData = resultCtx.getImageData(0, 0, img.width, img.height);
    
    // Extract mask from alpha channel
    state.mask = extractMask(resultImageData);
    
    // Update foreground to be the cutout version
    state.foregroundImage = resultImageData;
    
    state.status = 'Subject extracted successfully!';
    state.activeTab = 'mask';
  } catch (err) {
    // Fallback: simple threshold-based extraction
    console.warn('Background removal library not available, using fallback:', err);
    state.mask = extractMask(state.foregroundImage);
    state.status = 'Mask extracted (using fallback method)';
    state.activeTab = 'mask';
  }
  
  state.isProcessing = false;
  render();
  renderPreviewCanvas();
}

/**
 * Generate shadow from mask
 */
function generateShadowAction() {
  if (!state.mask) return;
  
  state.isProcessing = true;
  state.status = 'Generating shadow...';
  render();
  
  // Use setTimeout to allow UI update
  setTimeout(() => {
    try {
      state.shadow = generateShadow(
        state.mask!,
        state.light,
        state.shadowSettings,
        state.depthMap || undefined
      );
      
      state.status = 'Shadow generated successfully!';
      state.activeTab = 'shadow';
    } catch (err) {
      state.status = `Error generating shadow: ${err}`;
    }
    
    state.isProcessing = false;
    render();
    renderPreviewCanvas();
  }, 50);
}

/**
 * Create final composite
 */
function createComposite() {
  if (!state.foregroundImage || !state.backgroundImage || !state.mask || !state.shadow) return;
  
  state.isProcessing = true;
  state.status = 'Creating composite...';
  render();
  
  setTimeout(() => {
    try {
      const bgWidth = state.backgroundImage!.width;
      const bgHeight = state.backgroundImage!.height;
      const fgWidth = state.foregroundImage!.width;
      const fgHeight = state.foregroundImage!.height;
      
      // Scale foreground to fit background
      const scale = Math.min(bgWidth / fgWidth, bgHeight / fgHeight) * 0.8;
      const newWidth = Math.round(fgWidth * scale);
      const newHeight = Math.round(fgHeight * scale);
      
      const fgResized = resizeImageData(state.foregroundImage!, newWidth, newHeight);
      const maskResized = resizeImageData(state.mask!, newWidth, newHeight);
      const shadowResized = resizeImageData(state.shadow!, newWidth, newHeight);
      
      // Calculate centered position
      const centerX = Math.round((bgWidth - newWidth) / 2) + state.position.x;
      const centerY = Math.round((bgHeight - newHeight) / 2) + state.position.y;
      
      state.composite = compositeImages(
        fgResized,
        state.backgroundImage!,
        maskResized,
        shadowResized,
        { x: centerX, y: centerY }
      );
      
      state.status = 'Composite created successfully!';
      state.activeTab = 'composite';
    } catch (err) {
      state.status = `Error creating composite: ${err}`;
    }
    
    state.isProcessing = false;
    render();
    renderPreviewCanvas();
  }, 50);
}

/**
 * Export all images
 */
function exportAll() {
  const downloadImage = (imageData: ImageData, filename: string) => {
    const canvas = document.createElement('canvas');
    canvas.width = imageData.width;
    canvas.height = imageData.height;
    const ctx = canvas.getContext('2d')!;
    ctx.putImageData(imageData, 0, 0);
    
    const link = document.createElement('a');
    link.download = filename;
    link.href = canvas.toDataURL('image/png');
    link.click();
  };
  
  if (state.composite) downloadImage(state.composite, 'composite.png');
  if (state.shadow) downloadImage(state.shadow, 'shadow_only.png');
  if (state.mask) downloadImage(state.mask, 'mask_debug.png');
  
  state.status = 'All images downloaded!';
  render();
}

/**
 * Reset all state
 */
function resetAll() {
  state.foregroundImage = null;
  state.foregroundFileName = '';
  state.backgroundImage = null;
  state.backgroundFileName = '';
  state.depthMap = null;
  state.depthMapFileName = '';
  state.mask = null;
  state.shadow = null;
  state.composite = null;
  state.light = { ...defaultLightSettings };
  state.shadowSettings = { ...defaultShadowSettings };
  state.position = { x: 0, y: 0 };
  state.activeTab = 'composite';
  state.status = 'Reset complete - Load images to begin';
  render();
}

// Initialize app
document.addEventListener('DOMContentLoaded', init);
