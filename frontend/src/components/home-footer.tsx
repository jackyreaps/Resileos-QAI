import Link from "next/link";

export function HomeFooter() {
  return (
    <footer className="mt-16 border-t border-border px-4 py-10">
      <div className="mx-auto grid max-w-6xl gap-8 sm:grid-cols-3">
        <div>
          <h2 className="text-sm font-medium">Talk and ask</h2>
          <ul className="mt-3 space-y-2 text-sm text-muted-foreground">
            <li>
              <Link href="/souls">Souls</Link>
            </li>
            <li>
              <Link href="/chat">Chat</Link>
            </li>
            <li>
              <Link href="/proof">Proof Verifier</Link>
            </li>
          </ul>
        </div>
        <div>
          <h2 className="text-sm font-medium">Make and learn</h2>
          <ul className="mt-3 space-y-2 text-sm text-muted-foreground">
            <li>
              <Link href="/studio">Studio</Link>
            </li>
            <li>
              <Link href="/academy">Academy</Link>
            </li>
            <li>
              <Link href="/video">Video</Link>
            </li>
          </ul>
        </div>
        <div>
          <h2 className="text-sm font-medium">Check and keep</h2>
          <ul className="mt-3 space-y-2 text-sm text-muted-foreground">
            <li>
              <Link href="/hubs">Hubs</Link>
            </li>
            <li>
              <Link href="/characters">Characters</Link>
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
