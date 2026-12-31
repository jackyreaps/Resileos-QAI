import Link from "next/link";

export function HomeFooter() {
  return (
    <footer className="mt-16 border-t border-border px-4 py-10">
      <div className="mx-auto grid max-w-6xl gap-8 sm:grid-cols-3">
        <div>
          <h2 className="text-sm font-medium">Talk and learn</h2>
          <ul className="mt-3 space-y-2 text-sm text-muted-foreground">
            <li>
              <Link href="/souls">Souls</Link>
            </li>
            <li>
              <Link href="/academy">Academy</Link>
            </li>
            <li>
              <Link href="/everything">Everything it can do</Link>
            </li>
          </ul>
        </div>
        <div>
          <h2 className="text-sm font-medium">Make and play</h2>
          <ul className="mt-3 space-y-2 text-sm text-muted-foreground">
            <li>
              <Link href="/studio">Studio</Link>
            </li>
            <li>
              <Link href="/game">Play</Link>
            </li>
            <li>
              <Link href="/video">Video</Link>
            </li>
          </ul>
        </div>
        <div>
          <h2 className="text-sm font-medium">Keep and check</h2>
          <ul className="mt-3 space-y-2 text-sm text-muted-foreground">
            <li>
              <Link href="/files">Files</Link>
            </li>
            <li>
              <Link href="/proof">Receipts</Link>
            </li>
            <li>
              <Link href="/pricing">Pricing</Link>
            </li>
          </ul>
        </div>
      </div>
    </footer>
  );
}
