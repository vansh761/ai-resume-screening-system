import { Link } from 'react-router'
import { Sheet } from '../components/ui'

export function NotFound() {
  return (
    <Sheet className="mx-auto max-w-md p-6">
      <h1 className="font-display text-3xl">Page not found</h1>
      <p className="mt-2 text-muted">That address doesn't lead anywhere.</p>
      <p className="mt-6">
        <Link to="/" className="underline">
          Go to the start page
        </Link>
      </p>
    </Sheet>
  )
}
