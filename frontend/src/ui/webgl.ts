/** WebGL2 support; false in jsdom and on old devices, where 3D scenes render nothing. */
export function hasWebGL(): boolean {
  try {
    return 'WebGL2RenderingContext' in window && !!document.createElement('canvas').getContext('webgl2')
  } catch {
    return false
  }
}
