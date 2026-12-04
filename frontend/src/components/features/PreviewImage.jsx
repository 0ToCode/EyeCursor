import { Camera } from 'lucide-react'
import { usePreview } from '../../hooks/useAgent'

/** The camera frame with the engine's own overlay (face = blue, eyes = green, pupils = red crosses). */
export default function PreviewImage({ running }) {
  const url = usePreview()
  return (
    <div className="relative aspect-[4/3] w-full overflow-hidden rounded-xl border border-line bg-sunken">
      {running && url ? (
        <img src={url} alt="Live camera preview from the EyeCursor agent" className="size-full object-contain" draggable="false" />
      ) : (
        <div className="absolute inset-0 grid place-items-center text-center text-sm text-faint">
          <div>
            <Camera className="mx-auto mb-2 size-8 opacity-60" aria-hidden="true" />
            {running ? 'Waiting for the first frame…' : 'No camera signal'}
          </div>
        </div>
      )}
    </div>
  )
}
