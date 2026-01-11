/**
 * 🌑 Realistic Shadow Engine
 * Core algorithms for generating realistic shadows in browser
 */

export interface LightSettings {
  angle: number;        // 0-360 degrees (direction light comes FROM)
  elevation: number;    // 0-90 degrees (height of light source)
  intensity: number;    // Shadow darkness (0-1)
  softness: number;     // Shadow edge softness multiplier
}

export interface ShadowSettings {
  contactDarkness: number;   // Darkness at contact point (0-1)
  contactSharpness: number;  // How sharp contact shadow is (0-1)
  falloffDistance: number;   // How far shadow extends (multiplier)
  blurGrowth: number;        // How fast blur increases with distance
  opacityDecay: number;      // How fast opacity decreases with distance
}

export const defaultLightSettings: LightSettings = {
  angle: 135,
  elevation: 45,
  intensity: 0.7,
  softness: 1.0
};

export const defaultShadowSettings: ShadowSettings = {
  contactDarkness: 0.9,
  contactSharpness: 0.8,
  falloffDistance: 1.0,
  blurGrowth: 1.5,
  opacityDecay: 0.6
};

/**
 * Calculate shadow offset based on light direction
 * 
 * Angle convention:
 *   0° = light from right, shadow goes left
 *   45° = light from upper-right, shadow goes lower-left
 *   90° = light from top, shadow goes down
 *   135° = light from upper-left, shadow goes lower-right
 *   180° = light from left, shadow goes right
 *   270° = light from bottom, shadow goes up
 */
function calculateShadowOffset(
  lightAngle: number,
  lightElevation: number,
  shadowLength: number
): { x: number; y: number } {
  // Convert to radians
  const lightAngleRad = (lightAngle * Math.PI) / 180;
  
  // Higher elevation = shorter shadow
  const elevationFactor = Math.cos((lightElevation * Math.PI) / 180);
  
  // Shadow goes in OPPOSITE direction of light
  // In image coords: +X is right, +Y is down
  return {
    x: -Math.cos(lightAngleRad) * shadowLength * elevationFactor,
    y: Math.sin(lightAngleRad) * shadowLength * elevationFactor
  };
}

/**
 * Apply box blur to ImageData
 */
function boxBlur(imageData: ImageData, radius: number): ImageData {
  const { width, height, data } = imageData;
  const output = new Uint8ClampedArray(data.length);
  
  radius = Math.floor(radius);
  if (radius < 1) {
    output.set(data);
    return new ImageData(output, width, height);
  }
  
  const kernelSize = radius * 2 + 1;
  const kernelArea = kernelSize * kernelSize;
  
  // Horizontal pass
  const temp = new Float32Array(data.length);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      let sumR = 0, sumG = 0, sumB = 0, sumA = 0;
      let count = 0;
      
      for (let kx = -radius; kx <= radius; kx++) {
        const px = Math.min(Math.max(x + kx, 0), width - 1);
        const idx = (y * width + px) * 4;
        sumR += data[idx];
        sumG += data[idx + 1];
        sumB += data[idx + 2];
        sumA += data[idx + 3];
        count++;
      }
      
      const outIdx = (y * width + x) * 4;
      temp[outIdx] = sumR / count;
      temp[outIdx + 1] = sumG / count;
      temp[outIdx + 2] = sumB / count;
      temp[outIdx + 3] = sumA / count;
    }
  }
  
  // Vertical pass
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      let sumR = 0, sumG = 0, sumB = 0, sumA = 0;
      let count = 0;
      
      for (let ky = -radius; ky <= radius; ky++) {
        const py = Math.min(Math.max(y + ky, 0), height - 1);
        const idx = (py * width + x) * 4;
        sumR += temp[idx];
        sumG += temp[idx + 1];
        sumB += temp[idx + 2];
        sumA += temp[idx + 3];
        count++;
      }
      
      const outIdx = (y * width + x) * 4;
      output[outIdx] = sumR / count;
      output[outIdx + 1] = sumG / count;
      output[outIdx + 2] = sumB / count;
      output[outIdx + 3] = sumA / count;
    }
  }
  
  return new ImageData(output, width, height);
}

/**
 * Stack blur (faster approximation of Gaussian blur)
 */
function stackBlur(imageData: ImageData, radius: number): ImageData {
  // Apply box blur multiple times for Gaussian-like effect
  let result = imageData;
  const passes = 3;
  const passRadius = Math.ceil(radius / passes);
  
  for (let i = 0; i < passes; i++) {
    result = boxBlur(result, passRadius);
  }
  
  return result;
}

/**
 * Extract alpha channel as mask from ImageData
 */
