import { useEffect, useRef } from 'react'
import L from 'leaflet'
import type { RegionStatus } from '../types'
import { STATUS_COLOR, STATUS_LABEL } from '../utils/status'

const CITY_CENTERS: Record<string, L.LatLngTuple> = {
  Karachi: [24.86, 67.01],
  Lahore: [31.52, 74.36],
  Islamabad: [33.69, 73.05],
}

interface Props {
  statuses: RegionStatus[]
  selectedRegion: string | null
  selectedIsp: string
  onSelect: (region: string, isp: string) => void
}

// Map province name to the displayed statuses
function bestStatusForProvince(
  province: string,
  isp: string,
  statuses: RegionStatus[]
): { status: RegionStatus['overall_status']; items: RegionStatus[] } {
  const matches = statuses.filter(
    s => s.region !== null &&
      (provinceOf(s.region) === province) &&
      (isp === '' || s.isp === isp)
  )
  if (!matches.length) return { status: 'insufficient_data', items: [] }

  // Worst status wins for display
  const rank: Record<string, number> = {
    disrupted: 3, degraded: 2, operational: 1, insufficient_data: 0
  }
  const worst = matches.reduce((a, b) =>
    (rank[b.overall_status] ?? 0) > (rank[a.overall_status] ?? 0) ? b : a
  )
  return { status: worst.overall_status, items: matches }
}

function provinceOf(region: string): string {
  const m: Record<string, string> = {
    Karachi: 'Sindh',
    Lahore: 'Punjab',
    Islamabad: 'Islamabad Capital Territory',
  }
  return m[region] || region
}

export function PakistanMap({ statuses, selectedRegion, selectedIsp, onSelect }: Props) {
  const mapRef = useRef<L.Map | null>(null)
  const containerRef = useRef<HTMLDivElement>(null)
  const layerRef = useRef<L.LayerGroup | null>(null)

  useEffect(() => {
    if (mapRef.current || !containerRef.current) return

    const map = L.map(containerRef.current, {
      center: [30.0, 69.5],
      zoom: 5,
      zoomControl: false,
      scrollWheelZoom: false,
      zoomSnap: 0.25,
    })

    L.control.zoom({ position: 'topright' }).addTo(map)
    map.fitBounds([[23.5, 60.9], [37.1, 77.9]], { padding: [16, 16], maxZoom: 6 })

    map.attributionControl.addAttribution('<a href="https://www.geoboundaries.org/">Province boundaries: geoBoundaries</a>')

    const resize = new ResizeObserver(() => map.invalidateSize({ pan: false }))
    resize.observe(containerRef.current)
    mapRef.current = map
    return () => {
      resize.disconnect()
      map.remove()
      mapRef.current = null
      layerRef.current = null
    }
  }, [])

  // Re-draw GeoJSON layer whenever statuses or filter changes
  useEffect(() => {
    const map = mapRef.current
    if (!map) return

    if (layerRef.current) {
      map.removeLayer(layerRef.current)
      layerRef.current = null
    }

    const controller = new AbortController()
    fetch('/pakistan_provinces.geojson', { signal: controller.signal })
      .then(response => {
        if (!response.ok) throw new Error('Could not load province boundaries')
        return response.json()
      })
      .then(geoData => {
        if (controller.signal.aborted) return
        const layer = L.layerGroup()
        L.geoJSON(geoData, {
          style: (feature) => {
            const province = feature?.properties?.province ?? ''
            const { status } = bestStatusForProvince(province, selectedIsp, statuses)
            const isSelected = selectedRegion !== null && feature?.properties?.region === selectedRegion
            return {
              fillColor: STATUS_COLOR[status],
              fillOpacity: isSelected ? 0.53 : status === 'insufficient_data' ? 0.20 : 0.39,
              color: isSelected ? '#124f39' : '#798e85',
              weight: isSelected ? 2 : 1,
            }
          },
          onEachFeature: (feature, layer) => {
            const province = feature.properties?.province ?? ''
            const region = feature.properties?.region ?? null
            const { status, items } = bestStatusForProvince(province, selectedIsp, statuses)

            const label = STATUS_LABEL[status]
            layer.bindTooltip(
              `<strong>${province}</strong><br/>
              <span style="color:${STATUS_COLOR[status]}">${label}</span>`,
              { sticky: true, className: 'pio-tooltip' }
            )

            layer.on('click', () => {
              if (region) {
                const isp = items[0]?.isp || selectedIsp || 'ISP-A'
                onSelect(region, isp)
              }
            })
          },
        }).addTo(layer)

        for (const [city, center] of Object.entries(CITY_CENTERS)) {
          const { status, items } = bestStatusForProvince(provinceOf(city), selectedIsp, statuses)
          L.circleMarker(center, {
            radius: city === selectedRegion ? 7 : 5,
            color: '#ffffff',
            weight: 2,
            fillColor: STATUS_COLOR[status],
            fillOpacity: 1,
          })
            .bindTooltip(city, { permanent: true, direction: 'right', offset: [5, 0], className: 'city-label' })
            .on('click', () => onSelect(city, items[0]?.isp || selectedIsp || 'ISP-A'))
            .addTo(layer)
        }
        layer.addTo(map)
        layerRef.current = layer
      })
      .catch(error => { if (!controller.signal.aborted) console.error(error) })
    return () => controller.abort()
  }, [statuses, selectedRegion, selectedIsp, onSelect])

  return (
    <>
      <div ref={containerRef} className="connectivity-map" aria-label="Interactive map of Pakistan" />
      <div className="map-legend" aria-label="Map legend">
        {Object.entries(STATUS_COLOR).map(([status, color]) => (
          <span key={status}><i style={{ background: color }} />{STATUS_LABEL[status as keyof typeof STATUS_LABEL]}</span>
        ))}
      </div>
    </>
  )
}
