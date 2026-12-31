import Link from "next/link";

export default function NotFound() {
  return (
    <main className="mx-auto flex w-full max-w-lg flex-col gap-4 px-4 py-16">
      <h1 className="text-3xl font-semibold">Page not found</h1>
      <p className="text-muted-foreground">That address is not part of this app.</p>
      <Link href="/" className="text-primary underline">
        Back home
      </Link>
    </main>
  );
}