export function extractMask(imageData: ImageData): ImageData {
  const { width, height, data } = imageData;
  const maskData = new Uint8ClampedArray(width * height * 4);
  
  for (let i = 0; i < data.length; i += 4) {
    const alpha = data[i + 3];
    maskData[i] = alpha;
    maskData[i + 1] = alpha;
    maskData[i + 2] = alpha;
    maskData[i + 3] = 255;
  }
  
  return new ImageData(maskData, width, height);
}

/**
 * Create shadow projection from mask
 */
function createShadowProjection(
  mask: ImageData,
  light: LightSettings,
  settings: ShadowSettings
): ImageData {
  const { width, height, data } = mask;
  const shadowData = new Uint8ClampedArray(width * height * 4);
  
  // Find subject bounds
  let minY = height, maxY = 0;
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const idx = (y * width + x) * 4;
      if (data[idx] > 127) {
        minY = Math.min(minY, y);
        maxY = Math.max(maxY, y);
      }
    }
  }
  
  const subjectHeight = maxY - minY;
  if (subjectHeight <= 0) {
    return new ImageData(shadowData, width, height);
  }
  
  // Calculate base shadow offset
  const baseLength = height * 0.5 * settings.falloffDistance;
  const offset = calculateShadowOffset(light.angle, light.elevation, baseLength);
  
  // Project shadow
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const srcIdx = (y * width + x) * 4;
      const maskValue = data[srcIdx];
      
      if (maskValue < 10) continue;
      
      // Height factor (0 at bottom/contact, 1 at top)
      const heightFactor = Math.max(0, (maxY - y) / subjectHeight);
      
      // Calculate shadow position
      const shadowX = Math.round(x + offset.x * heightFactor);
      const shadowY = Math.round(y + offset.y * heightFactor);
      
      if (shadowX >= 0 && shadowX < width && shadowY >= 0 && shadowY < height) {
        const dstIdx = (shadowY * width + shadowX) * 4;
        
        // Attenuation based on height
        const attenuation = 1.0 - heightFactor * settings.opacityDecay;
        const shadowValue = Math.round(maskValue * attenuation);
        
        // Max blend
        shadowData[dstIdx] = Math.max(shadowData[dstIdx], shadowValue);
        shadowData[dstIdx + 1] = Math.max(shadowData[dstIdx + 1], shadowValue);
        shadowData[dstIdx + 2] = Math.max(shadowData[dstIdx + 2], shadowValue);
        shadowData[dstIdx + 3] = 255;
      }
    }
  }
  
  return new ImageData(shadowData, width, height);
}

/**
 * Create contact shadow at base of subject
 */
function createContactShadow(
  mask: ImageData,
  settings: ShadowSettings
): ImageData {
  const { width, height, data } = mask;
  const contactData = new Uint8ClampedArray(width * height * 4);
  
  // Find bottom of mask
  let maxY = 0;
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const idx = (y * width + x) * 4;
      if (data[idx] > 127) {
        maxY = Math.max(maxY, y);
      }
    }
  }
  
  const contactHeight = Math.max(Math.floor(height * 0.05), 10);
  const contactStart = Math.max(0, maxY - contactHeight);
  
  // Create contact zone
  for (let y = contactStart; y < Math.min(height, maxY + contactHeight / 2); y++) {
    const refY = Math.min(y, maxY);
    
    // Calculate fade
    let fade: number;
    if (y <= maxY) {
      fade = (y - contactStart) / contactHeight;
    } else {
      fade = 1.0 - (y - maxY) / (contactHeight / 2);
    }
    fade = Math.max(0, Math.min(1, fade));
    
    for (let x = 0; x < width; x++) {
      const refIdx = (refY * width + x) * 4;
      const dstIdx = (y * width + x) * 4;
      
      if (data[refIdx] > 127) {
        const value = Math.round(255 * fade * settings.contactDarkness);
        contactData[dstIdx] = value;
        contactData[dstIdx + 1] = value;
        contactData[dstIdx + 2] = value;
        contactData[dstIdx + 3] = 255;
      }
    }
  }
  
  // Apply small blur for contact shadow
  const blurRadius = Math.max(2, Math.floor(height * 0.005 * (1 - settings.contactSharpness) + 2));
  return stackBlur(new ImageData(contactData, width, height), blurRadius);
}

/**
 * Apply progressive blur based on distance from contact
 */
