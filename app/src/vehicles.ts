import type { Spots } from './trip'

/**
 * Every folder in src/vehicles is one vehicle: vehicle.json, drive.json, model.glb, light.glb, shadow.webp, thumb.webp.
 * Drop a folder in and it appears in the garage; nothing needs registering.
 */
export type VehicleInfo = {
  order: number
  year: number
  make: string
  model: string
  category: string
  /** drivetrain diagram in the specs panel */
  drive: 'RWD' | 'FWD' | 'AWD' | 'Chain' | 'Shaft' | 'Belt'
  /** starting angle in radians, when the default three-quarter view does not flatter it */
  yaw?: number
  /** camera distance and aim height in metres, for vehicles much smaller than a car */
  dist?: number
  aim?: number
  /** what opens at a tap, in words; how it moves is stored in the model, see blender/moving.py */
  opens?: string
  /** amount is the bar's fill from 0 to 1; leave it out for plain text */
  specs: { label: string; value: string; amount?: number }[]
  ownership: { owner?: string; acquired?: string; owned?: string; mileage?: string; color?: string; status?: string }
  notes?: string
  credit: { title: string; author: string; url: string; license: string; licenseUrl: string; changes: string }
}

/** drive.json holds where the wheels and lamps are, for driving; scripts/spots.mjs writes it. */
export type Vehicle = VehicleInfo & { spots: Spots; id: string; modelUrl: string; lightUrl: string; shadowUrl: string; thumbUrl: string }

const info = import.meta.glob<VehicleInfo>('./vehicles/*/vehicle.json', { eager: true, import: 'default' })
const spots = import.meta.glob<Spots>('./vehicles/*/drive.json', { eager: true, import: 'default' })
const files = import.meta.glob<string>('./vehicles/*/*.{glb,webp}', { eager: true, query: '?url', import: 'default' })

export const vehicles: Vehicle[] = Object.entries(info)
  .map(([path, v]) => {
    const dir = path.slice(0, path.lastIndexOf('/'))
    const file = (name: string) => {
      const url = files[`${dir}/${name}`]
      if (!url) throw new Error(`${dir} is missing ${name}`)
      return url
    }
    return {
      ...v,
      id: dir.split('/').pop()!,
      spots: spots[`${dir}/drive.json`],
      modelUrl: file('model.glb'),
      lightUrl: file('light.glb'),
      shadowUrl: file('shadow.webp'),
      thumbUrl: file('thumb.webp'),
    }
  })
  .sort((a, b) => a.order - b.order)
