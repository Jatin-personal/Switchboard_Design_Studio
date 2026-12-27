declare module 'three/examples/jsm/controls/OrbitControls.js' {
  export class OrbitControls {
    constructor(camera: any, domElement: any)
    enableDamping: boolean
    dampingFactor: number
    target: any
    minDistance: number
    maxDistance: number
    maxPolarAngle: number
    update(): void
    dispose(): void
  }
}