function applyDistanceBlur(
  shadow: ImageData,
  mask: ImageData,
  settings: ShadowSettings,
  light: LightSettings
): ImageData {
  const { width, height } = shadow;
  
  // Find contact point (bottom of mask)
  let maxY = 0;
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const idx = (y * width + x) * 4;
      if (mask.data[idx] > 127) {
        maxY = Math.max(maxY, y);
      }
    }
  }
  
  // Create multiple blur layers
  const numLayers = 6;
  const layers: ImageData[] = [];
  
  for (let i = 0; i < numLayers; i++) {
    const layerDist = i / numLayers;
    const blurAmount = Math.floor(2 + layerDist * height * 0.08 * settings.blurGrowth * light.softness);
    layers.push(stackBlur(
      new ImageData(new Uint8ClampedArray(shadow.data), width, height),
      blurAmount
    ));
  }
  
  // Blend layers based on distance
  const resultData = new Uint8ClampedArray(width * height * 4);
  
  for (let y = 0; y < height; y++) {
    const distFromContact = y - maxY;
    
    // Determine which layer to use
    const normalizedDist = Math.max(0, distFromContact) / (height * 0.3);
    const layerIdx = Math.min(Math.floor(normalizedDist * numLayers), numLayers - 1);
    const nextLayerIdx = Math.min(layerIdx + 1, numLayers - 1);
    const blend = (normalizedDist * numLayers) % 1;
    
    for (let x = 0; x < width; x++) {
      const idx = (y * width + x) * 4;
      
      // Interpolate between layers
      const value1 = layers[layerIdx].data[idx];
      const value2 = layers[nextLayerIdx].data[idx];
      const value = Math.round(value1 * (1 - blend) + value2 * blend);
      
      resultData[idx] = value;
      resultData[idx + 1] = value;
      resultData[idx + 2] = value;
      resultData[idx + 3] = 255;
    }
  }
  
  return new ImageData(resultData, width, height);
}

/**
 * Apply depth-based warping to shadow
 */
function applyDepthWarp(
  shadow: ImageData,
  depthMap: ImageData,
  light: LightSettings
): ImageData {
  const { width, height } = shadow;
  const resultData = new Uint8ClampedArray(width * height * 4);
  
  // Light direction
  const lightRad = (light.angle * Math.PI) / 180;
  const lightX = Math.cos(lightRad);
  const lightY = -Math.sin(lightRad);
  
  const warpStrength = 15.0;
  
  for (let y = 1; y < height - 1; y++) {
    for (let x = 1; x < width - 1; x++) {
      // Calculate depth gradient (Sobel-like)
      const idxL = (y * width + (x - 1)) * 4;
      const idxR = (y * width + (x + 1)) * 4;
      const idxT = ((y - 1) * width + x) * 4;
      const idxB = ((y + 1) * width + x) * 4;
      
      const gradX = (depthMap.data[idxR] - depthMap.data[idxL]) / 255.0;
      const gradY = (depthMap.data[idxB] - depthMap.data[idxT]) / 255.0;
      
      // Displacement based on depth gradient and light
      const dispX = gradX * lightX * warpStrength;
      const dispY = gradY * lightY * warpStrength;
      
      // Sample from displaced position
      const srcX = Math.round(x - dispX);
      const srcY = Math.round(y - dispY);
      
      const dstIdx = (y * width + x) * 4;
      
      if (srcX >= 0 && srcX < width && srcY >= 0 && srcY < height) {
        const srcIdx = (srcY * width + srcX) * 4;
        
        // Modulate by depth (higher = lighter shadow)
        const idx = (y * width + x) * 4;
        const depthMod = 1.0 - (depthMap.data[idx] / 255.0) * 0.3;
        
        resultData[dstIdx] = Math.round(shadow.data[srcIdx] * depthMod);
        resultData[dstIdx + 1] = Math.round(shadow.data[srcIdx + 1] * depthMod);
        resultData[dstIdx + 2] = Math.round(shadow.data[srcIdx + 2] * depthMod);
        resultData[dstIdx + 3] = 255;
      }
    }
  }
  
  return new ImageData(resultData, width, height);
}

/**
 * Combine two ImageData by taking maximum values
 */
function maxBlend(a: ImageData, b: ImageData): ImageData {
  const resultData = new Uint8ClampedArray(a.data.length);
  
  for (let i = 0; i < a.data.length; i += 4) {
    resultData[i] = Math.max(a.data[i], b.data[i]);
    resultData[i + 1] = Math.max(a.data[i + 1], b.data[i + 1]);
    resultData[i + 2] = Math.max(a.data[i + 2], b.data[i + 2]);
    resultData[i + 3] = 255;
  }
  
  return new ImageData(resultData, a.width, a.height);
}

/**
 * Generate complete shadow from mask
 */
export function generateShadow(
  mask: ImageData,
  light: LightSettings = defaultLightSettings,
  settings: ShadowSettings = defaultShadowSettings,
  depthMap?: ImageData
): ImageData {
  // 1. Create projected shadow
  const projectedShadow = createShadowProjection(mask, light, settings);
  
  // 2. Apply distance-based blur
  const blurredShadow = applyDistanceBlur(projectedShadow, mask, settings, light);
  
  // 3. Create contact shadow
  const contactShadow = createContactShadow(mask, settings);
  
  // 4. Combine shadows
  let combined = maxBlend(blurredShadow, contactShadow);
  
  // 5. Apply depth warp if provided
  if (depthMap) {
    combined = applyDepthWarp(combined, depthMap, light);
  }
  
  // 6. Apply intensity
  const { width, height } = combined;
  const resultData = new Uint8ClampedArray(combined.data.length);
  
  for (let i = 0; i < combined.data.length; i += 4) {
    const value = Math.round(combined.data[i] * light.intensity);
    resultData[i] = value;
    resultData[i + 1] = value;
    resultData[i + 2] = value;
    resultData[i + 3] = 255;
  }
  
  return new ImageData(resultData, width, height);
}

/**
 * Composite foreground onto background with shadow
 */
export function compositeImages(
  foreground: ImageData,
  background: ImageData,
  mask: ImageData,
  shadow: ImageData,
  position: { x: number; y: number } = { x: 0, y: 0 }
): ImageData {
  const bgWidth = background.width;
  const bgHeight = background.height;
  const fgWidth = foreground.width;
  const fgHeight = foreground.height;
  
  // Copy background
  const resultData = new Uint8ClampedArray(background.data);
  
  // Apply shadow
  for (let y = 0; y < fgHeight; y++) {
    const bgY = y + position.y;
    if (bgY < 0 || bgY >= bgHeight) continue;
    
    for (let x = 0; x < fgWidth; x++) {
      const bgX = x + position.x;
      if (bgX < 0 || bgX >= bgWidth) continue;
      
      const srcIdx = (y * fgWidth + x) * 4;
      const dstIdx = (bgY * bgWidth + bgX) * 4;
      
      // Shadow darkening
      const shadowAlpha = shadow.data[srcIdx] / 255.0 * 0.7;
      resultData[dstIdx] = Math.round(resultData[dstIdx] * (1 - shadowAlpha));
      resultData[dstIdx + 1] = Math.round(resultData[dstIdx + 1] * (1 - shadowAlpha));
      resultData[dstIdx + 2] = Math.round(resultData[dstIdx + 2] * (1 - shadowAlpha));
    }
  }
  
  // Composite foreground
  for (let y = 0; y < fgHeight; y++) {
    const bgY = y + position.y;
    if (bgY < 0 || bgY >= bgHeight) continue;
    
    for (let x = 0; x < fgWidth; x++) {
      const bgX = x + position.x;
      if (bgX < 0 || bgX >= bgWidth) continue;
      
      const srcIdx = (y * fgWidth + x) * 4;
      const dstIdx = (bgY * bgWidth + bgX) * 4;
      
      // Alpha blend
      const alpha = mask.data[srcIdx] / 255.0;
      
      if (alpha > 0.01) {
        resultData[dstIdx] = Math.round(
          foreground.data[srcIdx] * alpha + resultData[dstIdx] * (1 - alpha)
        );
        resultData[dstIdx + 1] = Math.round(
          foreground.data[srcIdx + 1] * alpha + resultData[dstIdx + 1] * (1 - alpha)
        );
        resultData[dstIdx + 2] = Math.round(
          foreground.data[srcIdx + 2] * alpha + resultData[dstIdx + 2] * (1 - alpha)
        );
      }
    }
  }
  
  return new ImageData(resultData, bgWidth, bgHeight);
}

/**
 * Resize ImageData to fit target dimensions
 */
export function resizeImageData(
  imageData: ImageData,
  targetWidth: number,
  targetHeight: number
): ImageData {
  const canvas = document.createElement('canvas');
  const ctx = canvas.getContext('2d')!;
  
  // Draw original
  const tempCanvas = document.createElement('canvas');
  tempCanvas.width = imageData.width;
  tempCanvas.height = imageData.height;
  tempCanvas.getContext('2d')!.putImageData(imageData, 0, 0);
  
  // Resize
  canvas.width = targetWidth;
  canvas.height = targetHeight;
  ctx.drawImage(tempCanvas, 0, 0, targetWidth, targetHeight);
  
  return ctx.getImageData(0, 0, targetWidth, targetHeight);
}
